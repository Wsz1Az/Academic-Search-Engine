# 文本预处理：扫描 papers/*.txt 全量文档，生成 data/key_words.json（结构与旧流程兼容）
import json
import sys
from pathlib import Path

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

from utils import get_stop_words, get_lemmatizer, tokenize

BASE_DIR = Path(__file__).resolve().parent
PAPERS_DIR = BASE_DIR / "papers"


def _collect_doc_ids():
    """从 *.txt 文件名解析 int doc_id，忽略非法文件名。"""
    ids = set()
    for f in PAPERS_DIR.glob("*.txt"):
        try:
            ids.add(int(f.stem))
        except ValueError:
            pass
    return ids


def _read_paper_text(path: Path) -> str:
    with open(path, encoding="utf-8") as f:
        lines = f.readlines()
    return (lines[0] if lines else "") + (lines[4] if len(lines) > 4 else "")


def main():
    if not PAPERS_DIR.is_dir():
        print("错误：未找到 papers/ 目录。", file=sys.stderr)
        sys.exit(1)

    all_txt = list(PAPERS_DIR.glob("*.txt"))
    n_txt_files = len(all_txt)
    invalid_names = 0
    for f in all_txt:
        try:
            int(f.stem)
        except ValueError:
            invalid_names += 1

    doc_ids = _collect_doc_ids()
    if not doc_ids:
        print(
            "错误：papers/ 中无合法文档。请确保存在形如「数字.txt」的文件（如 0.txt、42.txt）。",
            file=sys.stderr,
        )
        sys.exit(1)

    max_id = max(doc_ids)
    stop_words = get_stop_words()
    lem = get_lemmatizer()

    corpus = []
    clean_corpus = []
    raw_corpus = []
    n_processed = 0

    for i in range(max_id + 1):
        path = PAPERS_DIR / f"{i}.txt"
        if path.exists():
            try:
                text = _read_paper_text(path)
                clean = tokenize(text, lem, stop_words)
                raw_text = tokenize(text, lem, set())
                clean_corpus.append(clean)
                raw_corpus.append(raw_text)
                joined = " ".join(clean)
                corpus.append(joined)
                n_processed += 1
            except Exception:
                clean_corpus.append([])
                raw_corpus.append([])
                corpus.append("")
        else:
            clean_corpus.append([])
            raw_corpus.append([])
            corpus.append("")

    vectorizer = TfidfVectorizer()
    X = vectorizer.fit_transform(corpus)

    data = {
        "word": vectorizer.get_feature_names_out(),
        "tfidf": X.toarray().sum(axis=0).tolist(),
    }
    df = pd.DataFrame(data)
    df.sort_values(by="tfidf", ascending=False, inplace=True)
    key_words = df.head(500)["word"].to_list()

    DATA_DIR = BASE_DIR / "data"
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(DATA_DIR / "key_words.json", "w", encoding="utf-8") as f:
        f.write(json.dumps(key_words))

    n_keywords = len(key_words)
    print(f"检测到的 *.txt 文件数: {n_txt_files}")
    if invalid_names:
        print(f"（其中无法解析为 doc_id 的文件已忽略: {invalid_names} 个）")
    print(f"合法 doc_id 数（0…{max_id} 槽位中存在文件的篇数）: {len(doc_ids)}")
    print(f"实际参与处理的文档数（成功读取的 .txt 篇数）: {n_processed}")
    print(f"生成关键词数量: {n_keywords}")
    print("已生成 data/key_words.json")


if __name__ == "__main__":
    main()
