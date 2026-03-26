"""doc_chat/schema.py"""
from __future__ import annotations
from typing import Optional
from pydantic import BaseModel, Field


class ChatSource(BaseModel):
    page_index: Optional[int] = Field(default=None, description="1-based page number where this answer is grounded.")
    node_id: Optional[str] = Field(default=None, description="PageIndex node_id of the section cited.")
    section_title: Optional[str] = Field(default=None, description="Title of the section or heading cited.")
    excerpt: Optional[str] = Field(default=None, description="Brief verbatim or near-verbatim quote (max 120 chars) supporting the answer.")


class DocChatReply(BaseModel):
    """Output of the Document Chat agent."""
    answer: str = Field(description="Answer to the user's question, grounded in the document. Use plain prose. Cite page numbers inline as (p.N).")
    sources: list[ChatSource] = Field(default_factory=list, description="Document anchors cited in the answer, ordered by relevance.")
