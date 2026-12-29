"""命令行问答，用于在没有前端时调检索和生成。

    python scripts/ask.py "阿莫西林有什么不良反应"
    python scripts/ask.py "儿童怎么用" --retrieve-only     # 只看召回，不调生成模型
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.llm import client as llm  # noqa: E402
from app.llm import prompt as prompt_mod  # noqa: E402
from app.rag import retriever  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="命令行提问")
    ap.add_argument("question")
    ap.add_argument("--retrieve-only", action="store_true", help="只打印召回结果")
    ap.add_argument("--fake-embed", action="store_true", help="配合伪向量索引自检")
    args = ap.parse_args()

    hits = retriever.retrieve(args.question, fake_embed=args.fake_embed)
    print(f"召回 {len(hits)} 段：")
    for i, h in enumerate(hits, 1):
        m = h["metadata"] or {}
        page = f" p{m['page']}" if m.get("page") and m["page"] > 0 else ""
        print(f"  [{i}] {m.get('title', '?')} | {m.get('section') or '-'}{page} | score={h['score']:.3f}")
        print(f"      {h['document'][:100].replace(chr(10), ' ')}")

    if args.retrieve_only or not hits:
        return

    messages = prompt_mod.build_messages(args.question, prompt_mod.format_context(hits), [])
    print("\n--- 回答 ---")
    try:
        for piece in llm.chat(messages, stream=True):
            print(piece, end="", flush=True)
        print()
    except llm.LLMError as exc:
        print(f"\n[生成失败] {exc}")


if __name__ == "__main__":
    main()