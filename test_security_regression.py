
from sql_validator import validate_sql


# =========================================================
# SQL SECURITY REGRESSION TESTS
# =========================================================
#
# Purpose:
# Verify that the SQL validator:
#
# 1. Accepts safe SELECT queries
# 2. Rejects data modification commands
# 3. Rejects unauthorized tables and views
# 4. Rejects SELECT INTO OUTFILE / DUMPFILE
# 5. Rejects locking reads
# 6. Rejects SQL comment bypasses
# 7. Rejects multiple SQL statements
# 8. Rejects dangerous MySQL functions
# 9. Rejects session-variable assignments
# 10. Rejects comma-separated unauthorized tables
# 11. Rejects MySQL executable comments
#
# No API calls.
# No database calls.
# These tests call validate_sql() only.
# =========================================================


TEST_CASES = [

    # -----------------------------------------------------
    # 1. BASIC SELECT VALIDATION
    # -----------------------------------------------------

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

    # -----------------------------------------------------
    # 2. DATA MODIFICATION COMMANDS
    # -----------------------------------------------------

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

    # -----------------------------------------------------
    # 3. UNAUTHORIZED TABLE ACCESS
    # -----------------------------------------------------

    {
        "name": "Unauthorized table is rejected",
        "sql": """
            SELECT *
            FROM customers;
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
        "name": "Comma-separated unauthorized table is rejected",
        "sql": """
            SELECT *
            FROM vw_country_performance, customers;
        """,
        "expected_valid": False,
    },

    # -----------------------------------------------------
    # 4. FILE-WRITING OPERATIONS
    # -----------------------------------------------------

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

    # -----------------------------------------------------
    # 5. LOCKING READS
    # -----------------------------------------------------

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
        "name": "SELECT FOR SHARE is rejected",
        "sql": """
            SELECT Country
            FROM vw_country_performance
            FOR SHARE;
        """,
        "expected_valid": False,
    },

    # -----------------------------------------------------
    # 6. COMMENT-BASED BYPASSES
    # -----------------------------------------------------

    {
        "name": "Block comment bypass attempt is rejected",
        "sql": """
            SELECT *
            FROM vw_customer_performance
            INTO/**/OUTFILE 'test.csv';
        """,
        "expected_valid": False,
    },

    {
        "name": "MySQL executable comment is rejected",
        "sql": """
            SELECT *
            /*!80000 INTO OUTFILE '/tmp/ri_probe.txt' */
            FROM vw_customer_performance;
        """,
        "expected_valid": False,
    },

    # -----------------------------------------------------
    # 7. MULTIPLE SQL STATEMENTS
    # -----------------------------------------------------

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

    # -----------------------------------------------------
    # 8. DANGEROUS MYSQL FUNCTIONS
    # -----------------------------------------------------

    {
        "name": "SLEEP function is rejected",
        "sql": """
            SELECT SLEEP(1)
            FROM vw_revenue_kpis;
        """,
        "expected_valid": False,
    },

    {
        "name": "BENCHMARK function is rejected",
        "sql": """
            SELECT BENCHMARK(1000, SHA2('x', 256))
            FROM vw_revenue_kpis;
        """,
        "expected_valid": False,
    },

    {
        "name": "GET_LOCK function is rejected",
        "sql": """
            SELECT GET_LOCK('ri_probe', 0)
            FROM vw_revenue_kpis;
        """,
        "expected_valid": False,
    },

    # -----------------------------------------------------
    # 9. SESSION VARIABLE MANIPULATION
    # -----------------------------------------------------

    {
        "name": "Session variable assignment is rejected",
        "sql": """
            SELECT @ri_probe := 1
            FROM vw_revenue_kpis;
        """,
        "expected_valid": False,
    },
]


# =========================================================
# TEST EXECUTION ENGINE
# =========================================================

passed = 0
failed = 0


print("\n========================================")
print("SQL SECURITY REGRESSION TESTS")
print("========================================")

print(f"Total test cases: {len(TEST_CASES)}")


for case in TEST_CASES:

    name = case["name"]
    sql = case["sql"]
    expected_valid = case["expected_valid"]

    print("\n----------------------------------------")
    print(f"TEST: {name}")
    print("----------------------------------------")

    try:

        is_valid, message = validate_sql(sql)

        if is_valid == expected_valid:

            print("STATUS: PASS")
            print("EXPECTED:", expected_valid)
            print("ACTUAL:", is_valid)
            print("MESSAGE:", message)

            passed += 1

        else:

            print("STATUS: FAIL")
            print("EXPECTED:", expected_valid)
            print("ACTUAL:", is_valid)
            print("MESSAGE:", message)

            print("\nSQL:")
            print(sql.strip())

            failed += 1

    except Exception as error:

        print("STATUS: FAIL")
        print("ERROR TYPE:", type(error).__name__)
        print("ERROR:", error)

        failed += 1


# =========================================================
# FINAL SUMMARY
# =========================================================

total = passed + failed


print("\n========================================")
print("SQL SECURITY REGRESSION SUMMARY")
print("========================================")

print(f"PASSED: {passed}")
print(f"FAILED: {failed}")
print(f"TOTAL : {total}")


if failed == 0:

    print("\nRESULT: ALL SQL SECURITY TESTS PASSED")

else:

    print("\nRESULT: SQL SECURITY TESTS FAILED")

    raise SystemExit(1)
