#!/usr/bin/env python3
"""
删除 backend/papers 中 author 字段为空的论文文件
格式：每行依次为 title, author, pub, date, abstract, url（第 2 行为 author）
"""
import os

PAPERS_DIR = os.path.join(os.path.dirname(__file__), "papers")


def main():
    deleted = []
    kept = 0
    for fname in sorted(os.listdir(PAPERS_DIR)):
        if not fname.endswith(".txt"):
            continue
        path = os.path.join(PAPERS_DIR, fname)
        try:
            with open(path, "r", encoding="utf-8") as f:
                lines = f.readlines()
            # 第 2 行（索引 1）为 author
            author = lines[1].strip() if len(lines) > 1 else ""
            if not author:
                os.remove(path)
                deleted.append(fname)
            else:
                kept += 1
        except Exception as e:
            print(f"  跳过 {fname}: {e}")
    if deleted:
        preview = ", ".join(deleted[:15]) + ("..." if len(deleted) > 15 else "")
        print(f"已删除 {len(deleted)} 个 author 为空的文件: {preview}")
    else:
        print("未发现 author 为空的文件")
    print(f"保留 {kept} 个有效文件")


if __name__ == "__main__":
    main()
