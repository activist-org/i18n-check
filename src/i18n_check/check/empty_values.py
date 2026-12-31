# SPDX-License-Identifier: GPL-3.0-or-later
"""
Check if the i18n-src file has empty string values.

If yes, report the keys with empty values so they can be filled in or removed.

Examples
--------
Run the following script in terminal:

>>> i18n-check -ev
>>> i18n-check -ev -f  # to delete empty values automatically
"""

import json
import sys
from pathlib import Path

from rich import print as rprint

from i18n_check.utils import (
    config_i18n_directory,
    config_i18n_src_file,
    config_i18n_src_file_name,
    fmt_singular_or_plural,
    get_all_json_files,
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


# MARK: Empty Values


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

        rprint(
            "\n[yellow]💡 Tip: You can automatically delete empty value keys by running the --empty-values (-ev) check with the --delete (-d) flag.[/yellow]"
        )

        if all_checks_enabled:
            raise ValueError("The empty values i18n check has failed.")

        else:
            sys.exit(1)

    else:
        rprint(
            f"[green]✅ empty-values success: No empty i18n values found in the {config_i18n_src_file_name} i18n source file.[/green]"
        )

    return True


# MARK: Delete Values


def _delete_empty_value_keys_from_target_files(
    json_files: list[str], empty_value_keys: list[str]
) -> int:
    """
    Delete empty-value source keys from target localization JSON files.

    Parameters
    ----------
    json_files : list[str]
        A list of JSON file paths to update.

    empty_value_keys : list[str]
        A list of keys with empty values to delete.

    Returns
    -------
    int
        The number of target JSON files that were modified.
    """
    target_files_updated = 0
    for file_path in json_files:
        if Path(file_path).resolve() == Path(config_i18n_src_file).resolve():
            continue

        target_data = read_json_file(file_path=file_path)
        keys_removed = False

        for key in empty_value_keys:
            if key in target_data:
                del target_data[key]
                keys_removed = True

        if keys_removed:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(target_data, f, indent=2, ensure_ascii=False)
                f.write("\n")
            target_files_updated += 1

    return target_files_updated


def empty_values_check_and_delete(
    empty_value_keys: list[str], all_checks_enabled: bool = False
) -> bool:
    """
    Delete keys with empty values from source and target JSON files.

    Parameters
    ----------
    empty_value_keys : list[str]
        A list of i18n keys that have empty string values.

    all_checks_enabled : bool, optional, default=False
        Whether all checks are being ran by the CLI.

    Returns
    -------
    bool
        True if the operation is successful.

    Raises
    ------
    ValueError, sys.exit(1)
        An error is raised and the system prints error details if there are issues with file operations.
    """
    if not empty_value_keys:
        rprint(
            "[green]✅ empty-values delete success: No empty value keys to delete.[/green]"
        )
        return True

    try:
        src_data = read_json_file(file_path=config_i18n_src_file)

        for key in empty_value_keys:
            if key in src_data:
                del src_data[key]

        with open(config_i18n_src_file, "w", encoding="utf-8") as f:
            json.dump(src_data, f, indent=2, ensure_ascii=False)
            f.write("\n")

        json_files = get_all_json_files(directory=config_i18n_directory)
        target_files_updated = _delete_empty_value_keys_from_target_files(
            json_files=json_files, empty_value_keys=empty_value_keys
        )

        # Check if sorted-keys is enabled and sort files if needed.
        try:
            from i18n_check.utils import config

            if config.get("checks", {}).get("sorted-keys", {}).get("active", False):
                from i18n_check.check.sorted_keys import fix_sorted_keys

                for file_path in json_files:
                    fix_sorted_keys(file_path)

                rprint(
                    "[green]✨ Files sorted alphabetically as sorted-keys check is enabled.[/green]"
                )

        except Exception:
            # If sorting fails, continue - deletion was successful.
            pass

        key_or_keys = fmt_singular_or_plural(c=len(empty_value_keys), s="key", p="keys")
        file_or_files = fmt_singular_or_plural(
            c=target_files_updated, s="file", p="files"
        )

        rprint(
            f"[green]✅ empty-values delete success: Removed {len(empty_value_keys)} empty value {key_or_keys} "
            f"from the i18n source file and {target_files_updated} target {file_or_files}.[/green]"
        )

        return True

    except Exception as e:
        error_message = (
            f"[red]❌ empty-values delete error: Failed to delete keys. {str(e)}[/red]"
        )
        rprint(error_message)

        if all_checks_enabled:
            raise ValueError("The empty values delete operation has failed.")

        else:
            sys.exit(1)


# MARK: Variables

empty_value_keys = get_empty_value_keys(i18n_src_dict=i18n_src_dict)
