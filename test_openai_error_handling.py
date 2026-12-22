"""Offline tests for OpenAI API error handling in sql_generator.py.

Run from the project directory with:
    python test_openai_error_handling.py

All API calls are mocked. This file does not send requests to OpenAI.
"""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from openai import (
    APITimeoutError,
    APIConnectionError,
    RateLimitError,
    APIStatusError,
)

import sql_generator


# Minimal request/response stand-ins accepted by the installed OpenAI SDK.
_FAKE_REQUEST = SimpleNamespace()
_FAKE_RESPONSE_429 = SimpleNamespace(
    status_code=429,
    request=_FAKE_REQUEST,
    headers={},
)
_FAKE_RESPONSE_500 = SimpleNamespace(
    status_code=500,
    request=_FAKE_REQUEST,
    headers={},
)


class TestOpenAIErrorHandling(unittest.TestCase):
    """Verify each OpenAI exception is converted to a safe RuntimeError."""

    def assert_api_error_is_translated(self, api_error, expected_message):
        # The patch prevents a real network request and avoids API usage.
        with patch.object(
            sql_generator.client.responses,
            "create",
            side_effect=api_error,
        ) as mocked_create:
            with self.assertRaises(RuntimeError) as captured:
                sql_generator.generate_sql(
                    "Summarize revenue by country for 2020"
                )

        self.assertIn(expected_message, str(captured.exception))
        self.assertIs(captured.exception.__cause__, api_error)
        mocked_create.assert_called_once()

    def test_timeout_error(self):
        error = APITimeoutError(request=_FAKE_REQUEST)
        self.assert_api_error_is_translated(
            error,
            "OpenAI API request timed out",
        )

    def test_connection_error(self):
        error = APIConnectionError(
            message="Test connection failure",
            request=_FAKE_REQUEST,
        )
        self.assert_api_error_is_translated(
            error,
            "OpenAI API connection failed",
        )

    def test_rate_limit_error(self):
        error = RateLimitError(
            "Test rate limit",
            response=_FAKE_RESPONSE_429,
            body=None,
        )
        self.assert_api_error_is_translated(
            error,
            "OpenAI API rate limit or quota error",
        )

    def test_api_status_error(self):
        error = APIStatusError(
            "Test server error",
            response=_FAKE_RESPONSE_500,
            body=None,
        )
        self.assert_api_error_is_translated(
            error,
            "OpenAI API returned HTTP status 500",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
