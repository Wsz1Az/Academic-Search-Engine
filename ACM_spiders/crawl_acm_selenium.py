#!/usr/bin/env python3
"""
ACM Digital Library 爬虫 - Selenium + Chrome 版本
使用 undetected-chromedriver 降低被 Cloudflare 等安全验证识别的概率
输出格式与 Scrapy 版本兼容（papers/*.txt）
"""
import os
import time
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# 优先使用 undetected-chromedriver（可绕过 Cloudflare 等验证）
try:
    import undetected_chromedriver as uc
    USE_UNDETECTED = True
except ImportError:
    USE_UNDETECTED = False
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options

# 输出目录：backend/papers（与 main、preprocess 一致）
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
PAPERS_DIR = os.path.join(PROJECT_ROOT, "backend", "papers")

# 配置
SUBJECT = "ai"  # 学科，可选：ai|machine-learning|computer-systems|information-systems|theory-of-computation|software|human-centered-computing 等，见 https://dl.acm.org/browse
EPUB_START, EPUB_END = "20230511", "20260322"  # 出版日期范围 YYYYMMDD
# 不同学科需不同 queryID，可在浏览器中访问对应学科页从 URL 复制；ai 的 queryID 如下
QUERY_ID = "34/2F5459999869"  # ai 学科；换学科时留空或从浏览器 URL 复制
PAGE_START, PAGE_END = 6, 20  # 页范围；小规模测试可改为 (1, 2)


def _list_url(page: int) -> str:
    base = f"https://dl.acm.org/subject/{SUBJECT}?pageSize=50&sortBy=cited&startPage={page}&EpubDate=%5B{EPUB_START}%20TO%20{EPUB_END}%5D"
    return f"{base}&queryID={QUERY_ID}" if QUERY_ID else base
DELAY = 2  # 请求间隔（秒）
# 代理：设置 ACM_NO_PROXY=1 可禁用；否则使用 ACM_PROXY 或 127.0.0.1:12334
PROXY = None if os.environ.get("ACM_NO_PROXY") else (
    os.environ.get("ACM_PROXY") or os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or "http://127.0.0.1:12334"
)


def create_driver():
    """创建 Chrome WebDriver，优先使用 undetected-chromedriver 绕过 Cloudflare"""
    proxy_arg = None
    if PROXY:
        proxy_host = PROXY.replace("http://", "").replace("https://", "").split("/")[0]
        proxy_arg = f"--proxy-server={proxy_host}"
        print(f"使用代理: {PROXY}")

    if USE_UNDETECTED:
        opts = uc.ChromeOptions()
        if proxy_arg:
            opts.add_argument(proxy_arg)
        opts.add_argument("--window-size=1920,1080")
        print("使用 undetected-chromedriver（降低被安全验证识别的概率）")
        return uc.Chrome(options=opts)
    else:
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        opts = Options()
        opts.add_argument("--disable-blink-features=AutomationControlled")
        opts.add_experimental_option("excludeSwitches", ["enable-automation"])
        opts.add_argument("--no-sandbox")
        opts.add_argument("--disable-dev-shm-usage")
        opts.add_argument("--window-size=1920,1080")
        if proxy_arg:
            opts.add_argument(proxy_arg)
        return webdriver.Chrome(options=opts)


def _safe_text(driver, selectors):
    """尝试多个 CSS 选择器，返回第一个匹配的文本"""
    for sel in selectors:
        try:
            el = driver.find_element(By.CSS_SELECTOR, sel)
            if el and el.text and el.text.strip():
                return el.text.strip()
        except Exception:
            continue
    return ""


