# Legal Adjudication Domain - Documentation

This directory contains all documentation for the Legal Adjudication domain.

## Structure

```
docs/
├── README.md                  ← This file
└── manual/                    ← User manual and agent documentation
    ├── index.html             ← Manual homepage
    ├── workflow.html          ← Pipeline workflow visualization
    ├── clerk.html             ← Clerk Agent documentation
    ├── registrar.html         ← Registrar Agent documentation
    ├── judge.html             ← Judge Agent documentation
    ├── statuses.html          ← Case status reference
    └── style.css              ← Styling for manual pages
```

## Contents

### User Manual (`manual/`)
Comprehensive documentation for the legal adjudication pipeline:

- **Overview** (`index.html`) — Introduction to the system and pipeline
- **Pipeline Workflow** (`workflow.html`) — Visual workflow of the 7-agent pipeline
- **Clerk Agent** (`clerk.html`) — Party submission extraction and fact extraction
- **Registrar Agent** (`registrar.html`) — Issue framing and procedural analysis
- **Judge Agent** (`judge.html`) — IRAC reasoning and court order generation
- **Statuses** (`statuses.html`) — Case status reference guide

## Agents Documented

1. **Clerk** — Extracts facts, issues, citations, prayers from documents
2. **Verifier** — Cross-checks extracted information against source
3. **Registrar** — Frames issues neutrally and performs procedural analysis
4. **Procedural** — Checks jurisdiction, standing, limitation of action
5. **Devil's Advocate** — Stress-tests issues from both sides
6. **Judge** — Applies IRAC reasoning and drafts court order
7. **Drafter** — Formats court order into proper legal prose

## Future Expansion

Each domain will have its own documentation structure:

```
/pageindex/domains/
├── legal_adjudication/docs/manual/    ✅ DONE
├── ibc_resolution_verification/docs/manual/  ← To be created
├── document_analysis/docs/manual/     ← To be created
└── contract_analysis/docs/manual/     ← To be created
```

## Viewing the Manual

To view the manual, open `manual/index.html` in a web browser.

```bash
# macOS
open pageindex/domains/legal_adjudication/docs/manual/index.html

# Linux
firefox pageindex/domains/legal_adjudication/docs/manual/index.html

# Or serve with Python
cd pageindex/domains/legal_adjudication/docs/manual
python3 -m http.server 8000
# Then visit http://localhost:8000
```

## Navigation

The manual pages are self-contained HTML files with:
- Sidebar navigation linking all pages
- Code examples and workflow diagrams
- Agent skill descriptions
- Status reference guide
- Consistent styling via `style.css`

## See Also

- `pageindex/domains/legal_adjudication/README.md` — Domain overview
- `pageindex/domains/legal_adjudication/agents/*/skills.md` — Individual agent expertise
- `pageindex/domains/legal_adjudication/agents/*/README.md` — Agent-specific documentation

---

**Last Updated**: 2026-03-27
**Status**: ✅ Live - Legal Adjudication domain manual
**Next**: Create similar manuals for other domains
