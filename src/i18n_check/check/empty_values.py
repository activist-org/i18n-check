# SPDX-License-Identifier: GPL-3.0-or-later
"""
Checks if the i18n-src file has empty string values.

If yes, report the keys with empty values so they can be filled in or removed.

Examples
--------
Run the following script in terminal:

>>> i18n-check -ev
"""

import sys

from rich import print as rprint

from i18n_check.utils import (
    config_i18n_src_file,
    config_i18n_src_file_name,
    fmt_singular_or_plural,
    read_json_file,
)

# MARK: Paths / Files

i18n_src_dict = read_json_file(file_path=config_i18n_src_file)

# MARK: Empty Values


def get_empty_value_keys(i18n_src_dict: dict[str, str]) -> list[str]:
    """
    Find keys with empty or whitespace-only string values in the i18n source dictionary.

    Parameters
    ----------
    i18n_src_dict : dict[str, str]
        The dictionary containing i18n keys and their associated values.

    Returns
    -------
    list[str]
        A sorted list of keys whose values are empty or contain only whitespace.
    """
    return sorted(
        k for k, v in i18n_src_dict.items() if isinstance(v, str) and v.strip() == ""
    )


# MARK: Error Outputs


def empty_values_check(
    empty_value_keys: list[str],
    all_checks_enabled: bool = False,
) -> bool:
    """
    Check and report if there are empty translation values.

    Parameters
    ----------
    empty_value_keys : list[str]
        A list of i18n keys that have empty string values.

    all_checks_enabled : bool, optional, default=False
        Whether all checks are being ran by the CLI.

    Returns
    -------
    bool
        True if the check is successful.

    Raises
    ------
    ValueError, sys.exit(1)
        An error is raised and the system prints error details if empty values are found.
    """
    if empty_value_keys:
        num_empty = len(empty_value_keys)
        is_or_are = fmt_singular_or_plural(c=num_empty, s="is", p="are")
        value_or_values = fmt_singular_or_plural(c=num_empty, s="value", p="values")
        key_or_keys = fmt_singular_or_plural(c=num_empty, s="key", p="keys")
        it_or_them = fmt_singular_or_plural(c=num_empty, s="it", p="them")

        error_message = "\n[red]"
        error_message += (
            f"❌ empty-values error: There {is_or_are} {num_empty} empty i18n "
            f"{value_or_values} present in the {config_i18n_src_file_name} i18n source file. "
            f"Please add a value for the following {key_or_keys} or remove {it_or_them}:"
        )
        error_message += (
            f"\n\nEmpty value {key_or_keys}: {', '.join(sorted(empty_value_keys))}"
        )
        error_message += "[/red]"

        rprint(error_message)

        if all_checks_enabled:
            raise ValueError("The empty values i18n check has failed.")

        else:
            sys.exit(1)

    else:
        rprint(
            f"[green]✅ empty-values success: No empty i18n values found in the {config_i18n_src_file_name} i18n source file.[/green]"
        )

    return True


# MARK: Variables

empty_value_keys = get_empty_value_keys(i18n_src_dict=i18n_src_dict)
