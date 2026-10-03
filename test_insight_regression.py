from insight_generator import (
    sanitize_insight,
    extract_ranking_intent,
    generate_deterministic_ranking_insight,
)


# =========================================================
# BUSINESS INSIGHT REGRESSION TESTS
# =========================================================
#
# No OpenAI API calls.
# No database calls.
#
# Tests:
# 1. Ranking intent extraction
# 2. Highest ranking formatting
# 3. Lowest ranking formatting
# 4. Revenue per Unit formatting
# 5. Revenue per Order formatting
# 6. Units per Order formatting
# 7. Gross-margin language sanitization
#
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


print("\n========================================")
print("BUSINESS INSIGHT REGRESSION TESTS")
print("========================================")


# =========================================================
# 1. Ranking Intent Tests
# =========================================================

print("\n----------------------------------------")
print("1. RANKING INTENT")
print("----------------------------------------")


highest = extract_ranking_intent(
    "Which country has the highest revenue?"
)

check(
    "Highest direction detected",
    highest["direction"] == "highest"
)

check(
    "Revenue metric detected",
    highest["metric"]["column"] == "Revenue"
)


lowest = extract_ranking_intent(
    "Which country has the lowest profit?"
)

check(
    "Lowest direction detected",
    lowest["direction"] == "lowest"
)

check(
    "Profit metric detected",
    lowest["metric"]["column"] == "Profit"
)


top_five = extract_ranking_intent(
    "Show the top 5 countries by revenue."
)

check(
    "Top 5 count detected",
    top_five["count"] == 5
)


# =========================================================
# 2. Highest Revenue Ranking
# =========================================================

print("\n----------------------------------------")
print("2. HIGHEST REVENUE")
print("----------------------------------------")


highest_results = [
    {
        "Country": "United States",
        "Revenue": "5268961.03",
    }
]


highest_insight = generate_deterministic_ranking_insight(
    "Which country has the highest revenue?",
    highest_results
)


check(
    "Highest revenue insight generated",
    bool(highest_insight)
)

check(
    "Highest result contains entity",
    "United States" in highest_insight
)

check(
    "Highest result contains revenue",
    "$5,268,961.03" in highest_insight
)

check(
    "Highest result uses top wording",
    "top 1 country" in highest_insight.lower()
)


# =========================================================
# 3. Lowest Profit Ranking
# =========================================================

print("\n----------------------------------------")
print("3. LOWEST PROFIT")
print("----------------------------------------")


lowest_results = [
    {
        "Country": "Italy",
        "Profit": "100000.00",
    }
]


lowest_insight = generate_deterministic_ranking_insight(
    "Which country has the lowest profit?",
    lowest_results
)


check(
    "Lowest profit insight generated",
    bool(lowest_insight)
)

check(
    "Lowest result contains entity",
    "Italy" in lowest_insight
)

check(
    "Lowest result contains profit",
    "$100,000.00" in lowest_insight
)

check(
    "Lowest result uses bottom wording",
    "bottom 1 country" in lowest_insight.lower()
)


# =========================================================
# 4. Revenue Per Unit
# =========================================================

print("\n----------------------------------------")
print("4. REVENUE PER UNIT")
print("----------------------------------------")


rpu_results = [
    {
        "Product Name": "Example Product",
        "Revenue_Per_Unit": "3199.99",
    }
]


rpu_insight = generate_deterministic_ranking_insight(
    "Which product has the highest revenue per unit?",
    rpu_results
)


check(
    "Revenue-per-unit insight generated",
    bool(rpu_insight)
)

check(
    "Revenue-per-unit entity preserved",
    "Example Product" in rpu_insight
)

check(
    "Revenue-per-unit value formatted",
    "$3,199.99" in rpu_insight
)

check(
    "Revenue-per-unit label preserved",
    "revenue per unit" in rpu_insight.lower()
)


# =========================================================
# 5. Revenue Per Order
# =========================================================

print("\n----------------------------------------")
print("5. REVENUE PER ORDER")
print("----------------------------------------")


rpo_results = [
    {
        "Country": "Germany",
        "Revenue_Per_Order": "1250.50",
    }
]


rpo_insight = generate_deterministic_ranking_insight(
    "Which country has the highest revenue per order?",
    rpo_results
)


check(
    "Revenue-per-order insight generated",
    bool(rpo_insight)
)

check(
    "Revenue-per-order entity preserved",
    "Germany" in rpo_insight
)

check(
    "Revenue-per-order value formatted",
    "$1,250.50" in rpo_insight
)

check(
    "Revenue-per-order label preserved",
    "revenue per order" in rpo_insight.lower()
)


# =========================================================
# 6. Units Per Order
# =========================================================

print("\n----------------------------------------")
print("6. UNITS PER ORDER")
print("----------------------------------------")


upo_results = [
    {
        "Country": "Canada",
        "Units_Per_Order": "4.75",
    }
]


upo_insight = generate_deterministic_ranking_insight(
    "Which country has the highest units per order?",
    upo_results
)


check(
    "Units-per-order insight generated",
    bool(upo_insight)
)

check(
    "Units-per-order entity preserved",
    "Canada" in upo_insight
)

check(
    "Units-per-order value formatted",
    "4.75" in upo_insight
)

check(
    "Units-per-order label preserved",
    "units per order" in upo_insight.lower()
)


# =========================================================
# 7. Gross Margin Sanitization
# =========================================================

print("\n----------------------------------------")
print("7. GROSS MARGIN SANITIZATION")
print("----------------------------------------")


bad_sentence_1 = (
    "Gross margin was 58.58% of revenue retained as profit."
)

cleaned_1 = sanitize_insight(
    bad_sentence_1
)

check(
    "Removes incorrect gross-margin wording",
    "retained as profit" not in cleaned_1.lower()
)

check(
    "Preserves gross-margin percentage",
    "58.58%" in cleaned_1
)


bad_sentence_2 = (
    "Gross margin means money retained as profit."
)

cleaned_2 = sanitize_insight(
    bad_sentence_2
)

check(
    "Removes money-retained definition",
    "money retained as profit" not in cleaned_2.lower()
)

check(
    "Replaces with percentage wording",
    "percentage measure" in cleaned_2.lower()
)


# =========================================================
# Final Summary
# =========================================================

print("\n========================================")
print("BUSINESS INSIGHT REGRESSION SUMMARY")
print("========================================")

print(f"PASSED: {passed}")
print(f"FAILED: {failed}")
print(f"TOTAL : {passed + failed}")

if failed == 0:
    print("\nRESULT: ALL BUSINESS INSIGHT TESTS PASSED")

else:
    print("\nRESULT: BUSINESS INSIGHT TESTS FAILED")
    raise SystemExit(1)