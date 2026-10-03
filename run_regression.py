import sys
import subprocess


LOCAL_TESTS = [
    "test_regression.py",
    "test_security_regression.py",
    "test_insight_regression.py",
    "test_edge_cases.py",
]

LIVE_TESTS = [
    "test_llm_regression.py",
    "test_grounding_regression.py",
]


def run_test(test_file):
    print("=" * 70)
    print(f"RUNNING: {test_file}")
    print("=" * 70)

    result = subprocess.run(
        [sys.executable, test_file],
        capture_output=False
    )

    print()

    if result.returncode == 0:
        print(f"PASS: {test_file}")
    else:
        print(f"FAIL: {test_file}")

    print()

    return result.returncode


def main():
    run_live = "--live" in sys.argv

    tests_to_run = list(LOCAL_TESTS)

    if run_live:
        tests_to_run.extend(LIVE_TESTS)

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
    print()

    failed_tests = []

    for test_file in tests_to_run:
        return_code = run_test(test_file)

        if return_code != 0:
            failed_tests.append(test_file)

    print("=" * 70)
    print("REGRESSION SUMMARY")
    print("=" * 70)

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
        print("Expected baseline: 151/151 tests.")
    else:
        print("All local regression suites passed.")
        print("Expected baseline: 144/144 tests.")
        print()
        print("Live OpenAI tests were not run.")
        print("Run: python run_regression.py --live")


if __name__ == "__main__":
    main()