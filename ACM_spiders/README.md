# ACM Digital Library 爬虫使用文档

本目录包含两种 ACM 论文爬虫实现：**Scrapy 版本**与 **Selenium + Chrome 版本**。两者输出格式相同，均保存至 `backend/papers/` 目录。

---

## 一、环境准备

### 1.1 安装依赖

```bash
pip install -r ../requirements.txt
```

或单独安装爬虫相关依赖：

```bash
# Scrapy 版本
pip install scrapy itemadapter

# Selenium 版本（推荐，可绕过 403 及安全验证）
pip install selenium undetected-chromedriver
```

### 1.2 Selenium 额外要求

- **Google Chrome**：需已安装 [Chrome 浏览器](https://www.google.com/chrome/)
- **undetected-chromedriver**：用于降低被 Cloudflare 等安全验证识别的概率（`pip install undetected-chromedriver`）
- **代理**（国内访问 ACM 必需）：如 v2rayN、Clash 等，混合端口常用 `127.0.0.1:12334`

---

## 二、Selenium 爬虫（推荐）

### 2.1 为什么用 Selenium？

ACM 对 Scrapy 等直接 HTTP 请求常返回 **403 Forbidden**，且可能显示 **「执行安全验证」** 页面（Cloudflare 等），原因包括：

- TLS 指纹与真实浏览器不同
- 请求头/行为被识别为爬虫

本爬虫使用 **undetected-chromedriver** 驱动 Chrome，可降低被安全验证识别的概率；若仍出现验证页，请在浏览器中完成验证，爬虫会自动检测通过后继续。

### 2.2 基本使用

```bash
cd ACM_spiders
python crawl_acm_selenium.py
```

运行后会：

1. 自动打开 Chrome 窗口并访问 ACM 列表页
2. **暂停并提示**：若出现人机验证（验证码、勾选等），请在浏览器中完成，完成后回到终端按 **回车键** 继续
3. 逐篇进入详情页并提取：标题、作者、出版信息、日期、摘要、URL
4. 将结果保存到 `../backend/papers/` 目录

### 2.3 配置说明

在 `crawl_acm_selenium.py` 顶部可修改：

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `SUBJECT` | ai | 学科范围，可选：`ai`、`machine-learning`、`computer-systems`、`information-systems`、`theory-of-computation`、`software`、`human-centered-computing` 等（见 [ACM Browse](https://dl.acm.org/browse)） |
| `EPUB_START`, `EPUB_END` | 20210511, 20230511 | 出版日期范围（YYYYMMDD） |
| `PAGE_START`, `PAGE_END` | 1, 20 | 爬取页数范围 |
| `DELAY` | 2 | 每次请求间隔（秒），建议 ≥2 以免被封 |
| `PROXY` | 见下方 | 代理地址 |

### 2.4 代理配置

**默认**：使用 `http://127.0.0.1:12334`（v2rayN 混合端口）。

**自定义代理**（PowerShell）：

```powershell
$env:ACM_PROXY = "http://127.0.0.1:12334"
python crawl_acm_selenium.py
```

**禁用代理**（如已在海外或使用系统代理）：

```powershell
$env:ACM_NO_PROXY = "1"
python crawl_acm_selenium.py
```

### 2.5 无头模式（可选）

若不想显示 Chrome 窗口，可在 `create_driver()` 中加入：

```python
opts.add_argument("--headless=new")
```

### 2.6 安全验证（「执行安全验证」页面）

若 ACM 出现 **「此网站使用安全服务来防范恶意自动程序」** 等验证页：

1. **在浏览器中完成验证**：勾选、点击或完成验证码
2. **自动检测**：爬虫会每 2 秒检测一次，验证通过后**自动继续**，无需操作
3. **超时处理**：若 90 秒内未检测到通过，会提示「请按回车键继续」，完成验证后按 **Enter** 即可

建议安装 `undetected-chromedriver` 以降低出现验证页的概率：

```bash
pip install undetected-chromedriver
```

### 2.7 常见问题

| 现象 | 处理方式 |
|------|----------|
| `selenium.common.exceptions.SessionNotCreatedException` | 升级 Chrome 到最新版，或安装与 Chrome 版本匹配的 chromedriver |
| 页面加载慢 | 适当增大 `DELAY`，或检查网络/代理 |
| 仍出现 403 | 确认代理已开启，或尝试更换代理节点（如美国、欧洲） |

---

## 三、Scrapy 爬虫

### 3.1 基本使用

```bash
cd ACM_spiders
python -m scrapy crawl article
```

> 若直接输入 `scrapy` 报错，请使用 `python -m scrapy`。

### 3.2 代理配置

在 `ACM_spiders/settings.py` 中设置：

```python
ACM_PROXY = "http://127.0.0.1:12334"
```

或通过环境变量：

```powershell
$env:ACM_PROXY = "http://127.0.0.1:12334"
python -m scrapy crawl article
```

### 3.3 修改爬取范围

在 `ACM_spiders/spiders/spider.py` 中修改 `start_urls` 的 `range(1, 2)` 为 `range(1, 20)` 等。

### 3.4 说明

国内环境下 Scrapy 常遇到 403，建议优先使用 Selenium 版本。

---

## 四、输出格式

两种爬虫均输出到 `backend/papers/{序号}.txt`，每行一项：

```
标题
作者1, 作者2, ...
出版信息
日期
摘要
URL
```

序号从 1000 起，避免覆盖已有 0–999 的论文。

---

## 五、目录结构

```
ACM_spiders/
├── README.md                 # 本文档
├── crawl_acm_selenium.py     # Selenium 爬虫（推荐）
├── scrapy.cfg
└── ACM_spiders/
    ├── settings.py           # Scrapy 配置（含代理）
    ├── middlewares.py
    ├── pipelines.py
    ├── items.py
    └── spiders/
        └── spider.py         # Scrapy 爬虫
```

---

## 六、与后续流程的衔接

爬取完成后，`backend/papers/` 中的 txt 文件可直接用于：

- `preprocess/` 中的文本预处理与倒排索引
- `main/` 中的 FastAPI 检索服务

无需额外转换。
