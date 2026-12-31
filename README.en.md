# Academic-Search-Engine

[简体中文](README.md)　·　`python`  ·  `fastapi`  ·  `react`  ·  `information-retrieval`  ·  `tf-idf`

Search a local paper collection with an inverted index, TF-IDF and cosine ranking. Label individual results to inspect precision and average precision.

<img src="media/demo.gif" alt="Benchmark output replay · module test" width="820">

*Benchmark output replay · module test* · [Still frame](media/run.png)

## Quick start

Run the first command independently. For search, place permitted text files in backend/papers using the [report](docs/report.md) format. In another terminal run npm ci and npm run dev inside src.

```shell
python benchmark.py

pip install -r requirements.txt
cd backend
python build_index.py
cd ..
python run_backend.py
```

Source entry　[`backend/main.py`](backend/main.py)　·　[中文使用说明](GUIDE.zh-CN.md)

## Architecture

```mermaid
flowchart LR
P[Paper files] --> B[Index builder] --> I[Vectors and postings]
I --> A[FastAPI]
A <--> R[React]
A --> M[Evaluation]
```

## Workflow

```mermaid
flowchart TD
Q[Query] --> T[Normalize terms] --> C[Find candidates] --> S[Rank by cosine similarity]
S --> J[Label results] --> E[Compute precision and AP]
```

## Experiment and scope

Relevant ranks are 1, 3 and 6 in a synthetic list of ten. Each batch scores 10,000 lists. The map field is single-query AP here. This checks metric arithmetic only.

**P@5 = 0.40 · P@10 = 0.30 · AP = 0.7222 · 1.868 µs/list**

[benchmark.py](benchmark.py) ran on Windows with Python 3.13. Timing is the median of seven batch means. The animation reveals the captured results in order.
