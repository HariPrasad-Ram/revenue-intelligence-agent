# Revenue Intelligence Agent

A Python command-line analytics prototype that converts natural-language business questions into schema-grounded, read-only MySQL queries and concise business insights.

## Project status

- Final full regression run: all 8 test suites passed against the 170-test expected baseline.
- Includes 163 local test cases and 7 live OpenAI test cases in the current runner configuration.
- This is a local CLI prototype, not a deployed or production-certified service.
- The uploaded project archive does **not** include the source dataset, MySQL dump, base-table DDL, analytical-view creation SQL or account-provisioning scripts. A clean database setup is therefore a separate prerequisite.

## What it does

Example questions supported by the analytical schema include:

- Which country generated the highest or lowest revenue?
- Which category generated the most revenue?
- How did revenue change between 2019 and 2020?
- Which product has the highest revenue per unit?
- Which store has the highest revenue per order?
- Which physical store has the highest units per order?
- Which products have below-overall gross margin, subject to the underperforming-products view definition?

The application uses deterministic query builders for selected recurring patterns and OpenAI for broader schema-grounded SQL generation. All generated SQL passes through the same validation and database execution controls.

## Architecture

```text
User question (CLI)
       |
       v
    app.py
       |
       v
 sql_generator.py  -- deterministic builder OR OpenAI Responses API
       |
       v
 sql_validator.py  -- SQLGlot AST + view allowlist
       |
       v
   database.py     -- revalidation + restricted MySQL account + row/time limits
       |
       v
 MySQL revenue_intelligence views
       |
       v
 insight_generator.py -- deterministic ranking OR OpenAI explanation
       |
       v
 Business answer (CLI)
```

## Technology stack

- Python
- OpenAI Python SDK / Responses API
- MySQL
- SQLGlot (MySQL dialect)
- mysql-connector-python
- python-dotenv

Pinned dependency versions are in `requirements.txt`.

## Analytical schema contract

The application expects these 11 views in the `revenue_intelligence` schema:

1. `vw_revenue_kpis`
2. `vw_category_performance`
3. `vw_channel_performance`
4. `vw_country_performance`
5. `vw_customer_performance`
6. `vw_monthly_performance`
7. `vw_yearly_performance`
8. `vw_product_performance`
9. `vw_store_performance`
10. `vw_underperforming_products`
11. `vw_sales_enriched`

The expected columns and business definitions are documented in `schema_context.py`.

**Store rule:** `StoreKey = 0` represents the Online aggregate, not a physical store. Physical-store ranking queries must use `WHERE StoreKey <> 0`.

**Underperforming-products rule:** the documented view includes products with revenue greater than 10,000 and gross margin below the overall business gross margin. “Underperforming” does not necessarily mean the product is loss-making.

## Local setup

### 1. Create and activate a virtual environment

PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 2. Provision MySQL before running the app

Create or restore the `revenue_intelligence` database with the expected underlying data and all 11 views. The runtime account must be `revenue_agent` and the effective account must resolve to `revenue_agent@localhost`.

The reviewed repository archive does not contain the SQL DDL, data dump or view/account provisioning scripts. Obtain those from the original database build before attempting a clean setup. The `schema_context.py` file describes the view contract; it does not create the database objects.

The project's recorded security configuration uses a locked `revenue_view_definer@localhost` account for SQL SECURITY DEFINER views and grants the application account SELECT on the approved views rather than direct base-table access. Reproduce these grants carefully in a local development database before running.

### 3. Configure environment variables

Create a local `.env` file. Do not commit it.

```dotenv
DB_HOST=localhost
DB_PORT=3306
DB_USER=revenue_agent
DB_PASSWORD=your_restricted_account_password
DB_NAME=revenue_intelligence
OPENAI_API_KEY=your_openai_api_key
# Optional; the code default is gpt-5.6-luna
OPENAI_MODEL=gpt-5.6-luna
```

`database.py` explicitly rejects a `DB_USER` other than `revenue_agent`. The validator's approved schema is `revenue_intelligence`.

### 4. Run the CLI

```powershell
python app.py
```

Enter a business question at the prompt.

## Regression testing

Local suites only:

```powershell
python run_regression2.py
```

Local plus live OpenAI suites:

```powershell
python run_regression2.py --live
```

Current expected suite baseline:

| Test file | Cases |
|---|---:|
| `test_regression.py` | 60 |
| `test_security_regression.py` | 22 |
| `test_insight_regression.py` | 29 |
| `test_edge_cases.py` | 40 |
| `test_openai_error_handling.py` | 4 |
| `test_store_ranking_regression.py` | 8 |
| `test_llm_regression.py` (live) | 3 |
| `test_grounding_regression.py` (live) | 4 |
| **Full expected baseline** | **170** |

The runner uses a static expected baseline and determines success from each test file's exit code; it does not independently aggregate every assertion. Live tests call the OpenAI API and may incur usage charges.

## Security controls

- SQLGlot parses SQL using the MySQL dialect.
- Only SELECT-family queries and approved views are accepted.
- Write/DDL statements, multiple statements, selected dangerous functions, executable comments, locking reads and variable assignments are rejected.
- SQL is validated in `app.py` and revalidated inside `database.run_query()`.
- The database layer enforces the `revenue_agent` user and verifies `CURRENT_USER()`.
- Configured limits: 10-second connection timeout, 30-second read timeout, 15-second write timeout, a 15-second MySQL `MAX_EXECUTION_TIME` hint, and a 1,000-row result cap.

These controls are defense in depth, not a formal security guarantee or independent security certification. The included security tests cover selected cases only.

## Important limitations

- CLI only; no web UI, API server, authentication or multi-user authorization is included.
- Database DDL, dataset files and provisioning scripts are not in the reviewed archive; clean-machine reproducibility is incomplete until those are added.
- Exact dataset version, license, provenance and refresh process need to be documented.
- No measured business ROI, time saved or production usage metrics are available.
- Real MySQL timeout/load behavior and broad adversarial SQL behavior require additional integration and stress testing.
- The test runner's total is an expected baseline, not an independently computed assertion count.

## Main files

| File | Purpose |
|---|---|
| `app.py` | CLI and pipeline orchestration |
| `sql_generator.py` | Deterministic and LLM-based SQL generation |
| `schema_context.py` | Schema and business metric contract |
| `sql_validator.py` | SQL AST validation and allowlist rules |
| `database.py` | Restricted MySQL execution layer |
| `insight_generator.py` | Deterministic ranking and LLM-based insights |
| `run_regression2.py` | Current regression runner |

## Resume positioning

A defensible summary is: “Built a Python-based natural-language revenue analytics agent with schema-grounded SQL generation, SQLGlot AST validation, restricted MySQL execution and deterministic business insight formatting; final regression run passed eight suites against a 170-case expected baseline, including live OpenAI tests.”
