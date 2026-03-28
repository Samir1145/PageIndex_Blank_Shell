"""doc_chat/agent.py — Document Chat Agent."""
from __future__ import annotations
import logging
from .schema import DocChatReply
from pageindex.shared.llm import _chat, _resolve_model, _truncate_doc

log = logging.getLogger(__name__)


def run_doc_chat(
    model: str,
    document_text: str = "",
    question: str = "",
    history: list[dict] | None = None,
    node_chunks: list[dict] | None = None,
    analysis_summary: str = "",
) -> DocChatReply:
    """
    Answer a question about a document, grounded in its text.

    Two modes:
      - Retrieval mode (preferred): pass node_chunks (list of FTS5-retrieved
        section dicts with 'title', 'start_page', 'end_page', 'text').
        Only the relevant sections are injected — 85-95% fewer tokens than
        injecting the full document.
      - Legacy mode: pass document_text (full page text). Used as fallback
        when tree hasn't been built yet or FTS5 returned no results.

    Args:
        model:            LiteLLM model string (fast tier used)
        document_text:    Full page text fallback (only used in legacy mode)
        question:         The user's current question
        history:          Prior turns as [{"role": "...", "content": "..."}, ...]
        node_chunks:      FTS5-retrieved section dicts from db.search_nodes_for_chat()
        analysis_summary: Optional compact structured summary (parties, key issues)
    """
    _model = _resolve_model("fast", model)
    retrieval_mode = bool(node_chunks)
    log.info(
        "Doc Chat | model=%s | retrieval=%s | chunks=%d | question_len=%d | history=%d",
        _model, retrieval_mode, len(node_chunks or []), len(question), len(history or [])
    )

    # Build conversation history block (last 6 messages = 3 turns)
    history_block = ""
    if history:
        for msg in history[-6:]:
            role = "User" if msg.get("role") == "user" else "Assistant"
            history_block += f"\n{role}: {msg.get('content', '')}\n"
        history_block = "\n## Prior Conversation\n" + history_block + "\n"

    if retrieval_mode:
        # Build a compact context block from retrieved node chunks
        context_parts = []
        if analysis_summary:
            context_parts.append(f"## Document Summary\n{analysis_summary}")
        for chunk in node_chunks:
            header = f"## Section: {chunk['title']} (p.{chunk['start_page']}–{chunk['end_page']})"
            context_parts.append(f"{header}\n{chunk['text']}")
        context_block = "\n\n".join(context_parts)

        prompt = (
            "You are a legal document assistant. Answer the user's question using only "
            "the relevant document sections retrieved below.\n\n"
            "Rules:\n"
            "- Ground every claim in the provided sections. Cite page numbers inline as (p.N).\n"
            "- If the answer is not in the retrieved sections, say so clearly — do not guess.\n"
            "- Be concise. Use plain prose unless the question specifically asks for a list.\n"
            "- In the sources array, include one entry per page/section you drew on."
            f"{history_block}"
            f"\n## User Question\n\n{question}\n\n"
            f"{context_block}"
        )
    else:
        # Legacy mode: full document text
        prompt = (
            "You are a legal document assistant. Answer the user's question using only "
            "the document text below.\n\n"
            "Rules:\n"
            "- Ground every claim in the document. Cite page numbers inline as (p.N).\n"
            "- If the answer is not in the document, say so clearly — do not guess.\n"
            "- Be concise. Use plain prose unless the question specifically asks for a list.\n"
            "- In the sources array, include one entry per page/section you drew on."
            f"{history_block}"
            f"\n## User Question\n\n{question}\n\n"
            f"## Document Text\n\n{_truncate_doc(document_text, _model)}"
        )

    result = _chat(_model, prompt, DocChatReply, temperature=0, _label="doc_chat")
    log.info("Doc Chat done | sources=%d | retrieval=%s", len(result.sources), retrieval_mode)
    return result
