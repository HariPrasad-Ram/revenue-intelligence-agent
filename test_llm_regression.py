
from sql_generator import generate_sql
from sql_validator import validate_sql


# =========================================================
# STRONG LLM REGRESSION TESTS
# =========================================================
#
# These tests make live OpenAI API calls.
#
# Each test checks:
# 1. SQL is generated
# 2. Required business fields are present
# 3. Approved database views are used
# 4. Time and filter logic is present
# 5. Ranking logic is present when required
# 6. SQL passes the project validator
#
# Revenue comparison supports two valid approaches:
# 1. Conditional aggregation using Revenue_2019 / Revenue_2020
# 2. Window function using LAG(Revenue)
#
# No database execution is performed by this test file.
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
            "revenue_change",
            "revenue_change_pct",
            "vw_yearly_performance",
            "2019",
            "2020",
        ],

        # At least one complete calculation approach
        # must be present.
        "required_logic_alternatives": [
            {
                "name": "Conditional aggregation",
                "terms": [
                    "revenue_2019",
                    "revenue_2020",
                ],
            },
            {
                "name": "LAG window function",
                "terms": [
                    "lag(revenue) over (order by sales_year)",
                    "revenue - lag(revenue) over (order by sales_year)",
                    "nullif(lag(revenue) over (order by sales_year), 0)",
                ],
            },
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


# =========================================================
# TEST COUNTERS
# =========================================================

passed = 0
failed = 0


# =========================================================
# NORMALIZATION HELPERS
# =========================================================

def normalize_sql(sql):
    """
    Normalize SQL whitespace and case for comparisons.
    """

    return " ".join(sql.lower().split())


def check_required_terms(sql, required_terms):
    """
    Return required terms missing from generated SQL.
    """

    normalized = normalize_sql(sql)

    return [
        term
        for term in required_terms
        if term.lower() not in normalized
    ]


def check_forbidden_terms(sql, forbidden_terms):
    """
    Return forbidden terms found in generated SQL.
    """

    normalized = normalize_sql(sql)

    return [
        term
        for term in forbidden_terms
        if term.lower() in normalized
    ]


def check_required_logic_alternatives(sql, alternatives):
    """
    Accept the SQL if at least one complete calculation
    approach is present.

    Returns:
        (True, matched_approach)
        (False, None)
    """

    normalized = normalize_sql(sql)

    for alternative in alternatives:

        required_terms = alternative["terms"]

        if all(
            term.lower() in normalized
            for term in required_terms
        ):
            return True, alternative["name"]

    return False, None


# =========================================================
# TEST EXECUTION
# =========================================================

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
        # 1. Generate SQL through OpenAI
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
        # 2. Check required SQL elements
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
        # 3. Check alternative business calculation logic
        # -------------------------------------------------

        logic_alternatives = case.get(
            "required_logic_alternatives"
        )

        if logic_alternatives:

            logic_valid, matched_approach = (
                check_required_logic_alternatives(
                    sql,
                    logic_alternatives
                )
            )

            if not logic_valid:

                print("STATUS: FAIL")
                print(
                    "Reason: No recognized revenue comparison "
                    "calculation was found."
                )

                print(
                    "Accepted approaches:",
                    [
                        alternative["name"]
                        for alternative in logic_alternatives
                    ]
                )

                print("\nGenerated SQL:")
                print(sql)

                failed += 1
                continue

            print(
                "Calculation approach:",
                matched_approach
            )

        # -------------------------------------------------
        # 4. Check forbidden SQL elements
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
        # 5. Validate SQL security
        # -------------------------------------------------

        is_valid, validation_message = validate_sql(sql)

        if not is_valid:

            print("STATUS: FAIL")
            print("Reason: SQL validator rejected the query.")
            print("Validation message:", validation_message)

            print("\nGenerated SQL:")
            print(sql)

            failed += 1
            continue

        # -------------------------------------------------
        # 6. Success
        # -------------------------------------------------

        print("STATUS: PASS")
        print("SQL validation:", validation_message)

        print("\nGenerated SQL:")
        print(sql)

        passed += 1

    except Exception as error:

        print("STATUS: FAIL")
        print("ERROR TYPE:", type(error).__name__)
        print("ERROR:", error)

        failed += 1


# =========================================================
# FINAL SUMMARY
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
