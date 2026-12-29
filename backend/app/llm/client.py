"""大模型调用封装。

全项目只有这个文件出现具体厂商细节：换模型（DeepSeek / 通义 / 本地 vLLM）只改这里。
"""
import json

import requests

from .. import config


class LLMError(RuntimeError):
    pass


def _ensure_key():
    if not config.LLM_API_KEY:
        raise LLMError("未配置 LLM_API_KEY，请把 backend/.env.example 复制为 .env 并填写")


def chat(messages, temperature=0.2, max_tokens=1500, stream=False):
    """非流式返回字符串；流式返回生成器（逐段 yield 文本）。"""
    _ensure_key()
    payload = {
        "model": config.LLM_MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": stream,
    }
    try:
        resp = requests.post(
            f"{config.LLM_BASE_URL}/chat/completions",
            headers={
                "Authorization": f"Bearer {config.LLM_API_KEY}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=config.LLM_TIMEOUT,
            stream=stream,
        )
    except requests.RequestException as exc:
        raise LLMError(f"模型接口网络错误：{exc}") from exc

    if resp.status_code != 200:
        raise LLMError(f"模型接口返回 {resp.status_code}：{resp.text[:300]}")

    if not stream:
        try:
            return resp.json()["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, ValueError) as exc:
            raise LLMError(f"模型返回格式异常：{resp.text[:300]}") from exc

    return _iter_stream(resp)


def chat_tool(messages, tools, temperature=0.3, max_tokens=1200):
    """带工具定义的一次调用，返回原始 message 字典（可能含 tool_calls）。

    工具阶段不走流式：先让模型决定“要不要调工具、参数是什么”，
    再由上层决定是直接回文本，还是把草稿交给用户确认。
    """
    _ensure_key()
    payload = {
        "model": config.LLM_MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "tools": tools,
        "tool_choice": "auto",
    }
    try:
        resp = requests.post(
            f"{config.LLM_BASE_URL}/chat/completions",
            headers={
                "Authorization": f"Bearer {config.LLM_API_KEY}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=config.LLM_TIMEOUT,
        )
    except requests.RequestException as exc:
        raise LLMError(f"模型接口网络错误：{exc}") from exc

    if resp.status_code != 200:
        raise LLMError(f"模型接口返回 {resp.status_code}：{resp.text[:300]}")

    try:
        message = resp.json()["choices"][0]["message"]
    except (KeyError, IndexError, ValueError) as exc:
        raise LLMError(f"模型返回格式异常：{resp.text[:300]}") from exc
    if not isinstance(message, dict):
        raise LLMError("模型返回的工具消息格式异常")
    return message


def chat_vision(messages, temperature=0.1, max_tokens=1200, model=None):
    """视觉模型调用（非流式）：messages 里可以放 image_url，返回文本。

    和 chat() 的区别只有三处：模型名、base_url/key、允许图片内容。
    """
    api_key = config.VL_API_KEY or config.LLM_API_KEY
    if not api_key:
        raise LLMError("未配置视觉模型 Key（VL_API_KEY 或 LLM_API_KEY）")
    payload = {
        "model": model or config.VL_MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
    }
    try:
        resp = requests.post(
            f"{config.VL_BASE_URL}/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=config.VL_TIMEOUT,
        )
    except requests.RequestException as exc:
        raise LLMError(f"视觉模型网络错误：{exc}") from exc

    if resp.status_code != 200:
        raise LLMError(f"视觉模型返回 {resp.status_code}：{resp.text[:300]}")

    try:
        return resp.json()["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, ValueError) as exc:
        raise LLMError(f"视觉模型返回格式异常：{resp.text[:300]}") from exc


def _iter_stream(resp):
    # 必须按字节读再显式 utf-8 解码：模型服务返回的 text/event-stream 通常不带 charset，
    # requests 会默认按 latin-1 解码，中文会变成乱码。
    for raw in resp.iter_lines(decode_unicode=False):
        if not raw:
            continue
        line = raw.decode("utf-8", errors="ignore")
        if not line.startswith("data:"):
            continue
        data = line[5:].strip()
        if data == "[DONE]":
            break
        try:
            obj = json.loads(data)
        except json.JSONDecodeError:
            continue
        choices = obj.get("choices") or []
        if not choices:
            continue
        delta = choices[0].get("delta") or {}
        piece = delta.get("content")
        if piece:
            yield piece