def extract_article(driver, url):
    """
    从文章详情页提取数据，基于 ACM 新页面结构：
    - h1[property="name"]: 标题
    - span[property="author"]: 作者（givenName + familyName）
    - div.core-self-citation span[property="name"]: 出版信息
    - span.core-date-published: 日期
    - section.abstract / div.abstractInFull: 摘要
    """
    driver.get(url)
    time.sleep(DELAY + 2)  # 多等 2 秒确保动态内容加载

    # 标题：h1[property="name"]（含 subtitle）
    title = _safe_text(driver, [
        "h1[property='name']",
        "h1.citation__title",
        "h1[class*='title']",
        "h1",
    ])
    if not title:
        title = (driver.title or "").replace(" - ACM Digital Library", "").strip()

    # 出版信息：div.core-self-citation 中的期刊名
    pub = _safe_text(driver, [
        "div.core-self-citation span[property='name']",
        "span.epub-section__title",
        "div.core-self-citation a span[property='name']",
    ])

    # 日期：span.core-date-published
    date = _safe_text(driver, [
        "span.core-date-published",
        "span.CitationCoverDate",
        "[class*='date-published']",
    ])

    # 作者：span[property="author"] 内的 givenName + familyName，或 a[title]
    author = []
    for xpath in [
        "//span[@property='author']",  # 新结构：每个作者一个 span
        "//span[@class='loa__author-name']/span",  # 旧结构
    ]:
        try:
            els = driver.find_elements(By.XPATH, xpath)
            for el in els:
                name = ""
                try:
                    a = el.find_element(By.CSS_SELECTOR, "a[title]")
                    name = (a.get_attribute("title") or "").strip()
                except Exception:
                    pass
                if not name:
                    try:
                        given = el.find_element(By.CSS_SELECTOR, "span[property='givenName']")
                        family = el.find_element(By.CSS_SELECTOR, "span[property='familyName']")
                        name = f"{given.text or ''} {family.text or ''}".strip()
                    except Exception:
                        name = el.text.strip() if el.text else ""
                if name and len(name) > 1 and "Info" not in name and "Claims" not in name:
                    author.append(name)
            if author:
                break
        except Exception:
            continue

    # 摘要：优先使用 ACM 新结构 section#abstract div[role="paragraph"]（完整摘要）
    abstract = ""
    for container_sel, content_sel in [
        ("section#abstract", "div[role='paragraph']"),           # 新结构：完整摘要
        ("section[property='abstract']", "div[role='paragraph']"),
        ("section#abstract", None),                               # 容器全文
        ("section[property='abstract']", None),
        ("div.abstractInFull", None),
        ("section.abstract", None),
        ("[class*='abstractInFull']", None),
        ("div.abstract-section", None),
    ]:
        try:
            container = driver.find_element(By.CSS_SELECTOR, container_sel)
            if not container:
                continue
            if content_sel:
                paras = container.find_elements(By.CSS_SELECTOR, content_sel)
                parts = []
                for p in paras:
                    if p and p.text and p.text.strip():
                        parts.append(p.text.strip())
                abstract = " ".join(parts) if parts else ""
            else:
                abstract = " ".join(t.strip() for t in container.text.split() if t.strip()) if container.text else ""
            if abstract and len(abstract) > 50:
                break
        except Exception:
            continue
    return {
        "title": title,
        "pub": pub,
        "date": date,
        "author": author,
        "abstract": abstract,
        "url": url,
    }


