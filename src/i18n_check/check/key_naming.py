# SPDX-License-Identifier: GPL-3.0-or-later
"""
Check if the i18n-src file has invalid keys given the files in which they're used.

If yes, suggest new names for the keys based on the lowest possible file level usage.

Examples
--------
Run the following script in terminal:

>>> i18n-check -kn
>>> i18n-check -kn -f  # to fix key naming automatically
"""

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

from rich import print as rprint

from i18n_check.check.repeat_keys import check_file_keys_repeated
from i18n_check.check.sorted_keys import check_file_keys_sorted
from i18n_check.utils import (
    collect_files_to_check,
    collect_source_and_search_dir_files_to_fix,
    config_file_types_to_check,
    config_global_directories_to_skip,
    config_global_files_to_skip,
    config_i18n_directory,
    config_i18n_src_file,
    config_key_naming_directories_to_skip,
    config_key_naming_files_to_skip,
    config_key_naming_regexes_to_ignore,
    config_nonexistent_keys_search_directories,
    config_repeat_keys_active,
    config_sorted_keys_active,
    config_src_directories,
    filter_valid_key_parts,
    fmt_singular_or_plural,
    get_all_json_files,
    path_to_valid_key,
    read_json_file,
    replace_text_in_file,
)

# MARK: Paths / Files

i18n_src_dict = read_json_file(file_path=config_i18n_src_file)

# MARK: Key-Files Dict


def _return_filepath_from_src_directory(filepath: str, src_directory: str):
    """
    Return the passed filepath relative to the passed src_directory.

    # Note: The filepath is definitely in the src_directory.

    Parameters
    ----------
    filepath : str
        A string representation of the filepath.

    src_directory : str
        A string representation of one of the project source directories.

    Returns
    -------
    str
        The file path proceeding from the given src_directory.
    """
    filepath_from_src = filepath.split(src_directory)[1]
    filepath_from_src = filepath_from_src[1:]
    for file_type in config_file_types_to_check:
        filepath_from_src = filepath_from_src.replace(file_type, "")

    return filepath_from_src


def _derive_key_to_file_dict(
    all_keys: list[str],
    files_to_check_contents: dict[str, str],
    src_directories: list[Path],
):
    """
    Derive a dictionary of i18n keys to their corresponding files.

    Parameters
    ----------
    all_keys : list[str]
        All i18n keys from the i18n source file.

    files_to_check_contents : dict[str, str]
        A map of files to their contents.

    src_directories : list[Path]
        The source directory where the files are located.

    Returns
    -------
    dict[str, list[str]]
        A dictionary where keys are i18n keys and values are lists of file paths where those keys are used.
        Note: At this stage the dictionary does include empty lists, which represent unused keys.
    """
    key_file_dict: dict[str, list[str]] = defaultdict(list)
    for k in all_keys:
        key_file_dict[k] = []
        for f, c in files_to_check_contents.items():
            if k in c:
                for d in src_directories:
                    if str(d) in f:
                        filepath_from_src = _return_filepath_from_src_directory(
                            filepath=f, src_directory=str(d)
                        )

                        key_file_dict[k].append(filepath_from_src)

    return key_file_dict


def map_keys_to_files(
    i18n_src_dict: dict[str, str] = i18n_src_dict,
    src_directories: list[Path] = config_src_directories,
) -> dict[str, list[str]]:
    """
    Map i18n keys to the files they are used in.

    Parameters
    ----------
    i18n_src_dict : dict[str, str]
        The dictionary containing i18n source keys and their associated values.

    src_directories : list[Path]
        The source directory where the files are located.

    Returns
    -------
    dict[str, list[str]]
        A dictionary where keys are i18n keys and values are lists of file paths where those keys are used.
    """
    files_to_check = collect_files_to_check(
        directories=src_directories,
        file_types_to_check=config_file_types_to_check,
        directories_to_skip=config_key_naming_directories_to_skip,
        files_to_skip=config_key_naming_files_to_skip,
    )

    files_to_check_contents: dict[str, str] = {}
    for frontend_file in files_to_check:
        with open(frontend_file, "r", encoding="utf-8") as f:
            files_to_check_contents[frontend_file] = f.read()

    all_keys = list(i18n_src_dict.keys())
    key_to_file_dict = _derive_key_to_file_dict(
        all_keys=all_keys,
        files_to_check_contents=files_to_check_contents,
        src_directories=src_directories,
    )

    # Note: This removes empty lists that are unused keys as this is handled by i18n_check_unused_keys.
    return {k: list(set(v)) for k, v in key_to_file_dict.items() if len(v) > 0}


