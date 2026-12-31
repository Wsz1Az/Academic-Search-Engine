#!/usr/bin/env python3
"""
删除 backend/papers 中的重复文档
以 URL（第 6 行）为主键查重，相同 URL 视为同一篇论文，保留序号最小的，删除其余
"""
import os
import re

PAPERS_DIR = os.path.join(os.path.dirname(__file__), "papers")


def _normalize_url(url):
    """URL 规范化，便于去重比较"""
    if not url:
        return ""
    return url.strip().rstrip("/").lower()


def _parse_id(fname):
    """从文件名提取数字 ID，用于决定保留哪个"""
    m = re.match(r"^(\d+)\.txt$", fname)
    return int(m.group(1)) if m else 999999


def main():
    # url -> [(fname, path, doc_id), ...]
    url_to_files = {}
    for fname in os.listdir(PAPERS_DIR):
        if not fname.endswith(".txt"):
            continue
        path = os.path.join(PAPERS_DIR, fname)
        try:
            with open(path, "r", encoding="utf-8") as f:
                lines = f.readlines()
            url = lines[5].strip() if len(lines) > 5 else ""
            if not url or "dl.acm.org" not in url:
                url = f"__no_url_{fname}"
            key = _normalize_url(url)
            doc_id = _parse_id(fname)
            url_to_files.setdefault(key, []).append((fname, path, doc_id))
        except Exception as e:
            print(f"  跳过 {fname}: {e}")

    deleted = []
    for key, files in url_to_files.items():
        if len(files) <= 1:
            continue
        # 按 doc_id 升序，保留最小的
        files.sort(key=lambda x: x[2])
        for fname, path, _ in files[1:]:
            try:
                os.remove(path)
                deleted.append(fname)
            except Exception as e:
                print(f"  删除失败 {fname}: {e}")

    total = sum(len(f) for f in url_to_files.values())
    if deleted:
        preview = ", ".join(deleted[:15]) + ("..." if len(deleted) > 15 else "")
        print(f"已删除 {len(deleted)} 个重复文档: {preview}")
    else:
        print("未发现重复文档")
    print(f"保留 {total - len(deleted)} 个不重复文件")


if __name__ == "__main__":
    main()
