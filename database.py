
import os

import mysql.connector
from dotenv import load_dotenv


# ---------------------------------------------------------
# Load environment variables from .env
# ---------------------------------------------------------
load_dotenv()


def run_query(sql):
    """
    Execute a validated read-only SQL query against the
    Revenue Intelligence database.

    The query results are returned as dictionaries so that
    downstream components know the exact column associated
    with each value.

    Example:

        [
            {
                "Total_Revenue": 55755479.59,
                "Total_Orders": 26326
            }
        ]

    Parameters:
        sql (str): Validated SQL SELECT query.

    Returns:
        list[dict]: Query results with column names.
    """

    connection = None
    cursor = None

    try:

        # -------------------------------------------------
        # Create database connection
        # -------------------------------------------------
        connection = mysql.connector.connect(
            host=os.getenv("DB_HOST"),
            port=os.getenv("DB_PORT"),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
            database=os.getenv("DB_NAME")
        )


        # -------------------------------------------------
        # Create cursor
        # -------------------------------------------------
        cursor = connection.cursor()


        # -------------------------------------------------
        # Execute validated read-only query
        # -------------------------------------------------
        cursor.execute(sql)


        # -------------------------------------------------
        # Get column names returned by the query
        # -------------------------------------------------
        column_names = [
            column[0]
            for column in cursor.description
        ]


        # -------------------------------------------------
        # Fetch query results
        # -------------------------------------------------
        rows = cursor.fetchall()


        # -------------------------------------------------
        # Convert each row into a dictionary.
        #
        # This preserves the relationship between:
        #
        #     column name → value
        #
        # so the insight generator never has to guess
        # what a value represents.
        # -------------------------------------------------
        results = [
            dict(
                zip(
                    column_names,
                    row
                )
            )
            for row in rows
        ]


        return results

    finally:

        # -------------------------------------------------
        # Always close cursor
        # -------------------------------------------------
        if cursor is not None:
            cursor.close()


        # -------------------------------------------------
        # Always close database connection
        # -------------------------------------------------
        if connection is not None:
            connection.close()


if __name__ == "__main__":

    # -----------------------------------------------------
    # Simple database connection test
    #
    # Use an approved analytical view.
    # -----------------------------------------------------

    test_sql = """
    SELECT Country, Revenue
    FROM vw_country_performance
    ORDER BY Revenue DESC
    LIMIT 1;
    """


    try:

        results = run_query(
            test_sql
        )


        print("Database test successful!")

        print("\nResults:")

        for row in results:
            print(row)


    except Exception as error:

        print("Database test failed.")
        print("Error:", error)

