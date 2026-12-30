"""The data file of a table: the schema of what the project's generator writes."""

from __future__ import annotations

import math
from collections.abc import Iterable
from typing import Any

from .table import Checker, Issue, Table, TableError, is_composite, is_number, show

DATA_KEYS = {"schema_version", "generator", "inputs", "values", "records"}


def not_finite(value: Any) -> bool:
    """Whether a value is NaN or infinite, or holds such a number (json.dumps writes both)."""
    if isinstance(value, dict):
        return any(map(not_finite, value.values()))
    return isinstance(value, float) and not math.isfinite(value)


def check(checker: Checker, data: Any, name: str) -> list[Issue]:
    where = f"data {name}"
    if not checker.keys(data, DATA_KEYS, where, ("schema_version", "records")):
        return checker.issues
    checker.version(data, where, True)
    checker.string(data, "generator", where)
    inputs = data.get("inputs", {})
    if not isinstance(inputs, dict) or not all(isinstance(v, str) for v in inputs.values()):
        checker.error(where, f"{where}: inputs must map paths to sha256 strings")
    values = data.get("values", {})
    if not isinstance(values, dict):
        checker.error(where, f"{where}: values must be an object")
        values = {}
    for key, value in values.items():
        if not_finite(value):
            checker.error(where, f"{where}: value {key!r} is {show(value)}; write null for a missing value")
    records = data.get("records")
    if not isinstance(records, list):
        checker.error(where, f"{where}: records must be a list of objects")
        return checker.issues
    for i, record in enumerate(records):
        if not isinstance(record, dict):
            checker.error(where, f"{where}: record {i} must be an object")
            continue
        for field, value in record.items():
            if not (value is None or isinstance(value, str) or is_number(value)
                    or is_composite(value)):
                checker.error(where, f"{where}: record {i} field {field!r} is {show(value)}; "
                                     "a value is a string, number, null or an object of numbers")
            elif not_finite(value):
                checker.error(where, f"{where}: record {i} field {field!r} is {show(value)}; "
                                     "write null for a missing value")
    return checker.issues


def check_maps(ops: list[dict[str, Any]], tables: Iterable[Table]) -> None:
    """Refuse maps.site.name.A when the data has no field 'site': the dot may belong to the field."""
    paths = [str(op.get("path")).split(".", 2) for op in ops]
    dotted = [parts for parts in paths if parts[0] == "maps" and "." in parts[-1]]
    fields = {field for table in tables for field in table.fields} if dotted else set()
    for parts in dotted:
        if fields and parts[1] not in fields:
            raise TableError(f"set {'.'.join(parts)}: the data has no field {parts[1]!r}; "
                             "for a field with a dot in its name, set the whole 'maps' of the table")
