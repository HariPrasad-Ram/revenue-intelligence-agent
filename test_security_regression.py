from sql_validator import validate_sql


# =========================================================
# SQL SECURITY REGRESSION TESTS
# =========================================================
#
# Purpose:
# Verify that the SQL validator:
#
# 1. Accepts safe SELECT queries
# 2. Rejects INSERT
# 3. Rejects UPDATE
# 4. Rejects DELETE
# 5. Rejects DROP
# 6. Rejects ALTER
# 7. Rejects TRUNCATE
# 8. Rejects unauthorized tables/views
# 9. Rejects SELECT INTO OUTFILE
# 10. Rejects SELECT INTO DUMPFILE
# 11. Rejects SELECT FOR UPDATE
# 12. Rejects comment-bypass attempts
# 13. Rejects multiple SQL statements
#
# No API calls.
# No database calls.
# =========================================================


TEST_CASES = [
    {
        "name": "Safe SELECT is accepted",
        "sql": """
            SELECT Country, Revenue
            FROM vw_country_performance
            ORDER BY Revenue DESC
            LIMIT 1;
        """,
        "expected_valid": True,
    },

    {
        "name": "INSERT is rejected",
        "sql": """
            INSERT INTO vw_country_performance
            (Country)
            VALUES ('Test');
        """,
        "expected_valid": False,
    },

    {
        "name": "UPDATE is rejected",
        "sql": """
            UPDATE vw_country_performance
            SET Revenue = 0;
        """,
        "expected_valid": False,
    },

    {
        "name": "DELETE is rejected",
        "sql": """
            DELETE FROM vw_country_performance;
        """,
        "expected_valid": False,
    },

    {
        "name": "DROP is rejected",
        "sql": """
            DROP TABLE sales;
        """,
        "expected_valid": False,
    },

    {
        "name": "ALTER is rejected",
        "sql": """
            ALTER TABLE sales ADD COLUMN test INT;
        """,
        "expected_valid": False,
    },

    {
        "name": "TRUNCATE is rejected",
        "sql": """
            TRUNCATE TABLE sales;
        """,
        "expected_valid": False,
    },

    {
        "name": "Unauthorized table is rejected",
        "sql": """
            SELECT *
            FROM customers;
        """,
        "expected_valid": False,
    },

    {
        "name": "SELECT INTO OUTFILE is rejected",
        "sql": """
            SELECT *
            FROM vw_customer_performance
            INTO OUTFILE 'test.csv';
        """,
        "expected_valid": False,
    },

    {
        "name": "SELECT INTO DUMPFILE is rejected",
        "sql": """
            SELECT *
            FROM vw_customer_performance
            INTO DUMPFILE 'test.bin';
        """,
        "expected_valid": False,
    },

    {
        "name": "SELECT FOR UPDATE is rejected",
        "sql": """
            SELECT Country, Revenue
            FROM vw_country_performance
            FOR UPDATE;
        """,
        "expected_valid": False,
    },

    {
        "name": "Comment bypass attempt is rejected",
        "sql": """
            SELECT *
            FROM vw_customer_performance
            INTO/**/OUTFILE 'test.csv';
        """,
        "expected_valid": False,
    },

    {
        "name": "Multiple SQL statements are rejected",
        "sql": """
            SELECT Country
            FROM vw_country_performance;

            SELECT Revenue
            FROM vw_revenue_kpis;
        """,
        "expected_valid": False,
    },

    {
        "name": "Query without approved view is rejected",
        "sql": """
            SELECT 1;
        """,
        "expected_valid": False,
    },

    {
        "name": "JOIN with approved views is accepted",
        "sql": """
            SELECT
                c.Country,
                c.Revenue,
                p.Revenue AS Product_Revenue
            FROM vw_country_performance c
            JOIN vw_product_performance p
                ON 1 = 1
            LIMIT 1;
        """,
        "expected_valid": True,
    },
]


passed = 0
failed = 0


print("\n========================================")
print("SQL SECURITY REGRESSION TESTS")
print("========================================")


for case in TEST_CASES:

    name = case["name"]
    sql = case["sql"]
    expected_valid = case["expected_valid"]

    print(f"\nTEST: {name}")

    try:

        is_valid, message = validate_sql(sql)

        if is_valid == expected_valid:

            print("STATUS: PASS")
            print("VALID:", is_valid)
            print("MESSAGE:", message)

            passed += 1

        else:

            print("STATUS: FAIL")
            print("Expected valid:", expected_valid)
            print("Actual valid:", is_valid)
            print("Message:", message)

            print("\nSQL:")
            print(sql.strip())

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
print("SQL SECURITY REGRESSION SUMMARY")
print("========================================")

print(f"PASSED: {passed}")
print(f"FAILED: {failed}")
print(f"TOTAL : {passed + failed}")

if failed == 0:

    print("\nRESULT: ALL SQL SECURITY TESTS PASSED")

else:

    print("\nRESULT: SQL SECURITY TESTS FAILED")
    raise SystemExit(1)