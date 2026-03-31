# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This repository contains two integrated systems:

1. **PageIndex** — a reasoning-based RAG system that builds hierarchical tree indexes from PDF/Markdown documents using LLM reasoning instead of vector embeddings. It is the document ingestion layer.

2. **Two Pipeline Systems** built on top of PageIndex:

   **a) Adversarial Multi-Agent Synthesis Pipeline** — a 7-agent legal adjudication pipeline for court documents. It frames contested issues, stress-tests arguments, and produces formally drafted court orders.

   **b) IBC Resolution Plan Verification Pipeline** — a 5-stage verification flow for Insolvency and Bankruptcy Code cases. It verifies resolution plans against eligibility (Section 29A), compliance (Regulation 38), and financial viability (Section 53 waterfall) requirements.

All agents use structured outputs via Instructor + LiteLLM.

The backend is Python/Flask; the frontend is React + Vite (single component).

---

## Development Commands

### Backend
```bash
cd PageIndex
pip3 install -r requirements.txt
# Ollama is used for LLM inference (no API key needed)
# Make sure Ollama is running: curl http://localhost:11434/api/tags
python3 server.py     # Flask API server on :8000
```

CLI mode (PageIndex tree-building only, no server):
```bash
python3 run_pageindex.py --pdf_path document.pdf --model ollama/qwen3-coder-next:cloud
```

### Frontend
```bash
cd frontend
npm install
npm run dev      # Dev server on :5173 (HMR)
npm run build    # Production build
npm run lint     # ESLint
npm run preview  # Preview production build
```

### Testing
```bash
# Backend tests (run from PageIndex directory)
python3 -m pytest tests/ -v

# Specific test files
python3 -m pytest tests/test_pipeline.py -v
python3 -m pytest tests/test_agents.py -v
python3 -m pytest tests/test_db.py -v

# Frontend tests (if any are added)
cd frontend
npm test
```

### Kill/restart server (common need)
```bash
lsof -i :8000 -sTCP:LISTEN   # find PID
kill -9 <PID>
python3 server.py &
```

---

## Architecture

### PageIndex Core (`pageindex/page_index.py`)
Given a PDF:
1. Detects existing table of contents via LLM
2. Recursively builds a hierarchical tree of document sections
3. Generates per-node summaries and assigns `node_id`s
4. Returns a nested JSON structure

`page_index_md.py` handles Markdown files. `utils.py` provides `llm_completion()` / `llm_acompletion()` with 10-retry logic, PDF text extraction, and token counting.

### Adversarial Pipeline (`pageindex/agents.py`, `pageindex/pipeline.py`)

**Seven agents**, each a structured LLM call via Instructor. All use `_chat(model, prompt, ResponseModel, system=skills, temperature=t)`.

| # | Agent | Model tier | Temp | Input → Output |
|---|-------|-----------|------|----------------|
| 1 | **Clerk** | fast | 0 | Document text → `StandardizedPartySubmission` |
| 2 | **Verifier** | fast | 0 | Clerk output + doc text → `VerifiedPartySubmission` |
| 3 | **Registrar** | balanced | 0 | Both submissions + audits → `AdversarialMatrix` |
| 4 | **Procedural** | balanced | 0 | AdversarialMatrix → `ProceduralAnalysis` |
| 5 | **Devil's Advocate** | powerful | 0.4 | Cleared issues → `StressTestedMatrix` |
| 6 | **Judge** | powerful | 0 | Per issue IRAC → `ReasonedDecision` × N + `DraftCourtOrder` |
| 7 | **Drafter** | fast | 0.2 | DraftCourtOrder → `FormalCourtOrder` |

**Clerk + Verifier are chained** — `run_pipeline_clerk()` runs both in sequence per document within the same thread (Petitioner and Respondent in parallel). Status goes directly from `clerk_running` → `verifier_done`.

**Human review gate** sits after Devil's Advocate. The human approves or rejects the matrix. On rejection, the reason is stored in `case_results.rejection_reason` and injected into the Registrar prompt on re-run.

### IBC Resolution Plan Verification Pipeline (`pageindex/ib_pipeline.py`)

**Five stages** for Insolvency and Bankruptcy Code (IBC) cases:

| Stage | Name | Model | Key Function |
|-------|------|-------|--------------|
| 1 | Document Intake | fast | Extract IM + Resolution Plan data, parse creditor claims |
| 2 | Eligibility (29A) | fast | Verify applicant not disqualified under Section 29A |
| 3 | Compliance (R38) | balanced | Check mandatory contents per Regulation 38 |
| 4 | Financial Check | powerful | Calculate liquidation waterfall (Section 53), compare to plan |
| 5 | Final Report | fast | Compile verification report with recommendation |

