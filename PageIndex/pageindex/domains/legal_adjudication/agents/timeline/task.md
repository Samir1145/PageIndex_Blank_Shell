{# variables: case_title, undisputed_background, petitioner_facts_json, respondent_facts_json #}
Extract a **chronological timeline** of all dated events in the case: **{{case_title}}**.

## Instructions

For each event with a date or time reference:
- Set `date` to the date as stated in the document (e.g. "15 March 2021", "March 2021", "2019")
- Set `date_sort` to ISO format YYYY-MM-DD for sorting (use "01" for unknown day/month; null if year unknown too)
- Write a clear, neutral `description` of what happened
- Set `party` to who performed or initiated this event: "Petitioner", "Respondent", "Both", or "Neutral" (for court orders, third-party events, undisputed background)
- Classify `event_type`: filing, notice, payment, agreement, breach, court_action, or other
- Assign `significance`: high (central to the dispute), medium (relevant context), low (routine background)

**Deduplicate**: if both parties describe the same event, include it once with `party: "Both"`.
**Sort** all events chronologically by `date_sort`. Events with unknown year go at the end.

---

## Undisputed Background

{{undisputed_background}}

---

## Petitioner — Extracted Facts

{{petitioner_facts_json}}

---

## Respondent — Extracted Facts

{{respondent_facts_json}}
