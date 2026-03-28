# PageIndex Domains Architecture

## Vision

Transform PageIndex from **single-domain to multi-domain platform** with clear organizational structure.

```
PAGEINDEX (Core Platform)
│
├─ CORE (Shared Foundation)
│  ├─ Document Processing (OCR, parsing, indexing)
│  ├─ LLM Integration (multi-model support)
│  ├─ Database (SQLite, migrations)
│  ├─ API Framework (Flask routing)
│  └─ Common Utilities (token counting, prompt loading, etc.)
│
└─ DOMAINS (Specialized Pipelines)
   ├─ Legal Adjudication
   ├─ IBC Resolution Verification
   ├─ Contract Analysis
   ├─ IBC Compliance
   ├─ Compliance Automation
   ├─ Regulatory Framework Checker
   ├─ Intellectual Property Analysis
   ├─ Healthcare Compliance
   ├─ Real Estate Transactions
   ├─ Financial Document Analysis
   ├─ Employment Agreement Review
   └─ [Custom Domains via SDK]
```

---

## New Folder Structure

```
PageIndex/
├── pageindex/
│   ├── core/                           ← Shared foundation
│   │   ├── page_index.py
│   │   ├── page_index_md.py
│   │   ├── utils.py
│   │   ├── models.py
│   │   ├── config.yaml
│   │   ├── prompt_loader.py
│   │   ├── domain_registry.py          ← NEW: Domain management
│   │   ├── domain_loader.py            ← NEW: Load domains dynamically
│   │   └── liquidation_calculator.py
│   │
│   ├── domains/                        ← NEW: Domain folder
│   │   ├── __init__.py
│   │   ├── base_domain.py              ← NEW: Abstract base class
│   │   ├── domain_config.yaml          ← NEW: Domain registry config
│   │   │
│   │   ├── legal_adjudication/
│   │   │   ├── README.md
│   │   │   ├── domain.yaml
│   │   │   ├── schema.py
│   │   │   ├── pipeline.py
│   │   │   ├── agents/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── clerk/
│   │   │   │   │   ├── agent.py
│   │   │   │   │   ├── skills.md
│   │   │   │   │   └── schema.py
│   │   │   │   ├── verifier/
│   │   │   │   ├── registrar/
│   │   │   │   ├── procedural/
│   │   │   │   ├── devils_advocate/
│   │   │   │   ├── judge/
│   │   │   │   └── drafter/
│   │   │   ├── prompts/
│   │   │   │   ├── clerk_task.md
│   │   │   │   ├── judge_task.md
│   │   │   │   └── ...
│   │   │   └── workflows/
│   │   │       └── adjudication_workflow.yaml
│   │   │
│   │   ├── ibc_resolution_verification/
│   │   │   ├── README.md
│   │   │   ├── domain.yaml
│   │   │   ├── schema.py
│   │   │   ├── pipeline.py
│   │   │   ├── agents/
│   │   │   │   ├── document_intake/
│   │   │   │   ├── eligibility_29a/
│   │   │   │   ├── reg38_compliance/
│   │   │   │   ├── financial_stress/
│   │   │   │   └── final_report/
│   │   │   ├── prompts/
│   │   │   └── workflows/
│   │   │
│   │   ├── contract_analysis/
│   │   │   ├── README.md
│   │   │   ├── domain.yaml
│   │   │   ├── schema.py
│   │   │   ├── pipeline.py
│   │   │   ├── agents/
│   │   │   │   ├── extractor/
│   │   │   │   ├── risk_assessor/
│   │   │   │   ├── comparator/
│   │   │   │   ├── deal_verifier/
│   │   │   │   ├── drafter/
│   │   │   │   └── closing_specialist/
│   │   │   ├── prompts/
│   │   │   └── workflows/
│   │   │
│   │   ├── ibc_compliance/
│   │   │   ├── README.md
│   │   │   ├── domain.yaml
│   │   │   ├── schema.py
│   │   │   ├── pipeline.py
│   │   │   └── agents/
│   │   │
│   │   ├── compliance_automation/
│   │   │   ├── README.md
│   │   │   ├── domain.yaml
│   │   │   ├── schema.py
│   │   │   ├── pipeline.py
│   │   │   └── agents/
│   │   │
│   │   ├── regulatory_framework_checker/
│   │   ├── intellectual_property_analysis/
│   │   ├── healthcare_compliance/
│   │   ├── real_estate_transactions/
│   │   ├── financial_document_analysis/
│   │   ├── employment_agreement_review/
│   │   │
│   │   └── custom_domains/           ← User-created domains
│   │       ├── sample_domain/
│   │       └── .gitkeep
│   │
│   ├── api/                           ← API routes
│   │   ├── __init__.py
│   │   ├── domain_api.py              ← NEW: Generic domain API
│   │   ├── documents_api.py
│   │   ├── cases_api.py
│   │   ├── insolvency_api.py
│   │   └── contracts_api.py
│   │
│   └── db/
│       ├── db.py
│       └── migrations/
│
├── server.py                          ← Updated for multi-domain
├── run_pageindex.py                   ← Updated for multi-domain
├── DOMAINS_ARCHITECTURE.md            ← This file
└── DOMAIN_DEVELOPMENT_GUIDE.md        ← Guide for creating domains
```

