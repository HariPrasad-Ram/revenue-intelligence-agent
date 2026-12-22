
import os

import mysql.connector
import sqlglot
from sqlglot.tokens import TokenType
from dotenv import load_dotenv

from sql_validator import validate_sql


# =========================================================
# REVENUE INTELLIGENCE AGENT
# DATABASE EXECUTION LAYER
# =========================================================

load_dotenv()


# =========================================================
# EXECUTION SECURITY CONFIGURATION
# =========================================================

EXPECTED_DB_USER = "revenue_agent"
EXPECTED_DB_ACCOUNT = "revenue_agent@localhost"

MAX_RESULT_ROWS = 1000

MAX_EXECUTION_TIME_MS = 15000

CONNECTION_TIMEOUT_SECONDS = 10
READ_TIMEOUT_SECONDS = 30
WRITE_TIMEOUT_SECONDS = 15


# =========================================================
# CUSTOM DATABASE EXCEPTION
# =========================================================

class DatabaseExecutionError(RuntimeError):
    """Controlled database execution error."""


# =========================================================
# MARKDOWN FENCE NORMALIZATION
# =========================================================

def remove_markdown_fences(sql):
    """
    Remove optional Markdown SQL code fences.
    """

    sql = sql.strip()

    if not sql.startswith("```"):
        return sql

    lines = sql.splitlines()

    if lines and lines[0].strip().lower() in {
        "```",
        "```sql",
        "```mysql",
    }:
        lines = lines[1:]

    if lines and lines[-1].strip() == "```":
        lines = lines[:-1]

    return "\n".join(lines).strip()


# =========================================================
# TOP-LEVEL SELECT DETECTION
# =========================================================

def add_execution_timeout_hint(sql):
    """
    Insert a trusted MySQL MAX_EXECUTION_TIME hint
    immediately after the outermost SELECT keyword.

    Handles:
        Normal SELECT
        CTE queries
        UNION queries

    This function must only be called after SQL validation.
    """

    try:
        tokens = sqlglot.tokenize(
            sql,
            read="mysql"
        )

    except Exception as error:

        raise DatabaseExecutionError(
            "Unable to prepare SQL for execution."
        ) from error

    depth = 0
    select_token = None

    for token in tokens:

        if token.token_type == TokenType.L_PAREN:

            depth += 1
            continue

        if token.token_type == TokenType.R_PAREN:

            depth -= 1

            if depth < 0:
                break

            continue

        if (
            token.token_type == TokenType.SELECT
            and depth == 0
        ):

            select_token = token
            break

    if select_token is None:

        raise DatabaseExecutionError(
            "Unable to identify the main SELECT statement."
        )

    insertion_position = select_token.end + 1

    hint = (
        f" /*+ MAX_EXECUTION_TIME("
        f"{MAX_EXECUTION_TIME_MS}) */"
    )

    return (
        sql[:insertion_position]
        + hint
        + sql[insertion_position:]
    )


# =========================================================
# DATABASE CONFIGURATION
# =========================================================

def get_database_config():
    """
    Read and validate database configuration.

    The application must connect using the restricted
    revenue_agent account, never an administrative account.
    """

    required_variables = [
        "DB_HOST",
        "DB_USER",
        "DB_NAME",
    ]

    missing_variables = [
        variable
        for variable in required_variables
        if not os.getenv(variable)
    ]

    if missing_variables:

        raise DatabaseExecutionError(
            "Missing database configuration: "
            + ", ".join(missing_variables)
        )

    db_user = os.getenv("DB_USER")

    if db_user != EXPECTED_DB_USER:

        raise DatabaseExecutionError(
            "The application must use the restricted "
            "revenue_agent database account."
        )

    try:

        db_port = int(
            os.getenv("DB_PORT", "3306")
        )

    except ValueError as error:

        raise DatabaseExecutionError(
            "Invalid database port configuration."
        ) from error

    return {
        "host": os.getenv("DB_HOST"),
        "port": db_port,
        "user": db_user,
        "password": os.getenv("DB_PASSWORD", ""),
        "database": os.getenv("DB_NAME"),
        "connection_timeout": CONNECTION_TIMEOUT_SECONDS,
        "read_timeout": READ_TIMEOUT_SECONDS,
        "write_timeout": WRITE_TIMEOUT_SECONDS,
        "autocommit": True,
    }


# =========================================================
# APPLICATION ACCOUNT VERIFICATION
# =========================================================

def verify_application_account(cursor):
    """
    Verify the effective MySQL account.

    This prevents accidental execution through a more
    privileged database account.
    """

    cursor.execute(
        "SELECT CURRENT_USER() AS effective_account"
    )

    result = cursor.fetchone()

    if not result:

        raise DatabaseExecutionError(
            "Unable to verify the database account."
        )

    effective_account = result["effective_account"]

    if effective_account != EXPECTED_DB_ACCOUNT:

        raise DatabaseExecutionError(
            "Database access denied: unexpected effective "
            "MySQL account."
        )


# =========================================================
# BOUNDED RESULT RETRIEVAL
# =========================================================

