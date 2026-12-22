import sys
import subprocess


# =========================================================
# REVENUE INTELLIGENCE AGENT
# MASTER REGRESSION RUNNER
# =========================================================

LOCAL_TESTS = [
    "test_regression.py",
    "test_security_regression.py",
    "test_insight_regression.py",
    "test_edge_cases.py",
    "test_openai_error_handling.py",
    "test_store_ranking_regression.py",
]

LIVE_TESTS = [
    "test_llm_regression.py",
    "test_grounding_regression.py",
]

# Expected test counts based on current test suites.
EXPECTED_LOCAL_TESTS = 163
EXPECTED_LIVE_TESTS = 7
EXPECTED_FULL_TESTS = EXPECTED_LOCAL_TESTS + EXPECTED_LIVE_TESTS


# =========================================================
# RUN INDIVIDUAL TEST FILE
# =========================================================

def run_test(test_file):
    print("=" * 70)
    print(f"RUNNING: {test_file}")
    print("=" * 70)

    try:
        result = subprocess.run(
            [sys.executable, test_file],
            capture_output=False,
            check=False
        )

        print()

        if result.returncode == 0:
            print(f"PASS: {test_file}")
        else:
            print(f"FAIL: {test_file}")
            print(f"Exit code: {result.returncode}")

        print()
        return result.returncode

    except Exception as error:
        print(f"ERROR running {test_file}")
        print(f"{type(error).__name__}: {error}")
        print()
        return 1


# =========================================================
# MAIN REGRESSION RUNNER
# =========================================================

def main():
    run_live = "--live" in sys.argv

    tests_to_run = list(LOCAL_TESTS)

    if run_live:
        tests_to_run.extend(LIVE_TESTS)

    expected_baseline = (
        EXPECTED_FULL_TESTS
        if run_live
        else EXPECTED_LOCAL_TESTS
    )

    print("=" * 70)
    print("REVENUE INTELLIGENCE AGENT")
    print("MASTER REGRESSION RUNNER")
    print("=" * 70)

    if run_live:
        print("Mode: FULL REGRESSION")
        print("Includes live OpenAI API tests.")
    else:
        print("Mode: LOCAL REGRESSION")
        print("Live OpenAI tests are skipped.")
        print("Use --live to include them.")

    print(f"Test files to run: {len(tests_to_run)}")
    print(f"Expected test baseline: {expected_baseline}")
    print("Note: baseline is the expected total from the listed suites; pass/fail is determined by each test file exit code.")
    print()

    failed_tests = []

    # -----------------------------------------------------
    # Execute all selected test files
    # -----------------------------------------------------

    for test_file in tests_to_run:
        return_code = run_test(test_file)

        if return_code != 0:
            failed_tests.append(test_file)

    # -----------------------------------------------------
    # Final summary
    # -----------------------------------------------------

    print("=" * 70)
    print("REGRESSION SUMMARY")
    print("=" * 70)

    print(f"Test files executed: {len(tests_to_run)}")
    print(f"Expected test baseline: {expected_baseline}")
    print("Note: baseline is the expected total from the listed suites; pass/fail is determined by each test file exit code.")

    if failed_tests:
        print("RESULT: FAILED")
        print()
        print("Failed test files:")

        for test_file in failed_tests:
            print(f" - {test_file}")

        sys.exit(1)

    print("RESULT: PASSED")
    print()

    if run_live:
        print("All local and live regression suites passed.")
        print(
            f"Expected baseline: "
            f"{EXPECTED_FULL_TESTS}/{EXPECTED_FULL_TESTS} tests."
        )
    else:
        print("All local regression suites passed.")
        print(
            f"Expected baseline: "
            f"{EXPECTED_LOCAL_TESTS}/{EXPECTED_LOCAL_TESTS} tests."
        )
        print()
        print("Live OpenAI tests were not run.")
        print("Run: python run_regression2.py --live")


# =========================================================
# ENTRY POINT
# =========================================================

if __name__ == "__main__":
    main()
