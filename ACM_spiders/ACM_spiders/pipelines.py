# Define your item pipelines here
#
# Don't forget to add your pipeline to the ITEM_PIPELINES setting
# See: https://docs.scrapy.org/en/latest/topics/item-pipeline.html


# useful for handling different item types with a single interface
import os
from itemadapter import ItemAdapter

# 输出到 backend/papers（与 main、preprocess 一致）
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PAPERS_DIR = os.path.join(PROJECT_ROOT, "backend", "papers")


class AcmdlPipeline:
    i = 1000  # 从 1000 开始，避免覆盖已有 0-999 的论文
    def process_item(self, item, spider):
        dict_item = dict(item)
        title = dict_item.get('title') or ''
        author = dict_item.get('author') or []
        pub = dict_item.get('pub') or ''
        date = dict_item.get('date') or ''
        abstract = dict_item.get('abstract') or ''
        url = dict_item.get('url') or ''
        os.makedirs(PAPERS_DIR, exist_ok=True)
        file = open(os.path.join(PAPERS_DIR, f"{self.i}.txt"), "w", encoding="utf-8")
        file.write(str(title) + '\n')
        file.write(", ".join(str(i) for i in author) + '\n')
        file.write(str(pub) + '\n')
        file.write(str(date) + '\n')
        file.write(str(abstract) + '\n')
        file.write(str(url) + '\n')
        file.close()
        self.i += 1
        return dict_item