# MARK: Reduce Keys


def _ignore_key(key: str, keys_to_ignore_regex: list[str]) -> bool:
    """
    Derive whether the key being checked is within the patterns to ignore.

    Parameters
    ----------
    key : str
        The key to that might be ignored if it matches the patterns to skip.

    keys_to_ignore_regex : list[str]
        A list of regex patterns to match with keys that should be ignored during validation.
        Keys matching any of these patterns will be skipped during the audit.
        For backward compatibility, a single string is also accepted and will be converted to a list.

    Returns
    -------
    bool
        Whether the key should be ignored or not in the invalid keys check.
    """
    return any(pattern and re.search(pattern, key) for pattern in keys_to_ignore_regex)


def _filter_key_file_dict(
    keys_to_ignore_regex: list[str] | None, key_file_dict: dict[str, list[str]]
) -> dict[str, list[str]]:
    """
    Build and filter key file dictionary.

    Parameters
    ----------
    keys_to_ignore_regex : list[str] | None
        A list of regex patterns to match with keys that should be ignored during validation.

    key_file_dict : dict[str, list[str]]
        A dictionary where keys are i18n keys and values are lists of file paths where those keys are used.

    Returns
    -------
    dict[str, list[str]]
        Returns a filtered key file dictionary.
    """
    return (
        {
            k: v
            for k, v in key_file_dict.items()
            if not _ignore_key(key=k, keys_to_ignore_regex=keys_to_ignore_regex)
        }
        if keys_to_ignore_regex
        else key_file_dict
    )


def _get_ideal_key_base_single_path(file_path: str) -> str:
    """
    Derive the ideal key base from a single path.

    Parameters
    ----------
    file_path : str
        The file path where i18n key is used.

    Returns
    -------
    str
        The ideal key base derived from the file path with a trailing period.
    """
    formatted_potential_key = path_to_valid_key(file_path)
    potential_key_parts = formatted_potential_key.split(".")
    # Is the part in the last key part such that it's a parent directory that's included in the file name.
    valid_key_parts = filter_valid_key_parts(potential_key_parts)
    # Get rid of repeat key parts for files that are the same name as their directory.
    valid_key_parts = [p for p in valid_key_parts if valid_key_parts.count(p) == 1]
    return ".".join(valid_key_parts) + "."


def _get_ideal_key_base_multiple_paths(file_paths: list[str]) -> str:
    """
    Derive the ideal key base from multiple file paths.

    Finds the common parts across all file paths and builds the ideal key
    base from them. Inserts ``_global`` where the paths diverge.

    Parameters
    ----------
    file_paths : list[str]
        The file paths where the i18n key is used across multiple files.

    Returns
    -------
    str
        The ideal key base derived from the common parts of all file paths.
    """
    formatted_potential_keys = [path_to_valid_key(p) for p in file_paths]
    # Match all entries with their counterparts from other valid key parts.
    corresponding_valid_key_parts = list(
        zip(*(k.split(".") for k in formatted_potential_keys))
    )

    # Append all parts in order so long as all valid keys share the same part.
    extended_key_base = ""
    global_added = False
    for current_parts in corresponding_valid_key_parts:
        if len(set(current_parts)) != 1 and not global_added:
            extended_key_base += "_global."
            global_added = True

        if len(set(current_parts)) == 1:
            extended_key_base += f"{current_parts[0]}."

    extended_key_base_split = extended_key_base.split()
    # Don't include a key part if it's included in the final one (i.e. organizational sub dir).
    valid_key_parts = filter_valid_key_parts(extended_key_base_split)
    return ".".join(valid_key_parts)


