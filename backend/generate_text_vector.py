"""
根据现有的 key_words.json、rev_index.json 和 papers 生成 text_vector.json
支持 TF-IDF 加权向量，提升检索排序质量
"""
import json
import math
from pathlib import Path

from utils import get_stop_words, get_lemmatizer, tokenize

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / 'data'

stop_words = get_stop_words()
lem = get_lemmatizer()

# 加载已有数据（从 data/ 目录）
DATA_DIR.mkdir(parents=True, exist_ok=True)
with open(DATA_DIR / 'key_words.json', encoding='utf-8') as f:
    key_words = json.load(f)

with open(DATA_DIR / 'rev_index.json', encoding='utf-8') as f:
    rev_index = json.load(f)

# 收集 rev_index 中出现的所有 doc id
doc_ids = set()
for word_data in rev_index.values():
    doc_ids.update(int(k) for k in word_data.keys())
max_id = max(doc_ids) if doc_ids else 0

# 获取 papers 目录下实际存在的文件
papers_dir = BASE_DIR / 'papers'
existing_ids = set()
for f in papers_dir.glob('*.txt'):
    try:
        existing_ids.add(int(f.stem))
    except ValueError:
        pass

# 需要生成向量的 doc id：rev_index 中的与 papers 的交集，以及 rev_index 中所有的
ids_to_process = doc_ids | existing_ids
max_id = max(max_id, max(ids_to_process) if ids_to_process else 0)

# 构建 clean_corpus：只处理存在的 papers
clean_corpus = {}
for i in ids_to_process:
    paper_path = papers_dir / f'{i}.txt'
    if paper_path.exists():
        try:
            with open(paper_path, encoding='utf-8') as f:
                lines = f.readlines()
            text = (lines[0] if lines else '') + (lines[4] if len(lines) > 4 else '')
            clean_corpus[i] = tokenize(text, lem, stop_words)
        except Exception:
            clean_corpus[i] = []
    else:
        clean_corpus[i] = []

N = max_id + 1  # 文档总数

# 计算 IDF: idf[t] = log((N+1) / (df[t]+1))
idf = []
for j in range(min(500, len(key_words))):
    term = key_words[j]
    df = len(rev_index.get(term, {}))
    idf.append(math.log((N + 1) / (df + 1)))

# 生成 TF-IDF 向量
text_vector = []
for i in range(N):
    vec = []
    for j in range(min(500, len(key_words))):
        term = key_words[j]
        # TF: 词频，从 rev_index 获取
        tf_raw = 0
        if term in rev_index and str(i) in rev_index[term]:
            tf_raw = len(rev_index[term][str(i)])
        elif term in clean_corpus.get(i, []):
            tf_raw = clean_corpus[i].count(term)
        # 子线性 TF: 1+log(tf) 避免长文档主导
        tf = (1 + math.log(tf_raw)) if tf_raw > 0 else 0
        vec.append(round(tf * idf[j], 6))
    while len(vec) < 500:
        vec.append(0.0)
    text_vector.append(vec)

with open(DATA_DIR / 'text_vector.json', 'w', encoding='utf-8') as f:
    json.dump(text_vector, f)

with open(DATA_DIR / 'idf.json', 'w', encoding='utf-8') as f:
    json.dump(idf, f)

print(f"已生成 data/text_vector.json (TF-IDF)，共 {len(text_vector)} 个文档向量")
print(f"已生成 data/idf.json")
