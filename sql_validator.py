
import re


# These are the only database views our AI agent is allowed to query.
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


# SQL commands / operations that must never be executed
# by our AI agent.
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


def strip_sql_comments(sql):
    """
    Remove SQL comments while preserving text inside quoted strings.

    Handles:
        -- single-line comments
        # single-line comments
        /* multi-line comments */

    Quoted strings such as:
        'test -- value'
        'hello /* world */'
    are preserved.
    """

    result = []

    i = 0
    length = len(sql)

    in_single_quote = False
    in_double_quote = False
    in_backtick = False

    while i < length:

        char = sql[i]

        # -------------------------------------------------
        # Handle single-quoted strings
        # -------------------------------------------------
        if in_single_quote:

            result.append(char)

            # Handle escaped single quote using backslash
            if char == "\\" and i + 1 < length:

                result.append(sql[i + 1])
                i += 2
                continue

            # Handle closing single quote
            if char == "'":

                # SQL escaped quote: ''
                if i + 1 < length and sql[i + 1] == "'":

                    result.append(sql[i + 1])
                    i += 2
                    continue

                in_single_quote = False

            i += 1
            continue


        # -------------------------------------------------
        # Handle double-quoted strings
        # -------------------------------------------------
        if in_double_quote:

            result.append(char)

            if char == "\\" and i + 1 < length:

                result.append(sql[i + 1])
                i += 2
                continue

            if char == '"':

                # SQL escaped quote: ""
                if i + 1 < length and sql[i + 1] == '"':

                    result.append(sql[i + 1])
                    i += 2
                    continue

                in_double_quote = False

            i += 1
            continue


        # -------------------------------------------------
        # Handle backtick identifiers
        # -------------------------------------------------
        if in_backtick:

            result.append(char)

            if char == "`":

                # MySQL escaped backtick: ``
                if i + 1 < length and sql[i + 1] == "`":

                    result.append(sql[i + 1])
                    i += 2
                    continue

                in_backtick = False

            i += 1
            continue


        # -------------------------------------------------
        # Start quoted string / identifier
        # -------------------------------------------------
        if char == "'":

            in_single_quote = True
            result.append(char)
            i += 1
            continue


        if char == '"':

            in_double_quote = True
            result.append(char)
            i += 1
            continue


        if char == "`":

            in_backtick = True
            result.append(char)
            i += 1
            continue


        # -------------------------------------------------
        # Single-line comment: --
        # -------------------------------------------------
        if char == "-" and i + 1 < length and sql[i + 1] == "-":

            i += 2

            while i < length and sql[i] not in ("\n", "\r"):

                i += 1

            result.append(" ")
            continue


        # -------------------------------------------------
        # Single-line comment: #
        # -------------------------------------------------
        if char == "#":

            i += 1

            while i < length and sql[i] not in ("\n", "\r"):

                i += 1

            result.append(" ")
            continue


        # -------------------------------------------------
        # Multi-line comment: /* ... */
        # -------------------------------------------------
        if char == "/" and i + 1 < length and sql[i + 1] == "*":

            i += 2

            while i + 1 < length:

                if sql[i] == "*" and sql[i + 1] == "/":

                    i += 2
                    break

                i += 1

            result.append(" ")
            continue


        # -------------------------------------------------
        # Normal character
        # -------------------------------------------------
        result.append(char)
        i += 1


    return "".join(result)


