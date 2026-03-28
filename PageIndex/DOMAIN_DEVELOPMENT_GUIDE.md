# PageIndex Domain Development Guide

## Creating Custom Domains for PageIndex

---

## Quick Start: Create Your First Domain in 30 Minutes

### Step 1: Scaffold Domain (2 min)

```bash
# Use the CLI (future feature)
pageindex domain create my_domain --template=standard

# Or manually:
mkdir -p pageindex/domains/my_domain/agents
cd pageindex/domains/my_domain
```

### Step 2: Create Required Files (10 min)

#### `domain.yaml`
```yaml
domain:
  id: "my_domain"
  name: "My Custom Domain"
  version: "1.0.0"
  description: "What this domain does"

  agents:
    analyzer:
      role: "Analyze documents"
      model_tier: "balanced"
      temperature: 0
      max_tokens: 4000

  workflows:
    quick_analysis:
      name: "Quick Analysis"
      agents: ["analyzer"]
      time_estimate: "2-3 minutes"

  inputs:
    - type: "document"
      format: "pdf|docx|txt"

  outputs:
    - schema: "AnalysisResult"
```

#### `schema.py`
```python
from pydantic import BaseModel, Field
from datetime import datetime

class AnalysisResult(BaseModel):
    """Output of domain analysis"""
    analysis_id: str = Field(..., description="Unique ID")
    summary: str = Field(..., description="Analysis summary")
    findings: list = Field(default_factory=list, description="Key findings")
    timestamp: datetime = Field(default_factory=datetime.now)
```

#### `pipeline.py`
```python
from pageindex.core.base_domain import BaseDomain

class MyDomain(BaseDomain):
    def __init__(self):
        super().__init__("my_domain")
        self.load_config()
        self.load_agents()

    def run_quick_analysis(self, document_path: str):
        """Run quick analysis workflow"""
        return self.run_workflow("quick_analysis", {"document": document_path})
```

#### `README.md`
```markdown
# My Custom Domain

## Overview
What this domain does and why it's useful.

## Workflows
- Quick Analysis (2-3 min)

## Use Cases
- Example 1
- Example 2

## Getting Started
```

### Step 3: Create Agents (10 min)

```bash
mkdir agents/analyzer
```

#### `agents/analyzer/agent.py`
```python
from pageindex.core.agent_base import Agent

class AnalyzerAgent(Agent):
    def __init__(self):
        super().__init__(
            name="Analyzer",
            model_tier="balanced",
            temperature=0
        )

    async def analyze(self, document_text: str) -> dict:
        """Analyze document"""
        prompt = self.load_skills()
        response = await self.call_llm(prompt, document_text)
        return response.parsed
```

#### `agents/analyzer/skills.md`
```markdown
# Analyzer Skills

You are an expert analyst. Your role:
1. Read and understand documents
2. Extract key information
3. Provide insightful analysis
4. Flag important items

## Expertise Areas
- Document structure analysis
- Content extraction
- Pattern recognition
- Risk identification

## Output Format
Provide structured JSON with:
- summary (2-3 sentences)
- findings (list of key points)
- recommendations (suggested actions)
```

### Step 4: Test Domain (5 min)

```bash
# Test locally
python -c "
from pageindex.domains.my_domain.pipeline import MyDomain

domain = MyDomain()
result = domain.run_quick_analysis('sample.pdf')
print(result)
"
```

### Step 5: Register Domain (1 min)

```bash
# Domain auto-discovered from domains/ folder
# Or manually register in pageindex/core/domain_registry.py
```

**Done! Your domain is live!** ✨

---

## Detailed Domain Structure

### Minimal Domain (Required Files)

```
my_domain/
├── domain.yaml          ← Configuration
├── schema.py            ← Data models
├── pipeline.py          ← Main orchestration
├── README.md            ← Documentation
└── agents/
    └── my_agent/
        └── agent.py     ← Agent implementation
```

**Estimated LOC**: ~200 lines total

### Full Domain (Recommended)

