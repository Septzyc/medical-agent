# 医学知识库问答 Agent

本地知识库 + 检索增强（RAG）的医学问答系统。前端只调后端接口，不碰任何数据库；后端无状态，不保存对话。

## 目录结构

```
medical-agent/
├── backend/
│   ├── app/
│   │   ├── main.py            FastAPI 入口
│   │   ├── config.py          所有可调参数集中在这里
│   │   ├── schemas.py         接口数据结构
│   │   ├── api/chat.py        /chat 与 /chat/stream
│   │   ├── rag/
│   │   │   ├── ingest.py      解析 → 切块 → 向量化 → 入库
│   │   │   ├── splitter.py    切块策略
│   │   │   ├── embedder.py    bge-m3 调用
│   │   │   ├── store.py       向量库（Chroma，缺失时自动降级本地 numpy）+ BM25 索引
│   │   │   ├── bm25.py        关键词检索（字二元切分，无需分词器）
│   │   │   └── retriever.py   混合召回（向量 + 关键词） + 阈值过滤
│   │   └── llm/
│   │       ├── client.py      模型调用封装（换模型只改这里）
│   │       ├── rewrite.py     多轮追问改写
│   │       └── prompt.py      系统提示词与材料拼装
│   ├── data/
│   │   ├── raw/               放你的 PDF / md / docx
│   │   └── chroma/            索引目录（自动生成）
│   ├── scripts/
│   │   ├── build_index.py     一键建库
│   │   └── ask.py             命令行问答
│   ├── requirements.txt
│   └── .env.example
└── frontend/
    ├── src/
    │   ├── App.vue
    │   ├── style.css            设计令牌 + 双栏布局 + Markdown 样式
    │   ├── api/index.js         流式接口封装（SSE 解析）
    │   ├── utils/markdown.js    自研极简 Markdown 渲染（不引第三方库）
    │   └── components/{ChatWindow,MessageItem,SourceCard}.vue
    ├── vite.config.js
    └── package.json
```

## 启动步骤

### 1. 后端（Anaconda 3.12 建的独立虚拟环境）

Anaconda base 关闭了 user site（`PYTHONNOUSERSITE=1`），直接往 base 装会因权限失败，所以用项目内 venv，环境由 `D:\Anaconda\python.exe` 创建：

```powershell
cd D:\medical-agent\backend

# 已执行过，重装时才需要
D:\Anaconda\python.exe -m venv .venv
.\.venv\Scripts\python.exe -m pip install fastapi uvicorn pymupdf python-docx requests numpy python-dotenv

# 可选：装 Chroma（不装也能跑，会自动降级为本地 numpy 存储）
.\.venv\Scripts\python.exe -m pip install chromadb
```

`.env` 已从模板生成，只需填两个 Key。

### 2. 配置 Key（两个平台都有免费档，课设零成本）

- `LLM_API_KEY`：智谱开放平台 `open.bigmodel.cn`，模型用 `glm-4.7-flash`（输入输出全免）
- `EMBED_API_KEY`：硅基流动 `cloud.siliconflow.cn`，模型用 `BAAI/bge-m3`（免费，需实名认证）

### 3. 建索引

```powershell
cd D:\medical-agent\backend

# 先看切块质量，不调用接口
.\.venv\Scripts\python.exe scripts\build_index.py --dry-run

# 正式建库
.\.venv\Scripts\python.exe scripts\build_index.py
```

### 4. 命令行验证检索（很重要，先别急着开前端）

```powershell
.\.venv\Scripts\python.exe scripts\ask.py "阿莫西林有哪些不良反应"
.\.venv\Scripts\python.exe scripts\ask.py "儿童剂量怎么确定" --retrieve-only
```

如果召回段不对，调 `.env` 里的 `CHUNK_SIZE` / `TOP_K` / `SCORE_THRESHOLD`，再重建索引。检索不对，后面 prompt 怎么改都没用。

### 5. 起服务

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

打开 http://127.0.0.1:8000/docs 可以直接试接口；`/api/health` 能看索引块数和 Key 是否配好。

### 6. 前端

```powershell
cd frontend
npm install
npm run dev
```

打开 http://localhost:5173（Vite 已配好 `/api` 代理到 8000）。

## 接口

`POST /api/chat`

```json
{
  "messages": [{"role": "user", "content": "阿莫西林怎么用"}],
  "question": "那儿童呢"
}
```

`messages` 是最近几轮对话，由前端持有，后端用完即丢。响应包含 `answer`、`rewritten_query`、`sources`、`latency_ms`。

`POST /api/chat/stream` 同样的入参，返回 SSE，事件类型 `meta` / `delta` / `done` / `error`。

## 换成你自己的文档

**三种方式，任选一种：**

1. **直接放文件**：把 PDF / md / docx 拖进 `backend/data/raw/`（可以按科室分子目录），然后重建索引。
2. **重建索引（服务在跑）**：不用重启，直接调接口

   ```powershell
   Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/reindex
   ```

   返回 `{"chunks": 128, "store_backend": "local"}` 就说明生效了，刷新页面即可。
3. **重建索引（命令行）**：

   ```powershell
   cd backend
   .\.venv\Scripts\python.exe scripts\build_index.py
   ```

**加文档时注意：**

