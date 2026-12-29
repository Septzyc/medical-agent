# 医学知识库问答 Agent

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


###后期可修改的：
1.语音通话
2.用户记忆
3.地图