```
my_domain/
├── domain.yaml
├── schema.py
├── pipeline.py
├── __init__.py
├── README.md                ← Domain overview
├── WORKFLOWS.md             ← Workflow documentation
├── QUICK_START.md           ← Getting started
│
├── agents/
│   ├── __init__.py
│   ├── agent_1/
│   │   ├── __init__.py
│   │   ├── agent.py         ← Implementation
│   │   ├── skills.md        ← Expertise/prompt
│   │   └── schema.py        ← Input/output models
│   └── agent_2/
│
├── prompts/                 ← Task templates
│   ├── task_1.md
│   └── variables.yaml
│
├── workflows/               ← Workflow definitions
│   └── workflow_1.yaml
│
├── tests/                   ← Unit tests
│   ├── test_agents.py
│   └── test_workflow.py
│
└── examples/                ← Sample documents
    └── example.pdf
```

**Estimated LOC**: ~1000-2000 lines total

---

## Agent Development

### Agent Types

#### 1. **Analyzer Agent** (Fast)
Extracts information from documents.

```python
class AnalyzerAgent(Agent):
    async def analyze(self, text: str) -> dict:
        """Extract and analyze"""
        prompt = self.load_skills()
        response = await self.call_llm(prompt, text)
        return response.parsed  # Returns structured output
```

#### 2. **Reasoner Agent** (Balanced/Powerful)
Multi-step reasoning and analysis.

```python
class ReasonerAgent(Agent):
    async def reason(self, inputs: dict) -> dict:
        """Step-by-step reasoning"""
        # Step 1: Understand inputs
        # Step 2: Analyze relationships
        # Step 3: Synthesize conclusion
        return structured_output
```

#### 3. **Generator Agent** (Powerful)
Generates new content (amendments, reports, etc.).

```python
class GeneratorAgent(Agent):
    async def generate(self, template: str, data: dict) -> str:
        """Generate formatted content"""
        prompt = self.load_skills()
        response = await self.call_llm(prompt + template, data)
        return response.text  # Returns formatted document
```

#### 4. **Validator Agent** (Fast)
Validates and checks documents.

```python
class ValidatorAgent(Agent):
    async def validate(self, document: dict, rules: list) -> dict:
        """Validate against rules"""
        prompt = self.load_skills()
        response = await self.call_llm(prompt, {document, rules})
        return response.parsed  # Returns validation report
```

---

## Workflow Definition

### Workflow YAML Structure

```yaml
workflows:
  workflow_name:
    name: "Display Name"
    description: "What this workflow does"

    # How agents execute
    sequence: "agent_1 → agent_2 → agent_3"  # Sequential
    # OR
    parallelization: "agent_1, agent_2 (parallel) → agent_3"

    # Time estimate
    time_estimate: "5-10 minutes"

    # Required inputs
    required_inputs:
      - document
      - parameters

    # Human review gates
    human_gates:
      - after_step: "agent_2"
        approval_required: true
        rejection_reason_required: true

    # Output
    outputs:
      - schema: "WorkflowResult"
        format: "json|pdf|docx"

    # Use cases
    use_cases:
      - "Use case 1"
      - "Use case 2"
```

### Python Workflow Implementation

```python
class MyWorkflow:
    def __init__(self, domain):
        self.domain = domain
        self.agents = domain.agents

    async def execute_workflow_name(self, inputs: dict) -> dict:
        """Execute the workflow"""

        # Step 1: Run agent 1
        result_1 = await self.agents["agent_1"].analyze(inputs["document"])

        # Step 2: Human review gate
        await self.request_human_approval(result_1)

        # Step 3: Run agent 2 (parallel with agent 3)
        result_2, result_3 = await asyncio.gather(
            self.agents["agent_2"].process(result_1),
            self.agents["agent_3"].process(result_1)
        )

        # Step 4: Final synthesis
        final_result = await self.agents["agent_4"].synthesize(result_2, result_3)

        return final_result
```

---

## Skills File Format

Each agent has a `skills.md` file that teaches the LLM domain expertise.