def save_paper(data, index):
    """保存为 papers/{index}.txt，格式与 Scrapy pipeline 一致"""
    os.makedirs(PAPERS_DIR, exist_ok=True)
    path = os.path.join(PAPERS_DIR, f"{index}.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write(str(data.get("title", "")) + "\n")
        f.write(", ".join(str(a) for a in data.get("author", [])) + "\n")
        f.write(str(data.get("pub", "")) + "\n")
        f.write(str(data.get("date", "")) + "\n")
        f.write(str(data.get("abstract", "")) + "\n")
        f.write(str(data.get("url", "")) + "\n")
    print(f"  已保存: {path}")


VERIFY_POLL_INTERVAL = 2   # 检测间隔（秒）
VERIFY_TIMEOUT = 90        # 自动检测超时（秒），超时后需手动按回车


def _normalize_url(url):
    """URL 规范化，便于去重比较"""
    if not url:
        return ""
    url = url.strip().rstrip("/")
    if url.startswith("https://"):
        return url
    if url.startswith("http://"):
        return url.replace("http://", "https://", 1)
    return "https://dl.acm.org" + url if url.startswith("/") else url


def load_existing_urls_and_next_index():
    """
    扫描 backend/papers 下已有文件，收集 URL 并计算下一个可用序号。
    返回 (existing_urls_set, next_index)
    """
    existing_urls = set()
    max_index = -1
    if not os.path.isdir(PAPERS_DIR):
        return existing_urls, 1000
    for fname in os.listdir(PAPERS_DIR):
        if not fname.endswith(".txt"):
            continue
        try:
            idx = int(fname[:-4])
            max_index = max(max_index, idx)
        except ValueError:
            continue
        path = os.path.join(PAPERS_DIR, fname)
        try:
            with open(path, "r", encoding="utf-8") as f:
                lines = f.readlines()
            if lines:
                url = lines[-1].strip()
                if url and ("dl.acm.org" in url or url.startswith("/doi/")):
                    existing_urls.add(_normalize_url(url))
        except Exception:
            pass
    next_index = max_index + 1 if max_index >= 0 else 1000
    return existing_urls, next_index


def wait_for_verification_passed(driver):
    """
    等待安全验证通过：自动检测列表页是否加载成功；
    若超时则提示用户手动完成验证后按回车。
    """
    print("\n等待安全验证通过...")
    print("若出现「执行安全验证」页面，请在浏览器中完成验证（勾选、点击等）")
    elapsed = 0
    while elapsed < VERIFY_TIMEOUT:
        try:
            links = driver.find_elements(By.CSS_SELECTOR, "span.hlFld-Title a")
            if links:
                print(f"  验证已通过，检测到 {len(links)} 篇文章，继续爬取")
                return
        except Exception:
            pass
        time.sleep(VERIFY_POLL_INTERVAL)
        elapsed += VERIFY_POLL_INTERVAL
        if elapsed % 10 == 0 and elapsed > 0:
            print(f"  已等待 {elapsed} 秒，请完成浏览器中的验证...")
    print("\n" + "=" * 60)
    print("自动检测超时。若您已在浏览器中完成验证，请按 回车键 继续")
    print("若仍未完成，请先完成验证再按回车")
    print("=" * 60)
    input()


def main():
    print("ACM 爬虫 (Selenium + Chrome)")
    print(f"学科范围: {SUBJECT} | 日期: {EPUB_START}–{EPUB_END} | 页: {PAGE_START}–{PAGE_END}")
    print(f"输出目录: {PAPERS_DIR}")
    existing_urls, paper_index = load_existing_urls_and_next_index()
    print(f"已有 {len(existing_urls)} 篇，新数据从序号 {paper_index} 开始")
    driver = create_driver()
    saved_count = 0
    try:
        for page in range(PAGE_START, PAGE_END + 1):
            list_url = _list_url(page)
            print(f"\n正在爬取列表页 {page}: {list_url[:80]}...")
            driver.get(list_url)
            time.sleep(3)  # 给安全验证页足够加载时间
            # 首次访问时必等验证；中间某页出现 0 篇时也视为可能触发了验证
            if page == PAGE_START:
                wait_for_verification_passed(driver)
            links = driver.find_elements(By.CSS_SELECTOR, "span.hlFld-Title a")
            hrefs = []
            for a in links:
                href = a.get_attribute("href")
                if href and "/doi/" in href and "/doi/proceedings/" not in href:
                    hrefs.append(href)
            # 找到 0 篇时，可能是中途出现验证，等待用户完成并重试
            if not hrefs:
                print("  找到 0 篇，可能触发了安全验证，请完成验证...")
                wait_for_verification_passed(driver)
                time.sleep(2)
                links = driver.find_elements(By.CSS_SELECTOR, "span.hlFld-Title a")
                hrefs = []
                for a in links:
                    href = a.get_attribute("href")
                    if href and "/doi/" in href and "/doi/proceedings/" not in href:
                        hrefs.append(href)
            # 过滤已爬取的 URL
            new_hrefs = [h for h in hrefs if _normalize_url(h) not in existing_urls]
            skipped = len(hrefs) - len(new_hrefs)
            if skipped:
                print(f"  找到 {len(hrefs)} 篇，跳过 {skipped} 篇已存在，待爬 {len(new_hrefs)} 篇")
            elif new_hrefs:
                print(f"  找到 {len(new_hrefs)} 篇文章")
            else:
                print(f"  找到 {len(hrefs)} 篇（本页无新文章，可能已到底部）" if hrefs else "  本页无文章，跳过")
            for href in new_hrefs:
                try:
                    data = extract_article(driver, href)
                    # 跳过提取失败的文章（无标题且无摘要）
                    if not data.get("title") and not data.get("abstract"):
                        print(f"  跳过（提取失败）: {href[:60]}...")
                        continue
                    save_paper(data, paper_index)
                    existing_urls.add(_normalize_url(href))
                    paper_index += 1
                    saved_count += 1
                except Exception as e:
                    print(f"  跳过 {href}: {e}")
                time.sleep(DELAY)
    finally:
        try:
            driver.quit()
        except Exception:
            pass  # 忽略 Ctrl+C 等中断时的 quit 错误
    print(f"\n完成，本次新保存 {saved_count} 篇到 {PAPERS_DIR}")


if __name__ == "__main__":
    main()
