"""case_counsel/agent.py — Case Counsel Agent."""
from __future__ import annotations
import logging
from .schema import CounselReply
from pageindex.shared.llm import _chat, _resolve_model

log = logging.getLogger(__name__)

# Rough cap on case context injected (chars) — prevents token overflow on long cases
_CONTEXT_CAP = 60_000


def run_case_counsel(
    model: str,
    case_context: str,
    question: str,
    history: list[dict] | None = None,
) -> CounselReply:
    """
    Answer a question about a case, drawing on all available pipeline outputs.

    Args:
        model:        LiteLLM model string
        case_context: Pre-assembled text of all available pipeline outputs
        question:     The user's current question
        history:      Prior turns as [{"role": "user"|"assistant", "content": str}, ...]

    Returns:
        CounselReply with answer + pipeline source anchors
    """
    _model = _resolve_model("powerful", model)
    log.info("Case Counsel | model=%s | context_len=%d | question_len=%d", _model, len(case_context), len(question))

    # Build conversation history block (last 6 messages = 3 turns)
    history_block = ""
    if history:
        for msg in history[-6:]:
            role = "User" if msg.get("role") == "user" else "Assistant"
            history_block += f"\n{role}: {msg.get('content', '')}\n"
        history_block = "\n## Prior Conversation\n" + history_block + "\n"

    # Cap context to prevent overflow
    ctx = case_context[:_CONTEXT_CAP] + ("\n[... context truncated ...]" if len(case_context) > _CONTEXT_CAP else "")

    prompt = f"""You are an expert legal research assistant with full knowledge of this case's adjudication pipeline.

You have access to all outputs produced by the pipeline agents so far: Clerk extractions, Verifier audits, the Registrar's Adversarial Matrix, Procedural Analysis, Devil's Advocate stress tests, Judge's IRAC reasoning, and the Drafter's formal order — whichever are available.

Answer the user's question by drawing on this material. Be precise and cite the specific agent output or section your answer comes from.

Rules:
- Only use information present in the case context below. Do not guess or hallucinate.
- If a pipeline stage hasn't run yet, say so.
- Be concise. Answer the question directly without restating it.
- In sources, name the agent and the specific item referenced.
{history_block}
## User Question

{question}

## Case Context

{ctx}"""

    result = _chat(_model, prompt, CounselReply, temperature=0, _label="case_counsel")
    log.info("Case Counsel done | sources=%d", len(result.sources))
    return result