def _find_invalid_key_names(file_paths: list[str]) -> str:
    """
    Derive the ideal key base from one or more file paths.

    Delegates to ``_get_ideal_key_base_single_path`` if the key is used in one
    file, or ``_get_ideal_key_base_multiple_paths`` if used across several files.

    Parameters
    ----------
    file_paths : list[str]
        The file paths where the i18n key is used.

    Returns
    -------
    str
        The ideal key base derived from the given file paths.
    """
    if len(file_paths) == 1:
        return _get_ideal_key_base_single_path(file_paths[0])

    return _get_ideal_key_base_multiple_paths(file_paths)


def audit_invalid_i18n_key_names(
    key_file_dict: dict[str, list[str]],
    keys_to_ignore_regex: list[str] | None = None,
) -> dict[str, str]:
    """
    Audit i18n keys for naming conventions.

    Parameters
    ----------
    key_file_dict : dict[str, list[str]]
        A dictionary where keys are i18n keys and values are lists of file paths where those keys are used.

    keys_to_ignore_regex : list[str] | None, default=None
        A list of regex patterns to match with keys that should be ignored during validation.
        Keys matching any of these patterns will be skipped during the audit.
        For backward compatibility, a single string is also accepted and will be converted to a list.

    Returns
    -------
    dict[str, str]
        A dictionary mapping keys that are not named correctly to their suggested corrections.
    """
    if keys_to_ignore_regex is None:
        keys_to_ignore_regex = []

    filtered_key_file_dict = _filter_key_file_dict(
        keys_to_ignore_regex=keys_to_ignore_regex, key_file_dict=key_file_dict
    )
    invalid_keys_by_name: dict[str, str] = {}
    for k, file_paths in filtered_key_file_dict.items():
        ideal_key_base = f"i18n.{_find_invalid_key_names(file_paths=file_paths)}"
        if k[: len(ideal_key_base)] != ideal_key_base:
            invalid_keys_by_name[k] = f"{ideal_key_base}{k.split('.')[-1]}"

    return invalid_keys_by_name


# MARK: Error Outputs


def _create_message_format(invalid_keys: dict[str, str], keys: str, key: str) -> str:
    """
    Create message format based on the length of keys.

    Parameters
    ----------
    invalid_keys : dict[str,str]
        A dictionary mapping invalid keys to their corrected format.

    keys : str
        A string value as a message if the dictionary has more than one key.

    key : str
        A string value as a message if the dictionary has one key.

    Returns
    -------
    str
        A finalized string for message format.
    """
    if len(invalid_keys) > 1:
        return keys
    return key


def _print_invalid_keys(
    invalid_keys_by_name: dict,
    invalid_keys_by_name_error: str,
    fix: bool,
    all_checks_enabled: bool,
) -> None:
    """
    Print the results of key formatting check and exit if issues are found.

    Parameters
    ----------
    invalid_keys_by_name : dict
        A dictionary mapping invalid keys to their correct order.

    invalid_keys_by_name_error : str
        A string to print when invalid formatted keys are found.

    fix : bool
        If True, automatically corrects the invalid key formats in the source files.

    all_checks_enabled : bool
        Whether all checks are being ran by the CLI.

    Returns
    -------
    None
        Prints invalid formatted keys, raises ValueError and Terminates if invalid otherwise prints the validated message.

    Raises
    ------
    ValueError, sys.exit(1)
        An error is raised and the system prints error details if there are invalid keys by format.
    """
    if invalid_keys_by_name:
        rprint(f"\n[red] {invalid_keys_by_name_error} [/red]")

        if not fix:
            rprint(
                "\n[yellow]💡 Tip: You can automatically fix invalid key names by running the --key-naming (-kn) check with the --fix (-f) flag.[/yellow]\n"
            )

            if all_checks_enabled:
                raise ValueError("The key naming i18n check has failed.")

            else:
                sys.exit(1)
    else:
        rprint(
            "[green]✅ key-naming success: All i18n keys are named correctly in the i18n-src file.[/green]"
        )


