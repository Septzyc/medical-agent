# -*- coding: utf-8 -*-
r"""医学图谱实体名称 → Chroma（分批入库，带进度日志，可截图）。

按 CSV 文件逐个入库，日志格式与课堂示例一致：
    当前集合的元素个数为：100
    ...
      ↑ DISEASE_DISHES.csv -> 4506 条（Food）

运行（Neo4j 不必启动，本脚本只写 Chroma）：
    .\.venv\Scripts\python.exe scripts\embed_kg_names.py --data-dir D:\data
"""
import argparse
import csv
import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = Path(r"D:\medical-agent\backend")
CHROMA_DIR = BASE / "data" / "chroma_db"
COLLECTION = "medical_relation_names_bge_zh"
BATCH_EMBED = 100
THREADS = 6

# 文件 -> (节点标签, 日志里显示的名字)
PLAN = [
    ("Disease.csv", "Disease", "Disease"),
    ("DISEASE_SYMPTOM.csv", "Symptom", "Symptom"),
    ("DISEASE_ACOMPANY.csv", "Accompany", "Accompany"),
    ("DISEASE_CUREWAY.csv", "Cureway", "Cureway"),
    ("DISEASE_DRUG.csv", "Drug", "Drug"),
    ("DISEASE_CHECK.csv", "Check", "Check"),
    ("DISEASE_DO_EAT.csv", "DoEat", "DoEat"),
    ("DISEASE_NOT_EAT.csv", "NotEat", "NotEat"),
    ("DISEASE_DISHES.csv", "Food", "Food"),
    ("DISEASE_CATEGORY.csv", "Category", "Category"),
    ("DISEASE_DEPARTMENT.csv", "Department", "Department"),
]


def load_env():
    env = {}
    for line in (BASE / ".env").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def embed(texts, env):
    url = env.get("EMBED_BASE_URL") or env.get("LLM_BASE_URL", "https://api.siliconflow.cn/v1")
    key = env.get("EMBED_API_KEY") or env.get("LLM_API_KEY")
    model = env.get("EMBED_MODEL", "BAAI/bge-m3")
    body = json.dumps({"model": model, "input": texts}, ensure_ascii=False).encode("utf-8")
    for attempt in range(5):
        try:
            req = urllib.request.Request(
                url.rstrip("/") + "/embeddings",
                data=body,
                headers={"Content-Type": "application/json", "Authorization": "Bearer " + key},
            )
            with urllib.request.urlopen(req, timeout=180) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            return [d["embedding"] for d in data["data"]]
        except Exception:
            if attempt == 4:
                raise
            time.sleep(2 * (attempt + 1))


def read_rows(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        return [{str(k).strip().lower(): (v or "").strip() for k, v in r.items()} for r in reader]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=r"D:\data")
    args = ap.parse_args()
    env = load_env()

    files = {p.name.upper(): p for p in Path(args.data_dir).rglob("*.csv")}
    print("=" * 62)
    print("医学图谱实体名称入库 Chroma（集合 " + COLLECTION + "）")
    print("=" * 62)

    import chromadb

    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    try:
        client.delete_collection(COLLECTION)
    except Exception:
        pass
    col = client.create_collection(
        name=COLLECTION,
        metadata={"hnsw:space": "cosine", "desc": "医学图谱实体名称，bge-m3 1024 维"},
    )

    seen_ids = set()
    for fname, label, shown in PLAN:
        p = files.get(fname.upper())
        if not p:
            continue
        rows = read_rows(p)
        if "name" in (rows[0] if rows else {}) and "desc" in (rows[0] if rows else {}):
            names = [r["name"] for r in rows if r.get("name")]
        else:
            names = [r["to"] for r in rows if r.get("to")]

        # 同一张表内去重；不同表之间允许同名（标签不同，属不同节点）
        new_names, local = [], set()
        for n in names:
            if n in local:
                continue
            local.add(n)
            new_names.append(n)
        if not new_names:
            print(f"  ↑ {fname} -> 0 条（{shown}）")
            continue

        batches = [new_names[i:i + BATCH_EMBED] for i in range(0, len(new_names), BATCH_EMBED)]
        with ThreadPoolExecutor(max_workers=THREADS) as ex:
            for part, vecs in zip(batches, ex.map(lambda b: embed(b, env), batches)):
                ids, kept_docs, kept_vecs = [], [], []
                for name, vec in zip(part, vecs):
                    cid = f"{label}:{name}"
                    if cid in seen_ids:
                        continue
                    seen_ids.add(cid)
                    ids.append(cid)
                    kept_docs.append(name)
                    kept_vecs.append(vec)
                if ids:
                    col.add(ids=ids, documents=kept_docs, embeddings=kept_vecs,
                            metadatas=[{"type": label} for _ in ids])
                print(f"当前集合的元素个数为：{col.count()}")
        print(f"  ↑ {fname} -> {len(new_names)} 条（{shown}）")

    print()
    print(f"全部完成，当前集合的元素个数为：{col.count()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())