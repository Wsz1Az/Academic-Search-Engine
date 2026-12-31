"""
生成二进制索引与文档元数据缓存，加速后端启动与检索
输出: data/ 目录下
运行: python generate_binary_index.py
"""
import json
import pickle
from pathlib import Path
import numpy as np

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / 'data'


def main():
    papers_dir = BASE_DIR / 'papers'
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    # 1. 加载并保存 key_words
    with open(DATA_DIR / 'key_words.json', encoding='utf-8') as f:
        key_words = json.load(f)
    with open(DATA_DIR / 'key_words.pkl', 'wb') as f:
        pickle.dump(key_words, f)
    print("data/key_words.pkl OK")

    # 2. 加载并保存 rev_index
    with open(DATA_DIR / 'rev_index.json', encoding='utf-8') as f:
        rev_index = json.load(f)
    with open(DATA_DIR / 'rev_index.pkl', 'wb') as f:
        pickle.dump(rev_index, f)
    print("data/rev_index.pkl OK")

    # 3. 加载并保存 text_vector (numpy)
    with open(DATA_DIR / 'text_vector.json', encoding='utf-8') as f:
        text_vec = json.load(f)
    arr = np.array(text_vec, dtype=np.float32)
    np.save(DATA_DIR / 'text_vector.npy', arr)
    print("data/text_vector.npy OK")

    # 4. 加载并保存 idf
    try:
        with open(DATA_DIR / 'idf.json', encoding='utf-8') as f:
            idf = json.load(f)
        np.save(DATA_DIR / 'idf.npy', np.array(idf, dtype=np.float32))
        print("data/idf.npy OK")
    except FileNotFoundError:
        print("idf.json 不存在，跳过")

    # 5. 构建并保存文档元数据缓存 (D)
    from utils import parse_doc_meta
    doc_meta = parse_doc_meta(papers_dir)
    with open(DATA_DIR / 'doc_meta.pkl', 'wb') as f:
        pickle.dump(doc_meta, f)
    print(f"data/doc_meta.pkl OK ({len(doc_meta)} 篇)")

    print("\n二进制索引已生成至 data/ 目录，可重启 main.py 享受更快启动")

if __name__ == '__main__':
    main()
