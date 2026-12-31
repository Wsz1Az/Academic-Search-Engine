"""
公共工具：停用词、分词、文档元数据解析
供 main.py、build_index.py、generate_text_vector.py 共用
"""
import re
from pathlib import Path


def get_stop_words():
    """返回停用词集合（与 main/generate_text_vector/preprocess 一致）"""
    from stop_words import get_stop_words as _get
    sw = set(_get('en'))
    sw.update(["using", "show", "result", "large", "also",
               "iv", "one", "two", "new", "previously", "shown", "based"])
    return sw


def _ensure_nltk_wordnet():
    """首次使用时若本地无 WordNet 语料则自动下载（与 README 中手动 download 等价）。"""
    import nltk
    try:
        from nltk.corpus import wordnet as wn
        wn.synsets("test")
    except (LookupError, OSError):
        nltk.download("wordnet", quiet=True)
        nltk.download("omw-1.4", quiet=True)


def get_lemmatizer():
    """返回 NLTK WordNetLemmatizer"""
    _ensure_nltk_wordnet()
    from nltk.stem.wordnet import WordNetLemmatizer
    return WordNetLemmatizer()


# 常见缩写/简写 -> 词表中的完整形式，用于查询扩展
QUERY_EXPANSION = {
    "ai": ["artificial", "intelligence"],
    "ml": ["machine", "learning"],
    "dl": ["deep", "learning"],
    "nlp": ["natural", "language", "processing"],
    "cv": ["computer", "vision"],
    "tech": ["technology"],
    "techs": ["technology"],
}


def expand_query_tokens(tokens: list) -> list:
    """对查询词进行扩展：缩写映射为词表中的完整形式"""
    out = []
    for w in tokens:
        if w in QUERY_EXPANSION:
            out.extend(QUERY_EXPANSION[w])
        else:
            out.append(w)
    return out


def tokenize(text: str, lem, stop_words: set) -> list:
    """
    文本预处理与分词（与 main.handle_query、generate_text_vector 一致）
    返回 lemmatize 后的词列表
    """
    text = re.sub("[^a-zA-Z]", " ", text)
    text = text.lower()
    text = re.sub("&lt;/?.*?&gt", " &lt;&gt; ", text)
    text = re.sub(r"(\d|\W)+", " ", text)
    words = text.split()
    return [lem.lemmatize(w) for w in words if w not in stop_words]


def extract_snippet(
    abstract: str,
    query_message: str,
    expanded_tokens: list,
    min_len: int = 120,
    max_len: int = 220,
    fallback_len: int = 160,
) -> str:
    """
    从摘要中截取用于展示的片段：优先覆盖查询词/扩展词命中位置，长度约 min_len~max_len；
    无命中时返回摘要前 fallback_len 字符（可带省略号）。
    """
    abstract = (abstract or "").strip()
    if not abstract:
        return ""

    terms = []
    for t in expanded_tokens or []:
        if isinstance(t, str) and len(t) >= 2:
            terms.append(t.lower())
    for w in re.findall(r"[a-zA-Z]+", query_message or ""):
        if len(w) >= 2:
            terms.append(w.lower())
    # 长词优先，减少短词误匹配
    terms = sorted(set(terms), key=len, reverse=True)

    lower_abs = abstract.lower()
    pos = None
    for term in terms:
        p = lower_abs.find(term)
        if p != -1:
            pos = p
            break
    if pos is None:
        for term in terms:
            try:
                m = re.search(r"\b" + re.escape(term) + r"\b", abstract, re.IGNORECASE)
            except re.error:
                continue
            if m:
                pos = m.start()
                break

    if pos is None:
        if len(abstract) <= fallback_len:
            return abstract
        return abstract[:fallback_len].rstrip() + "..."

    # 以命中点为中心取窗口，并约束在 [min_len, max_len]
    start = max(0, pos - 70)
    end = min(len(abstract), pos + 130)
    if end - start < min_len:
        end = min(len(abstract), start + min_len)
    if end - start > max_len:
        end = start + max_len
    if end < len(abstract) and end - start < min_len:
        start = max(0, end - min_len)

    snippet = abstract[start:end]
    prefix = "..." if start > 0 else ""
    suffix = "..." if end < len(abstract) else ""
    return prefix + snippet + suffix


def parse_doc_meta(papers_dir: Path) -> dict:
    """
    从 papers 目录解析文档元数据（与 main._load_doc_meta、generate_binary_index 一致）
    返回 {doc_id: {title, author, ref, date, abstract, url, key}}
    """
    meta = {}
    for f in papers_dir.glob('*.txt'):
        try:
            doc_id = int(f.stem)
        except ValueError:
            continue
        try:
            with open(f, encoding='utf-8') as fp:
                lines = [fp.readline() for _ in range(6)]
            meta[doc_id] = {
                'title': lines[0] if len(lines) > 0 else '',
                'author': lines[1] if len(lines) > 1 else '',
                'ref': lines[2] if len(lines) > 2 else '',
                'date': lines[3] if len(lines) > 3 else '',
                'abstract': lines[4] if len(lines) > 4 else '',
                'url': lines[5] if len(lines) > 5 else '',
                'key': doc_id
            }
        except Exception:
            pass
    return meta