def fetch_limited_results(cursor):
    """
    Fetch at most MAX_RESULT_ROWS results.

    One additional row is requested to detect overflow.

    Oversized results are rejected rather than silently
    truncated. Remaining rows are discarded in batches
    to release the unbuffered cursor cleanly.
    """

    rows = cursor.fetchmany(
        size=MAX_RESULT_ROWS + 1
    )

    if len(rows) > MAX_RESULT_ROWS:

        # Discard remaining rows in bounded batches.
        # Do not store the discarded results in memory.
        while True:

            batch = cursor.fetchmany(
                size=MAX_RESULT_ROWS
            )

            if not batch:
                break

        raise DatabaseExecutionError(
            f"Query returned more than {MAX_RESULT_ROWS} rows. "
            "Please narrow the question or request a smaller "
            "result set."
        )

    return rows


# =========================================================
# MAIN DATABASE QUERY FUNCTION
# =========================================================

def run_query(sql):
    """
    Execute a validated read-only SQL query.

    Security controls:

    1. SQL validator runs at the database boundary.
    2. Only the restricted application account is permitted.
    3. A MySQL execution-time hint limits SELECT execution.
    4. Connection, read and write timeouts are configured.
    5. Results are limited to MAX_RESULT_ROWS.
    6. Oversized results are rejected.
    7. Cursor and connection are always closed.

    Returns:
        list[dict]: Query results.

    Raises:
        DatabaseExecutionError: On validation, execution,
        configuration, timeout or result-size failures.
    """

    connection = None
    cursor = None

    # -----------------------------------------------------
    # STEP 1: Validate SQL before opening a connection
    # -----------------------------------------------------

    is_valid, validation_message = validate_sql(sql)

    if not is_valid:

        raise DatabaseExecutionError(
            f"SQL validation rejected the query: "
            f"{validation_message}"
        )

    # -----------------------------------------------------
    # STEP 2: Normalize the validated SQL
    # -----------------------------------------------------

    sql = remove_markdown_fences(sql)

    # -----------------------------------------------------
    # STEP 3: Add trusted execution timeout hint
    # -----------------------------------------------------

    execution_sql = add_execution_timeout_hint(sql)

    try:

        # -------------------------------------------------
        # STEP 4: Connect using restricted account
        # -------------------------------------------------

        database_config = get_database_config()

        connection = mysql.connector.connect(
            **database_config
        )

        # -------------------------------------------------
        # STEP 5: Create unbuffered dictionary cursor
        # -------------------------------------------------

        cursor = connection.cursor(
            dictionary=True,
            buffered=False
        )

        # -------------------------------------------------
        # STEP 6: Verify effective MySQL account
        # -------------------------------------------------

        verify_application_account(cursor)

        # -------------------------------------------------
        # STEP 7: Execute validated SQL
        # -------------------------------------------------

        cursor.execute(execution_sql)

        # -------------------------------------------------
        # STEP 8: Validate result metadata
        # -------------------------------------------------

        if cursor.description is None:

            raise DatabaseExecutionError(
                "The executed query did not return a result set."
            )

        # -------------------------------------------------
        # STEP 9: Fetch results with row limit
        # -------------------------------------------------

        results = fetch_limited_results(cursor)

        return results

    except DatabaseExecutionError:

        raise

    except mysql.connector.Error as error:

        # -------------------------------------------------
        # MySQL execution errors
        # -------------------------------------------------

        if getattr(error, "errno", None) == 3024:

            raise DatabaseExecutionError(
                "The database query exceeded the "
                "15-second execution limit."
            ) from error

        if getattr(error, "errno", None) in (2013, 2055):

            raise DatabaseExecutionError(
                "The database connection was interrupted "
                "or timed out."
            ) from error

        error_number = getattr(
            error,
            "errno",
            "unknown"
        )

        raise DatabaseExecutionError(
            f"Database operation failed "
            f"(MySQL error {error_number})."
        ) from error

    except Exception as error:

        raise DatabaseExecutionError(
            "Unexpected database execution error."
        ) from error

    finally:

        # -------------------------------------------------
        # STEP 10: Close cursor
        # -------------------------------------------------

        if cursor is not None:

            try:
                cursor.close()

            except Exception:
                pass

        # -------------------------------------------------
        # STEP 11: Close connection
        # -------------------------------------------------

        if connection is not None:

            try:
                connection.close()

            except Exception:
                pass


# =========================================================
# MANUAL DATABASE CONNECTION TEST
# =========================================================

if __name__ == "__main__":

    print("\n========================================")
    print("DATABASE EXECUTION SECURITY TEST")
    print("========================================")

    test_sql = """
        SELECT Country, Revenue
        FROM vw_country_performance
        ORDER BY Revenue DESC
        LIMIT 1;
    """

    try:

        results = run_query(test_sql)

        print("\nDatabase test successful!")

        print("\nResults:")

        for row in results:
            print(row)

    except Exception as error:

        print("\nDatabase test failed.")
        print("Reason:", error)