---

## Core Infrastructure for Domains

### 1. **base_domain.py** - Abstract Base Class

```python
class BaseDomain:
    """All domains inherit from this base class"""

    def __init__(self, domain_id: str):
        self.domain_id = domain_id
        self.name = None
        self.version = None
        self.agents = {}
        self.workflows = {}

    def load_config(self) -> dict:
        """Load domain.yaml"""
        pass

    def load_agents(self) -> dict:
        """Dynamically load all agents"""
        pass

    def get_workflow(self, workflow_name: str):
        """Get workflow definition"""
        pass

    def run_workflow(self, workflow_name: str, inputs: dict):
        """Execute a workflow"""
        pass

    def validate_inputs(self, inputs: dict) -> bool:
        """Validate inputs before processing"""
        pass

    def export_results(self, format: str):
        """Export results (JSON, PDF, etc.)"""
        pass
```

### 2. **domain_registry.py** - Domain Management

```python
class DomainRegistry:
    """Registry of all available domains"""

    def __init__(self):
        self.domains = {}
        self.domain_versions = {}

    def register_domain(self, domain_id: str, domain_class):
        """Register a domain"""
        pass

    def list_domains(self) -> List[str]:
        """List all available domains"""
        pass

    def get_domain(self, domain_id: str) -> BaseDomain:
        """Get a domain instance"""
        pass

    def get_workflows(self, domain_id: str) -> List[str]:
        """List workflows for a domain"""
        pass

    def validate_domain(self, domain_id: str) -> bool:
        """Validate domain integrity"""
        pass
```

### 3. **domain_loader.py** - Dynamic Loading

```python
class DomainLoader:
    """Dynamically load domains at runtime"""

    def __init__(self, domains_dir: str):
        self.domains_dir = domains_dir
        self.loaded_domains = {}

    def discover_domains(self) -> List[str]:
        """Find all domain folders"""
        pass

    def load_domain(self, domain_id: str):
        """Load a specific domain"""
        pass

    def load_all_domains(self):
        """Load all domains at startup"""
        pass

    def reload_domain(self, domain_id: str):
        """Hot-reload a domain without restart"""
        pass

    def validate_domain_structure(self, domain_path: str) -> bool:
        """Check domain has required files"""
        pass
```

### 4. **domain_api.py** - Generic API Routes

```python
# Generic endpoints that work with ANY domain

@app.route('/api/domains', methods=['GET'])
def list_domains():
    """List all available domains"""
    pass

@app.route('/api/domains/<domain_id>/workflows', methods=['GET'])
def get_domain_workflows(domain_id):
    """List workflows for a domain"""
    pass

@app.route('/api/domains/<domain_id>/run/<workflow_id>', methods=['POST'])
def run_domain_workflow(domain_id, workflow_id):
    """Run any workflow from any domain"""
    pass

@app.route('/api/domains/<domain_id>/status/<job_id>', methods=['GET'])
def get_workflow_status(domain_id, job_id):
    """Get status of running workflow"""
    pass

@app.route('/api/domains/<domain_id>/results/<job_id>', methods=['GET'])
def get_workflow_results(domain_id, job_id):
    """Get results of completed workflow"""
    pass
```

---

## Each Domain Folder Contains

### Minimal Structure (Required)

