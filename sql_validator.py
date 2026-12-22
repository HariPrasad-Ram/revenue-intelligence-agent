
import re

import sqlglot
from sqlglot import exp
from sqlglot.errors import ErrorLevel, ParseError


# =========================================================
# REVENUE INTELLIGENCE AGENT
# SQL SECURITY VALIDATOR
# =========================================================
#
# Uses SQLGlot to parse MySQL SQL into an AST.
#
# IMPORTANT:
# Parsing is not a security guarantee.
# This validator applies explicit structural restrictions.
# MySQL account privileges remain a separate security layer.
# =========================================================


# =========================================================
# 1. DATABASE ALLOWLIST
# =========================================================

ALLOWED_SCHEMA = "revenue_intelligence"

ALLOWED_VIEWS = {
    "vw_category_performance",
    "vw_channel_performance",
    "vw_country_performance",
    "vw_customer_performance",
    "vw_monthly_performance",
    "vw_product_performance",
    "vw_revenue_kpis",
    "vw_sales_enriched",
    "vw_store_performance",
    "vw_underperforming_products",
    "vw_yearly_performance",
}


# =========================================================
# 2. FORBIDDEN SQL COMMANDS
# =========================================================

FORBIDDEN_KEYWORDS = {
    "INSERT",
    "UPDATE",
    "DELETE",
    "DROP",
    "ALTER",
    "TRUNCATE",
    "CREATE",
    "GRANT",
    "REVOKE",
    "REPLACE",
}


# =========================================================
# 3. DANGEROUS MYSQL FUNCTIONS
# =========================================================

FORBIDDEN_FUNCTIONS = {
    "SLEEP",
    "BENCHMARK",
    "GET_LOCK",
    "RELEASE_LOCK",
    "IS_FREE_LOCK",
    "IS_USED_LOCK",
    "LOAD_FILE",
    "LAST_INSERT_ID",
    "MASTER_POS_WAIT",
    "WAIT_FOR_EXECUTED_GTID_SET",
    "GTID_SUBSET",
    "GTID_SUBTRACT",
    "SERVICE_GET_READ_LOCKS",
    "SERVICE_GET_WRITE_LOCKS",
    "SERVICE_RELEASE_READ_LOCKS",
    "SERVICE_RELEASE_WRITE_LOCKS",
}


# =========================================================
# 4. ALLOWED UNRECOGNIZED / ANONYMOUS FUNCTIONS
# =========================================================
#
# SQLGlot recognizes many MySQL functions as dedicated AST
# nodes. Those are checked against FORBIDDEN_FUNCTIONS.
#
# Functions represented as Anonymous nodes must be explicitly
# approved here. Unknown user-defined functions are rejected.
#
# Extend this allowlist only after reviewing a real use case.
# =========================================================

SAFE_ANONYMOUS_FUNCTIONS = {
    "DATE_FORMAT",
    "DATEDIFF",
    "TIMESTAMPDIFF",
    "IFNULL",
    "COALESCE",
    "NULLIF",
    "CONCAT",
    "CONCAT_WS",
    "LOWER",
    "UPPER",
    "TRIM",
    "LTRIM",
    "RTRIM",
    "SUBSTRING",
    "SUBSTR",
    "LEFT",
    "RIGHT",
    "LENGTH",
    "CHAR_LENGTH",
    "REPLACE",
    "LOCATE",
    "INSTR",
    "ABS",
    "CEIL",
    "CEILING",
    "FLOOR",
    "MOD",
    "POWER",
    "SQRT",
    "GREATEST",
    "LEAST",
    "DAYNAME",
    "MONTHNAME",
    "DAYOFWEEK",
    "DAYOFYEAR",
    "WEEK",
    "QUARTER",
    "TO_DAYS",
    "FROM_DAYS",
    "STR_TO_DATE",
    "DATE_ADD",
    "DATE_SUB",
    "ADDDATE",
    "SUBDATE",
    "MAKEDATE",
    "MAKETIME",
    "SEC_TO_TIME",
    "TIME_TO_SEC",
    "JSON_EXTRACT",
    "JSON_UNQUOTE",
    "JSON_LENGTH",
    "REGEXP_REPLACE",
    "REGEXP_LIKE",
    "FIND_IN_SET",
    "FIELD",
    "FORMAT",
    "GROUP_CONCAT",
}


