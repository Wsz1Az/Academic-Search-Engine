# 信息检索系统（ACM 论文）

基于本地语料的向量空间检索演示项目：倒排索引、TF-IDF 加权与余弦相似度排序，FastAPI 后端 + React 前端。

## 项目结构

```
information_retrieval/
├── run_backend.py       # 从根目录启动后端（推荐）
├── backend/             # 后端相关文件
│   ├── main.py          # FastAPI 入口
│   ├── utils.py         # 公共工具（停用词、分词、parse_doc_meta）
│   ├── build_index.py   # 统一索引构建（推荐，一步生成全部）
│   ├── preprocess.py    # 仅生成 key_words.json
│   ├── generate_text_vector.py   # 生成 text_vector、idf
│   ├── generate_binary_index.py  # 生成二进制索引
│   ├── requirements.txt # 后端依赖
│   ├── papers/          # 论文数据（*.txt，文件名为数字 doc_id）
│   ├── data/            # 索引数据（JSON + 二进制）
│   │   ├── key_words.json
│   │   ├── rev_index.json
│   │   ├── text_vector.json
│   │   ├── idf.json
│   │   ├── *.pkl
│   │   └── *.npy
│   ├── rate.txt         # 用户评分记录
│   └── evaluation.json  # 人工评价记录 (P@k, MAP)
├── ACM_spiders/         # Scrapy 爬虫
├── src/                 # React 前端
└── docs/report.md       # 实验报告
```

## 快速启动

1. **安装依赖**
   ```bash
   pip install -r requirements.txt
   python -c "import nltk; nltk.download('wordnet'); nltk.download('omw-1.4')"
   ```
   若未执行上一行，首次检索时 `utils.get_lemmatizer()` 也会尝试自动下载 NLTK 语料（需联网）。

2. **启动后端**
   ```bash
   python run_backend.py
   ```
   或进入 backend 目录：`cd backend && python main.py`

3. **启动前端**
   ```bash
   cd src && npm install && npm run dev
   ```

4. 访问 http://localhost:3000 进行检索（默认连接本机 `127.0.0.1:8000` 后端，可在 `src/src/App.jsx` 中修改 `API_BASE`）

5. **测试关键词示例**
   - `AI tech`、`machine learning`、`deep learning`：人工智能与机器学习
   - `computer vision`、`image detection`：计算机视觉与图像检测
   - `natural language`、`NLP`：自然语言处理
   - `neural network`、`transformer`：神经网络与 Transformer
   - `graph`、`knowledge`：图与知识相关
   - `recommendation`、`sentiment`：推荐与情感分析

6. **重建索引（新增/更新论文后）**  
   优先使用 `build_index.py` 扫描 `papers/*.txt` 全量构建 `key_words.json`、`rev_index.json`、`text_vector.json`、`idf.json`、二进制索引与 `doc_meta.pkl`。仅运行 `preprocess.py` 不会生成倒排索引与完整向量。
   ```bash
   cd backend && python build_index.py
   ```

更多设计与实验说明见 `docs/report.md`。