Each stage updates `insolvency_matters.status`. Stages run sequentially; failure sets status to `error`.

### Model Tiering (`pageindex/config.yaml`)

Both pipelines share model configuration via `config.yaml`:

```yaml
pipeline:
  model_fast:     "ollama/qwen3-coder-next:cloud"  # Analyst, Doc Extractor, Note Builder, Doc Chat, Clerk, Verifier
  model_balanced: "ollama/qwen3-coder-next:cloud"  # Registrar, Issues Extractor
  model_powerful: "ollama/qwen3-coder-next:cloud"  # Judge, Devil's Advocate
  model_vision:   "ollama/qwen3-coder-next:cloud"  # OCR fallback
  temperature:
    devils_advocate: 0.4
    drafter: 0.2
    # all others: 0
  max_doc_tokens: 80000  # documents longer than this are truncated before injection
```

**Model tiering by pipeline:**

| Pipeline | Stage | Model Tier | Agents |
|----------|-------|------------|--------|
| Adversarial | Clerk/Verifier | fast | gpt-4o-mini |
| Adversarial | Registrar/Procedural | balanced | gpt-4o-2024-11-20 |
| Adversarial | Judge/Devil's Advocate | powerful | gpt-4o-2024-11-20 |
| IBC | Document Intake | fast | haiku-4-5 |
| IBC | Eligibility (29A) | fast | haiku-4-5 |
| IBC | Compliance (R38) | balanced | sonnet-4-6 |
| IBC | Financial Check | powerful | opus-4-6 |
| IBC | Final Report | fast | haiku-4-5 |

### Skills Files (`pageindex/prompts/skills/`)

Each agent has a `{name}_skills.md` file loaded as the system prompt. These contain domain expertise (Indian procedural law, IRAC discipline, citation formats, drafting conventions). The task prompt is the user message. This split enables prompt caching.

```
clerk_skills.md
verifier_skills.md
registrar_skills.md
procedural_skills.md
devils_advocate_skills.md
judge_skills.md
drafter_skills.md
```

### Prompt Templates (`pageindex/prompts/`)

All prompts are `.md` files with `{{variable}}` placeholders loaded by `prompt_loader.py`. Use `load_prompt(name, **vars)` for task prompts and `load_skills(name)` for system prompts. The loader is LRU-cached; call `reload_prompts()` to clear.

### Pipeline Status Machine

**Adversarial Pipeline (Legacy Legal Adjudication):**
```
pending
→ clerk_running → verifier_done          ← Clerk+Verifier chained
→ registrar_running → registrar_done
→ procedural_running → procedural_done
→ devils_advocate_running → review_pending
→ review_approved | review_rejected      ← Human gate
→ judge_running → judge_done
→ drafter_running → complete
→ error
```

**IBC Resolution Plan Verification Pipeline:**
```
pending
→ intake_running → intake_done
→ eligibility_running → eligibility_done
→ compliance_running → compliance_done
→ financial_running → financial_done
→ complete
→ error
```

### Backend (`server.py` + `db.py`)

`server.py` exposes REST endpoints for both PageIndex documents and pipeline cases. Each pipeline stage has a `POST /api/cases/<id>/run/<stage>` endpoint that spawns a background thread. Logs stream via SSE (`GET /api/logs/stream`).