# =========================================================
# 5. INPUT LIMITS
# =========================================================

MAX_SQL_LENGTH = 50_000
MAX_AST_NODES = 5_000


# =========================================================
# 6. MARKDOWN FENCE NORMALIZATION
# =========================================================

def remove_markdown_fences(sql):
    """
    Remove optional Markdown SQL code fences.

    Supports:
        ```sql
        SELECT ...
        ```

        ```mysql
        SELECT ...
        ```
    """

    sql = sql.strip()

    if not sql.startswith("```"):
        return sql

    lines = sql.splitlines()

    if lines:
        first_line = lines[0].strip().lower()

        if first_line in {
            "```",
            "```sql",
            "```mysql",
        }:
            lines = lines[1:]

    if lines and lines[-1].strip() == "```":
        lines = lines[:-1]

    return "\n".join(lines).strip()


# =========================================================
# 7. MYSQL EXECUTABLE COMMENT DETECTION
# =========================================================

def contains_mysql_special_comments(sql):
    """
    Detect MySQL executable comments and optimizer hints.

    Rejected formats:
        /*! ... */
        /*+ ... */

    Markers inside quoted strings or identifiers are ignored.

    Ordinary comments are left for SQLGlot to parse.
    """

    i = 0
    length = len(sql)
    quote = None

    while i < length:

        char = sql[i]

        # -------------------------------------------------
        # Inside a quoted string or identifier
        # -------------------------------------------------

        if quote is not None:

            if char == "\\" and quote != "`":
                i += 2
                continue

            if char == quote:

                # Doubled quote escape
                if i + 1 < length and sql[i + 1] == quote:
                    i += 2
                    continue

                quote = None

            i += 1
            continue

        # -------------------------------------------------
        # Start quoted content
        # -------------------------------------------------

        if char in ("'", '"', "`"):
            quote = char
            i += 1
            continue

        # -------------------------------------------------
        # MySQL executable comments / optimizer hints
        # -------------------------------------------------

        if sql.startswith("/*!", i) or sql.startswith("/*+", i):
            return True

        # -------------------------------------------------
        # Ordinary block comments
        # -------------------------------------------------

        if sql.startswith("/*", i):

            end = sql.find("*/", i + 2)

            if end == -1:
                return False

            i = end + 2
            continue

        # -------------------------------------------------
        # MySQL # single-line comments
        # -------------------------------------------------

        if char == "#":

            while i < length and sql[i] not in ("\n", "\r"):
                i += 1

            continue

        # -------------------------------------------------
        # MySQL -- comments require whitespace/control after --
        # -------------------------------------------------

        if (
            sql.startswith("--", i)
            and (
                i + 2 >= length
                or sql[i + 2].isspace()
                or ord(sql[i + 2]) < 32
            )
        ):

            while i < length and sql[i] not in ("\n", "\r"):
                i += 1

            continue

        i += 1

    return False


# =========================================================
# 8. FUNCTION NAME EXTRACTION
# =========================================================

def get_function_name(function):
    """
    Return a normalized SQL function name from an AST node.
    """

    if isinstance(function, exp.Anonymous):
        return function.name.upper()

    try:
        return function.sql_name().upper()

    except Exception:
        return function.__class__.__name__.upper()


# =========================================================
# 9. CTE ALIAS EXTRACTION
# =========================================================

def get_cte_aliases(tree):
    """
    Extract CTE names so that references to CTEs are not
    incorrectly treated as physical database tables.
    """

    aliases = set()

    for cte in tree.find_all(exp.CTE):

        alias = cte.alias_or_name

        if alias:
            aliases.add(alias.casefold())

    return aliases


# =========================================================
# 10. TABLE / VIEW VALIDATION
# =========================================================

