# SPDX-License-Identifier: GPL-3.0-or-later
"""
Tests for empty_values.py.
"""

from unittest.mock import patch

import pytest

from i18n_check.check.empty_values import (
    empty_values_check,
    empty_values_check_and_delete,
    get_empty_value_keys,
)
from i18n_check.utils import read_json_file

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
    assert "💡 Tip: You can automatically delete empty value keys" in output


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


def test_empty_values_check_and_delete_no_keys(capsys) -> None:
    """
    Test that delete reports success cleanly when there are no empty value keys.
    """
    result = empty_values_check_and_delete(empty_value_keys=[])
    assert result is True
    output = capsys.readouterr().out
    assert "✅ empty-values delete success: No empty value keys to delete." in output


def test_empty_values_delete_removes_keys_from_json_files(tmp_path, capsys) -> None:
    """
    Test that delete functionality removes empty-value keys from source and target JSON files.
    """
    i18n_dir = tmp_path / "i18n"
    i18n_dir.mkdir(parents=True)

    src_file = i18n_dir / "test_src.json"
    src_file.write_text(
        "{\n"
        '  "i18n.valid_key": "Valid value",\n'
        '  "i18n.empty_key": "",\n'
        '  "i18n.whitespace_key": "   "\n'
        "}\n",
        encoding="utf-8",
    )

    target_file = i18n_dir / "test_target.json"
    target_file.write_text(
        "{\n"
        '  "i18n.valid_key": "Valid target value",\n'
        '  "i18n.empty_key": "Target value",\n'
        '  "i18n.whitespace_key": "Target whitespace value"\n'
        "}\n",
        encoding="utf-8",
    )

    with (
        patch("i18n_check.check.empty_values.config_i18n_src_file", src_file),
        patch("i18n_check.check.empty_values.config_i18n_directory", i18n_dir),
    ):
        empty_keys = get_empty_value_keys(read_json_file(src_file))
        assert empty_keys == ["i18n.empty_key", "i18n.whitespace_key"]

        result = empty_values_check_and_delete(empty_value_keys=empty_keys)
        assert result is True

        updated_src = read_json_file(src_file)
        updated_target = read_json_file(target_file)

        assert updated_src == {"i18n.valid_key": "Valid value"}
        assert updated_target == {"i18n.valid_key": "Valid target value"}

    output = capsys.readouterr().out
    assert "Removed 2 empty value keys" in output
    assert "1 target file" in output


if __name__ == "__main__":
    pytest.main()