### Structure

```markdown
# [Agent Name] Skills & Domain Knowledge

You are [expert description].

## Core Competencies

### 1. [Competency Area]
- Skill 1
- Skill 2

### 2. [Competency Area]
- Skill 3
- Skill 4

## Procedures

### For [common task]:
1. Step 1
2. Step 2
3. Step 3

## Quality Standards

- Accuracy: [target %]
- Completeness: [what must be included]
- Format: [how to structure output]

## Escalation Triggers

Escalate if you find:
- ❗ Critical issue 1
- ❗ Critical issue 2

## Output Formatting

[Show expected JSON/format structure]
```

### Example: Risk Assessor Skills

```markdown
# Risk Assessor Skills

You are an expert risk analyst specializing in [domain] risk identification.

## Core Competencies

### 1. Risk Identification
- Financial risks (costs, liabilities)
- Legal risks (compliance, disputes)
- Operational risks (performance, SLAs)
- Strategic risks (competitive, term)

### 2. Risk Scoring
- Severity: Critical (9-10), High (7-8), Medium (5-6), Low (1-4)
- Probability: Likely (>50%), Possible (25-50%), Unlikely (<25%)
- Impact: Financial, operational, legal, strategic

## Procedures

### For each risk:
1. Identify the risk clearly
2. Locate clause/section
3. Assess severity (Critical/High/Medium/Low)
4. Estimate financial impact
5. Suggest mitigation
6. Recommend acceptance threshold

## Quality Standards
- Find 90%+ of actual risks
- Severity rating accuracy: 85%+
- Actionable mitigations (not generic)

## Escalation Triggers
- ❗ Unlimited liability exposure
- ❗ Perpetual obligations
- ❗ Unilateral modification rights

## Output Format
```json
{
  "risk_id": "R001",
  "description": "...",
  "severity": "Critical|High|Medium|Low",
  "mitigation": "..."
}
```
```

---

## Testing Your Domain

### Unit Tests

```python
# tests/test_analyzer.py
import pytest
from my_domain.agents.analyzer.agent import AnalyzerAgent
from my_domain.schema import AnalysisResult

@pytest.mark.asyncio
async def test_analyzer_extracts_data():
    agent = AnalyzerAgent()
    result = await agent.analyze("Sample document text")

    assert isinstance(result, AnalysisResult)
    assert result.summary is not None
    assert len(result.findings) > 0

@pytest.mark.asyncio
async def test_analyzer_handles_empty_input():
    agent = AnalyzerAgent()
    result = await agent.analyze("")

    assert result.summary == ""
    assert len(result.findings) == 0
```

### Integration Tests

```python
# tests/test_workflow.py
import pytest
from my_domain.pipeline import MyDomain

@pytest.mark.asyncio
async def test_workflow_end_to_end():
    domain = MyDomain()
    result = await domain.run_quick_analysis("sample.pdf")

    assert result.analysis_id is not None
    assert len(result.findings) > 0
    assert result.timestamp is not None
```

### Run Tests

```bash
pytest tests/
pytest tests/ -v                    # Verbose
pytest tests/test_workflow.py      # Single test file
pytest tests/ --cov                # Coverage report
```

---

## Publishing Your Domain

### Step 1: Validate Domain

```bash
pageindex domain validate my_domain
# Checks:
# ✅ domain.yaml exists and valid
# ✅ schema.py has valid Pydantic models
# ✅ pipeline.py implements BaseDomain
# ✅ agents/ folder exists
# ✅ README.md describes domain
# ✅ All tests pass
```

### Step 2: Package Domain

```bash
pageindex domain package my_domain --version=1.0.0
# Creates: my_domain-1.0.0.zip
```

### Step 3: Publish to Registry

```bash
pageindex domain publish my_domain/my_domain-1.0.0.zip \
  --pricing=per_case \
  --cost=0.10 \
  --description="My custom domain for X" \
  --tags=legal,custom
```

### Step 4: Market Your Domain

