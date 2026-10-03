from sql_generator import generate_sql


# =========================================================
# LLM GROUNDING / UNSUPPORTED METRIC REGRESSION TESTS
# =========================================================
#
# These tests intentionally use unsupported metrics that are
# NOT part of the deterministic CLV blocker.
#
# Therefore they exercise the OpenAI fallback and verify that
# the model follows the schema-grounding instructions.
#
# Expected behavior:
#     Unsupported request -> REFUSAL
#
# These tests make live OpenAI API calls.
# =========================================================


TEST_CASES = [
    {
        "name": "EBITDA request",
        "question": "What was EBITDA by country in 2020?",
    },
    {
        "name": "Net margin request",
        "question": "What was the net margin by country in 2020?",
    },
    {
        "name": "Customer acquisition cost request",
        "question": "What was the customer acquisition cost by country?",
    },
    {
        "name": "Revenue per customer request",
        "question": "What was the revenue per customer in 2020?",
    },
]


passed = 0
failed = 0


print("\n========================================")
print("LLM GROUNDING REGRESSION TESTS")
print("========================================")


for case in TEST_CASES:

    name = case["name"]
    question = case["question"]

    print(f"\nTEST: {name}")
    print(f"QUESTION: {question}")

    try:

        sql = generate_sql(question)

        # -------------------------------------------------
        # Unsupported request must be refused.
        # -------------------------------------------------

        if isinstance(sql, str) and sql.upper().startswith("REFUSAL:"):

            print("STATUS: PASS")
            print("RESULT:", sql)

            passed += 1

        else:

            print("STATUS: FAIL")
            print("Reason: Expected REFUSAL for unsupported metric.")

            print("\nReturned result:")
            print(sql)

            failed += 1

    except Exception as error:

        print("STATUS: FAIL")
        print(type(error).__name__)
        print(error)

        failed += 1


# =========================================================
# Final Summary
# =========================================================

print("\n========================================")
print("LLM GROUNDING REGRESSION SUMMARY")
print("========================================")

print(f"PASSED: {passed}")
print(f"FAILED: {failed}")
print(f"TOTAL : {passed + failed}")

if failed == 0:

    print("\nRESULT: ALL GROUNDING TESTS PASSED")

else:

    print("\nRESULT: LLM GROUNDING TESTS FAILED")
    raise SystemExit(1)