def validate_table_references(tree):
    """
    Validate every table reference in the SQL AST.

    Allowed:
        approved_view
        revenue_intelligence.approved_view
        CTE aliases

    Rejected:
        base tables
        unknown views
        other schemas
        catalogs
        table-valued functions
    """

    cte_aliases = get_cte_aliases(tree)

    approved_view_found = False

    for table in tree.find_all(exp.Table):

        # Table references must be normal identifiers.
        # This rejects table-valued functions and unusual
        # table expressions that are not explicitly supported.

        if not isinstance(table.this, exp.Identifier):

            return False, (
                "Table-valued functions or unsupported "
                "table expressions are not allowed."
            )

        table_name = table.name
        database_name = table.db
        catalog_name = table.catalog

        if not table_name:
            return False, "Invalid table reference."

        table_normalized = table_name.casefold()

        database_normalized = (
            database_name.casefold()
            if database_name
            else ""
        )

        catalog_normalized = (
            catalog_name.casefold()
            if catalog_name
            else ""
        )

        # -------------------------------------------------
        # CTE references are allowed only without a schema
        # or catalog qualification.
        # Their underlying source tables are checked
        # independently below.
        # -------------------------------------------------

        if (
            table_normalized in cte_aliases
            and not database_normalized
            and not catalog_normalized
        ):
            continue

        # -------------------------------------------------
        # Reject catalog-qualified objects
        # -------------------------------------------------

        if catalog_normalized:
            return False, (
                "Catalog-qualified table references are not allowed."
            )

        # -------------------------------------------------
        # Only the approved database schema is permitted
        # -------------------------------------------------

        if (
            database_normalized
            and database_normalized != ALLOWED_SCHEMA.casefold()
        ):
            return False, (
                f"Unauthorized database schema: {database_name}"
            )

        # -------------------------------------------------
        # Exact view allowlist
        # -------------------------------------------------

        if table_normalized not in {
            view.casefold() for view in ALLOWED_VIEWS
        }:

            return False, (
                f"Unauthorized table or view detected: {table_name}"
            )

        approved_view_found = True

    if not approved_view_found:

        return False, (
            "No approved database view was referenced."
        )

    return True, "Approved table references."


# =========================================================
# 11. AST SECURITY VALIDATION
# =========================================================

def validate_ast_security(tree):
    """
    Inspect the parsed SQL abstract syntax tree for
    unsafe operations.
    """

    # -----------------------------------------------------
    # Only SELECT-family query roots are allowed.
    #
    # This permits SELECT and set operations such as UNION,
    # while rejecting INSERT, UPDATE, DELETE, DDL, commands,
    # and other non-query statements.
    # -----------------------------------------------------

    if not isinstance(tree, exp.Query):

        return False, (
            "Only SELECT queries and approved SELECT set "
            "operations are allowed."
        )

    # -----------------------------------------------------
    # Reject MySQL locking reads.
    # Covers FOR UPDATE and FOR SHARE.
    # -----------------------------------------------------

    for node in tree.walk():

        if isinstance(node, exp.Lock):

            return False, (
                "SELECT locking reads are not allowed."
            )

    # -----------------------------------------------------
    # Reject session variables and parameter references.
    #
    # This intentionally rejects both reads and assignments
    # involving MySQL user/system variables and placeholders.
    # -----------------------------------------------------

    for node in tree.walk():

        if isinstance(node, exp.Parameter):

            return False, (
                "Session variables and SQL parameters "
                "are not allowed."
            )

        # PropertyEQ represents MySQL := assignment syntax.
        if isinstance(node, exp.PropertyEQ):

            return False, (
                "SQL variable or property assignments are not allowed."
            )

    # -----------------------------------------------------
    # Reject SELECT INTO and similar operations.
    # -----------------------------------------------------

    for node in tree.walk():

        if node.__class__.__name__ == "Into":

            return False, (
                "SELECT INTO operations are not allowed."
            )

    # -----------------------------------------------------
    # Inspect every function node.
    # -----------------------------------------------------

    for function in tree.find_all(exp.Func):

        function_name = get_function_name(function)

        # Explicit high-risk function denylist
        if function_name in FORBIDDEN_FUNCTIONS:

            return False, (
                f"Forbidden SQL function detected: {function_name}"
            )

        # Unknown anonymous functions are not trusted.
        # This reduces exposure to unreviewed UDFs.
        if isinstance(function, exp.Anonymous):

            if function_name not in SAFE_ANONYMOUS_FUNCTIONS:

                return False, (
                    f"Unapproved SQL function detected: {function_name}"
                )

    # -----------------------------------------------------
    # Validate all table references.
    # -----------------------------------------------------

    return validate_table_references(tree)