- Write blog post about domain
- Share example workflows
- Offer free tier for early adopters
- Gather user feedback & iterate

---

## Domain Marketplace Monetization

### Pricing Models

#### 1. Per-Case
```
$X per document processed
- Simple & predictable
- User sees cost upfront
```

#### 2. Per-Workflow
```
$X per workflow execution
- Usage-based
- Scales with volume
```

#### 3. Subscription
```
$X per month, unlimited usage
- Predictable revenue
- High-volume users prefer this
```

#### 4. Freemium
```
Free tier: 5 documents/month
Pro: $9.99/month, unlimited
Enterprise: Custom pricing
- Build user base
- Upsell to pro users
```

### Revenue Sharing

PageIndex takes 30%, domain creator takes 70%:
- Domain creator earns as users deploy
- Incentivizes quality domains
- Builds sustainable ecosystem

---

## Common Domain Patterns

### Pattern 1: Extract → Analyze → Report

```
Input Document
     ↓
[Extractor] → Structured Data
     ↓
[Analyzer] → Analysis Results
     ↓
[Reporter] → Formatted Report
     ↓
Output
```

**Use for**: Contract analysis, document review, compliance checking

### Pattern 2: Verify → Score → Recommend

```
Input (Document + Rules)
     ↓
[Verifier] → Compliance Status
     ↓
[Scorer] → Compliance Score
     ↓
[Recommender] → Recommendations
     ↓
Output (Verification Report)
```

**Use for**: Compliance checking, validation, approval workflows

### Pattern 3: Compare → Highlight → Reconcile

```
Input (2+ Documents)
     ↓
[Comparator] → Differences
     ↓
[Highlighter] → Significance Ratings
     ↓
[Reconciler] → Resolution Options
     ↓
Output (Comparison Report)
```

**Use for**: Document comparison, version tracking

### Pattern 4: Chain-of-Thought Reasoning

```
Input
     ↓
[Step1Agent] → Intermediate Result
     ↓
[Step2Agent] → Intermediate Result
     ↓
[Step3Agent] → Intermediate Result
     ↓
[SynthesisAgent] → Final Conclusion
     ↓
Output
```

**Use for**: Complex reasoning, IRAC legal analysis, decision-making

---

## Troubleshooting

### Domain Won't Load

```
Error: Domain 'my_domain' not found

Solutions:
1. Check folder exists: pageindex/domains/my_domain/
2. Check domain.yaml exists and valid YAML
3. Check domain.id matches folder name
4. Check __init__.py exists in folder
5. Check Python imports work: python -c "from pageindex.domains.my_domain import *"
```

### Agent Not Found

```
Error: Agent 'analyzer' not found in domain

Solutions:
1. Check agents/ folder exists
2. Check agent folder exists: agents/analyzer/
3. Check agent.py exists
4. Check domain.yaml lists agent in agents section
5. Check agent class name in domain.yaml config matches implementation
```

### Tests Failing

```
Solutions:
1. Run with verbose: pytest -vv
2. Check dependencies: pip install -r requirements.txt
3. Check paths: pytest from root directory
4. Mock LLM calls in tests (don't call real API)
5. Check schema validation: make sure output matches defined schema
```

---

## Next Steps

1. **Create your domain** using this guide
2. **Test thoroughly** with unit & integration tests
3. **Document** workflows and use cases
4. **Publish** to domain marketplace
5. **Gather feedback** from users
6. **Iterate** and improve domain

---

## Resources

- **Base Classes**: `pageindex/core/base_domain.py`, `pageindex/core/agent_base.py`
- **Examples**: Look at `pageindex/domains/legal_adjudication/` for complete example
- **Documentation**: See `DOMAINS_ARCHITECTURE.md` for system overview
- **CLI Help**: `pageindex domain --help`

---

## Support

Questions? Issues?
- Check existing domains for examples
- Read DOMAINS_ARCHITECTURE.md for architecture
- Check Common Issues section above
- Open issue on GitHub

---

**Happy domain building! 🚀**