**IBC Pipeline Endpoints:**

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/insolvency/matters` | GET | List all insolvency matters |
| `/api/insolvency/matters` | POST | Create new insolvency matter |
| `/api/insolvency/matters/<id>` | GET | Get matter with documents and claims |
| `/api/insolvency/matters/<id>` | DELETE | Archive matter (soft delete) |
| `/api/insolvency/matters/<id>/restore` | POST | Restore archived matter |
| `/api/insolvency/matters/<id>/purge` | DELETE | Permanently delete matter |
| `/api/insolvency/matters/<id>/documents` | POST | Attach document (IM or Resolution Plan) |
| `/api/insolvency/matters/<id>/creditor_claims` | GET | List creditor claims |
| `/api/insolvency/matters/<id>/creditor_claims` | POST | Add creditor claim |
| `/api/insolvency/matters/<id>/creditor_claims/<claim_id>` | DELETE | Remove creditor claim |
| `/api/insolvency/matters/<id>/creditor_claims/clear` | POST | Clear all claims |
| `/api/insolvency/matters/<id>/run/intake` | POST | Trigger Document Intake stage |
| `/api/insolvency/matters/<id>/run/eligibility` | POST | Trigger Section 29A Eligibility stage |
| `/api/insolvency/matters/<id>/run/compliance` | POST | Trigger Regulation 38 Compliance stage |
| `/api/insolvency/matters/<id>/run/financial` | POST | Trigger Financial Check stage |
| `/api/insolvency/matters/<id>/run/final_report` | POST | Trigger Final Report stage |
| `/api/insolvency/matters/<id>/report` | GET | Get full verification report |
| `/api/insolvency/matters/<id>/reset` | POST | Reset error matter to pending |

`db.py` manages SQLite (WAL mode) with idempotent schema migrations in `_MIGRATIONS`. Key tables:

**PageIndex tables:**
- `documents` — file metadata and processing status
- `document_trees` — full JSON tree + statistics
- `tree_nodes` — flattened nodes for querying
- `search_fts` — FTS5 virtual table (auto-synced via triggers)
- `document_pages` — per-page extracted text (used by pipeline agents)

**Pipeline tables (Adversarial):**
- `cases` — case metadata and current status
- `case_documents` — per-party documents with `clerk_output`, `verifier_output` JSON blobs
- `case_results` — all pipeline outputs: `adversarial_matrix`, `sifted_matrix`, `stress_tested_matrix`, `draft_court_order`, `formal_court_order`, `human_review_status`, `rejection_reason`

**IBC Pipeline tables:**
- `insolvency_matters` — case metadata, status, corporate debtor info
- `matter_documents` — links documents (IM, Resolution Plan) to matters
- `creditor_claims` — creditor claims with class, amounts, secured status
- `insolvency_results` — all pipeline outputs: `section_29a_report`, `reg38_compliance_report`, `financial_assessment`, `liquidation_waterfall`, `verification_report`, recommendation

### Pydantic Models (`pageindex/models.py`)

Canonical data contracts between agents. Key models:
- `StandardizedPartySubmission` — Clerk output (facts, issues, citations, prayers)
- `VerifiedPartySubmission` — Verifier output (confidence, flags, citation audit)
- `AdversarialMatrix` — Registrar output (framed issues, undisputed background)
- `ProceduralAnalysis` — Procedural Agent output (jurisdiction/limitation/standing findings, issues_to_proceed)
- `StressTestedMatrix` — Devil's Advocate output (per-issue vulnerability analysis)
- `DraftCourtOrder` / `FormalCourtOrder` — Judge and Drafter outputs
- `FramedIssue` — carries `issue_id` as provenance anchor through the entire chain

### Frontend (`frontend/src/App.jsx`)

Single React component (~2000 lines). Two modes: Document mode (PageIndex tree viewer + PDF) and Case mode (pipeline UI).

**Case mode** has 8-step progress bar and 8 tabs for the legacy adversarial pipeline: Setup, Clerk, Verify, Registrar, Procedure, Stress (Devil's Advocate), Judge, Draft. Uses `statusRank()` helper for progress bar logic. Polls case status every 2 seconds. Human review gate is in the Devil's Advocate tab.

**IBC Verification mode** (separate UI flow) has 5 stages: Document Intake, Eligibility (29A), Compliance (R38), Financial Check, Final Report. Tracks insolvency matters with creditor claims and produces verification reports with recommendations.

### Environment

- Backend: `OLLAMA_API_BASE=http://localhost:11434` in `PageIndex/.env` (default Ollama endpoint)
- All LLM calls go through **LiteLLM**, which routes to:
  - **Ollama** (local inference) — configured via `OLLAMA_API_BASE`
  - Any provider supported by LiteLLM (OpenAI, Anthropic, etc.) — via model string prefixes like `openai/`, `anthropic/`

---

## Key Data Flows

### PageIndex (document indexing)
```
Upload PDF → POST /api/documents/upload
  → background thread: page_index_main()
    → LLM detects TOC → builds tree → generates summaries
  → tree saved to SQLite (JSON blob + flattened nodes + FTS5)
  → status: "done"
Frontend polls → fetches tree → renders expandable tree
  → clicking node scrolls PDF viewer to that page range
```