```
my_domain/
├── domain.yaml                  ← Domain config (agents, workflows, models)
├── schema.py                    ← Pydantic models for domain outputs
├── pipeline.py                  ← Workflow orchestration
├── README.md                    ← Domain documentation
└── agents/                      ← Specialized agents
    ├── agent_1/
    │   ├── agent.py
    │   ├── skills.md
    │   └── schema.py
    └── agent_2/
```

### Full Structure (Recommended)

```
my_domain/
├── README.md                    ← Domain overview
├── WORKFLOWS.md                 ← Workflow documentation
├── QUICK_START.md               ← Getting started guide
├── domain.yaml                  ← Agent & workflow config
├── schema.py                    ← Data models
├── pipeline.py                  ← Orchestration logic
├── __init__.py                  ← Python module initialization
│
├── agents/                      ← Specialized agents
│   ├── __init__.py
│   ├── agent_1/
│   │   ├── __init__.py
│   │   ├── agent.py            ← Agent implementation
│   │   ├── skills.md           ← Domain expertise (prompt)
│   │   └── schema.py           ← Input/output models
│   └── agent_2/
│       └── ...
│
├── prompts/                     ← Task prompts (optional)
│   ├── task_1.md
│   ├── task_2.md
│   └── variables.yaml
│
├── workflows/                   ← Workflow definitions (optional)
│   ├── workflow_1.yaml
│   └── workflow_2.yaml
│
├── tests/                       ← Unit tests (optional)
│   ├── test_agent_1.py
│   └── test_workflow.py
│
└── examples/                    ← Example documents (optional)
    ├── sample_doc_1.pdf
    └── sample_doc_2.pdf
```

---

## 12 Planned Domains (Brainstorm)

### 1. **legal_adjudication** ✅
**Purpose**: Court case adjudication
**Agents**: Clerk, Verifier, Registrar, Procedural, Devils_Advocate, Judge, Drafter (7)
**Workflows**: Full adjudication, quick analysis, issue framing
**Status**: Exists - move to domains/legal_adjudication/

### 2. **ibc_resolution_verification** ✅
**Purpose**: IBC resolution plan verification
**Agents**: Document_Intake, Eligibility_29A, Reg38_Compliance, Financial_Stress, Final_Report (5)
**Workflows**: Full verification, eligibility check, financial check, compliance report
**Status**: Exists - move to domains/ibc_resolution_verification/

### 3. **contract_analysis** ✅
**Purpose**: Contract intelligence (matches Kira)
**Agents**: Extractor, Risk_Assessor, Comparator, Deal_Verifier, Drafter, Closing_Specialist (6)
**Workflows**: Quick extraction, full review, deal verification, comparison, amendment, closing
**Status**: Exists - move to domains/contract_analysis/

### 4. **ibc_compliance** (New)
**Purpose**: Broader IBC compliance checking
**Agents**:
- IBC_Compliance_Analyzer (check against IBC framework)
- Creditor_Class_Validator (verify creditor classifications)
- Waterfall_Validator (validate Section 53 waterfall)
- Timeline_Checker (verify statutory timelines)
- Final_Report_Generator
**Workflows**: Full compliance check, quick validation, report generation
**Key Features**: Section 29A, Reg 38, Section 53, timeline validation

### 5. **compliance_automation** (New)
**Purpose**: Multi-framework compliance checking
**Supported Frameworks**: GDPR, SOX, ISO 27001, HIPAA, CCPA, PIPL
**Agents**:
- Framework_Mapper (map documents to requirements)
- Gap_Analyzer (identify compliance gaps)
- Risk_Assessor (assess compliance risks)
- Remediation_Planner (recommend fixes)
- Report_Generator
**Workflows**: Framework selection, audit, gap analysis, remediation plan
**Key Feature**: Framework-agnostic agent team

### 6. **regulatory_framework_checker** (New)
**Purpose**: Check documents against regulations
**Supported Regulations**: Financial regulations, healthcare, environmental, labor
**Agents**:
- Requirement_Extractor (extract framework requirements)
- Evidence_Collector (find supporting evidence in docs)
- Compliance_Scorer (score compliance per requirement)
- Exception_Handler (identify and explain exceptions)
- Audit_Report_Generator
**Workflows**: Regulation selection, document review, audit report generation

