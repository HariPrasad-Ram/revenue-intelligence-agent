import re

from sql_generator import (
    contains_unsupported_metric,
    build_underperforming_product_query,
    extract_year_pair,
    build_revenue_driver_query,
    build_revenue_per_unit_ranking_query,
    build_units_per_order_ranking_query,
    build_revenue_per_order_ranking_query,
)


# =========================================================
# Regression Test Helpers
# =========================================================

passed = 0
failed = 0


def check(test_name, condition, details=""):
    global passed, failed

    if condition:
        passed += 1
        print(f"[PASS] {test_name}")
    else:
        failed += 1
        print(f"[FAIL] {test_name}")

        if details:
            print(f"       {details}")


def normalize_sql(sql):
    """
    Normalize SQL whitespace so regression tests focus on
    query structure rather than formatting.
    """

    if not sql:
        return ""

    return re.sub(
        r"\s+",
        " ",
        sql.strip().lower()
    )


# =========================================================
# 1. Unsupported Metric Regression
# =========================================================

print("\n========================================")
print("1. UNSUPPORTED METRIC TESTS")
print("========================================")

check(
    "Customer Lifetime Value is rejected",
    contains_unsupported_metric(
        "What is the customer lifetime value?"
    )
)

check(
    "CLV abbreviation is rejected",
    contains_unsupported_metric(
        "Show me CLV for customers."
    )
)

check(
    "Revenue remains supported",
    not contains_unsupported_metric(
        "What is total revenue?"
    )
)


# =========================================================
# 2. Underperforming Product Tests
# =========================================================

print("\n========================================")
print("2. UNDERPERFORMING PRODUCT TESTS")
print("========================================")

underperforming_sql = build_underperforming_product_query(
    "Which products are underperforming?"
)

normalized = normalize_sql(underperforming_sql)

check(
    "Underperforming product query is generated",
    bool(underperforming_sql)
)

check(
    "Uses verified underperforming-products view",
    "from vw_underperforming_products" in normalized
)

check(
    "Includes Product Name",
    "`product name`" in normalized
)

check(
    "Includes Gross Margin",
    "gross_margin_pct" in normalized
)

check(
    "Includes Margin Gap",
    "margin_gap_pct" in normalized
)


# =========================================================
# 3. Year Pair Extraction Tests
# =========================================================

print("\n========================================")
print("3. YEAR EXTRACTION TESTS")
print("========================================")

check(
    "Extracts 2019 and 2020",
    extract_year_pair(
        "Why did revenue decline from 2019 to 2020?"
    ) == (2019, 2020)
)

check(
    "Returns None when two years are unavailable",
    extract_year_pair(
        "What is revenue?"
    ) is None
)


# =========================================================
# 4. Revenue Driver Tests
# =========================================================

print("\n========================================")
print("4. REVENUE DRIVER TESTS")
print("========================================")

driver_sql = build_revenue_driver_query(
    2019,
    2020
)

driver_normalized = normalize_sql(driver_sql)

check(
    "Revenue driver query is generated",
    bool(driver_sql)
)

check(
    "Uses vw_sales_enriched",
    "from vw_sales_enriched" in driver_normalized
)

check(
    "Contains 2019 revenue",
    "revenue_2019" in driver_normalized
)

check(
    "Contains 2020 revenue",
    "revenue_2020" in driver_normalized
)

check(
    "Contains Revenue Change",
    "revenue_change" in driver_normalized
)

check(
    "Contains Country analysis",
    "'country' as dimension" in driver_normalized
)

check(
    "Contains Category analysis",
    "'category' as dimension" in driver_normalized
)


# =========================================================
# 5. Revenue Per Unit Tests
# =========================================================

print("\n========================================")
print("5. REVENUE PER UNIT TESTS")
print("========================================")

revenue_per_unit_questions = [
    "Which product has the highest revenue per unit?",
    "Which category has the highest revenue per unit?",
    "Which country has the highest revenue per unit?",
]