### Adversarial Pipeline (case adjudication - Legacy Legal)
```
Create case → POST /api/cases  (attach Petitioner + Respondent documents)
  → Run Clerk  POST /api/cases/<id>/run/clerk
      → Clerk extracts facts/issues/citations (fast model)
      → Verifier audits against source doc   (fast model, same thread)
      → status: verifier_done
  → Run Registrar  POST /api/cases/<id>/run/registrar
      → frames all contested issues neutrally (balanced model)
      → injects rejection_reason if prior matrix was rejected
      → status: registrar_done
  → Run Procedural  POST /api/cases/<id>/run/procedural
      → checks jurisdiction, limitation, standing, per-issue bars
      → status: procedural_done
  → Run Devil's Advocate  POST /api/cases/<id>/run/devils_advocate
      → stress-tests each cleared issue from both sides (powerful, temp=0.4)
      → status: review_pending
  → Human review  POST /api/cases/<id>/review  { action: approve|reject, reason }
      → approve → status: review_approved
      → reject  → stores reason, status: review_rejected (re-run Registrar to rebuild)
  → Run Judge  POST /api/cases/<id>/run/judge
      → IRAC per issue (powerful model, sequential)
      → synthesises final_order paragraph
      → status: judge_done
  → Run Drafter  POST /api/cases/<id>/run/drafter
      → formats DraftCourtOrder into formal prose (fast model, temp=0.2)
      → status: complete
```

### IBC Resolution Plan Verification Pipeline
```
Create matter → POST /api/insolvency/matters
  → Attach IM → POST /api/insolvency/matters/<id>/documents (doc_type=information_memorandum)
  → Attach RP → POST /api/insolvency/matters/<id>/documents (doc_type=resolution_plan)
  → Add Claims → POST /api/insolvency/matters/<id>/creditor_claims
  → Run Document Intake → POST /api/insolvency/matters/<id>/run/intake
  → Run Eligibility (29A) → POST /api/insolvency/matters/<id>/run/eligibility
  → Run Compliance (R38) → POST /api/insolvency/matters/<id>/run/compliance
  → Run Financial Check → POST /api/insolvency/matters/<id>/run/financial
  → Run Final Report → POST /api/insolvency/matters/<id>/run/final_report
  → Get Report → GET /api/insolvency/matters/<id>/report
```

---

## File Layout

```
PageIndex/                        # Backend root
├── pageindex/                    # Core package
│   ├── page_index.py             # PageIndex tree-building algorithm
│   ├── page_index_md.py          # Mark variant
│   ├── utils.py                  # LLM helpers, PDF parsing, token counting
│   ├── agents.py                 # Legacy 7-agent functions (clerk, verifier, etc.)
│   ├── pipeline.py               # Legacy pipeline orchestration
│   ├── ib_pipeline.py            # IBC 5-stage pipeline orchestration
│   ├── models.py                 # Legacy Pydantic models for agents
│   ├── prompt_loader.py          # load_prompt() + load_skills() + LRU cache
│   ├── config.yaml               # Model tiers, temperatures, token budget
│   ├── liquidation_calculator.py # IBC Section 53 waterfall calculation
│   └── agents/                   # Individual agent folders (one per file: README.md, agent.yaml, skills.md, task.md, schema.py, agent.py)
│       ├── clerk/
│       ├── verifier/
│       ├── registrar/
│       ├── procedural/
│       ├── devils_advocate/
│       ├── judge/
│       ├── drafter/
│       ├── eligibility_29a/      # IBC Stage 2
│       ├── reg38_compliance/     # IBC Stage 3
│       ├── financial_stress/     # IBC Stage 4
│       └── ...                   # Additional document analysis agents
├── server.py                     # Flask REST API
├── db.py                         # SQLite schema, migrations, query functions
├── run_pageindex.py              # CLI entry point
├── uploads/                      # Stored PDFs
└── results/                      # Generated JSON outputs (CLI mode)

frontend/
└── src/
    ├── App.jsx                   # Entire UI — Document mode + Case mode
    └── App.css                   # All styles
```

---

## Common Development Tasks

### Debugging Backend Issues
1. Check server logs in real-time: `tail -f PageIndex/server.log` (if logging enabled)
2. Verify Ollama is running: `curl http://localhost:11434/api/tags`
3. Test individual pipeline stages manually using the API endpoints
4. Check database state with SQLite browser or command line: `sqlite3 PageIndex/pageindex.db`

### Debugging Frontend Issues
1. Check browser console for React errors
2. Verify API connectivity: Network tab in dev tools
3. Check WebSocket connections for live updates
4. Validate environment variables in `.env` files

### Adding New Features
1. For new document analysis capabilities, consider adding to the domains structure
2. For backend API changes, update both server.py and corresponding db.py functions
3. For frontend changes, modify App.jsx (single component architecture)
4. Always run relevant tests after changes: `python3 -m pytest tests/ -v`

### Performance Optimization
1. Monitor LLM response times - consider adjusting temperature/max_tokens
2. Check database indexing for frequent queries
3. Optimize PDF processing for large documents
4. Consider caching frequently accessed trees or analysis results