"""接口数据结构（Pydantic）。前后端约定都写在这里。"""
from typing import List, Optional

from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: str = Field(description="user 或 assistant")
    content: str


class ChatRequest(BaseModel):
    messages: List[ChatMessage] = Field(default_factory=list, description="最近几轮对话，由前端持有")
    question: str = Field(description="本轮用户提问")
    top_n: Optional[int] = Field(default=None, description="覆盖默认的材料条数，便于做实验")
    audience: str = Field(default="", description="服务对象：adult/child/infant/elder/pregnant")
    profile: Optional[dict] = Field(default=None, description="用户长期档案（称呼、年龄、慢病、用药、过敏等）")


class Source(BaseModel):
    id: int
    title: str = ""
    section: str = ""
    page: Optional[int] = None
    publish_date: str = ""
    snippet: str = ""
    score: float = 0.0


class ChatResponse(BaseModel):
    answer: str
    rewritten_query: str
    sources: List[Source] = Field(default_factory=list)
    mode: str = Field(default="kb", description="kb 基于知识库；general 通用知识；none 拒答")
    latency_ms: int = 0