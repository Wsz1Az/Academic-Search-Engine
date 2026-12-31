"""
信息检索系统后端 - 优化版
A: 懒加载  B: Lifespan 后台加载  C: 二进制索引  D: 文档元数据缓存
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI
import uvicorn
import math
import json
import atexit
import pickle
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / 'data'

# 全局状态（由后台线程加载）
key_words = []
index = {}
text_vec = None
idf = None
doc_meta = {}
load_event = threading.Event()
load_error = None

# lem 与 stop_words：导入时立即启动后台预加载，不阻塞启动
lem = None
stop_words = None
_lem_ready = threading.Event()


def _preload_lem():
    global lem, stop_words
    try:
        from .utils import get_stop_words, get_lemmatizer
        stop_words = get_stop_words()
        lem = get_lemmatizer()
        lem.lemmatize('test')  # 预热：触发 NLTK 懒加载，避免首次请求耗时
    finally:
        _lem_ready.set()


threading.Thread(target=_preload_lem, daemon=True).start()

# rate 文件
rate_file = None


class Rate(BaseModel):
    query: str
    rate: str


class EvalItem(BaseModel):
    doc_id: int
    relevant: bool


class Evaluation(BaseModel):
    query: str
    items: list[EvalItem]


def _load_pkl_or_json(pkl_name: str, json_name: str):
    """优先加载 pkl，否则回退 json"""
    if (DATA_DIR / pkl_name).exists():
        with open(DATA_DIR / pkl_name, 'rb') as f:
            return pickle.load(f)
    with open(DATA_DIR / json_name, encoding='utf-8') as f:
        return json.load(f)


def _load_npy_or_json(npy_name: str, json_name: str, allow_none: bool = False):
    """优先加载 npy，否则回退 json（转 numpy）"""
    import numpy as np
    if (DATA_DIR / npy_name).exists():
        return np.load(DATA_DIR / npy_name)
    try:
        with open(DATA_DIR / json_name, encoding='utf-8') as f:
            data = json.load(f)
        return np.array(data, dtype=np.float32)
    except FileNotFoundError:
        return None if allow_none else None


def _load_lem_and_stopwords():
    """复用预加载的 lem/stop_words，若未就绪则等待"""
    _lem_ready.wait(timeout=30)
    if lem is None or stop_words is None:
        raise RuntimeError("lem/stop_words 加载超时")
    return lem, stop_words


def _load_doc_meta():
    if (DATA_DIR / 'doc_meta.pkl').exists():
        with open(DATA_DIR / 'doc_meta.pkl', 'rb') as f:
            return pickle.load(f)
    from .utils import parse_doc_meta
    return parse_doc_meta(BASE_DIR / 'papers')


def _load_data():
    """后台并行加载：优先二进制，回退 JSON；lem/stop_words 在后台加载避免阻塞启动"""
    global key_words, index, text_vec, idf, doc_meta, lem, stop_words, load_error
    try:
        with ThreadPoolExecutor(max_workers=5) as ex:
            fut_lem = ex.submit(_load_lem_and_stopwords)
            fut_kw = ex.submit(_load_pkl_or_json, 'key_words.pkl', 'key_words.json')
            fut_idx = ex.submit(_load_pkl_or_json, 'rev_index.pkl', 'rev_index.json')
            fut_tv = ex.submit(_load_npy_or_json, 'text_vector.npy', 'text_vector.json')
            fut_idf = ex.submit(_load_npy_or_json, 'idf.npy', 'idf.json', True)
            fut_dm = ex.submit(_load_doc_meta)

            fut_lem.result()  # 确保 lem/stop_words 已就绪
            key_words[:] = fut_kw.result()
            index.update(fut_idx.result())
            text_vec = fut_tv.result()
            idf = fut_idf.result()
            doc_meta.update(fut_dm.result())
    except Exception as e:
        load_error = e
        raise
    finally:
        load_event.set()


def _get_info(v):
    if v in doc_meta:
        return dict(doc_meta[v])
    papers_dir = BASE_DIR / 'papers'
    path = papers_dir / f'{v}.txt'
    if not path.exists():
        return {'title': '', 'author': '', 'ref': '', 'date': '', 'abstract': '', 'url': '', 'key': v}
    with open(path, encoding='utf-8') as f:
        title = f.readline()
        author = f.readline()
        ref = f.readline()
        date = f.readline()
        abstract = f.readline()
        url = f.readline()
    return {'title': title, 'author': author, 'ref': ref, 'date': date, 'abstract': abstract, 'url': url, 'key': v}


def handle_query(message, max_results=None):
    """检索；max_results 为 None 时返回全部命中（按相关度排序）。"""
    import numpy as np
    from .utils import tokenize, expand_query_tokens, extract_snippet
    limit = None
    if max_results is not None:
        limit = int(max_results)
        if limit <= 0:
            return []
    text = tokenize(message, lem, stop_words)
    expanded = expand_query_tokens(text)

    vec = np.zeros(len(key_words), dtype=np.float32)
    for i in range(len(key_words)):
        if key_words[i] in expanded:
            if idf is not None:
                cnt = expanded.count(key_words[i])
                tf_q = 1 + (math.log(cnt) if cnt > 1 else 0)
                vec[i] = float(tf_q * idf[i])
            else:
                vec[i] = 1.0
    nv = max(np.linalg.norm(vec), 1e-9)

    candidate_ids = set()
    word_to_docs = {}
    for word in expanded:
        if word in key_words and word in index:
            docs = [int(n) if isinstance(n, str) else n for n in index[word]]
            word_to_docs[word] = docs
            candidate_ids.update(docs)

    if not candidate_ids:
        return []

    ids = np.array(list(candidate_ids))
    doc_vecs = text_vec[ids]
    dots = np.dot(doc_vecs, vec)
    norms = np.linalg.norm(doc_vecs, axis=1)
    norms = np.where(norms > 0, norms, 1.0)
    mds = dots / (nv * norms)

    ret_info = {int(ids[i]): {'md': round(float(mds[i]), 2), 'match': ""} for i in range(len(ids))}
    for word, docs in word_to_docs.items():
        for i in docs:
            if i in ret_info and word not in ret_info[i]['match']:
                ret_info[i]['match'] += ' ' + word
    sort_md = sorted(ret_info.items(), key=lambda x: x[1]['md'], reverse=True)
    papers_dir = BASE_DIR / 'papers'
    ret_list = []
    for doc_id, info in sort_md:
        if not (papers_dir / f'{doc_id}.txt').exists():
            continue
        ret_obj = info.copy()
        ret_obj.update(_get_info(doc_id))
        abs_text = (ret_obj.get("abstract") or "").strip()
        title_text = (ret_obj.get("title") or "").strip()
        # 索引与 preprocess 使用「标题+摘要」建向量，摘要行为空时仍可能因标题命中；
        # snippet 优先摘要，否则用标题，避免卡片正文空白。
        snippet_source = abs_text if abs_text else title_text
        ret_obj["snippet"] = extract_snippet(snippet_source, message, expanded)
        ret_list.append(ret_obj)
        if limit is not None and len(ret_list) >= limit:
            break
    return ret_list


@asynccontextmanager
async def lifespan(app: FastAPI):
    """B: 应用启动即就绪，后台线程加载数据"""
    t = threading.Thread(target=_load_data, daemon=True)
    t.start()
    yield
    t.join(timeout=1)


app = FastAPI(lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

rate_file = open(BASE_DIR / 'rate.txt', 'a', encoding='utf-8')
atexit.register(rate_file.close)


@app.get("/21_taem")
def give_response(message: str):
    if not load_event.wait(timeout=60):
        raise RuntimeError("数据加载超时") from None
    if load_error:
        raise RuntimeError(f"加载失败: {load_error}") from load_error
    return handle_query(message)


@app.post("/rate")
def save_rate(r: Rate):
    rate_file.write(str(r) + '\n')
    rate_file.flush()


def compute_metrics(items: list[tuple[int, bool]]) -> dict:
    rel_list = [1 if r else 0 for _, r in items]
    n_rel = sum(rel_list)
    if n_rel == 0:
        return {"p_at_5": 0.0, "p_at_10": 0.0, "map": 0.0, "n_relevant": 0}
    k5 = min(5, len(rel_list))
    k10 = min(10, len(rel_list))
    p_at_5 = sum(rel_list[:5]) / 5.0 if k5 == 5 else sum(rel_list[:k5]) / k5
    p_at_10 = sum(rel_list[:10]) / 10.0 if k10 == 10 else sum(rel_list[:k10]) / k10
    precisions = []
    hit = 0
    for i, r in enumerate(rel_list):
        if r:
            hit += 1
            precisions.append(hit / (i + 1))
    ap = sum(precisions) / n_rel
    return {
        "p_at_5": round(p_at_5, 4),
        "p_at_10": round(p_at_10, 4),
        "map": round(ap, 4),
        "n_relevant": n_rel,
    }


@app.post("/evaluate")
def submit_evaluation(e: Evaluation):
    items = [(x.doc_id, x.relevant) for x in e.items]
    metrics = compute_metrics(items)
    record = {
        "query": e.query,
        "metrics": metrics,
        "items": [{"doc_id": x.doc_id, "relevant": x.relevant} for x in e.items],
    }
    eval_file = BASE_DIR / "evaluation.json"
    data = []
    if eval_file.exists():
        try:
            with open(eval_file, encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, IOError):
            data = []
    data.append(record)
    with open(eval_file, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return metrics


if __name__ == "__main__":
    # 从 backend/ 目录运行时使用 main:app
    uvicorn.run(app='main:app', host="127.0.0.1", port=8000, reload=True)
