import re

from sql_generator import (
    build_revenue_per_unit_ranking_query,
    build_units_per_order_ranking_query,
    build_revenue_per_order_ranking_query,
)

from insight_generator import (
    generate_deterministic_ranking_insight,
)


# =========================================================
# EDGE-CASE REGRESSION TEST HELPERS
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
    if not sql:
        return ""

    return re.sub(
        r"\s+",
        " ",
        sql.strip().lower()
    )


# =========================================================
# 1. LOWEST REVENUE PER UNIT
# =========================================================

print("\n========================================")
print("1. LOWEST REVENUE PER UNIT")
print("========================================")

rpu_lowest = build_revenue_per_unit_ranking_query(
    "Which product has the lowest revenue per unit?"
)

rpu_lowest_normalized = normalize_sql(rpu_lowest)

check(
    "Lowest Revenue/Unit query is generated",
    bool(rpu_lowest)
)

check(
    "Lowest Revenue/Unit uses ASC",
    "order by revenue_per_unit asc" in rpu_lowest_normalized
)

check(
    "Lowest Revenue/Unit uses product view",
    "from vw_product_performance" in rpu_lowest_normalized
)

check(
    "Lowest Revenue/Unit defaults to LIMIT 1",
    "limit 1" in rpu_lowest_normalized
)


# =========================================================
# 2. TOP / BOTTOM N REVENUE PER UNIT
# =========================================================

print("\n========================================")
print("2. TOP / BOTTOM N REVENUE PER UNIT")
print("========================================")

rpu_top5 = build_revenue_per_unit_ranking_query(
    "Show the top 5 products by revenue per unit."
)

rpu_top5_normalized = normalize_sql(rpu_top5)

check(
    "Top 5 Revenue/Unit query is generated",
    bool(rpu_top5)
)

check(
    "Top 5 Revenue/Unit uses DESC",
    "order by revenue_per_unit desc" in rpu_top5_normalized
)

check(
    "Top 5 Revenue/Unit uses LIMIT 5",
    "limit 5" in rpu_top5_normalized
)

rpu_bottom5_category = build_revenue_per_unit_ranking_query(
    "Show the bottom 5 categories by revenue per unit."
)

rpu_bottom5_category_normalized = normalize_sql(
    rpu_bottom5_category
)

check(
    "Bottom 5 Revenue/Unit category query is generated",
    bool(rpu_bottom5_category)
)

check(
    "Bottom 5 Revenue/Unit category uses ASC",
    "order by revenue_per_unit asc"
    in rpu_bottom5_category_normalized
)

check(
    "Bottom 5 Revenue/Unit category uses LIMIT 5",
    "limit 5" in rpu_bottom5_category_normalized
)

check(
    "Bottom 5 Revenue/Unit uses category view",
    "from vw_category_performance"
    in rpu_bottom5_category_normalized
)


# =========================================================
# 3. ALTERNATE REVENUE PER UNIT PHRASINGS
# =========================================================

print("\n========================================")
print("3. ALTERNATE REVENUE PER UNIT PHRASINGS")
print("========================================")

rpu_each_unit = build_revenue_per_unit_ranking_query(
    "Which product has the highest revenue for each unit sold?"
)

check(
    "Recognizes 'revenue for each unit sold'",
    bool(rpu_each_unit)
)

rpu_generated = build_revenue_per_unit_ranking_query(
    "Which country has the lowest revenue generated per unit?"
)

check(
    "Recognizes 'revenue generated per unit'",
    bool(rpu_generated)
)


# =========================================================
# 4. LOWEST UNITS PER ORDER
# =========================================================

print("\n========================================")
print("4. LOWEST UNITS PER ORDER")
print("========================================")

upo_lowest_customer = build_units_per_order_ranking_query(
    "Which customer has the lowest units per order?"
)

upo_lowest_customer_normalized = normalize_sql(
    upo_lowest_customer
)

check(
    "Lowest Units/Order customer query is generated",
    bool(upo_lowest_customer)
)

check(
    "Lowest Units/Order uses ASC",
    "order by units_per_order asc"
    in upo_lowest_customer_normalized
)

check(
    "Lowest Units/Order uses customer view",
    "from vw_customer_performance"
    in upo_lowest_customer_normalized
)


# =========================================================
# 5. TOP / BOTTOM N UNITS PER ORDER + ALTERNATE PHRASING
# =========================================================

print("\n========================================")
print("5. TOP / BOTTOM N UNITS PER ORDER")
print("========================================")

upo_bottom5_store = build_units_per_order_ranking_query(
    "Show the bottom 5 stores by units per order."
)

upo_bottom5_store_normalized = normalize_sql(
    upo_bottom5_store
)

check(
    "Bottom 5 Units/Order store query is generated",
    bool(upo_bottom5_store)
)

check(
    "Bottom 5 Units/Order uses ASC",
    "order by units_per_order asc"
    in upo_bottom5_store_normalized
)

check(
    "Bottom 5 Units/Order uses LIMIT 5",
    "limit 5" in upo_bottom5_store_normalized
)

check(
    "Bottom 5 Units/Order uses store view",
    "from vw_store_performance"
    in upo_bottom5_store_normalized
)

upo_alternate = build_units_per_order_ranking_query(
    "Which category sells the most units in each order?"
)

check(
    "Recognizes 'units in each order'",
    bool(upo_alternate)
)


# =========================================================
# 6. LOWEST REVENUE PER ORDER
# =========================================================

