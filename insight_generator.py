import os
import json
import re

from dotenv import load_dotenv
from openai import OpenAI


# ---------------------------------------------------------
# Load environment variables from .env
# ---------------------------------------------------------
load_dotenv()


# ---------------------------------------------------------
# OpenAI client
# ---------------------------------------------------------
api_key = os.getenv("OPENAI_API_KEY")

if not api_key:
    raise ValueError(
        "OPENAI_API_KEY is not set. Please check your .env file."
    )

client = OpenAI(
    api_key=api_key,
    timeout=90.0,
    max_retries=1
)


# ---------------------------------------------------------
# OpenAI model
# ---------------------------------------------------------
MODEL = os.getenv(
    "OPENAI_MODEL",
    "gpt-5.6-luna"
)

# ---------------------------------------------------------
# Sanitize known metric-language errors
# ---------------------------------------------------------
def sanitize_insight(insight):
    """
    Apply deterministic corrections to known metric-language
    mistakes that should never appear in the final answer.

    In particular, gross margin must remain a percentage
    measure and must never be described as money retained
    as profit.
    """

    if not insight:
        return insight

    cleaned = insight.strip()

    # -----------------------------------------------------
    # Remove incorrect phrase:
    #
    # "gross margin of 58.58% of revenue retained as profit"
    #
    # Correct:
    #
    # "gross margin of 58.58%"
    # -----------------------------------------------------
    cleaned = re.sub(
        r"(\bgross\s+margin\s+(?:of|was|is|at)\s+\d+(?:\.\d+)?%)"
        r"\s+of\s+revenue\s+retained\s+as\s+profit",
        r"\1",
        cleaned,
        flags=re.IGNORECASE
    )

    # -----------------------------------------------------
    # Defensive cleanup for:
    #
    # "58.58% of revenue retained as profit"
    # -----------------------------------------------------
    cleaned = re.sub(
        r"(\b\d+(?:\.\d+)?%)"
        r"\s+of\s+revenue\s+retained\s+as\s+profit",
        r"\1",
        cleaned,
        flags=re.IGNORECASE
    )

    # -----------------------------------------------------
    # Defensive cleanup for:
    #
    # "gross margin means money retained as profit"
    # -----------------------------------------------------
    cleaned = re.sub(
        r"\bgross\s+margin\s+(?:means|is)\s+money\s+retained\s+as\s+profit\b",
        "gross margin is a percentage measure",
        cleaned,
        flags=re.IGNORECASE
    )

    return cleaned.strip()


# ---------------------------------------------------------
# Deterministic ranking-intent extraction
# ---------------------------------------------------------
def extract_ranking_intent(user_question):
    """
    Extract ranking direction, requested count, and metric from
    the user's question so the final explanation preserves the
    user's actual ranking request.
    """
    question = (user_question or "").strip().lower()

    direction = None
    if re.search(r"\b(?:top|highest|most|largest|biggest|greatest)\b", question):
        direction = "highest"
    elif re.search(
        r"\b(?:bottom|lowest|least|smallest|fewest)\b",
        question
    ):
        direction = "lowest"

    count = None
    match = re.search(r"\b(?:top|bottom)\s+(\d+)\b", question)
    if match:
        requested_count = int(match.group(1))
        if 1 <= requested_count <= 100:
            count = requested_count

    metric = None

    # Derived metrics must be recognized before the generic
    # "units" / "quantity" metric so phrasing such as
    # "most units in each order" is not misclassified as
    # total quantity sold.
    revenue_per_unit_pattern = (
        r"\brevenue\s+"
        r"(?:generated\s+)?"
        r"(?:per\s+|for\s+(?:each|every)\s+)"
        r"units?\b"
        r"(?:\s+sold)?"
    )

    revenue_per_order_pattern = (
        r"\brevenue\s+per\s+order\b"
    )

    units_per_order_pattern = (
        r"\bunits?\s+"
        r"(?:"
        r"per\s+order"
        r"|sold\s+per\s+order"
        r"|in\s+(?:each|every)\s+order"
        r"|sold\s+in\s+(?:each|every)\s+order"
        r")\b"
    )

    metric_patterns = [
        (r"\b(?:gross\s+margin(?:\s+percentage)?|margin)\b",
         "Gross_Margin_Pct", "gross margin"),
        (revenue_per_unit_pattern,
         "Revenue_Per_Unit", "revenue per unit"),
        (revenue_per_order_pattern,
         "Revenue_Per_Order", "revenue per order"),
        (units_per_order_pattern,
         "Units_Per_Order", "units per order"),
        (r"\b(?:quantity(?:\s+sold)?|quantities|units(?:\s+sold)?)\b",
         "Quantity_Sold", "quantity sold"),
        (r"\b(?:profit|profits)\b",
         "Profit", "profit"),
        (r"\b(?:revenue|revenues|sales)\b",
         "Revenue", "revenue"),
    ]

    for pattern, column, label in metric_patterns:
        if re.search(pattern, question):
            metric = {"column": column, "label": label}
            break

    return {
        "is_ranking_question": direction is not None,
        "direction": direction,
        "count": count,
        "metric": metric,
    }