for question in revenue_per_unit_questions:

    sql = build_revenue_per_unit_ranking_query(
        question
    )

    normalized = normalize_sql(sql)

    label = question.replace("?", "")

    check(
        f"Generates SQL: {label}",
        bool(sql),
        "Expected deterministic Revenue-per-Unit SQL."
    )

    check(
        f"Contains Revenue_Per_Unit: {label}",
        "revenue_per_unit" in normalized
    )

    check(
        f"Uses DESC for highest ranking: {label}",
        "order by revenue_per_unit desc" in normalized
    )


# =========================================================
# 6. Revenue Per Unit Dimension Routing
# =========================================================

print("\n========================================")
print("6. REVENUE PER UNIT DIMENSION ROUTING")
print("========================================")

product_rpu_sql = build_revenue_per_unit_ranking_query(
    "Which product has the highest revenue per unit?"
)

category_rpu_sql = build_revenue_per_unit_ranking_query(
    "Which category has the highest revenue per unit?"
)

country_rpu_sql = build_revenue_per_unit_ranking_query(
    "Which country has the highest revenue per unit?"
)

check(
    "Product routes to vw_product_performance",
    "from vw_product_performance"
    in normalize_sql(product_rpu_sql)
)

check(
    "Product uses Product Name",
    "`product name`"
    in normalize_sql(product_rpu_sql)
)

check(
    "Category routes to vw_category_performance",
    "from vw_category_performance"
    in normalize_sql(category_rpu_sql)
)

check(
    "Country routes to vw_country_performance",
    "from vw_country_performance"
    in normalize_sql(country_rpu_sql)
)


# =========================================================
# 7. Units Per Order Tests
# =========================================================

print("\n========================================")
print("7. UNITS PER ORDER TESTS")
print("========================================")

units_per_order_questions = [
    "Which product has the highest units per order?",
    "Which customer has the highest units per order?",
    "Which store has the highest units per order?",
    "Which category has the highest units per order?",
    "Which country has the highest units per order?",
]

for question in units_per_order_questions:

    sql = build_units_per_order_ranking_query(
        question
    )

    normalized = normalize_sql(sql)

    label = question.replace("?", "")

    check(
        f"Generates SQL: {label}",
        bool(sql)
    )

    check(
        f"Contains Units_Per_Order: {label}",
        "units_per_order" in normalized
    )

    check(
        f"Uses DESC ranking: {label}",
        "order by units_per_order desc" in normalized
    )


# =========================================================
# 8. Revenue Per Order Tests
# =========================================================

print("\n========================================")
print("8. REVENUE PER ORDER TESTS")
print("========================================")

revenue_per_order_questions = [
    "Which product has the highest revenue per order?",
    "Which customer has the highest revenue per order?",
    "Which store has the highest revenue per order?",
    "Which category has the highest revenue per order?",
    "Which country has the highest revenue per order?",
]

for question in revenue_per_order_questions:

    sql = build_revenue_per_order_ranking_query(
        question
    )

    normalized = normalize_sql(sql)

    label = question.replace("?", "")

    check(
        f"Generates SQL: {label}",
        bool(sql)
    )

    check(
        f"Contains Revenue_Per_Order: {label}",
        "revenue_per_order" in normalized
    )

    check(
        f"Uses DESC ranking: {label}",
        "order by revenue_per_order desc" in normalized
    )


# =========================================================
# Final Summary
# =========================================================

print("\n========================================")
print("REGRESSION TEST SUMMARY")
print("========================================")

print(f"PASSED: {passed}")
print(f"FAILED: {failed}")
print(f"TOTAL : {passed + failed}")

if failed == 0:
    print("\nRESULT: ALL REGRESSION TESTS PASSED")
else:
    print("\nRESULT: REGRESSION TESTS FAILED")

    raise SystemExit(1)