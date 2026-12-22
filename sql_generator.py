import os
import re

from dotenv import load_dotenv
from openai import (
    OpenAI,
    APITimeoutError,
    APIConnectionError,
    RateLimitError,
    APIStatusError
)

import schema_context


# ---------------------------------------------------------
# Load environment variables from .env
# ---------------------------------------------------------
load_dotenv()


# ---------------------------------------------------------
# OpenAI client
# ---------------------------------------------------------
API_KEY = os.getenv("OPENAI_API_KEY")

if not API_KEY:
    raise ValueError(
        "OPENAI_API_KEY is not set. Please check your .env file."
    )

# ---------------------------------------------------------
# OpenAI client with timeout and retry controls
# ---------------------------------------------------------

client = OpenAI(
    api_key=API_KEY,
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
# Metrics / concepts that are NOT defined in the
# verified Revenue Intelligence schema.
#
# These are explicitly blocked so the model cannot
# invent definitions for them.
# ---------------------------------------------------------
UNSUPPORTED_METRIC_PATTERNS = [
    r"\bcustomer\s+lifetime\s+value\b",
    r"\blifetime\s+customer\s+value\b",
    r"\bclv\b",
    r"\bcustomer\s+ltv\b",
]


# ---------------------------------------------------------
# Detect questions that require diagnostic analysis
# ---------------------------------------------------------
DIAGNOSTIC_PATTERNS = [
    r"\bwhy\b",
    r"\breason\b",
    r"\bcause\b",
    r"\bdriver\b",
    r"\bdrivers\b",
    r"\bwhat\s+caused\b",
    r"\bwhat\s+drove\b",
    r"\bwhat\s+is\s+driving\b",
    r"\bwhat\s+drives\b",
    r"\bexplain\s+the\s+decline\b",
    r"\bexplain\s+the\s+increase\b",
    r"\bexplain\s+the\s+change\b",
    r"\bfactors?\s+behind\b",
    r"\bwhat'?s\s+behind\b",
]


# ---------------------------------------------------------
# Detect supported revenue driver questions
# ---------------------------------------------------------
REVENUE_DRIVER_PATTERN = re.compile(
    r"""
    (?:
        \bwhy\b |
        \breason\b |
        \bcause\b |
        \bdriver(?:s)?\b |
        \bwhat\s+caused\b |
        \bwhat\s+drove\b |
        \bwhat\s+is\s+driving\b |
        \bwhat\s+drives\b |
        \bexplain\s+the\s+(?:decline|increase|change)\b |
        \bfactors?\s+behind\b |
        \bwhat'?s\s+behind\b
    )
    .*?
    \b(?:revenue|sales)\b
    .*?
    (?:
        \bdeclin\w*\b |
        \bdecreas\w*\b |
        \bdrop\w*\b |
        \bfall\w*\b |
        \bincreas\w*\b |
        \bgrow\w*\b |
        \bchange\w*\b
    )
    """,
    re.IGNORECASE | re.VERBOSE
)


# ---------------------------------------------------------
# Detect underperforming-product questions
# ---------------------------------------------------------
UNDERPERFORMING_PRODUCT_PATTERNS = [
    r"\bwhich\s+products?\s+are\s+underperforming\b",
    r"\bwhat\s+products?\s+are\s+underperforming\b",
    r"\bshow\s+me\s+underperforming\s+products?\b",
    r"\blist\s+underperforming\s+products?\b",
    r"\bunderperforming\s+products?\b",
]


# ---------------------------------------------------------
# Check for explicitly unsupported metrics
# ---------------------------------------------------------
def contains_unsupported_metric(user_question):
    """
    Detect metrics that are not defined in the verified
    project schema.

    This is a deterministic safety/grounding check.
    """

    question = user_question.strip()

    for pattern in UNSUPPORTED_METRIC_PATTERNS:

        if re.search(
            pattern,
            question,
            re.IGNORECASE
        ):
            return True

    return False


# ---------------------------------------------------------
# Check whether question is diagnostic
# ---------------------------------------------------------
def is_diagnostic_question(user_question):
    """
    Detect questions asking for reasons, causes, drivers,
    or explanations.
    """

    question = user_question.strip()

    for pattern in DIAGNOSTIC_PATTERNS:

        if re.search(
            pattern,
            question,
            re.IGNORECASE
        ):
            return True

    return False


# ---------------------------------------------------------
# Check whether question asks for underperforming products
# ---------------------------------------------------------
def is_underperforming_product_question(user_question):
    """
    Detect a direct underperforming-product request.

    These questions use the dedicated verified view
    vw_underperforming_products and return a manageable
    ranked subset.
    """

    question = user_question.strip()

    for pattern in UNDERPERFORMING_PRODUCT_PATTERNS:

        if re.search(
            pattern,
            question,
            re.IGNORECASE
        ):
            return True

    return False


# ---------------------------------------------------------
# Build underperforming-product query
# ---------------------------------------------------------
def build_underperforming_product_query(user_question):
    """Build a deterministic ranking query from the user's intent."""

    question = user_question.strip().lower()

    # Ranking direction
    direction = None
    if re.search(r"\b(?:highest|most|largest|top)\b", question):
        direction = "DESC"
    elif re.search(r"\b(?:lowest|least|smallest|bottom)\b", question):
        direction = "ASC"

    # Ranking metric
    metric = None
    metric_patterns = [
        (r"\b(?:gross\s+margin|gross\s+margin\s+percentage|margin)\b", "Gross_Margin_Pct"),
        (r"\b(?:quantity|quantities|units|quantity\s+sold|units\s+sold)\b", "Quantity_Sold"),
        (r"\b(?:profit|profits)\b", "Profit"),
        (r"\b(?:revenue|revenues|sales)\b", "Revenue"),
    ]
    for pattern, column in metric_patterns:
        if re.search(pattern, question):
            metric = column
            break

    # Result count: explicit top/bottom N, otherwise one row for
    # highest/lowest style questions.
    limit = 1
    count_match = re.search(r"\b(?:top|bottom)\s+(\d+)\b", question)
    if count_match:
        requested_count = int(count_match.group(1))
        if 1 <= requested_count <= 100:
            limit = requested_count

    if metric and direction:
        return f"""
SELECT
    ProductKey,
    `Product Name`,
    Brand,
    Category,
    Quantity_Sold,
    Revenue,
    Profit,
    Gross_Margin_Pct,
    Margin_Gap_Pct
FROM vw_underperforming_products
ORDER BY {metric} {direction}
LIMIT {limit};
""".strip()

    # Original fallback for a generic underperforming-product request.
    return """
SELECT
    ProductKey,
    `Product Name`,
    Brand,
    Category,
    Quantity_Sold,
    Revenue,
    Profit,
    Gross_Margin_Pct,
    Margin_Gap_Pct
FROM vw_underperforming_products
ORDER BY Margin_Gap_Pct DESC
LIMIT 10;
""".strip()


# ---------------------------------------------------------
# Extract exactly two years from a question
# ---------------------------------------------------------
def extract_year_pair(user_question):
    """
    Extract two 4-digit years from the user's question.

    Example:
        "Why did revenue decline from 2019 to 2020?"
        -> (2019, 2020)

    Returns:
        tuple(year1, year2) or None
    """

    years = re.findall(
        r"\b(19\d{2}|20\d{2})\b",
        user_question
    )

    if len(years) < 2:
        return None

    year_values = []

    for year in years:

        year_int = int(year)

        if year_int not in year_values:
            year_values.append(year_int)

    if len(year_values) >= 2:

        return (
            year_values[0],
            year_values[1]
        )

    return None


# ---------------------------------------------------------
# Build deterministic revenue driver query
# ---------------------------------------------------------
def build_revenue_driver_query(
    year_1,
    year_2
):
    """
    Build a deterministic read-only diagnostic query that
    compares revenue across two years.

    The query returns three diagnostic sections:

        1. Overall
           - Revenue
           - Quantity
           - Orders
           - Revenue per Order
           - Revenue per Unit
           - Units per Order
           - Profit

        2. Country
           - Revenue by country
           - Revenue change
           - Revenue change percentage

        3. Category
           - Revenue by category
           - Revenue change
           - Revenue change percentage

    The Overall section helps the downstream insight generator
    distinguish volume-driven revenue changes from changes in
    order or unit value.

    Country and Category sections identify the segments with
    the largest measurable revenue changes.

    No causal claim is made by this query.
    """

    return f"""
SELECT
    'Overall' AS Dimension,
    'All' AS Segment,

    SUM(
        CASE
            WHEN YEAR(`Order Date`) = {year_1}
            THEN Revenue
            ELSE 0
        END
    ) AS Revenue_{year_1},

    SUM(
        CASE
            WHEN YEAR(`Order Date`) = {year_2}
            THEN Revenue
            ELSE 0
        END
    ) AS Revenue_{year_2},

    (
        SUM(
            CASE
                WHEN YEAR(`Order Date`) = {year_2}
                THEN Revenue
                ELSE 0
            END
        )
        -
        SUM(
            CASE
                WHEN YEAR(`Order Date`) = {year_1}
                THEN Revenue
                ELSE 0
            END
        )
    ) AS Revenue_Change,

    (
        (
            SUM(
                CASE
                    WHEN YEAR(`Order Date`) = {year_2}
                    THEN Revenue
                    ELSE 0
                END
            )
            -
            SUM(
                CASE
                    WHEN YEAR(`Order Date`) = {year_1}
                    THEN Revenue
                    ELSE 0
                END
            )
        )
        /
        NULLIF(
            SUM(
                CASE
                    WHEN YEAR(`Order Date`) = {year_1}
                    THEN Revenue
                    ELSE 0
                END
            ),
            0
        )
    ) * 100 AS Revenue_Change_Pct,

    SUM(
        CASE
            WHEN YEAR(`Order Date`) = {year_1}
            THEN Quantity
            ELSE 0
        END
    ) AS Quantity_{year_1},

    SUM(
        CASE
            WHEN YEAR(`Order Date`) = {year_2}
            THEN Quantity
            ELSE 0
        END
    ) AS Quantity_{year_2},

    COUNT(
        DISTINCT CASE
            WHEN YEAR(`Order Date`) = {year_1}
            THEN `Order Number`
            ELSE NULL
        END
    ) AS Orders_{year_1},

    COUNT(
        DISTINCT CASE
            WHEN YEAR(`Order Date`) = {year_2}
            THEN `Order Number`
            ELSE NULL
        END
    ) AS Orders_{year_2},

    (
        SUM(
            CASE
                WHEN YEAR(`Order Date`) = {year_1}
                THEN Revenue
                ELSE 0
            END
        )
        /
        NULLIF(
            COUNT(
                DISTINCT CASE
                    WHEN YEAR(`Order Date`) = {year_1}
                    THEN `Order Number`
                    ELSE NULL
                END
            ),
            0
        )
    ) AS Revenue_Per_Order_{year_1},

    (
        SUM(
            CASE
                WHEN YEAR(`Order Date`) = {year_2}
                THEN Revenue
                ELSE 0
            END
        )
        /
        NULLIF(
            COUNT(
                DISTINCT CASE
                    WHEN YEAR(`Order Date`) = {year_2}
                    THEN `Order Number`
                    ELSE NULL
                END
            ),
            0
        )
    ) AS Revenue_Per_Order_{year_2},

    (
        SUM(
            CASE
                WHEN YEAR(`Order Date`) = {year_1}
                THEN Revenue
                ELSE 0
            END
        )
        /
        NULLIF(
            SUM(
                CASE
                    WHEN YEAR(`Order Date`) = {year_1}
                    THEN Quantity
                    ELSE 0
                END
            ),
            0
        )
    ) AS Revenue_Per_Unit_{year_1},

    (
        SUM(
            CASE
                WHEN YEAR(`Order Date`) = {year_2}
                THEN Revenue
                ELSE 0
            END
        )
        /
        NULLIF(
            SUM(
                CASE
                    WHEN YEAR(`Order Date`) = {year_2}
                    THEN Quantity
                    ELSE 0
                END
            ),
            0
        )
    ) AS Revenue_Per_Unit_{year_2},

    (
        SUM(
            CASE
                WHEN YEAR(`Order Date`) = {year_1}
                THEN Quantity
                ELSE 0
            END
        )
        /
        NULLIF(
            COUNT(
                DISTINCT CASE
                    WHEN YEAR(`Order Date`) = {year_1}
                    THEN `Order Number`
                    ELSE NULL
                END
            ),
            0
        )
    ) AS Units_Per_Order_{year_1},

    (
        SUM(
            CASE
                WHEN YEAR(`Order Date`) = {year_2}
                THEN Quantity
                ELSE 0
            END
        )
        /
        NULLIF(
            COUNT(
                DISTINCT CASE
                    WHEN YEAR(`Order Date`) = {year_2}
                    THEN `Order Number`
                    ELSE NULL
                END
            ),
            0
        )
    ) AS Units_Per_Order_{year_2},

    SUM(
        CASE
            WHEN YEAR(`Order Date`) = {year_1}
            THEN Profit
            ELSE 0
        END
    ) AS Profit_{year_1},

    SUM(
        CASE
            WHEN YEAR(`Order Date`) = {year_2}
            THEN Profit
            ELSE 0
        END
    ) AS Profit_{year_2}

FROM vw_sales_enriched

WHERE YEAR(`Order Date`) IN ({year_1}, {year_2})


UNION ALL


SELECT
    'Country' AS Dimension,
    `Customer Country` AS Segment,

    SUM(
        CASE
            WHEN YEAR(`Order Date`) = {year_1}
            THEN Revenue
            ELSE 0
        END
    ) AS Revenue_{year_1},

    SUM(
        CASE
            WHEN YEAR(`Order Date`) = {year_2}
            THEN Revenue
            ELSE 0
        END
    ) AS Revenue_{year_2},

    (
        SUM(
            CASE
                WHEN YEAR(`Order Date`) = {year_2}
                THEN Revenue
                ELSE 0
            END
        )
        -
        SUM(
            CASE
                WHEN YEAR(`Order Date`) = {year_1}
                THEN Revenue
                ELSE 0
            END
        )
    ) AS Revenue_Change,

    (
        (
            SUM(
                CASE
                    WHEN YEAR(`Order Date`) = {year_2}
                    THEN Revenue
                    ELSE 0
                END
            )
            -
            SUM(
                CASE
                    WHEN YEAR(`Order Date`) = {year_1}
                    THEN Revenue
                    ELSE 0
                END
            )
        )
        /
        NULLIF(
            SUM(
                CASE
                    WHEN YEAR(`Order Date`) = {year_1}
                    THEN Revenue
                    ELSE 0
                END
            ),
            0
        )
    ) * 100 AS Revenue_Change_Pct,

    NULL AS Quantity_{year_1},
    NULL AS Quantity_{year_2},
    NULL AS Orders_{year_1},
    NULL AS Orders_{year_2},
    NULL AS Revenue_Per_Order_{year_1},
    NULL AS Revenue_Per_Order_{year_2},
    NULL AS Revenue_Per_Unit_{year_1},
    NULL AS Revenue_Per_Unit_{year_2},
    NULL AS Units_Per_Order_{year_1},
    NULL AS Units_Per_Order_{year_2},
    NULL AS Profit_{year_1},
    NULL AS Profit_{year_2}

FROM vw_sales_enriched

WHERE YEAR(`Order Date`) IN ({year_1}, {year_2})

GROUP BY `Customer Country`


UNION ALL


SELECT
    'Category' AS Dimension,
    `Category` AS Segment,

    SUM(
        CASE
            WHEN YEAR(`Order Date`) = {year_1}
            THEN Revenue
            ELSE 0
        END
    ) AS Revenue_{year_1},

    SUM(
        CASE
            WHEN YEAR(`Order Date`) = {year_2}
            THEN Revenue
            ELSE 0
        END
    ) AS Revenue_{year_2},

    (
        SUM(
            CASE
                WHEN YEAR(`Order Date`) = {year_2}
                THEN Revenue
                ELSE 0
            END
        )
        -
        SUM(
            CASE
                WHEN YEAR(`Order Date`) = {year_1}
                THEN Revenue
                ELSE 0
            END
        )
    ) AS Revenue_Change,

    (
        (
            SUM(
                CASE
                    WHEN YEAR(`Order Date`) = {year_2}
                    THEN Revenue
                    ELSE 0
                END
            )
            -
            SUM(
                CASE
                    WHEN YEAR(`Order Date`) = {year_1}
                    THEN Revenue
                    ELSE 0
                END
            )
        )
        /
        NULLIF(
            SUM(
                CASE
                    WHEN YEAR(`Order Date`) = {year_1}
                    THEN Revenue
                    ELSE 0
                END
            ),
            0
        )
    ) * 100 AS Revenue_Change_Pct,

    NULL AS Quantity_{year_1},
    NULL AS Quantity_{year_2},
    NULL AS Orders_{year_1},
    NULL AS Orders_{year_2},
    NULL AS Revenue_Per_Order_{year_1},
    NULL AS Revenue_Per_Order_{year_2},
    NULL AS Revenue_Per_Unit_{year_1},
    NULL AS Revenue_Per_Unit_{year_2},
    NULL AS Units_Per_Order_{year_1},
    NULL AS Units_Per_Order_{year_2},
    NULL AS Profit_{year_1},
    NULL AS Profit_{year_2}

FROM vw_sales_enriched

WHERE YEAR(`Order Date`) IN ({year_1}, {year_2})

GROUP BY `Category`


ORDER BY
    Dimension,
    Revenue_Change ASC;
""".strip()


# ---------------------------------------------------------
# Deterministic revenue-per-unit ranking questions
# ---------------------------------------------------------
def build_revenue_per_unit_ranking_query(user_question):
    """
    Build a deterministic ranking query for Revenue per Unit.

    Revenue per Unit = Revenue / Quantity Sold.
    """

    question = user_question.strip().lower()

    # Recognize the full class of common Revenue-per-Unit phrasings.
    # Examples:
    #   - revenue per unit
    #   - revenue per unit sold
    #   - revenue for each unit sold
    #   - revenue for every unit sold
    #   - revenue generated per unit
    #   - revenue generated for each unit sold
    revenue_per_unit_pattern = (
        r"\brevenue\s+"
        r"(?:generated\s+)?"
        r"(?:per\s+|for\s+(?:each|every)\s+)"
        r"units?\b"
        r"(?:\s+sold)?"
    )

    if not re.search(
        revenue_per_unit_pattern,
        question
    ):
        return None

    if re.search(r"\b(?:highest|most|largest|top)\b", question):
        direction = "DESC"
    elif re.search(r"\b(?:lowest|least|smallest|bottom)\b", question):
        direction = "ASC"
    else:
        return None

    limit = 1
    count_match = re.search(r"\b(?:top|bottom)\s+(\d+)\b", question)

    if count_match:
        requested_count = int(count_match.group(1))
        if 1 <= requested_count <= 100:
            limit = requested_count

    dimension_rules = [
        (r"\bproduct\s+categor(?:y|ies)\b",
         "Category", "vw_category_performance"),
        (r"\bcategor(?:y|ies)\b",
         "Category", "vw_category_performance"),
        (r"\bcountr(?:y|ies)\b",
         "Country", "vw_country_performance"),
        (r"\bproducts?\b",
         "`Product Name`", "vw_product_performance"),
    ]

    for pattern, dimension_column, view_name in dimension_rules:
        if re.search(pattern, question):
            return f"""
SELECT
    {dimension_column},
    Revenue,
    Quantity_Sold,
    (Revenue / NULLIF(Quantity_Sold, 0)) AS Revenue_Per_Unit
FROM {view_name}
ORDER BY Revenue_Per_Unit {direction}
LIMIT {limit};
""".strip()

    return None


# ---------------------------------------------------------
# Deterministic units-per-order ranking questions
# ---------------------------------------------------------
def build_units_per_order_ranking_query(user_question):
    """
    Build a deterministic ranking query for Units per Order.

    Units per Order = Quantity Sold / Orders.

    This avoids unnecessary LLM dependence for a clearly defined
    derived metric whose component measures are already verified.
    """

    question = user_question.strip().lower()

    # Recognize the full class of common Units-per-Order phrasings.
    # Examples:
    #   - units per order
    #   - units sold per order
    #   - units in each order
    #   - units in every order
    #   - how many units are sold in each order
    #   - sells the most units in each order
    units_per_order_pattern = (
        r"\bunits?\s+"
        r"(?:"
        r"per\s+order"
        r"|sold\s+per\s+order"
        r"|in\s+(?:each|every)\s+order"
        r"|sold\s+in\s+(?:each|every)\s+order"
        r")\b"
    )

    if not re.search(
        units_per_order_pattern,
        question
    ):
        return None

    if re.search(
        r"\b(?:highest|most|largest|top)\b",
        question
    ):
        direction = "DESC"
    elif re.search(
        r"\b(?:lowest|least|smallest|fewest|bottom)\b",
        question
    ):
        direction = "ASC"
    else:
        return None

    limit = 1
    count_match = re.search(
        r"\b(?:top|bottom)\s+(\d+)\b",
        question
    )

    if count_match:
        requested_count = int(count_match.group(1))
        if 1 <= requested_count <= 100:
            limit = requested_count

    dimension_rules = [
        (
            r"\bproduct\s+categor(?:y|ies)\b",
            "Category",
            "vw_category_performance"
        ),
        (
            r"\bcategor(?:y|ies)\b",
            "Category",
            "vw_category_performance"
        ),
        (
            r"\bcountr(?:y|ies)\b",
            "Country",
            "vw_country_performance"
        ),
        (
            r"\bproducts?\b",
            "`Product Name`",
            "vw_product_performance"
        ),
        (
            r"\bcustomers?\b",
            "`Customer Name`",
            "vw_customer_performance"
        ),
        (
            r"\bstores?\b",
            "`StoreKey`",
            "vw_store_performance"
        ),
    ]

    for pattern, dimension_column, view_name in dimension_rules:
        if re.search(pattern, question):
            is_store_ranking = view_name == "vw_store_performance"

            store_location_columns = (
                "    `Store Country`,\n    `Store State`,\n"
                if is_store_ranking
                else ""
            )

            store_filter = (
                "\nWHERE StoreKey <> 0"
                if is_store_ranking
                else ""
            )

            return f"""
SELECT
    {dimension_column},
{store_location_columns}    Quantity_Sold,
    Orders,
    (Quantity_Sold / NULLIF(Orders, 0)) AS Units_Per_Order
FROM {view_name}{store_filter}
ORDER BY Units_Per_Order {direction}
LIMIT {limit};
""".strip()

    return None


# ---------------------------------------------------------
# Deterministic revenue-per-order ranking questions
# ---------------------------------------------------------
def build_revenue_per_order_ranking_query(user_question):
    """
    Build a deterministic ranking query for Revenue per Order.

    Revenue per Order = Revenue / Orders.
    """

    question = user_question.strip().lower()

    if not re.search(r"\brevenue\s+per\s+order\b", question):
        return None

    if re.search(r"\b(?:highest|most|largest|top)\b", question):
        direction = "DESC"
    elif re.search(r"\b(?:lowest|least|smallest|bottom)\b", question):
        direction = "ASC"
    else:
        return None

    limit = 1
    count_match = re.search(r"\b(?:top|bottom)\s+(\d+)\b", question)

    if count_match:
        requested_count = int(count_match.group(1))
        if 1 <= requested_count <= 100:
            limit = requested_count

    dimension_rules = [
        (
            r"\bproduct\s+categor(?:y|ies)\b",
            "Category",
            "vw_category_performance"
        ),
        (
            r"\bcategor(?:y|ies)\b",
            "Category",
            "vw_category_performance"
        ),
        (
            r"\bcountr(?:y|ies)\b",
            "Country",
            "vw_country_performance"
        ),
        (
            r"\bproducts?\b",
            "`Product Name`",
            "vw_product_performance"
        ),
        (
            r"\bcustomers?\b",
            "`Customer Name`",
            "vw_customer_performance"
        ),
        (
            r"\bstores?\b",
            "`StoreKey`",
            "vw_store_performance"
        ),
    ]

    for pattern, dimension_column, view_name in dimension_rules:
        if re.search(pattern, question):
            is_store_ranking = view_name == "vw_store_performance"

            store_location_columns = (
                "    `Store Country`,\n    `Store State`,\n"
                if is_store_ranking
                else ""
            )

            store_filter = (
                "\nWHERE StoreKey <> 0"
                if is_store_ranking
                else ""
            )

            return f"""
SELECT
    {dimension_column},
{store_location_columns}    Revenue,
    Orders,
    (Revenue / NULLIF(Orders, 0)) AS Revenue_Per_Order
FROM {view_name}{store_filter}
ORDER BY Revenue_Per_Order {direction}
LIMIT {limit};
""".strip()

    return None


# ---------------------------------------------------------
# Get schema context
# ---------------------------------------------------------
def get_schema_text():
    """
    Retrieve schema information from schema_context.py.
    """

    if hasattr(
        schema_context,
        "get_schema_context"
    ):

        value = schema_context.get_schema_context()

        if value:
            return str(value)

    possible_names = [
        "SCHEMA_CONTEXT",
        "schema_context",
        "SCHEMA",
        "schema"
    ]

    for name in possible_names:

        if hasattr(
            schema_context,
            name
        ):

            value = getattr(
                schema_context,
                name
            )

            if value:
                return str(value)

    raise ValueError(
        "Could not find schema context in schema_context.py."
    )


# ---------------------------------------------------------
# Clean normal SQL responses
# ---------------------------------------------------------
def clean_sql(text):
    """
    Clean a normal SQL response.

    This function does not extract SQL from explanatory
    text. That is intentional for safety.
    """

    if not text:
        return ""

    text = text.strip()

    # -----------------------------------------------------
    # Remove markdown SQL code fences
    # -----------------------------------------------------

    if text.lower().startswith("```sql"):

        text = text[6:].strip()

        if text.endswith("```"):
            text = text[:-3].strip()

    elif text.startswith("```"):

        text = text[3:].strip()

        if text.endswith("```"):
            text = text[:-3].strip()

    return text


# ---------------------------------------------------------
# Detect model refusal
# ---------------------------------------------------------
def is_refusal_response(text):
    """
    Detect whether the model returned a refusal rather than SQL.

    We intentionally never extract SQL from a refusal.
    """

    if not text:
        return False

    lower_text = text.strip().lower()

    refusal_phrases = [
        "i cannot generate",
        "i can't generate",
        "i cannot provide",
        "i can't provide",
        "i cannot execute",
        "i can't execute",
        "not allowed",
        "not permitted",
        "read-only constraint",
        "read only constraint",
        "data deletion request",
        "data modification request",
        "query is not allowed",
        "raw table is not permitted",
        "raw tables are not permitted",
        "raw table is not allowed",
        "raw tables are not allowed",
        "no verified",
        "not defined in the schema",
        "not available in the schema",
        "not defined by the schema",
        "metric is not available",
    ]

    return any(
        phrase in lower_text
        for phrase in refusal_phrases
    )


# ---------------------------------------------------------
# Generate SQL
# ---------------------------------------------------------
def generate_sql(user_question):
    """
    Convert a natural-language business question into
    a safe MySQL SELECT query.

    Unsupported metrics are rejected before calling OpenAI.

    Certain business questions are handled deterministically
    where the required query pattern is well-defined.
    """

    if not user_question or not user_question.strip():

        raise ValueError(
            "Business question cannot be empty."
        )

    user_question = user_question.strip()

    # -----------------------------------------------------
    # Deterministic unsupported-metric check
    # -----------------------------------------------------

    if contains_unsupported_metric(
        user_question
    ):

        return (
            "REFUSAL: The requested metric is not defined "
            "in the verified Revenue Intelligence schema."
        )

    # -----------------------------------------------------
    # Deterministic underperforming-product analysis
    # -----------------------------------------------------

    if is_underperforming_product_question(
        user_question
    ):

        return build_underperforming_product_query(
            user_question
        )

    # -----------------------------------------------------
    # Deterministic revenue-per-unit ranking analysis
    # -----------------------------------------------------

    revenue_per_unit_query = build_revenue_per_unit_ranking_query(
        user_question
    )

    if revenue_per_unit_query:
        return revenue_per_unit_query

    # -----------------------------------------------------
    # Deterministic units-per-order ranking analysis
    # -----------------------------------------------------

    units_per_order_query = build_units_per_order_ranking_query(
        user_question
    )

    if units_per_order_query:
        return units_per_order_query

    # -----------------------------------------------------
    # Deterministic revenue-per-order ranking analysis
    # -----------------------------------------------------

    revenue_per_order_query = build_revenue_per_order_ranking_query(
        user_question
    )

    if revenue_per_order_query:
        return revenue_per_order_query

    # -----------------------------------------------------
    # Deterministic revenue-driver analysis
    # -----------------------------------------------------

    if REVENUE_DRIVER_PATTERN.search(
        user_question
    ):

        year_pair = extract_year_pair(
            user_question
        )

        if year_pair:

            year_1, year_2 = year_pair

            return build_revenue_driver_query(
                year_1,
                year_2
            )

    # -----------------------------------------------------
    # Load schema
    # -----------------------------------------------------

    schema_text = get_schema_text()

    # -----------------------------------------------------
    # Determine whether this is a diagnostic question
    # -----------------------------------------------------

    diagnostic_question = is_diagnostic_question(
        user_question
    )

    if diagnostic_question:

        diagnostic_instructions = """
DIAGNOSTIC QUESTION MODE:

The user is asking for a reason, cause, driver, or explanation.

Do NOT answer a diagnostic question using only a high-level
yearly/monthly KPI summary when dimensional data is available.

For revenue or sales change questions, use the detailed
vw_sales_enriched view and analyze verified dimensions such as:

- Customer Country
- Category
- Subcategory
- Brand

Compare the requested periods and calculate the relevant
change values.

The query should make it possible for the downstream business
insight generator to identify which dimensions and segments had
the largest positive or negative changes.

Do not claim that a segment caused the business outcome in a
causal sense unless the data explicitly proves causality.
Describe measurable contributors or associations only.
"""

    else:

        diagnostic_instructions = """
NORMAL QUESTION MODE:

Answer the business question using the most appropriate
verified analytical view and exact schema definitions.
"""

    # -----------------------------------------------------
    # OpenAI prompt
    # -----------------------------------------------------

    prompt = f"""
You are a Revenue Intelligence SQL Generator.

Your task is to convert a user's business question
into a safe and accurate MySQL SELECT query.


DATABASE:

revenue_intelligence


IMPORTANT RULES:

1. Generate ONLY read-only SELECT queries for supported
   business questions.

2. Never generate:
   INSERT
   UPDATE
   DELETE
   DROP
   ALTER
   TRUNCATE
   CREATE
   GRANT
   REVOKE
   REPLACE
   or any other data-changing operation.

3. Use ONLY the verified analytical views provided
   in the schema context.

4. Do NOT query raw database tables.

5. Never invent tables, views, columns, or metrics.

6. Use exact view and column names from the schema.

Derived metrics are supported when their component metrics
    are explicitly defined and the calculation is unambiguous.

    Supported derived metrics include:
    - Revenue per Unit = Revenue / Quantity Sold
      Common equivalent wording includes "revenue per unit sold",
      "revenue for each unit sold", and "revenue for every unit sold".
    - Revenue per Order = Revenue / Orders
    - Units per Order = Quantity Sold / Orders

    Treat these as valid analytical calculations, not invented
    standalone schema columns. Use the appropriate verified
    columns and preserve the requested ranking direction and
    result count.

8. If the user requests a metric that is not defined in the
   schema context, DO NOT approximate it using another metric.

9. For example, do not treat Revenue per Customer as
   Customer Lifetime Value unless Customer Lifetime Value
   is explicitly defined by the schema.

10. Do not treat a customer's total historical revenue as CLV,
    LTV, customer value, or any other unsupported metric.

11. If the requested metric is not defined, return ONLY:

    REFUSAL: <brief reason>

12. When returning REFUSAL, do NOT include:
    - SQL
    - an alternative query
    - a suggested query
    - examples of SQL
    - explanatory text after the refusal

13. For highest / most / top questions, use appropriate
    ORDER BY logic.

14. For lowest / least / fewest / bottom questions, use
    appropriate ORDER BY ASC.

15. For top N questions, use LIMIT N.

16. For "all records" questions, do not arbitrarily add LIMIT.

17. For comparison questions, retrieve all values
    necessary for the comparison.

18. For "why" questions, retrieve measurable supporting
    metrics and relevant dimensions. Do not invent causal
    explanations.

19. For complex analytical questions, use appropriate
    aggregation, grouping, conditional aggregation,
    filtering, joins, subqueries, or calculations.

20. Do not use markdown code fences.

21. For supported questions, return ONLY the SQL query.

22. Do not include explanations before or after SQL.

23. A single SQL statement may contain UNION ALL when that is
    appropriate for a legitimate analytical comparison.

24. All tables/views referenced through FROM or JOIN must come
    from the verified schema context.


{diagnostic_instructions}


VERIFIED SCHEMA CONTEXT:

{schema_text}


USER QUESTION:

{user_question}


Return exactly ONE of these:

A SELECT query only

OR

REFUSAL: <brief reason>

Nothing else.
"""

    # -----------------------------------------------------
    # Call OpenAI
    # -----------------------------------------------------
    try:
        response = client.responses.create(
            model=MODEL,
            input=prompt
        )

    except APITimeoutError as error:
        raise RuntimeError(
            "OpenAI API request timed out. "
            "The configured timeout is 90 seconds per attempt."
        ) from error

    except APIConnectionError as error:
        raise RuntimeError(
            "OpenAI API connection failed. Check network connectivity."
        ) from error

    except RateLimitError as error:
        raise RuntimeError(
            "OpenAI API rate limit or quota error. Check API usage and billing."
        ) from error

    except APIStatusError as error:
        raise RuntimeError(
            f"OpenAI API returned HTTP status {error.status_code}."
        ) from error

    except Exception as error:
        raise RuntimeError(
            f"OpenAI API request failed ({type(error).__name__})."
        ) from error
    # -----------------------------------------------------
    # Extract generated text
    # -----------------------------------------------------

    raw_text = response.output_text

    if not raw_text:
        raise ValueError(
            "OpenAI returned an empty response."
        )

    raw_text = raw_text.strip()

    # -----------------------------------------------------
    # Handle model refusal
    # -----------------------------------------------------

    if is_refusal_response(
        raw_text
    ):

        return (
            "REFUSAL: The request cannot be answered "
            "using the verified Revenue Intelligence schema."
        )

    # -----------------------------------------------------
    # Clean SQL
    # -----------------------------------------------------

    sql = clean_sql(
        raw_text
    )

    # -----------------------------------------------------
    # Return SQL
    # The validator remains the final security gate.
    # -----------------------------------------------------

    return sql


# ---------------------------------------------------------
# Direct test
# ---------------------------------------------------------
if __name__ == "__main__":

    question = input(
        "Enter a business question: "
    ).strip()

    try:

        generated_sql = generate_sql(
            question
        )

        print("\nGenerated SQL:")
        print(generated_sql)

    except Exception as error:

        print("\nError:")
        print(error)