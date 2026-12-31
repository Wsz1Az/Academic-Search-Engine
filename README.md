# Academic-Search-Engine

[English](README.en.md)　·　`python`  ·  `fastapi`  ·  `react`  ·  `information-retrieval`  ·  `tf-idf`

从论文文本构建倒排索引，用 TF-IDF 和余弦相似度排序。用户可逐条标记相关性，检查前十条结果的质量。

<img src="media/demo.gif" alt="实测输出回放 · 模块测试" width="820">

*实测输出回放 · 模块测试* · [静态截图](media/run.png)

## 快速开始

第一条命令独立运行。完整检索需按 [报告](docs/report.md) 准备合法语料到 backend/papers。另开终端进入 src，执行 npm ci 和 npm run dev。

```shell
python benchmark.py

pip install -r requirements.txt
cd backend
python build_index.py
cd ..
python run_backend.py
```

代码入口　[`backend/main.py`](backend/main.py)　·　[中文使用说明](GUIDE.zh-CN.md)

## 架构

```mermaid
flowchart LR
P[Paper files] --> B[Index builder] --> I[Vectors and postings]
I --> A[FastAPI]
A <--> R[React]
A --> M[Evaluation]
```

## 业务流程

```mermaid
flowchart TD
Q[Query] --> T[Normalize terms] --> C[Find candidates] --> S[Rank by cosine similarity]
S --> J[Label results] --> E[Compute precision and AP]
```

## 实验与边界

十条合成结果中第 1、3、6 条相关，每批评估 10,000 次。代码中的 map 字段在单次查询中表示 AP，不能据此推断真实检索质量。

**P@5 = 0.40 · P@10 = 0.30 · AP = 0.7222 · 1.868 µs/list**

在 Windows、Python 3.13 下运行 [benchmark.py](benchmark.py)，取 7 批平均单次耗时的中位数。GIF 依次展示同一次实验的输出。