def _sort_local_files(config_sorted_keys_active: bool, json_files: list[str]) -> None:
    """
    Check and sort the local files.

    Parameters
    ----------
    config_sorted_keys_active : bool
        Global boolean flag to sort local files.

    json_files : list[str]
        List of json_files required to be sorted.

    Returns
    -------
    None
        Checks, then sorts the local files if required, otherwise skips necessary repeated files.
    """
    if config_sorted_keys_active:
        for json_file in json_files:
            locale_dict = read_json_file(json_file)
            is_sorted, _ = check_file_keys_sorted(locale_dict)

            if not is_sorted:
                if (
                    config_repeat_keys_active
                    and not check_file_keys_repeated(json_file)[1]
                ):
                    sorted_locale_dict = dict(sorted(locale_dict.items()))

                    with open(json_file, "w", encoding="utf-8") as lf:
                        json.dump(sorted_locale_dict, lf, indent=2, ensure_ascii=False)
                        lf.write("\n")

                else:
                    rprint(
                        "\n[yellow]⚠️  Note: JSON key sorting skipped as there are repeat keys (i18n-check -rk)[/yellow]"
                    )


def invalid_key_names_check_and_fix(
    invalid_keys_by_name: dict[str, str],
    all_checks_enabled: bool = False,
    fix: bool = False,
) -> bool:
    """
    Report and correct invalid i18n key names based on their naming conventions.

    Parameters
    ----------
    invalid_keys_by_name : dict[str, str]
        A dictionary mapping i18n keys that are not named correctly to their suggested corrections.

    all_checks_enabled : bool, optional, default=False
        Whether all checks are being ran by the CLI.

    fix : bool, optional, default=False
        If True, automatically corrects the invalid key names in the source files.

    Returns
    -------
    bool
        True if the check is successful.

    Raises
    ------
    ValueError, sys.exit(1)
        An error is raised and the system prints error details if there are invalid keys by name.
    """
    invalid_keys_by_name_string = "".join(
        f"\n{k} -> {v}" for k, v in sorted(invalid_keys_by_name.items())
    )
    is_or_are = fmt_singular_or_plural(c=len(invalid_keys_by_name), s="is", p="are")
    key_is_or_keys_are = fmt_singular_or_plural(
        c=len(invalid_keys_by_name),
        s="key that is",
        p="keys that are",
    )
    key_or_keys = fmt_singular_or_plural(c=len(invalid_keys_by_name), s="key", p="keys")

    invalid_keys_by_name_error = f"""❌ key-naming error: There {is_or_are} {len(invalid_keys_by_name)} i18n {key_is_or_keys_are} not named correctly.
Please rename the following {key_or_keys} \\[current_key -> suggested_correction]:\n{invalid_keys_by_name_string}"""

    _print_invalid_keys(
        invalid_keys_by_name, invalid_keys_by_name_error, fix, all_checks_enabled
    )

    if fix and invalid_keys_by_name:
        files_to_fix = collect_source_and_search_dir_files_to_fix(
            src_directories=config_src_directories,
            search_directories=config_nonexistent_keys_search_directories,
            file_types_to_check=config_file_types_to_check,
            directories_to_skip=config_global_directories_to_skip,
            files_to_skip=config_global_files_to_skip,  # global to fix all instances
        )

        json_files = get_all_json_files(directory=config_i18n_directory)
        all_files_to_fix = json_files + files_to_fix

        # If incorrect key, replace it with the suggested key and give feedback with the replacement.
        for current, correct in invalid_keys_by_name.items():
            for f in all_files_to_fix:
                replace_text_in_file(path=f, old=current, new=correct)

        # Sort all locale files if the sorted-keys and repeat-keys checks are activated.
        _sort_local_files(config_sorted_keys_active, json_files)

        if all_checks_enabled:
            raise ValueError("The invalid keys i18n check has failed.")

        else:
            sys.exit(1)

    return True


# MARK: Variables

invalid_keys_key_file_dict = map_keys_to_files(
    i18n_src_dict=i18n_src_dict,
    src_directories=config_src_directories,
)
invalid_keys_by_name = audit_invalid_i18n_key_names(
    key_file_dict=invalid_keys_key_file_dict,
    keys_to_ignore_regex=config_key_naming_regexes_to_ignore,
)
