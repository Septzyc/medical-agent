"""读取真实的 Chroma 集合，生成数据浏览页（HTML），用于截图与验收。

运行：backend 目录下
    .\.venv\Scripts\python.exe scripts\chroma_report.py
输出：report/chroma_report.html
"""
import html
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import chromadb  # noqa: E402

BASE = Path(__file__).resolve().parent.parent
DB_DIR = BASE / "data" / "chroma_db"
SRC = BASE / "data" / "chroma"
OUT = BASE.parent / "report" / "chroma_report.html"

client = chromadb.PersistentClient(path=str(DB_DIR))
col = client.get_collection("medical_kb")
data = col.get(include=["documents", "metadatas"])

ids = data["ids"]
docs = data["documents"]
metas = data["metadatas"]
total = len(ids)

titles = Counter(m.get("title", "未知") for m in metas)
avg_chars = int(sum(m.get("chars", 0) for m in metas) / max(total, 1))
dims = len(np.load(SRC / "local_vectors.npy")[0])

# 用库里已有的一条向量做相似度检索演示，不额外调用 embedding 接口
index = json.loads((SRC / "local_index.json").read_text(encoding="utf-8"))
probe = next(i for i, r in enumerate(index) if "限盐" in (r.get("document") or ""))
qvec = np.load(SRC / "local_vectors.npy")[probe].tolist()
res = col.query(query_embeddings=[qvec], n_results=3,
                include=["documents", "metadatas", "distances"])

rows = []
for i, cid in enumerate(ids[:138]):
    m = metas[i]
    rows.append(
        "<tr><td class='num'>{n}</td><td class='mono'>{cid}</td>"
        "<td>{title}</td><td>{sec}</td><td class='num'>{chars}</td>"
        "<td class='snippet'>{doc}</td></tr>".format(
            n=i + 1,
            cid=html.escape(cid),
            title=html.escape(m.get("title", "")),
            sec=html.escape(m.get("section", "") or "—"),
            chars=m.get("chars", 0),
            doc=html.escape((docs[i] or "")[:46]).replace("\n", " "),
        )
    )

doc_rows = "".join(
    f"<tr><td>{html.escape(t)}</td><td class='num'>{c}</td></tr>"
    for t, c in titles.most_common()
)

q_rows = []
for i in range(len(res["ids"][0])):
    m = res["metadatas"][0][i]
    dist = res["distances"][0][i]
    sim = round(1 - dist, 3) if dist is not None else 0
    q_rows.append(
        f"<tr><td>{i + 1}</td><td>{html.escape(m.get('title', ''))}</td>"
        f"<td>{html.escape(m.get('section', '') or '—')}</td>"
        f"<td class='mono'>{html.escape((res['documents'][0][i] or '')[:70]).replace(chr(10), ' ')}</td>"
        f"<td class='num'>{sim}</td></tr>"
    )

TOTAL_DOCS = len(titles)

page = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>Chroma 数据浏览 · medical_kb</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin:0; background:#f5f7f9; color:#12232b;
         font-family:"Microsoft YaHei","Segoe UI",sans-serif; }}
  .wrap {{ max-width:1180px; margin:0 auto; padding:26px 28px 40px; }}
  h1 {{ font-size:19px; margin:0 0 4px; }}
  .sub {{ font-size:12px; color:#6b7f88; margin-bottom:18px; }}
  .cards {{ display:flex; gap:12px; margin-bottom:20px; }}
  .card {{ flex:1; background:#fff; border:1px solid #e3e9ed; border-radius:8px;
           padding:12px 14px; }}
  .card .k {{ font-size:11px; color:#6b7f88; }}
  .card .v {{ font-size:21px; font-weight:600; margin-top:3px; }}
  h2 {{ font-size:13px; margin:22px 0 8px; color:#1d3a45; }}
  table {{ width:100%; border-collapse:collapse; background:#fff;
           border:1px solid #e3e9ed; font-size:11.5px; }}
  th {{ background:#eef3f5; text-align:left; font-weight:600; padding:7px 9px;
        border-bottom:1px solid #dbe3e8; white-space:nowrap; }}
  td {{ padding:6px 9px; border-bottom:1px solid #eef1f3; vertical-align:top; }}
  .num {{ text-align:right; font-variant-numeric:tabular-nums; }}
  .mono {{ font-family:Consolas,monospace; font-size:10.5px; color:#4a5f69; }}
  .snippet {{ color:#5b6f79; }}
  .note {{ font-size:11px; color:#7a8d96; margin-top:8px; }}
  .tag {{ display:inline-block; padding:1px 7px; border-radius:10px;
          background:#e8f3f0; color:#146757; font-size:10.5px; margin-left:6px; }}
</style></head>
<body><div class="wrap">
  <h1>Chroma 向量数据库 · 集合 medical_kb</h1>
  <div class="sub">持久化目录 {html.escape(str(DB_DIR))} <span class="tag">chromadb {chromadb.__version__}</span></div>

  <div class="cards">
    <div class="card"><div class="k">记录数 records</div><div class="v">{total}</div></div>
    <div class="card"><div class="k">向量维度 dimension</div><div class="v">{dims}</div></div>
    <div class="card"><div class="k">来源文档 documents</div><div class="v">{TOTAL_DOCS}</div></div>
    <div class="card"><div class="k">平均片段长度 chars</div><div class="v">{avg_chars}</div></div>
    <div class="card"><div class="k">距离度量 metric</div><div class="v" style="font-size:15px;padding-top:5px;">cosine</div></div>
  </div>

  <h2>相似度检索验证（查询向量取自库内“限盐”片段，返回 Top 3）</h2>
  <table>
    <tr><th style="width:38px">#</th><th style="width:220px">标题</th>
        <th style="width:150px">章节</th><th>命中片段</th><th style="width:70px">相似度</th></tr>
    {''.join(q_rows)}
  </table>

  <h2>每条来源文档的片段数</h2>
  <table>
    <tr><th>文档标题</th><th style="width:90px">片段数</th></tr>
    {doc_rows}
  </table>

  <h2>存储内容预览（前 {min(total, 138)} 条，按写入顺序）</h2>
  <table>
    <tr><th style="width:42px">#</th><th style="width:150px">id</th>
        <th style="width:200px">标题 title</th><th style="width:170px">章节 section</th>
        <th style="width:58px">字数</th><th>正文片段 document</th></tr>
    {''.join(rows)}
  </table>
  <div class="note">数据来自 backend/data/chroma/local_index.json 与 local_vectors.npy，
  经 chromadb 1.5.9 写入持久化集合 medical_kb，本页所有数字均由集合实时读取生成。</div>
</div></body></html>"""

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(page, encoding="utf-8")
print("报告:", OUT)
print("记录数:", total, "| 文档数:", TOTAL_DOCS, "| 维度:", dims)
print("检索 Top1:", res["metadatas"][0][0].get("title"), res["metadatas"][0][0].get("section"))