- PDF 按页解析，元数据记页码；md / txt 按 `#` 标题分节，元数据记章节名。**所以 markdown 请用 `##` 分小节**，切块和引用都会更准。
- 建议每个文件开头写一行「发布：2024-03」，前端会显示材料时效。
- 文件名就是文档标题，写成《高血压基层诊疗指南（2024年修订版）》这种，别用 `1.pdf`。
- 加文档后**必须重建索引**，否则检索不到。服务在运行时调 `/api/reindex`，否则重启。
- 语料变多后，`SCORE_THRESHOLD` 需要重新标定（用 `README` 里的阈值扫描方法跑一遍）。

> `data/raw/sample/` 里那两篇是**虚构示例**，只为跑通流程，不含真实临床信息，正式使用前记得删掉。

## 常见问题

| 现象 | 原因 |
|---|---|
| `/api/health` 显示 chunks 为 0 | 没建索引，或 `data/raw` 里没有文档 |
| 回答总是「知识库中未收录」 | `SCORE_THRESHOLD` 太高，或索引和当前 embedding 模型不一致 |
| 换了 embedding 模型后报维度错误 | 模型换了要 `--rebuild` 重建，旧向量维度不匹配 |
| 前端 404 / 跨域 | 后端没起，或端口不是 8000 |
| 回答里没有 [1][2] 编号 | 模型没遵守提示词，可在 `llm/prompt.py` 里加强约束 |

## 调参与踩坑记录（写报告时可以直接用）

### 相似度阈值扫描

语料：2 篇示例文档，12 个文本块，embedding 为 bge-m3。问题顺序：不良反应 / 血压 / 儿童剂量 / 流感（库中无）/ 天气（库中无）。

| 阈值 | 各问题召回条数 | 结论 |
|---|---|---|
| 0.55 | 1, 3, 1, 1, 0 | 漏答风险低，但会带进无关材料 |
| 0.60 | 1, 2, 1, 0, 0 | 分离最干净，但在小语料上过拟合 |
| 0.65 | 0, 1, 1, 0, 0 | 过严，正常问题被切掉 |

最终取 **0.55**。理由：漏答比多给一段无关材料更糟，而提示词里的「材料不足就说未收录」这一条能兜住多召回的情况（实测模型确实会拒答）。

### 为什么要加关键词召回

只用向量时，「阿莫西林能吃吗」这类短问句和「用法用量」段落的相似度只有 0.48，直接落到阈值以下，答「未收录」。加了 BM25 后：

| 问题 | 纯向量 | 混合召回 |
|---|---|---|
| 阿莫西林能吃吗 | 0 段（答未收录） | 命中「用法用量」0.652 |
| 阿莫西林有哪些不良反应 | 不良反应 0.630 | 不良反应 0.784 |
| 高血压每天吃多少盐 | 限盐 0.773（但排序靠后） | 限盐 0.773，排第 1 |
| 得了流感该吃什么药（库中无） | 误召回 1 段 | 0 段 |
| 今天天气怎么样（库外） | 0 段 | 0 段 |

两个关键实现细节：

1. **BM25 只切字二元，不切单字**。单字（能、天、的）几乎每块都有，会把无关段落全召回。
2. **建索引时把「《文档标题》· 章节名」拼进正文**。药名往往只出现在标题里，不拼进去关键词永远匹配不到。
3. **融合用加权分而不是 RRF**。语料只有几十块时两路召回列表几乎重合，RRF 会把排名差异抹平，出现过「向量分最高的段落排第三」。现在以向量分为主，关键词归一化后给 0.15 的加成。

### 模型对比（同一问题）

| 模型 | 延迟 | 输出 tokens | 效果 |
|---|---|---|---|
| `THUDM/GLM-4-9B-0414`（免费） | 1.4s | 65 | 一段话讲完，无结构 |
| `zai-org/GLM-5.3-Flash` | 4.7s | 288（思考 91） | 分点清晰，偏啰嗦 |
| `deepseek-ai/DeepSeek-V4.1-Flash` | 2.8s | 214（思考 37） | 结论+分类+警示，结构好 |

选 DeepSeek-V4.1-Flash：比 GLM 快一倍，输出更紧凑。

### 三个编码/提示词坑

1. **流式响应中文乱码**：模型服务返回的 `text/event-stream` 不带 charset，`requests` 默认按 latin-1 解码，中文在进入业务代码前就烂了。必须 `iter_lines(decode_unicode=False)` 后自己 `decode("utf-8")`。
2. **SSE 再编码**：Starlette 对流式字符串的编码行为在不同版本下不一致，这里统一 `json.dumps(ensure_ascii=True)`，让流里只有 ASCII，任何环境都不会坏。
3. **改写模型把问句改成陈述句**：小模型容易把「那孩子能吃吗」改写成「儿童可以服用阿莫西林，但需按体重确定剂量」，等于提前替模型答了题，检索必然跑偏。提示词里必须明确「输出疑问句、禁止下结论」，并给出正反例。

### 成本

- embedding：硅基流动 `BAAI/bge-m3` 免费，建索引 0 元
- 生成：`DeepSeek-V4.1-Flash`，空闲时段约 **0.0014 元/次**，高峰约 0.0028 元/次
- 实测单次问答延迟 2.8～6.5 秒（材料越多、回答越长越慢，流式输出会掩盖大部分等待）

## 下一步可以加的

- 重排（bge-reranker）提升 top-4 精度
- 检索评测集 + Recall@k 脚本，作为论文实验章节
- 答案缓存，降低重复问题成本
- 引用角标点击后滚动到对应材料（现在点卡片展开）