# =========================================================
# 12. MAIN SQL VALIDATOR
# =========================================================

def validate_sql(sql):
    """
    Validate AI-generated SQL before database execution.

    Returns:
        (True, "SQL is valid.") when the query passes.

        (False, reason) when the query is rejected.

    The validator is designed for read-only analytics SQL
    against approved MySQL views in one database schema.
    """

    # -----------------------------------------------------
    # 1. Validate input type
    # -----------------------------------------------------

    if not isinstance(sql, str):

        return False, "SQL query must be a string."

    # -----------------------------------------------------
    # 2. Empty input
    # -----------------------------------------------------

    if not sql.strip():

        return False, "SQL query is empty."

    # -----------------------------------------------------
    # 3. Input length limit
    # -----------------------------------------------------

    if len(sql) > MAX_SQL_LENGTH:

        return False, (
            f"SQL query exceeds maximum length of "
            f"{MAX_SQL_LENGTH} characters."
        )

    # -----------------------------------------------------
    # 4. Normalize optional Markdown code fences
    # -----------------------------------------------------

    sql = remove_markdown_fences(sql)

    if not sql:
        return False, "SQL query is empty."

    # -----------------------------------------------------
    # 5. Reject MySQL executable comments and hints
    # -----------------------------------------------------

    if contains_mysql_special_comments(sql):

        return False, (
            "MySQL executable comments and optimizer hints "
            "are not allowed."
        )

    # -----------------------------------------------------
    # 6. Parse using the MySQL dialect
    #
    # SQLGlot can return multiple parsed statements.
    # Parser errors are treated as rejection.
    # -----------------------------------------------------

    try:

        parsed_statements = sqlglot.parse(
            sql,
            read="mysql",
            error_level=ErrorLevel.RAISE,
            max_nodes=MAX_AST_NODES,
        )

    except ParseError:

        return False, (
            "SQL could not be parsed safely as MySQL syntax."
        )

    except Exception:

        return False, (
            "Unexpected SQL parsing error."
        )

    # -----------------------------------------------------
    # 7. Enforce exactly one non-empty statement
    # -----------------------------------------------------

    statements = [
        statement
        for statement in parsed_statements
        if statement is not None
    ]

    if len(statements) != 1:

        return False, (
            "Multiple SQL statements are not allowed."
        )

    tree = statements[0]

    # -----------------------------------------------------
    # 8. Structural and security checks
    # -----------------------------------------------------

    is_safe, message = validate_ast_security(tree)

    if not is_safe:
        return False, message

    # -----------------------------------------------------
    # 9. Passed all validator checks
    # -----------------------------------------------------

    return True, "SQL is valid."


# =========================================================
# 13. MANUAL VALIDATOR SMOKE TESTS
# =========================================================

if __name__ == "__main__":

    test_cases = [

        (
            "Safe SELECT",
            """
            SELECT Country, Revenue
            FROM vw_country_performance
            ORDER BY Revenue DESC
            LIMIT 1;
            """,
        ),

        (
            "Unauthorized table",
            """
            SELECT *
            FROM customers;
            """,
        ),

        (
            "Dangerous SLEEP function",
            """
            SELECT SLEEP(1)
            FROM vw_revenue_kpis;
            """,
        ),

        (
            "Session variable assignment",
            """
            SELECT @ri_probe := 1
            FROM vw_revenue_kpis;
            """,
        ),

        (
            "Comma-separated unauthorized table",
            """
            SELECT *
            FROM vw_country_performance, customers;
            """,
        ),

        (
            "FOR SHARE locking read",
            """
            SELECT Country
            FROM vw_country_performance
            FOR SHARE;
            """,
        ),
    ]

    print("\n========================================")
    print("SQL VALIDATOR SMOKE TESTS")
    print("========================================")

    for name, query in test_cases:

        valid, message = validate_sql(query)

        print(f"\nTEST: {name}")
        print("VALID:", valid)
        print("MESSAGE:", message)
