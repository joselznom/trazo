"""The data file of a table: the schema of what the project's generator writes."""

from __future__ import annotations

import math
from collections.abc import Iterable
from typing import Any

from .table import NAME_RE, Checker, Issue, Table, TableError, data_path, is_composite, is_number, sha256_of, show

DATA_KEYS = {"schema_version", "generator", "inputs", "values", "records"}


def not_finite(value: Any) -> bool:
    """Whether a value is NaN or infinite, or holds such a number (json.dumps writes both)."""
    if isinstance(value, (dict, list)):
        return any(map(not_finite, value.values() if isinstance(value, dict) else value))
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


def digest(spec: Any) -> str | None:
    """The hash of the data file a spec names, also when the spec or the file has errors."""
    name = spec.get("data") if isinstance(spec, dict) else None
    return sha256_of(data_path(name)) if isinstance(name, str) and NAME_RE.match(name) else None


def check_maps(ops: list[dict[str, Any]], tables: Iterable[Table]) -> None:
    """Refuse maps.site.name.A unless 'site' is the only field it can name: the dot may belong to 'site.name'."""
    paths = [str(op.get("path")).split(".", 2) for op in ops]
    dotted = [parts for parts in paths if parts[0] == "maps" and "." in parts[-1]]
    fields = {field for table in tables for field in table.fields} if dotted else set()
    for parts in dotted:
        path = ".".join(parts)
        found = sorted(field for field in fields if path.startswith(f"maps.{field}."))
        if found != [parts[1]]:
            why = f"the fields {', '.join(map(repr, found))} fit it" if len(found) > 1 else f"the data has no field {parts[1]!r}"
            raise TableError(f"set {path}: {why}; for a field with a dot in its name, set the whole 'maps'")
