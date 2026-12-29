# SPDX-License-Identifier: GPL-3.0-or-later
"""
Tests for empty_values.py.
"""

import pytest

from i18n_check.check.empty_values import (
    empty_values_check,
    get_empty_value_keys,
)

from ..test_utils import (
    fail_checks_src_json,
    pass_checks_src_json,
)


@pytest.mark.parametrize(
    "input_dict,expected_output",
    [
        ({}, []),
        (pass_checks_src_json, []),
        (fail_checks_src_json, ["i18n.test_file.empty_value"]),
        (
            {
                "i18n.z_empty": "",
                "i18n.a_whitespace": "   ",
                "i18n.m_tabs_newline": "\t\n",
                "i18n.non_empty": "Hello",
            },
            ["i18n.a_whitespace", "i18n.m_tabs_newline", "i18n.z_empty"],
        ),
        (
            {
                "i18n.nested": {"nested_key": ""},
                "i18n.valid": "Value",
            },
            [],
        ),
    ],
)
def test_get_empty_value_keys(
    input_dict: dict[str, str], expected_output: list[str]
) -> None:
    """
    Test get_empty_value_keys with various scenarios.
    """
    assert get_empty_value_keys(input_dict) == expected_output


def test_empty_values_check_fail_frontend(capsys) -> None:
    """
    Test that the failing test frontend triggers an empty-values error.
    """
    empty_keys = get_empty_value_keys(fail_checks_src_json)
    assert "i18n.test_file.empty_value" in empty_keys

    with pytest.raises(SystemExit) as exc_info:
        empty_values_check(empty_value_keys=empty_keys)

    assert exc_info.value.code == 1
    output = capsys.readouterr().out
    assert "❌ empty-values error:" in output
    assert "i18n.test_file.empty_value" in output


def test_empty_values_check_fail_all_checks_enabled(capsys) -> None:
    """
    Test that empty_values_check raises ValueError when all_checks_enabled is True.
    """
    empty_keys = get_empty_value_keys(fail_checks_src_json)

    with pytest.raises(ValueError, match="The empty values i18n check has failed."):
        empty_values_check(empty_value_keys=empty_keys, all_checks_enabled=True)

    output = capsys.readouterr().out
    assert "i18n.test_file.empty_value" in output


def test_empty_values_check_pass_frontend(capsys) -> None:
    """
    Test that the passing test frontend passes the empty-values check.
    """
    empty_keys = get_empty_value_keys(pass_checks_src_json)
    assert empty_keys == []

    result = empty_values_check(empty_value_keys=empty_keys)
    assert result is True
    output = capsys.readouterr().out
    assert "✅ empty-values success: No empty i18n values found" in output


if __name__ == "__main__":
    pytest.main()
