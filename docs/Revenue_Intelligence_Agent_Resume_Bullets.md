# Revenue Intelligence Agent — Resume Entry

**Revenue Intelligence Agent** | Python, OpenAI API, MySQL, SQLGlot

- Built a Python-based Revenue Intelligence Agent that converts natural-language sales questions into schema-grounded, read-only MySQL queries and concise business insights using the OpenAI Responses API.
- Implemented SQLGlot AST validation with an allowlist of 11 analytical views, rejecting write statements, unauthorized relations, multi-statement SQL, locking reads and selected unsafe SQL functions.
- Designed a restricted MySQL execution layer that revalidates SQL, verifies the `revenue_agent` account, configures a 15-second SELECT execution-time hint and rejects result sets exceeding 1,000 rows.
- Added deterministic SQL builders for revenue per unit, revenue per order, units per order and underperforming-product analysis; final regression run passed eight suites against a 170-case expected baseline, including live OpenAI tests.

## Shorter version (if resume space is tight)

- Engineered a Python/OpenAI revenue analytics agent that translates natural-language questions into validated, read-only MySQL queries and business insights.
- Applied SQLGlot AST validation, an 11-view allowlist, restricted MySQL execution, 1,000-row result limits and deterministic ranking logic; passed the final 170-case expected regression baseline across eight suites.

## Claims to avoid

Do not claim production deployment, enterprise adoption, quantified time savings, revenue uplift, 100% SQL-injection prevention, a formal penetration test or a measured ROI. Those outcomes are not established by the reviewed evidence.