### 7. **intellectual_property_analysis** (New)
**Purpose**: IP ownership, licensing, and protection
**Agents**:
- IP_Identifier (identify all IP in documents)
- Ownership_Analyzer (determine IP ownership)
- License_Analyzer (analyze licensing terms)
- Risk_Assessor (identify IP risks)
- Portfolio_Manager
**Workflows**: IP audit, ownership verification, licensing review, risk assessment
**Key Features**: Patent, trademark, copyright, trade secret analysis

### 8. **healthcare_compliance** (New)
**Purpose**: Healthcare-specific compliance
**Agents**:
- HIPAA_Analyst (privacy and security)
- FDA_Analyst (FDA regulations)
- Billing_Analyst (billing compliance)
- Clinical_Reviewer (clinical documentation review)
- Risk_Assessor
**Workflows**: HIPAA audit, FDA compliance check, billing review, documentation review

### 9. **real_estate_transactions** (New)
**Purpose**: Real estate document analysis
**Agents**:
- Title_Analyst (title review)
- Property_Analyzer (property/land analysis)
- Escrow_Coordinator (closing coordination)
- Financing_Analyzer (financing document review)
- Risk_Assessor
**Workflows**: Title review, property analysis, closing coordination, financing check

### 10. **financial_document_analysis** (New)
**Purpose**: Financial statement and M&A analysis
**Agents**:
- Financial_Extractor (extract financial data)
- Statement_Analyzer (analyze P&L, balance sheet)
- Ratio_Calculator (calculate financial ratios)
- M&A_Analyzer (M&A-specific analysis)
- Risk_Assessor
**Workflows**: Statement review, trend analysis, M&A due diligence, valuation analysis

### 11. **employment_agreement_review** (New)
**Purpose**: Employment contracts and compliance
**Agents**:
- Agreement_Analyzer (review employment agreement)
- Compliance_Checker (check labor law compliance)
- Non_Compete_Analyzer (non-compete/non-solicitation review)
- IP_Assignment_Checker (IP assignment verification)
- Risk_Assessor
**Workflows**: Agreement review, compliance check, risk assessment, amendment generation

### 12. **document_audit_trail** (New)
**Purpose**: Audit and document integrity
**Agents**:
- Completeness_Checker (check document completeness)
- Consistency_Validator (validate consistency across docs)
- Version_Tracker (track document versions)
- Change_Analyzer (analyze changes)
- Audit_Report_Generator
**Workflows**: Completeness audit, consistency check, version validation, audit report

---

## Domain Comparison Matrix

```
┌──────────────────────────┬────────┬────────┬──────────┬─────────────┐
│ Domain                   │ Agents │ Status │ Use Case │ Complexity  │
├──────────────────────────┼────────┼────────┼──────────┼─────────────┤
│ Legal Adjudication       │ 7      │ ✅     │ Court    │ High        │
│ IBC Resolution Verif     │ 5      │ ✅     │ IBC      │ High        │
│ Contract Analysis        │ 6      │ ✅     │ Contracts│ Medium      │
│ IBC Compliance           │ 5      │ ⏳     │ IBC      │ High        │
│ Compliance Automation    │ 5      │ ⏳     │ Corp     │ High        │
│ Regulatory Framework     │ 5      │ ⏳     │ Corp     │ Medium      │
│ Intellectual Property    │ 5      │ ⏳     │ IP       │ Medium      │
│ Healthcare Compliance    │ 5      │ ⏳     │ Health   │ High        │
│ Real Estate Transactions │ 5      │ ⏳     │ Real Est │ Medium      │
│ Financial Analysis       │ 5      │ ⏳     │ Finance  │ Medium      │
│ Employment Agreements    │ 5      │ ⏳     │ HR       │ Low         │
│ Document Audit Trail     │ 5      │ ⏳     │ Audit    │ Low         │
└──────────────────────────┴────────┴────────┴──────────┴─────────────┘
```

---

## Migration Plan

### Phase 1: Reorganize Existing (Week 1)
1. Create `/domains/` folder structure
2. Move legal_adjudication to domains/
3. Move ibc_resolution_verification to domains/
4. Move contract_analysis to domains/
5. Update imports throughout codebase
6. Test all existing workflows

