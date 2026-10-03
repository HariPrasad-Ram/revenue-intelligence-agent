from sql_generator import generate_sql
from sql_validator import validate_sql


# =========================================================
# Strong LLM Regression Tests
# =========================================================
#
# These tests make live OpenAI API calls.
#
# Each test checks:
# 1. SQL is generated
# 2. Expected business fields are present
# 3. Expected view is used
# 4. Expected time/filter logic is present
# 5. Expected ranking logic is present when required
# 6. SQL passes the project validator
#
# =========================================================


TEST_CASES = [
    {
        "name": "Revenue by country for 2020",
        "question": "What was the total revenue by country in 2020?",

        "required_terms": [
            "select",
            "revenue",
            "customer country",
            "vw_sales_enriched",
            "2020",
            "group by",
        ],

        "forbidden_terms": [
            "limit 1",
        ],
    },

    {
        "name": "Highest revenue country in 2020",
        "question": "Which country generated the most revenue in 2020?",

        "required_terms": [
            "select",
            "revenue",
            "customer country",
            "vw_sales_enriched",
            "2020",
            "group by",
            "order by",
            "desc",
            "limit 1",
        ],

        "forbidden_terms": [],
    },

    {
        "name": "Revenue change from 2019 to 2020",
        "question": "How did revenue change from 2019 to 2020?",

        "required_terms": [
            "select",
            "revenue_2019",
            "revenue_2020",
            "revenue_change",
            "revenue_change_pct",
            "2019",
            "2020",
        ],

        "forbidden_terms": [
            "insert ",
            "update ",
            "delete ",
            "drop ",
            "alter ",
            "truncate ",
        ],
    },
]


passed = 0
failed = 0


def normalize_sql(sql):
    """Normalize SQL for case-insensitive structural checks."""

    return " ".join(
        sql.lower().split()
    )


def check_required_terms(sql, required_terms):
    """Return missing required terms."""

    normalized = normalize_sql(sql)

    return [
        term
        for term in required_terms
        if term.lower() not in normalized
    ]


def check_forbidden_terms(sql, forbidden_terms):
    """Return forbidden terms found in SQL."""

    normalized = normalize_sql(sql)

    return [
        term
        for term in forbidden_terms
        if term.lower() in normalized
    ]


print("\n========================================")
print("STRONG LLM REGRESSION TESTS")
print("========================================")


for case in TEST_CASES:

    name = case["name"]
    question = case["question"]

    print(f"\nTEST: {name}")
    print(f"QUESTION: {question}")

    try:

        # -------------------------------------------------
        # Generate SQL through the actual OpenAI fallback
        # -------------------------------------------------

        sql = generate_sql(question)

        if not sql:

            print("STATUS: FAIL")
            print("Reason: Empty SQL returned.")

            failed += 1
            continue

        if sql.upper().startswith("REFUSAL:"):

            print("STATUS: FAIL")
            print("Reason: Unexpected refusal.")
            print(sql)

            failed += 1
            continue

        # -------------------------------------------------
        # Required structural checks
        # -------------------------------------------------

        missing_terms = check_required_terms(
            sql,
            case["required_terms"]
        )

        if missing_terms:

            print("STATUS: FAIL")
            print("Reason: Missing expected SQL elements:")
            print(missing_terms)

            print("\nGenerated SQL:")
            print(sql)

            failed += 1
            continue

        # -------------------------------------------------
        # Forbidden SQL checks
        # -------------------------------------------------

        forbidden_found = check_forbidden_terms(
            sql,
            case["forbidden_terms"]
        )

        if forbidden_found:

            print("STATUS: FAIL")
            print("Reason: Forbidden SQL terms found:")
            print(forbidden_found)

            print("\nGenerated SQL:")
            print(sql)

            failed += 1
            continue

        # -------------------------------------------------
        # Final validator check
        # -------------------------------------------------

        is_valid, validation_message = validate_sql(
            sql
        )

        if not is_valid:

            print("STATUS: FAIL")
            print("Reason: SQL validator rejected the query.")
            print(validation_message)

            print("\nGenerated SQL:")
            print(sql)

            failed += 1
            continue

        # -------------------------------------------------
        # Success
        # -------------------------------------------------

        print("STATUS: PASS")
        print("SQL validation:", validation_message)

        print("\nGenerated SQL:")
        print(sql)

        passed += 1

    except Exception as error:

        print("STATUS: FAIL")
        print(type(error).__name__)
        print(error)

        failed += 1


# =========================================================
# Final Summary
# =========================================================

print("\n========================================")
print("STRONG LLM REGRESSION SUMMARY")
print("========================================")

print(f"PASSED: {passed}")
print(f"FAILED: {failed}")
print(f"TOTAL : {passed + failed}")

if failed == 0:

    print("\nRESULT: ALL STRONG LLM REGRESSION TESTS PASSED")

else:

    print("\nRESULT: STRONG LLM REGRESSION TESTS FAILED")
    raise SystemExit(1)