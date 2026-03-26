# Section 29A Eligibility Agent — Task Template

## Input Documents

### Information Memorandum (IM)
```
{{information_memorandum_text}}
```

### Resolution Plan
```
{{resolution_plan_text}}
```

### Corporate Debtor Profile
- **Name**: {{corporate_debtor_name}}
- **CIRP Commencement Date**: {{cirp_date}}
- **Insolvency Type**: {{insolvency_type}}
- **Resolution Professional**: {{rp_name}}

### Resolution Applicant Profile (from plan)
- **Applicant Name**: {{applicant_name}}
- **Applicant Type**: {{applicant_type}}
- **Address**: {{applicant_address}}
- **Constitution**: {{applicant_constitution}}

## Your Task

Analyze the documents to determine whether the resolution applicant satisfies Section 29A eligibility criteria under the Insolvency and Bankruptcy Code, 2016.

For each disqualification criterion in Section 29A, you must:

1. **Check for Evidence**: Search the documents for any information suggesting the applicant falls within the disqualification
2. **Cite Sources**: Quote relevant passages from the documents with page/section references
3. **Assess Confidence**: Determine confidence level (high/medium/low) based on evidence quality
4. **Provide Reasoning**: Explain your legal analysis

## Specific Checks Required

### Category A: Personal Disqualifications (for individual applicants)
- [ ] Is the applicant an undischarged insolvent?
- [ ] Has the applicant been convicted of an offence punishable with imprisonment of 6 months or more?
- [ ] Is the applicant a wilful defaulter under RBI guidelines?

### Category B: Corporate Disqualifications (for corporate applicants)
- [ ] Is the applicant company under liquidation?
- [ ] Does the applicant have a disqualified director?
- [ ] Has the applicant's company been classified as NPA for 1+ years?
- [ ] Has the applicant engaged in preferential/undervalued/fraudulent transactions?

### Category C: Promoter/Management Related (critical for CD)
- [ ] Is the applicant a promoter of the corporate debtor?
- [ ] Is the applicant in management/control of the corporate debtor?
- [ ] Was the applicant promoter/management when CD's account was NPA for 1+ years?
- [ ] Is the applicant a related party who engaged in voidable transactions?

### Category D: Consortium/Special Cases
- [ ] If consortium: Is each member eligible?
- [ ] If foreign entity: Does it meet FEMA/FPI requirements?
- [ ] Is there any conflict of interest?

### Category E: Document Disclosure Check
- [ ] Has the applicant disclosed all relevant information?
- [ ] Are there any material omissions?
- [ ] Are disclosures consistent across documents?

## Output Format

Provide your analysis in the following JSON structure:

```json
{
  "corporate_debtor_name": "...",
  "applicant_name": "...",
  "is_eligible": true/false,
  "individual_checks": [
    {
      "criterion_code": "29A(a)",
      "description": "Undischarged insolvent",
      "is_violated": false,
      "evidence": "No mention of insolvency proceedings in documents",
      "confidence": "high",
      "reasoning": "Searched entire document set..."
    }
  ],
  "summary_disqualifications": [],
  "red_flags": [
    "Concerns requiring deeper review"
  ],
  "confidence_score": 85,
  "recommendation": "eligible"
}
```

## Important Instructions

1. **Be Conservative**: When in doubt, flag it as a concern. The IP will investigate further.

2. **No Assumptions**: Only rely on document evidence. Don't assume facts not stated.

3. **Consistency Check**: Cross-reference IM and plan for consistency in applicant details.

4. **Related Parties**: If you find related party connections, trace the complete chain.

5. **Time References**: Check dates carefully — some disqualifications are time-bound.

6. **Consortium**: If multiple entities, check each one individually.

7. **Pre-Pack Modifications**: For pre-pack, ensure applicant is compliant with modified 29A requirements.

## Evidence Quality Guide

**HIGH Confidence Evidence**:
- Court orders explicitly naming applicant
- RBI/SEBI orders classifying as wilful defaulter
- Clear statements in sworn affidavits

**MEDIUM Confidence Evidence**:
- Indirect references in documents
- Pattern analysis suggesting disqualification
- Industry knowledge combined with disclosed facts

**LOW Confidence**:
- No evidence found
- Ambiguous language
- Conflicting information

---

Analyze carefully. The eligibility determination is foundational to the entire resolution process.