### Phase 2: Core Infrastructure (Week 2)
1. Create `base_domain.py` abstract class
2. Create `domain_registry.py`
3. Create `domain_loader.py`
4. Update `server.py` for multi-domain API
5. Create generic `/api/domains/` endpoints

### Phase 3: Expand Domains (Weeks 3-8)
1. Build ibc_compliance
2. Build compliance_automation
3. Build regulatory_framework_checker
4. Build intellectual_property_analysis
5. Build healthcare_compliance
6. Build real_estate_transactions
7. Build financial_document_analysis
8. Build employment_agreement_review
9. Build document_audit_trail

### Phase 4: Marketplace (Weeks 9-12)
1. Create domain registry API
2. Enable domain discovery
3. Build domain marketplace
4. Enable custom domain creation
5. Domain versioning & updates

---

## Domain Configuration File Format

Each domain has a `domain.yaml`:

```yaml
domain:
  id: "legal_adjudication"
  name: "Legal Adjudication Pipeline"
  version: "1.0.0"
  description: "7-agent legal case adjudication pipeline"

  # Agents in this domain
  agents:
    clerk:
      model_tier: "fast"
      temperature: 0
      max_tokens: 4000
    judge:
      model_tier: "powerful"
      temperature: 0
      max_tokens: 6000
    # ... etc

  # Workflows
  workflows:
    full_adjudication:
      name: "Full Adjudication"
      sequence: "clerk → verifier → registrar → ... → judge → drafter"
      time_estimate: "30-45 minutes"
      human_gates: ["after_devils_advocate", "after_judge"]

  # Required inputs
  inputs:
    - type: "document"
      name: "petitioner_submission"
      format: "pdf|docx|txt"

  # Output models
  outputs:
    - schema: "DraftCourtOrder"
      format: "json|pdf"

  # Metadata
  tags: ["legal", "adjudication", "court", "litigation"]
  authors: ["PageIndex"]
  license: "Commercial"
  pricing:
    model: "per_case"
    cost: "Varies by document length"
```

---

## API Evolution

### Old API (Single Domain)
```
POST /api/cases/run/clerk
POST /api/cases/run/judge
POST /api/insolvency/matters/<id>/run/intake
```

### New API (Multi-Domain)
```
# Generic domain API
GET /api/domains                              # List all domains
GET /api/domains/<domain_id>/workflows        # List domain workflows
POST /api/domains/<domain_id>/run/<workflow>  # Run any workflow
GET /api/domains/<domain_id>/status/<job_id>  # Get status
GET /api/domains/<domain_id>/results/<job_id> # Get results

# Legacy endpoints still work (backward compatible)
POST /api/cases/run/clerk                     # Maps to legal_adjudication
POST /api/insolvency/matters/<id>/run/intake  # Maps to ibc_resolution_verification
```

---

## Benefits of Domain Architecture

### For Users
✅ **Discovery** — Browse available domains
✅ **Clarity** — Understand what each domain does
✅ **Flexibility** — Mix & match domains for complex workflows
✅ **Simplicity** — Each domain is self-contained
✅ **Extensibility** — Create custom domains

### For Developers
✅ **Organization** — Clear folder structure
✅ **Modularity** — Domains don't interfere
✅ **Reusability** — Share common agents across domains
✅ **Testing** — Test each domain independently
✅ **Deployment** — Deploy domains separately

### For Business
✅ **Scalability** — Add domains without code changes
✅ **Marketplace** — Sell domains individually
✅ **Pricing** — Flexible pricing per domain
✅ **Support** — Domain-specific support
✅ **Analytics** — Track usage per domain

---

## Conclusion

This **domains architecture** transforms PageIndex from a fixed 3-pipeline system into an **extensible, multi-domain platform** that can:

1. **Support 12+ domains** immediately
2. **Enable custom domains** via SDK
3. **Scale horizontally** (add domains without core changes)
4. **Generate revenue** (domain marketplace)
5. **Serve multiple markets** (legal, finance, healthcare, compliance, etc.)

**Next Steps:**
1. Create domains folder structure
2. Implement base_domain.py and infrastructure
3. Move existing 3 domains
4. Build 3-4 most valuable new domains
5. Launch domain marketplace

---

**Estimated Timeline**: 12 weeks to full multi-domain platform with 12 domains