def validate_sql(sql):
    """
    Validate AI-generated SQL before it is sent to MySQL.

    Returns:
        (True, "SQL is valid.") when the query passes validation.

        (False, "reason") when the query is rejected.
    """

    # ---------------------------------------------------------
    # 1. Check that SQL was actually provided
    # ---------------------------------------------------------

    if not sql or not sql.strip():
        return False, "SQL query is empty."


    # ---------------------------------------------------------
    # 2. Remove leading/trailing whitespace
    # ---------------------------------------------------------

    sql = sql.strip()


    # ---------------------------------------------------------
    # 3. Remove Markdown code fences
    # ---------------------------------------------------------

    if sql.lower().startswith("```sql"):

        sql = sql[6:]

    elif sql.startswith("```"):

        sql = sql[3:]


    if sql.endswith("```"):

        sql = sql[:-3]


    sql = sql.strip()


    # ---------------------------------------------------------
    # 4. Remove SQL comments before security checks
    # ---------------------------------------------------------

    # This prevents comment-based bypasses such as:
    #
    # INTO/**/OUTFILE
    #
    # or:
    #
    # SE/**/LECT
    #
    # while preserving content inside quoted strings.

    sql_without_comments = strip_sql_comments(sql).strip()


    # ---------------------------------------------------------
    # 5. Only SELECT queries are allowed
    # ---------------------------------------------------------

    if not re.match(
        r"^\s*SELECT\b",
        sql_without_comments,
        re.IGNORECASE
    ):
        return False, "Only SELECT queries are allowed."


    # ---------------------------------------------------------
    # 6. Prevent multiple SQL statements
    # ---------------------------------------------------------

    statements = [
        statement.strip()
        for statement in sql_without_comments.split(";")
        if statement.strip()
    ]

    if len(statements) > 1:
        return False, "Multiple SQL statements are not allowed."


    # ---------------------------------------------------------
    # 7. Check for forbidden SQL commands
    # ---------------------------------------------------------

    sql_upper = sql_without_comments.upper()

    for keyword in FORBIDDEN_KEYWORDS:

        pattern = rf"\b{keyword}\b"

        if re.search(
            pattern,
            sql_upper
        ):
            return False, (
                f"Forbidden SQL command detected: {keyword}"
            )


    # ---------------------------------------------------------
    # 8. Block SELECT operations that can write data/files
    # ---------------------------------------------------------

    # MySQL:
    #
    # SELECT ... INTO OUTFILE
    # SELECT ... INTO DUMPFILE
    #
    # are not acceptable for a read-only analytics agent.

    if re.search(
        r"\bINTO\s+OUTFILE\b",
        sql_without_comments,
        re.IGNORECASE
    ):
        return False, (
            "SELECT INTO OUTFILE is not allowed."
        )


    if re.search(
        r"\bINTO\s+DUMPFILE\b",
        sql_without_comments,
        re.IGNORECASE
    ):
        return False, (
            "SELECT INTO DUMPFILE is not allowed."
        )


    # ---------------------------------------------------------
    # 9. Block SELECT FOR UPDATE
    # ---------------------------------------------------------

    if re.search(
        r"\bFOR\s+UPDATE\b",
        sql_without_comments,
        re.IGNORECASE
    ):
        return False, (
            "SELECT FOR UPDATE is not allowed."
        )


    # ---------------------------------------------------------
    # 10. Check that only approved views are referenced
    # ---------------------------------------------------------

    view_pattern = (
        r"\b(?:FROM|JOIN)\s+`?"
        r"([A-Za-z0-9_]+)"
        r"`?"
    )

    referenced_views = re.findall(
        view_pattern,
        sql_without_comments,
        re.IGNORECASE
    )


    for view in referenced_views:

        if view not in ALLOWED_VIEWS:
            return False, (
                f"Unauthorized table or view detected: {view}"
            )


    # ---------------------------------------------------------
    # 11. Require at least one approved view
    # ---------------------------------------------------------

    if not referenced_views:
        return False, (
            "No approved database view was referenced."
        )


    # ---------------------------------------------------------
    # 12. If everything passes, SQL is considered valid
    # ---------------------------------------------------------

    return True, "SQL is valid."


if __name__ == "__main__":

    # ---------------------------------------------------------
    # Test 1: Safe SQL
    # ---------------------------------------------------------

    safe_sql = """
    SELECT Country, Revenue
    FROM vw_country_performance
    ORDER BY Revenue DESC
    LIMIT 1;
    """

    is_valid, message = validate_sql(
        safe_sql
    )

    print("Test 1 - Safe SQL")
    print("Valid:", is_valid)
    print("Message:", message)
    print()


    # ---------------------------------------------------------
    # Test 2: Dangerous SQL
    # ---------------------------------------------------------

    dangerous_sql = """
    DROP TABLE sales;
    """

    is_valid, message = validate_sql(
        dangerous_sql
    )

    print("Test 2 - Dangerous SQL")
    print("Valid:", is_valid)
    print("Message:", message)
    print()


    # ---------------------------------------------------------
    # Test 3: Unauthorized table
    # ---------------------------------------------------------

    unauthorized_sql = """
    SELECT *
    FROM customers;
    """

    is_valid, message = validate_sql(
        unauthorized_sql
    )

    print("Test 3 - Unauthorized Table")
    print("Valid:", is_valid)
    print("Message:", message)
    print()


    # ---------------------------------------------------------
    # Test 4: SELECT INTO OUTFILE
    # ---------------------------------------------------------

    outfile_sql = """
    SELECT *
    FROM vw_customer_performance
    INTO OUTFILE 'test.csv';
    """

    is_valid, message = validate_sql(
        outfile_sql
    )

    print("Test 4 - SELECT INTO OUTFILE")
    print("Valid:", is_valid)
    print("Message:", message)
    print()


    # ---------------------------------------------------------
    # Test 5: SELECT INTO DUMPFILE
    # ---------------------------------------------------------

    dumpfile_sql = """
    SELECT *
    FROM vw_customer_performance
    INTO DUMPFILE 'test.bin';
    """

    is_valid, message = validate_sql(
        dumpfile_sql
    )

    print("Test 5 - SELECT INTO DUMPFILE")
    print("Valid:", is_valid)
    print("Message:", message)
    print()


    # ---------------------------------------------------------
    # Test 6: Comment-bypass attempt
    # ---------------------------------------------------------

    comment_bypass_sql = """
    SELECT *
    FROM vw_customer_performance
    INTO/**/OUTFILE 'test.csv';
    """

    is_valid, message = validate_sql(
        comment_bypass_sql
    )

    print("Test 6 - Comment Bypass")
    print("Valid:", is_valid)
    print("Message:", message)

