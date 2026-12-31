"""
统一索引构建脚本：合并 preprocess + generate_text_vector + generate_binary_index
一步生成 data/ 下所有 JSON 与二进制索引
运行: python build_index.py
"""
import json
import math
import pickle
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

from utils import get_stop_words, get_lemmatizer, tokenize, parse_doc_meta

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / 'data'
PAPERS_DIR = BASE_DIR / 'papers'


def _collect_papers():
    """收集 papers 目录下的 doc_id"""
    ids = set()
    for f in PAPERS_DIR.glob('*.txt'):
        try:
            ids.add(int(f.stem))
        except ValueError:
            pass
    return ids


def _build_corpus(doc_ids, lem, stop_words):
    """构建 clean_corpus 与 corpus 文本"""
    max_id = max(doc_ids) if doc_ids else 0
    clean_corpus = {}
    corpus_texts = []
    for i in range(max_id + 1):
        path = PAPERS_DIR / f'{i}.txt'
        if path.exists():
            try:
                with open(path, encoding='utf-8') as f:
                    lines = f.readlines()
                text = (lines[0] if lines else '') + (lines[4] if len(lines) > 4 else '')
                tokens = tokenize(text, lem, stop_words)
                clean_corpus[i] = tokens
                corpus_texts.append(' '.join(tokens))
            except Exception:
                clean_corpus[i] = []
                corpus_texts.append('')
        else:
            corpus_texts.append('')
    return clean_corpus, corpus_texts, max_id


def _build_key_words(corpus_texts):
    """用 TfidfVectorizer 筛选 top500 关键词（与 preprocess 一致）"""
    vectorizer = TfidfVectorizer()
    X = vectorizer.fit_transform(corpus_texts)
    data = {
        'word': vectorizer.get_feature_names_out(),
        'tfidf': X.toarray().sum(axis=0).tolist()
    }
    df = pd.DataFrame(data)
    df.sort_values(by='tfidf', ascending=False, inplace=True)
    return df.head(500)['word'].tolist()


def _build_rev_index(clean_corpus, key_words):
    """构建倒排索引：word -> {doc_id: [positions]}"""
    rev_index = {}
    for doc_id, tokens in clean_corpus.items():
        for j, word in enumerate(tokens):
            if word in key_words:
                if word not in rev_index:
                    rev_index[word] = {}
                if str(doc_id) not in rev_index[word]:
                    rev_index[word][str(doc_id)] = []
                rev_index[word][str(doc_id)].append(j)
    return rev_index


def _build_text_vector_and_idf(rev_index, key_words, clean_corpus, max_id):
    """构建 TF-IDF 向量与 IDF（与 generate_text_vector 一致）"""
    N = max_id + 1
    idf = []
    for j in range(min(500, len(key_words))):
        term = key_words[j]
        df = len(rev_index.get(term, {}))
        idf.append(math.log((N + 1) / (df + 1)))

    text_vector = []
    for i in range(N):
        vec = []
        for j in range(min(500, len(key_words))):
            term = key_words[j]
            tf_raw = 0
            if term in rev_index and str(i) in rev_index[term]:
                tf_raw = len(rev_index[term][str(i)])
            elif term in clean_corpus.get(i, []):
                tf_raw = clean_corpus[i].count(term)
            tf = (1 + math.log(tf_raw)) if tf_raw > 0 else 0
            vec.append(round(tf * idf[j], 6))
        while len(vec) < 500:
            vec.append(0.0)
        text_vector.append(vec)
    return text_vector, idf


def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    stop_words = get_stop_words()
    lem = get_lemmatizer()

    doc_ids = _collect_papers()
    if not doc_ids:
        print("未找到 papers，请确保 papers/ 目录下有 .txt 文件")
        return

    print("1. 构建 corpus...")
    clean_corpus, corpus_texts, max_id = _build_corpus(doc_ids, lem, stop_words)

    print("2. 生成 key_words...")
    key_words = _build_key_words(corpus_texts)
    with open(DATA_DIR / 'key_words.json', 'w', encoding='utf-8') as f:
        json.dump(key_words, f)
    print("   data/key_words.json OK")

    print("3. 生成 rev_index...")
    rev_index = _build_rev_index(clean_corpus, key_words)
    with open(DATA_DIR / 'rev_index.json', 'w', encoding='utf-8') as f:
        json.dump(rev_index, f)
    print("   data/rev_index.json OK")

    print("4. 生成 text_vector 与 idf...")
    text_vector, idf = _build_text_vector_and_idf(rev_index, key_words, clean_corpus, max_id)
    with open(DATA_DIR / 'text_vector.json', 'w', encoding='utf-8') as f:
        json.dump(text_vector, f)
    with open(DATA_DIR / 'idf.json', 'w', encoding='utf-8') as f:
        json.dump(idf, f)
    print(f"   data/text_vector.json OK ({len(text_vector)} 篇)")
    print("   data/idf.json OK")

    print("5. 生成二进制索引...")
    with open(DATA_DIR / 'key_words.pkl', 'wb') as f:
        pickle.dump(key_words, f)
    with open(DATA_DIR / 'rev_index.pkl', 'wb') as f:
        pickle.dump(rev_index, f)
    np.save(DATA_DIR / 'text_vector.npy', np.array(text_vector, dtype=np.float32))
    np.save(DATA_DIR / 'idf.npy', np.array(idf, dtype=np.float32))
    print("   data/*.pkl, *.npy OK")

    print("6. 生成 doc_meta...")
    doc_meta = parse_doc_meta(PAPERS_DIR)
    with open(DATA_DIR / 'doc_meta.pkl', 'wb') as f:
        pickle.dump(doc_meta, f)
    print(f"   data/doc_meta.pkl OK ({len(doc_meta)} 篇)")

    print("\n索引构建完成，可重启 main.py")


if __name__ == '__main__':
    main()