print("\n========================================")
print("6. LOWEST REVENUE PER ORDER")
print("========================================")

rpo_lowest_product = build_revenue_per_order_ranking_query(
    "Which product has the lowest revenue per order?"
)

rpo_lowest_product_normalized = normalize_sql(
    rpo_lowest_product
)

check(
    "Lowest Revenue/Order product query is generated",
    bool(rpo_lowest_product)
)

check(
    "Lowest Revenue/Order uses ASC",
    "order by revenue_per_order asc"
    in rpo_lowest_product_normalized
)

check(
    "Lowest Revenue/Order uses product view",
    "from vw_product_performance"
    in rpo_lowest_product_normalized
)

rpo_bottom5_store = build_revenue_per_order_ranking_query(
    "Show the bottom 5 stores by revenue per order."
)

rpo_bottom5_store_normalized = normalize_sql(
    rpo_bottom5_store
)

check(
    "Bottom 5 Revenue/Order store query is generated",
    bool(rpo_bottom5_store)
)

check(
    "Bottom 5 Revenue/Order uses ASC",
    "order by revenue_per_order asc"
    in rpo_bottom5_store_normalized
)

check(
    "Bottom 5 Revenue/Order uses LIMIT 5",
    "limit 5" in rpo_bottom5_store_normalized
)


# =========================================================
# 7. MULTI-ROW RANKING INSIGHT
# =========================================================

print("\n========================================")
print("7. MULTI-ROW RANKING INSIGHT")
print("========================================")

product_results = [
    {
        "Product Name": "Product A",
        "Revenue": "3000.00",
    },
    {
        "Product Name": "Product B",
        "Revenue": "2500.00",
    },
    {
        "Product Name": "Product C",
        "Revenue": "2000.00",
    },
]

multi_product_insight = generate_deterministic_ranking_insight(
    "Show the top 3 products by revenue.",
    product_results
)

check(
    "Multi-row ranking insight is generated",
    bool(multi_product_insight)
)

check(
    "Multi-row ranking preserves SQL order",
    (
        multi_product_insight.find("Product A")
        < multi_product_insight.find("Product B")
        < multi_product_insight.find("Product C")
    )
)

check(
    "Multi-row ranking uses plural 'are'",
    "are:" in multi_product_insight.lower()
)


# =========================================================
# 8. COUNTRY PLURALIZATION EDGE CASE
# =========================================================

print("\n========================================")
print("8. COUNTRY PLURALIZATION EDGE CASE")
print("========================================")

country_results = [
    {
        "Country": "United States",
        "Revenue": "5000.00",
    },
    {
        "Country": "Canada",
        "Revenue": "4000.00",
    },
]

country_insight = generate_deterministic_ranking_insight(
    "Show the top 2 countries by revenue.",
    country_results
)

check(
    "Country multi-row insight is generated",
    bool(country_insight)
)

check(
    "Country pluralization is natural",
    "top 2 countries by revenue are:"
    in country_insight.lower()
)


# =========================================================
# 9. TIE HANDLING
# =========================================================

print("\n========================================")
print("9. TIE HANDLING")
print("========================================")

tie_results = [
    {
        "Product Name": "Product A",
        "Revenue": "1000.00",
    },
    {
        "Product Name": "Product B",
        "Revenue": "1000.00",
    },
]

tie_insight = generate_deterministic_ranking_insight(
    "Show the top 2 products by revenue.",
    tie_results
)

check(
    "Tie ranking insight is generated",
    bool(tie_insight)
)

check(
    "Tie is explicitly reported",
    "have the same revenue" in tie_insight.lower()
)


# =========================================================
# 10. SINGLE-RESULT GRAMMAR
# =========================================================

print("\n========================================")
print("10. SINGLE-RESULT GRAMMAR")
print("========================================")

single_country_results = [
    {
        "Country": "United States",
        "Revenue": "5268961.03",
    }
]

highest_single = generate_deterministic_ranking_insight(
    "Which country has the highest revenue?",
    single_country_results
)

check(
    "Highest single-result insight is generated",
    bool(highest_single)
)

check(
    "Highest single-result uses 'is'",
    "top 1 country by revenue is:" in highest_single.lower()
)

lowest_single = generate_deterministic_ranking_insight(
    "Which country has the lowest revenue?",
    single_country_results
)

check(
    "Lowest single-result insight is generated",
    bool(lowest_single)
)

check(
    "Lowest single-result uses 'is'",
    "bottom 1 country by revenue is:" in lowest_single.lower()
)


# =========================================================
# 11. EMPTY / NON-RANKING INPUTS
# =========================================================

print("\n========================================")
print("11. EMPTY / NON-RANKING INPUTS")
print("========================================")

check(
    "Empty ranking results return None",
    generate_deterministic_ranking_insight(
        "Which country has the highest revenue?",
        []
    ) is None
)

check(
    "Non-ranking question returns None",
    generate_deterministic_ranking_insight(
        "What is total revenue?",
        single_country_results
    ) is None
)


# =========================================================
# FINAL SUMMARY
# =========================================================

print("\n========================================")
print("EDGE-CASE REGRESSION SUMMARY")
print("========================================")

print(f"PASSED: {passed}")
print(f"FAILED: {failed}")
print(f"TOTAL : {passed + failed}")

if failed == 0:
    print("\nRESULT: ALL EDGE-CASE TESTS PASSED")
else:
    print("\nRESULT: EDGE-CASE TESTS FAILED")
    raise SystemExit(1)
