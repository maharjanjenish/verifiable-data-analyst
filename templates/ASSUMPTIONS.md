# ASSUMPTIONS.md

Every semantic choice not explicitly specified by the human — "sales"
meaning net of refunds, "active" meaning a 30-day window, which timezone a
date boundary uses — gets one row here. IDs are sequential (`A001`,
`A002`, ...) and never reused. `Status` starts `proposed` and only becomes
`confirmed` or `vetoed` when the human explicitly says so in conversation
— never assume confirmation from silence. Surface each new `proposed` row
to the human in one line, before writing the next code cell. See
`skill/SKILL.md`, section "Assumption register", for the full rules.

| ID | Statement | Encoded in | Status |
|----|-----------|------------|--------|
<!-- e.g.: | A001 | sales = gross amount minus refunds (net) | analysis/014_revenue_by_region.py:14 | confirmed | -->
