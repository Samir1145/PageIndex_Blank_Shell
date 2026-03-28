# PageIndex Documentation Hub

Central documentation portal for all PageIndex domains.

## Quick Navigation

- **[Documentation Portal](index.html)** — Visual guide to all domains and agents
- **[Legal Adjudication Manual](../domains/legal_adjudication/docs/manual/index.html)** ✅ Live
- **[IBC Resolution Guide](../domains/ibc_resolution_verification/docs/manual/)** — Coming soon
- **[Document Analysis Guide](../domains/document_analysis/docs/manual/)** — Coming soon
- **[Contract Analysis Guide](../domains/contract_analysis/docs/manual/)** — Coming soon

## Structure

```
pageindex/docs/
├── index.html                  ← Documentation portal (this is the main entry point)
├── README.md                   ← This file
│
└── [Domain docs are in domain folders]
    pageindex/domains/legal_adjudication/docs/manual/
    pageindex/domains/ibc_resolution_verification/docs/manual/
    pageindex/domains/document_analysis/docs/manual/
    pageindex/domains/contract_analysis/docs/manual/
```

## What You'll Find

### Legal Adjudication Domain ✅
- **User Manual** — Complete guide to the 7-agent legal adjudication pipeline
- **Agent Guides** — Detailed documentation for Clerk, Registrar, Judge agents
- **Workflow Diagrams** — Visual representations of the pipeline
- **Status Reference** — Case status and state machine reference

### Other Domains (Coming Soon)
Each domain will have its own:
- User manual with workflow diagrams
- Individual agent documentation
- Skills and expertise guides
- Examples and use cases
- API reference

## Viewing the Documentation

### Option 1: Open index.html in Browser
```bash
# macOS
open pageindex/docs/index.html

# Linux
firefox pageindex/docs/index.html

# Windows
start pageindex/docs/index.html
```

### Option 2: Local Web Server
```bash
cd PageIndex
python3 -m http.server 8000

# Then visit:
# http://localhost:8000/pageindex/docs/
```

### Option 3: Direct File Access
Navigate to the manual folders directly:
- Legal Adjudication: `pageindex/domains/legal_adjudication/docs/manual/index.html`
- IBC Resolution: `pageindex/domains/ibc_resolution_verification/docs/manual/` (coming soon)

## Documentation Standards

Each domain's documentation should include:

1. **Overview Page** (`index.html`)
   - What the domain does
   - When to use it
   - Key workflows

2. **Workflow Page** (`workflow.html`)
   - Visual pipeline diagram
   - Agent sequence
   - Data flow

3. **Agent Pages** (one per major agent)
   - Agent purpose and responsibilities
   - Input/output specifications
   - Skills and expertise areas
   - Integration with other agents

4. **Reference Pages**
   - Status codes and state machines
   - Error handling
   - Configuration options

5. **Styling** (`style.css`)
   - Consistent design across all domain manuals
   - Responsive layout for mobile/tablet
   - Dark mode support (optional)

## Adding New Domain Documentation

When adding documentation for a new domain:

1. Create `pageindex/domains/[domain_name]/docs/` directory
2. Create `manual/` subdirectory
3. Add HTML pages following the structure above
4. Include `style.css` (can be shared or domain-specific)
5. Update the main portal at `pageindex/docs/index.html`
6. Create `docs/README.md` in the domain folder

## For Developers

### Domain Documentation Checklist
- [ ] Create `docs/manual/` directory
- [ ] Create `index.html` (overview)
- [ ] Create `workflow.html` (pipeline diagram)
- [ ] Create agent-specific pages
- [ ] Create reference pages (statuses, etc.)
- [ ] Add `style.css` for consistent styling
- [ ] Create `README.md` explaining contents
- [ ] Update main portal `pageindex/docs/index.html`
- [ ] Test all links and navigation

### Links to Agent Documentation
Whenever possible, link to agent documentation in the domain folder:
- `pageindex/domains/[domain]/agents/[agent]/skills.md` — Agent expertise
- `pageindex/domains/[domain]/agents/[agent]/README.md` — Agent overview

## Current Status

| Domain | Manual | Status |
|--------|--------|--------|
| Legal Adjudication | ✅ | Live |
| IBC Resolution | 🔄 | Coming Soon |
| Document Analysis | 🔄 | Coming Soon |
| Contract Analysis | 🔄 | Coming Soon |

---

**Last Updated**: 2026-03-27
**Next Step**: Create IBC Resolution documentation portal