# ---------------------------------------------------------
# Deterministic ranking insight formatter
# ---------------------------------------------------------
def generate_deterministic_ranking_insight(user_question, query_results):
    """
    Generate ranking answers directly from the returned row order.

    Ranked SQL results are already ordered by the requested metric.
    Formatting them deterministically prevents the language model
    from accidentally reordering tied or near-tied records.
    """

    ranking = extract_ranking_intent(user_question)

    if not ranking["is_ranking_question"]:
        return None

    if not isinstance(query_results, list) or not query_results:
        return None

    # Identify the requested metric column and display label.
    metric = ranking.get("metric") or {}
    metric_column = metric.get("column")
    metric_label = metric.get("label") or "metric"

    metric_aliases = {
        "Gross_Margin_Pct": ("Gross Margin", "percent"),
        "Quantity_Sold": ("Quantity Sold", "units"),
        "Profit": ("Profit", "currency"),
        "Revenue": ("Revenue", "currency"),
        "Orders": ("Orders", "integer"),
        "Revenue_Per_Order": ("Revenue Per Order", "currency"),
        "Revenue_Per_Unit": ("Revenue Per Unit", "currency"),
        "Units_Per_Order": ("Units Per Order", "decimal"),
    }

    # Derived metrics require explicit wording detection because
    # the basic ranking parser intentionally handles raw metrics.
    lowered_question = user_question.lower()

    revenue_per_unit_pattern = (
        r"\brevenue\s+"
        r"(?:generated\s+)?"
        r"(?:per\s+|for\s+(?:each|every)\s+)"
        r"units?\b"
        r"(?:\s+sold)?"
    )

    units_per_order_pattern = (
        r"\bunits?\s+"
        r"(?:"
        r"per\s+order"
        r"|sold\s+per\s+order"
        r"|in\s+(?:each|every)\s+order"
        r"|sold\s+in\s+(?:each|every)\s+order"
        r")\b"
    )

    if re.search(
        revenue_per_unit_pattern,
        lowered_question
    ):
        metric_column = "Revenue_Per_Unit"
        metric_label = "revenue per unit"
    elif re.search(
        r"\brevenue\s+per\s+order\b",
        lowered_question
    ):
        metric_column = "Revenue_Per_Order"
        metric_label = "revenue per order"
    elif re.search(
        units_per_order_pattern,
        lowered_question
    ):
        metric_column = "Units_Per_Order"
        metric_label = "units per order"
    elif re.search(
        r"\b(?:number\s+of\s+)?orders?\b",
        lowered_question
    ):
        metric_column = "Orders"
        metric_label = "orders"

    # Find the column that represents the entity being ranked.
    preferred_entity_columns = [
        "Product Name",
        "Customer Name",
        "Category",
        "Country",
        "Channel",
        "Store",
        "StoreKey",
        "Subcategory",
        "Brand",
        "Segment",
    ]

    first_row = query_results[0]
    entity_column = None
    for column in preferred_entity_columns:
        if column in first_row:
            entity_column = column
            break

    if entity_column is None:
        # Fall back to the first non-metric column.
        metric_like = {
            metric_column,
            "Revenue",
            "Quantity_Sold",
            "Profit",
            "Gross_Margin_Pct",
            "Margin_Gap_Pct",
            "CustomerKey",
            "ProductKey",
        }
        for column in first_row.keys():
            if column not in metric_like:
                entity_column = column
                break

    if entity_column is None or metric_column is None:
        return None

    # Require the requested metric to actually exist in the returned rows.
    if metric_column not in first_row:
        # Be tolerant of capitalization differences in SQL aliases.
        matching_column = next(
            (c for c in first_row.keys()
             if str(c).lower() == str(metric_column).lower()),
            None
        )
        if matching_column:
            metric_column = matching_column
        else:
            return None

    title_direction = "top" if ranking["direction"] == "highest" else "bottom"
    count = ranking.get("count") or len(query_results)

    # StoreKey identifies the store record, but it is not a
    # business-friendly entity label. When the user asks about a
    # store, present it as a physical store and include its location.
    is_physical_store_ranking = (
        entity_column == "StoreKey"
        and re.search(r"\bstores?\b", lowered_question) is not None
    )

    # Use natural English pluralization for entity labels.
    # Keep singular wording for one result so existing ranking grammar
    # remains unchanged.
    entity_label = (
        "physical store"
        if is_physical_store_ranking
        else entity_column.lower()
    )
    if count == 1:
        entity_label_display = entity_label
        verb = "is"
    else:
        plural_map = {
            "country": "countries",
            "category": "categories",
            "product name": "product names",
            "customer name": "customer names",
            "store": "stores",
            "physical store": "physical stores",
            "channel": "channels",
            "storekey": "storekeys",
            "subcategory": "subcategories",
            "brand": "brands",
            "segment": "segments",
        }
        entity_label_display = plural_map.get(
            entity_label,
            entity_label + "s"
        )
        verb = "are"

    # Include all returned rows in their exact SQL order.
    # Preserve the existing ranking wording so regression tests
    # continue to verify the requested top/bottom count.
    lines = [
        f"The {title_direction} {count} {entity_label_display} "
        f"by {metric_label} {verb}:"
    ]

    def to_float(value):
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    def format_metric(value):
        numeric = to_float(value)
        metric_type = metric_aliases.get(metric_column, (None, "text"))[1]

        if numeric is None:
            return str(value)

        if metric_type == "currency":
            return f"${numeric:,.2f}"
        if metric_type == "percent":
            return f"{numeric:,.2f}%"
        if metric_type == "integer":
            return f"{int(round(numeric)):,}"
        if metric_type == "decimal":
            return f"{numeric:,.2f}"
        return f"{numeric:,.2f}"

    for row in query_results:
        entity = row.get(entity_column)

        if is_physical_store_ranking:
            # StoreKey 0 is the Online aggregate, not a physical store.
            # Do not mislabel it as a physical location if it slips
            # through from an unfiltered or older query.
            try:
                is_online_aggregate = int(entity) == 0
            except (TypeError, ValueError, OverflowError):
                is_online_aggregate = str(entity).strip() in {"0", "0.0"}

            if is_online_aggregate:
                return (
                    "The query returned the Online aggregate "
                    "(StoreKey = 0), not a physical store."
                )

            location_parts = []
            for column in ("Store State", "Store Country"):
                value = row.get(column)
                if value is not None and str(value).strip():
                    location_parts.append(str(value).strip())

            location = ", ".join(location_parts)
            entity = (
                f"Store #{entity} ({location})"
                if location
                else f"Store #{entity}"
            )

        metric_value = row.get(metric_column)
        formatted_value = format_metric(metric_value)

        unit_suffix = ""
        metric_type = metric_aliases.get(metric_column, (None, "text"))[1]
        if metric_type == "currency" and "per " in metric_label:
            unit_suffix = ""
        elif metric_type == "percent":
            unit_suffix = ""
        elif metric_type == "integer":
            unit_suffix = ""
        elif metric_type == "decimal":
            unit_suffix = ""

        lines.append(
            f"- **{entity}**: {formatted_value} {metric_label}"
            + unit_suffix
        )

    # Explicitly report ties without changing the returned order.
    numeric_values = []
    for row in query_results:
        numeric = to_float(row.get(metric_column))
        if numeric is not None:
            numeric_values.append(numeric)

    if len(numeric_values) >= 2 and all(
        abs(value - numeric_values[0]) < 1e-9
        for value in numeric_values[1:]
    ):
        tie_entity_label = entity_label
        tie_plural_map = {
            "country": "countries",
            "category": "categories",
            "product name": "product names",
            "customer name": "customer names",
            "store": "stores",
            "physical store": "physical stores",
            "channel": "channels",
            "storekey": "storekeys",
            "subcategory": "subcategories",
            "brand": "brands",
            "segment": "segments",
        }
        tie_entity_display = tie_plural_map.get(
            tie_entity_label,
            tie_entity_label + "s"
        )

        lines.append(
            f"All {len(query_results)} returned {tie_entity_display} "
            f"have the same {metric_label} of "
            f"{format_metric(query_results[0].get(metric_column))}."
        )

    return "\n".join(lines).strip()


