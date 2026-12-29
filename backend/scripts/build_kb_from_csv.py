# -*- coding: utf-8 -*-
r"""用老师下发的 CSV 数据包重建向量知识库（全量 8808 个疾病）。

数据来源：
  D:\data\数据\Disease.csv                  疾病主表（desc/prevent/cause/...）
  D:\data\数据\*.csv + 知识图谱扩展数据\*.csv  9 张关系表（症状、用药、检查、宜吃、忌吃...）

做法：按疾病名把主表字段和 9 张关系表聚合成一段结构化档案文本，
      逐条 embedding（bge-m3，1024 维）写入 Chroma 集合 medical_kb，
      与原有 137 段人工整理的 md 语料共存（原有内容不清空）。

运行（backend 目录下）：
    .\.venv\Scripts\python.exe scripts\build_kb_from_csv.py            # 全量
    .\.venv\Scripts\python.exe scripts\build_kb_from_csv.py --limit 50 # 只跑前 50 个疾病做验证
"""
import argparse
import csv
import glob
import os
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config                       # noqa: E402
from app.rag import embedder                 # noqa: E402

DATA_DIR = Path(r"D:\data\数据")
ID_PREFIX = "kg::"
BATCH = 200          # 每批写入 Chroma 的条数

# 关系表 → (档案中的小标题, 最多保留几项)
REL_FILES = {
    "DISEASE_SYMPTOM.csv": ("症状", 40),
    "DISEASE_DRUG.csv": ("常用药物", 25),
    "DISEASE_CHECK.csv": ("检查项目", 25),
    "DISEASE_DEPARTMENT.csv": ("就诊科室", 6),
    "DISEASE_CATEGORY.csv": ("疾病分类", 6),
    "DISEASE_DISHES.csv": ("推荐食谱", 12),
    "DISEASE_DO_EAT.csv": ("宜吃食物", 25),
    "DISEASE_NOT_EAT.csv": ("忌吃食物", 25),
    "DISEASE_ACOMPANY.csv": ("并发症", 20),
    "DISEASE_CUREWAY.csv": ("治疗方式", 12),
}


def _clip(text, n):
    text = (text or "").replace("\r", "").strip()
    if len(text) <= n:
        return text
    return text[:n].rstrip("，,、。;； ") + "…"


def load_relations():
    """把 9 张关系表读成 {疾病名: {小标题: [对象, ...]}}"""
    found = {}
    for p in glob.glob(str(DATA_DIR / "**" / "*.csv"), recursive=True):
        found[os.path.basename(p).upper()] = p

    rel = defaultdict(lambda: defaultdict(list))
    stat = {}
    for fname, (label, cap) in REL_FILES.items():
        path = found.get(fname.upper())
        if not path:
            print(f"[warn] 缺少 {fname}")
            continue
        n = 0
        with open(path, encoding="utf-8", errors="ignore", newline="") as f:
            for row in csv.DictReader(f):
                a = (row.get("from") or "").strip()
                b = (row.get("to") or "").strip()
                if a and b:
                    bucket = rel[a][label]
                    if b not in bucket and len(bucket) < cap:
                        bucket.append(b)
                    n += 1
        stat[fname] = n
    print("[关系表] " + ", ".join(f"{k}={v}" for k, v in stat.items()))
    return rel


def load_diseases():
    path = DATA_DIR / "Disease.csv"
    rows = []
    with open(path, encoding="utf-8", errors="ignore", newline="") as f:
        for row in csv.DictReader(f):
            name = (row.get("name") or "").strip()
            if name:
                rows.append(row)
    print(f"[疾病主表] {len(rows)} 条")
    return rows


def build_doc(row, rel):
    name = (row.get("name") or "").strip()
    r = rel.get(name, {})
    lines = [f"【疾病名称】{name}"]

    if r.get("疾病分类"):
        lines.append("【所属分类】" + "、".join(r["疾病分类"]))
    if r.get("就诊科室"):
        lines.append("【就诊科室】" + "、".join(r["就诊科室"]))
    if r.get("症状"):
        lines.append("【常见症状】" + "、".join(r["症状"]))
    if r.get("并发症"):
        lines.append("【可能并发症】" + "、".join(r["并发症"]))
    if r.get("检查项目"):
        lines.append("【相关检查】" + "、".join(r["检查项目"]))
    if r.get("治疗方式"):
        lines.append("【治疗方式】" + "、".join(r["治疗方式"]))
    if r.get("常用药物"):
        lines.append("【常用药物】" + "、".join(r["常用药物"]))
    if r.get("宜吃食物"):
        lines.append("【宜吃】" + "、".join(r["宜吃食物"]))
    if r.get("忌吃食物"):
        lines.append("【忌吃】" + "、".join(r["忌吃食物"]))
    if r.get("推荐食谱"):
        lines.append("【推荐食谱】" + "、".join(r["推荐食谱"]))

    desc = _clip(row.get("desc"), 700)
    if desc:
        lines.append("【疾病概述】" + desc)
    cause = _clip(row.get("cause"), 500)
    if cause:
        lines.append("【病因】" + cause)
    prevent = _clip(row.get("prevent"), 500)
    if prevent:
        lines.append("【预防】" + prevent)

    extra = []
    if row.get("get_way"):
        extra.append(f"传播/发病方式：{_clip(row['get_way'], 60)}")
    if row.get("get_prob"):
        extra.append(f"患病概率：{_clip(row['get_prob'], 30)}")
    if row.get("cure_lasttime"):
        extra.append(f"治疗周期：{_clip(row['cure_lasttime'], 40)}")
    if row.get("cured_prob"):
        extra.append(f"治愈率：{_clip(row['cured_prob'], 40)}")
    if row.get("cost_money"):
        extra.append(f"费用参考：{_clip(row['cost_money'], 40)}")
    if row.get("yibao_status"):
        extra.append(f"医保：{_clip(row['yibao_status'], 20)}")
    if extra:
        lines.append("【其他信息】" + "；".join(extra))

    return "\n".join(lines)


