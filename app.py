
from sql_generator import generate_sql
from sql_validator import validate_sql
from database import run_query
from insight_generator import generate_insight


def run_agent(user_question):
    """
    Run the complete Revenue Intelligence Agent pipeline.

    Pipeline:
        User Question
            ↓
        SQL Generation
            ↓
        SQL Validation
            ↓
        Database Execution
            ↓
        Business Insight
    """

    # ---------------------------------------------------------
    # STEP 0: Validate user input
    # ---------------------------------------------------------

    if not user_question or not user_question.strip():

        print("\nPlease enter a business question.")

        return


    user_question = user_question.strip()


    # ---------------------------------------------------------
    # STEP 1: Generate SQL from the user's question
    # ---------------------------------------------------------

    print("\nGenerating SQL...")

    try:

        sql = generate_sql(
            user_question
        )

    except Exception as error:

        print("\nUnable to generate a safe SQL query.")
        print("Reason:", error)

        return


    print("\nGenerated SQL:")
    print(sql)


    # ---------------------------------------------------------
    # STEP 1B: Handle explicit refusal
    # ---------------------------------------------------------

    # A refusal is not SQL and should not be reported as
    # an ordinary SQL-validation error.

    if sql and sql.strip().upper().startswith("REFUSAL:"):

        print("\nRequest cannot be processed.")

        print(
            "Reason:",
            sql.strip()[len("REFUSAL:"):].strip()
        )

        return


    # ---------------------------------------------------------
    # STEP 2: Validate generated SQL
    # ---------------------------------------------------------

    print("\nValidating SQL...")

    try:

        is_valid, validation_message = validate_sql(
            sql
        )

    except Exception as error:

        print("\nSQL validation failed unexpectedly.")
        print("Reason:", error)

        return


    if not is_valid:

        print("\nSQL validation failed.")
        print("Reason:", validation_message)

        return


    print("SQL validation passed.")


    # ---------------------------------------------------------
    # STEP 3: Execute validated SQL
    # ---------------------------------------------------------

    print("\nExecuting SQL...")

    try:

        results = run_query(
            sql
        )

    except Exception as error:

        print("\nDatabase execution failed.")
        print("Reason:", error)

        return


    # ---------------------------------------------------------
    # STEP 4: Display query results
    # ---------------------------------------------------------

    print("\nQuery Results:")
    print(results)


    # ---------------------------------------------------------
    # STEP 5: Generate business insight
    # ---------------------------------------------------------

    print("\nGenerating business insight...")

    try:

        insight = generate_insight(
            user_question,
            results
        )

    except Exception as error:

        print("\nBusiness insight generation failed.")
        print("Reason:", error)

        return


    # ---------------------------------------------------------
    # STEP 6: Display final business answer
    # ---------------------------------------------------------

    print("\n========================================")
    print("BUSINESS INSIGHT")
    print("========================================")

    print(insight)

    print("========================================")


if __name__ == "__main__":

    print("========================================")
    print("   REVENUE INTELLIGENCE AGENT")
    print("========================================")

    question = input(
        "\nAsk a business question: "
    )

    run_agent(
        question
    )