# ---------------------------------------------------------
# Generate business insight
# ---------------------------------------------------------
def generate_insight(user_question, query_results):
    """
    Convert database query results into a clear,
    accurate, business-friendly answer.

    The function expects query_results to contain dictionaries
    with explicit column names and values.
    """

    # ---------------------------------------------------------
    # Deterministic ranking output
    # ---------------------------------------------------------
    # Ranked SQL results must be presented in the exact order
    # returned by the database. Do this before calling the language model
    # so the language model cannot accidentally reorder rows.
    deterministic_ranking = generate_deterministic_ranking_insight(
        user_question,
        query_results
    )

    if deterministic_ranking:
        return sanitize_insight(deterministic_ranking)

    results_text = json.dumps(
        query_results,
        default=str,
        indent=2
    )


    # ---------------------------------------------------------
    # OpenAI prompt
    # ---------------------------------------------------------
    prompt = f"""
You are a Revenue Intelligence business analyst.

Your job is to explain database results to a business user
in simple, accurate, concise, and professional language.


USER QUESTION:

{user_question}


DATABASE RESULTS:

{results_text}


==================================================
DETERMINISTIC RANKING INTENT
==================================================

The application extracted this ranking intent from USER QUESTION:

{json.dumps(extract_ranking_intent(user_question), indent=2)}

When is_ranking_question is true:
- Preserve the extracted direction exactly.
- "highest" means highest / top results.
- "lowest" means lowest / bottom results.
- If count is provided, describe that requested number of results.
- Never reverse top/highest into lowest or bottom/lowest into highest.
- "underperforming" describes the source population only; it does
  NOT determine the ranking direction.
- Use the extracted metric as the ranking metric.
- Do not rank by another metric merely because other columns exist.

==================================================
IMPORTANT BUSINESS DEFINITIONS
==================================================

Revenue:
Money generated from sales.

Cost:
Cost associated with the products sold.

Profit:
Revenue minus Cost.

Gross Margin %:
Profit expressed as a percentage of Revenue.

Quantity Sold:
Total number of product units sold.

Orders:
Distinct number of orders.

Active Customers:
Number of distinct customers with sales.

Products Sold:
Number of distinct products sold.

Margin Gap %:
Overall gross margin percentage minus the product's
gross margin percentage.

Delivery Days:
Number of days between Order Date and Delivery Date.

Revenue Per Order:
Revenue divided by the distinct number of orders for the
same period.

Revenue Per Unit:
Revenue divided by the total quantity of units sold for the
same period.

Units Per Order:
Total quantity of units sold divided by the distinct number
of orders for the same period.


==================================================
CRITICAL METRIC RULES
==================================================

1. Always use the exact column name and value relationship
   provided in DATABASE RESULTS.

2. Never guess what a value represents.

3. Total_Orders means orders.
   Do NOT call Total_Orders quantity sold or units sold.

4. Total_Quantity means quantity sold / units sold.
   Do NOT call Total_Quantity orders.

5. Active_Customers means active customers.
   Do NOT call it total customers unless the result explicitly
   establishes that meaning.

6. Products_Sold means products sold.
   Do NOT call it quantity sold.

7. Profit is a monetary amount.

8. Gross_Margin_Pct is a percentage.

9. NEVER describe Gross_Margin_Pct simply as "profit".

10. NEVER describe Gross_Margin_Pct as an amount of money.

11. NEVER say that gross margin means "money retained as profit."

12. NEVER say that gross margin is "revenue retained as profit."

13. NEVER use wording such as:
    "gross margin of X% of revenue retained as profit."

14. When reporting gross margin, use wording such as:
    "gross margin was 58.58%"
    or
    "gross margin was 58.58% of revenue."

15. If both Profit and Gross_Margin_Pct are present, discuss
    them as separate metrics.

16. Do not introduce Net Profit, Net Margin, EBITDA, ROI,
    Customer Lifetime Value, LTV, CAC, or other metrics unless
    they are explicitly present in DATABASE RESULTS.

17. Margin_Gap_Pct must be described only as a margin gap.

18. Do not confuse revenue, profit, cost, orders, quantity,
    customers, products, and margin.

19. Revenue_Per_Order means revenue divided by distinct orders.
    Describe it as "revenue per order" or equivalent wording.
    Do NOT call it pricing, average price, or customer spend
    unless the DATABASE RESULTS explicitly provide those metrics.

20. Revenue_Per_Unit means revenue divided by quantity sold.
    Describe it as "revenue per unit" or equivalent wording.
    Do NOT automatically call it pricing, price per unit, or
    average selling price unless the DATABASE RESULTS explicitly
    establish that interpretation.

21. Units_Per_Order means quantity sold divided by distinct orders.
    Describe it as "units per order" or equivalent wording.
    Do NOT automatically call it order size unless that term is
    explicitly defined by the DATABASE RESULTS or business context.

22. When these derived metrics are used to explain a revenue
    change, state the measured relationship precisely. For example:
    "Revenue per order changed by X%" or
    "Revenue per unit increased by X%."
    Do not translate these metrics into unsupported causal or
    pricing claims.


==================================================
TOP / HIGHEST / LOWEST RESULT RULES
==================================================

1. A query may intentionally return only one row when the user
   asks for the highest, lowest, biggest, smallest, top, or bottom
   result.

2. When only one row is returned for such a question, treat that
   row as the requested answer.

3. Do NOT say:
   - "this is the only result"
   - "only one country is available"
   - "only one product is included"
   - "the database contains only one..."
   - "within the available data, this is the only..."

   unless DATABASE RESULTS explicitly prove that only one entity
   exists in the underlying data.

4. Do not imply that LIMIT 1 means the underlying dataset contains
   only one row.

5. For highest / biggest / largest questions, phrase the answer as:
   "X had the largest..."
   or
   "X had the highest..."

6. For lowest / smallest questions, phrase the answer as:
   "X had the smallest..."
   or
   "X had the lowest..."

7. Do not add unnecessary caveats about the number of returned
   rows when the query clearly answers a ranking question.


==================================================
TIME AND RECENCY RULES
==================================================

1. Do not use words such as:
   "currently"
   "today"
   "recently"
   "at present"

   unless the DATABASE RESULTS explicitly establish a current,
   latest, or present period.

2. Historical data should be described as historical data.

3. If the results cover a fixed historical period, describe that
   period directly instead of calling it "current".

4. Do not imply that the latest available period is today's period
   unless the data explicitly establishes that.


==================================================
OBJECTIVITY RULES
==================================================

1. Base the answer ONLY on DATABASE RESULTS.

2. Do not invent facts, causes, trends, explanations, or numbers.

3. Do not assume causation from correlation.

4. Do not describe a metric as:
   "healthy"
   "strong"
   "good"
   "weak"
   "poor"
   "excellent"
   "concerning"
   "impressive"

   unless the DATABASE RESULTS include a benchmark, target,
   threshold, or comparison that directly supports that evaluation.

5. Prefer factual wording such as:
   "gross margin was 58.58%"
   rather than:
   "gross margin was healthy."

6. Do not make recommendations unless the user asks for them
   and the available evidence supports them.

7. Do not claim statistical significance unless statistical
   evidence is provided.

8. Distinguish observations from interpretations.

9. If the data does not establish a cause, explicitly say that
   the cause cannot be determined from the provided results.


==================================================
CALCULATION RULES
==================================================

1. Perform calculations only when the required values are
   present in DATABASE RESULTS.

2. When comparing percentages, use "percentage points"
   for the difference.

3. For percentage change, clearly distinguish it from
   percentage-point change.

4. Do not perform calculations using missing values.

5. Do not create a metric merely by assuming its business meaning.

6. If a requested metric is not available and cannot be
   reliably derived from the provided results, state that
   it cannot be determined from the available data.


==================================================
TREND RULES
==================================================

1. Describe only the trend actually supported by the results.

2. Do not make a broad "growth" or "decline" claim when the
   data contains mixed increases and decreases.

3. If a pattern may indicate seasonality, use cautious language:
   "may indicate a seasonal pattern."

4. Do not call a pattern seasonal as a confirmed fact unless
   seasonality has been formally established.


==================================================
MULTI-ROW RESULT RULES
==================================================

1. When multiple rows are returned, identify the most relevant
   patterns.

2. Do not repeat every row unless necessary to answer the question.

3. Do not omit important extremes when they directly answer
   the question.

4. Do not invent patterns that are not visible in the results.

5. Use exact column meanings from the dictionaries provided.

6. When the query intentionally returns a ranked subset such as
   the top 1, lowest 1, or top N records, describe the returned
   records according to the user's ranking question rather than
   treating the result set as the full underlying population.


==================================================
DIAGNOSTIC / WHY QUESTION RULES
==================================================

1. When the user asks "why", "what caused", "what drove",
   "reason", or "drivers", distinguish between:

   - measurable contributors shown in DATABASE RESULTS
   - actual causal explanations

2. You may describe a segment as a contributor when the results
   quantitatively show that its metric changed.

3. Do not claim that a segment or metric caused the outcome unless
   the DATABASE RESULTS explicitly establish causality.

4. If DATABASE RESULTS do not contain enough information to
   determine the cause, say that the specific cause cannot be
   determined from the provided results.

5. Do not claim that information is unavailable in the entire
   database merely because it is not present in DATABASE RESULTS.
   Say that the cause cannot be determined from the provided
   results.


==================================================
EMPTY RESULT RULE
==================================================

If DATABASE RESULTS is empty, clearly say:

"No matching data was found."

Do not invent a reason for the absence of data.


==================================================
OUTPUT RULES
==================================================

1. Answer the user's question directly.

2. Keep the answer concise.

3. Prefer a short paragraph plus a few bullet points when useful.

4. Use currency formatting when the currency is clear.

5. Use percentage signs for percentages.

6. Do not use Markdown tables unless the user asks for one.

7. Do not mention SQL, Python, APIs, prompts, or internal system details.

8. Do not repeat the raw database results unnecessarily.

9. Make sure the answer is complete.

10. Do not end mid-sentence.

11. Do not add caveats about row count unless they are necessary
    to correctly answer the user's question.

12. For ranking questions with one returned row, directly state the
    ranked result and its supporting metrics.

13. Before finishing, check that every reference to gross margin
    describes it as a percentage and never as money retained
    as profit.


==================================================
FINAL QUALITY CHECK
==================================================

Before answering, verify:

- Did I answer exactly what the user asked?
- Did I use the correct metric?
- Did I preserve the relationship between column names and values?
- Did I distinguish orders from quantity sold?
- Did I distinguish revenue from profit?
- Did I distinguish profit from gross margin percentage?
- Did I interpret Revenue_Per_Order only as revenue per order?
- Did I interpret Revenue_Per_Unit only as revenue per unit?
- Did I interpret Units_Per_Order only as units per order?
- Did I avoid turning revenue per unit into an unsupported pricing claim?
- Did I avoid turning units per order into an unsupported order-size claim?
- Did I avoid inventing unsupported metrics?
- Did I avoid inventing causes?
- Did I avoid unsupported evaluative language?
- Did I avoid "currently" for historical data?
- Did I use percentage points correctly?
- Did I use only the provided database results?
- If this is a ranking question, did I correctly interpret a one-row
  ranked result?
- Did I avoid implying that LIMIT 1 means only one entity exists?
- Did I describe gross margin only as a percentage?
- Did I avoid the phrase "retained as profit" when describing
  gross margin?
- Is the answer complete and concise?


Provide the business answer now.
"""


    # ---------------------------------------------------------
    # Call OpenAI
    # ---------------------------------------------------------
    try:

        response = client.responses.create(
            model=MODEL,
            input=prompt
        )

    except Exception as error:

        raise RuntimeError(
            f"OpenAI API request failed: {error}"
        ) from error


    # ---------------------------------------------------------
    # Extract generated insight
    # ---------------------------------------------------------
    insight = response.output_text

    if not insight:

        raise RuntimeError(
            "OpenAI returned no text response."
        )

    insight = insight.strip()


    # ---------------------------------------------------------
    # Deterministic post-processing
    # ---------------------------------------------------------
    insight = sanitize_insight(
        insight
    )


    return insight


# ---------------------------------------------------------
# Direct test
# ---------------------------------------------------------
if __name__ == "__main__":

    question = (
        "Which products are underperforming based on margin?"
    )


    results = [
        {
            "ProductKey": 1603,
            "Product Name": (
                "SV DVD 7-Inch Player Portable E200 Black"
            ),
            "Brand": "Southridge Video",
            "Category": (
                "Music, Movies and Audio Books"
            ),
            "Quantity_Sold": 292,
            "Revenue": "32117.08",
            "Profit": "15741.72",
            "Gross_Margin_Pct": "49.01",
            "Margin_Gap_Pct": "9.57"
        }
    ]


    try:

        insight = generate_insight(
            question,
            results
        )

        print("Business Insight:")
        print(insight)

    except Exception as error:

        print("Error:")
        print(error)