def embed_with_retry(texts, attempts=6, workers=1):
    """单批向量化，带指数退避重试；仍失败则返回 None 交给上层重排。"""
    for i in range(attempts):
        try:
            return embedder.embed_texts(texts)
        except Exception as exc:                      # 网络抖动 / SSL / 限流
            wait = min(30, 2 ** i)
            print(f"[重试{i+1}/{attempts}] {type(exc).__name__}: {str(exc)[:120]} → 等 {wait}s", flush=True)
            time.sleep(wait)
    return None


def embed_window(docs, window=384, workers=6, sub=16):
    """把一批文档切成小块并发请求，返回 (成功向量字典, 失败文档下标列表)。

    并发是为了绕开长文本单请求慢的问题；失败的块留待下一轮重排。
    """
    chunks = [(s, docs[s:s + sub]) for s in range(0, len(docs), sub)]
    vectors = {}
    failed = []

    def work(item):
        start, part = item
        vec = embed_with_retry(part)
        return start, part, vec

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for start, part, vec in pool.map(work, chunks):
            if vec is None:
                failed.extend(range(start, start + len(part)))
            else:
                for i, v in enumerate(vec):
                    vectors[start + i] = v
    return vectors, failed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="只处理前 N 个疾病（验证用）")
    ap.add_argument("--batch", type=int, default=BATCH)
    args = ap.parse_args()

    import chromadb
    from chromadb.config import Settings

    config.STORE_DIR.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(
        path=str(config.STORE_DIR), settings=Settings(anonymized_telemetry=False)
    )
    col = client.get_or_create_collection(
        name=config.COLLECTION_NAME, metadata={"hnsw:space": "cosine"}
    )
    before = col.count()
    print(f"[启动] 集合 {config.COLLECTION_NAME} 现有 {before} 条，持久化目录 {config.STORE_DIR}")
    print(f"[启动] 向量模型 {config.EMBED_MODEL}，批次 {config.EMBED_BATCH}，写入批 {args.batch}")

    existing = set(col.get(include=[])["ids"])
    rel = load_relations()
    rows = load_diseases()
    if args.limit:
        rows = rows[: args.limit]

    todo = []
    for row in rows:
        name = (row.get("name") or "").strip()
        cid = ID_PREFIX + name
        if cid in existing:
            continue
        todo.append((cid, name, build_doc(row, rel)))
    print(f"[待处理] {len(todo)} 条（已存在的跳过）")
    if not todo:
        print("[完成] 无需新增")
        return

    t0 = time.time()
    done = 0
    window = 400
    pending = list(todo)
    attempts = defaultdict(int)
    dropped = []

    def make_meta(p, doc):
        return {
            "title": p[1],
            "section": "疾病档案",
            "source": "Disease.csv + 知识图谱关系表",
            "kind": "kg_disease",
            "chars": len(doc),
        }

    while pending:
        part = pending[:window]
        pending = pending[window:]
        docs = [p[2] for p in part]
        vectors, failed = embed_window(docs)

        ok = [(i, part[i], docs[i]) for i in range(len(part)) if i in vectors]
        if ok:
            col.upsert(
                ids=[o[1][0] for o in ok],
                documents=[o[2] for o in ok],
                embeddings=[vectors[o[0]] for o in ok],
                metadatas=[make_meta(o[1], o[2]) for o in ok],
            )
        done += len(ok)
        for i in failed:
            item = part[i]
            attempts[item[0]] += 1
            if attempts[item[0]] >= 8:
                dropped.append(item[1])
            else:
                pending.append(item)

        elapsed = time.time() - t0
        speed = done / elapsed if elapsed else 0
        eta = len(pending) / speed if speed and done else 0
        print(
            f"[进度] {done}/{len(todo)}  集合总量 {col.count()}  本窗失败 {len(failed)}  "
            f"待补 {len(pending)}  已用 {elapsed/60:.1f} 分  速度 {speed:.1f} 条/秒  预计剩余 {eta/60:.1f} 分",
            flush=True,
        )
        if failed and len(pending) > 0 and speed < 0.2:
            print("[警告] 持续低速，可能接口限流，暂停 60s 后再试", flush=True)
            time.sleep(60)

    print(f"[完成] 新增 {done} 条，集合总量 {col.count()}，总耗时 {(time.time()-t0)/60:.1f} 分")
    if dropped:
        print(f"[未成功] {len(dropped)} 条多次重试仍失败：{dropped[:30]}")


if __name__ == "__main__":
    main()
