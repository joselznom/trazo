"""The issues that `trazo diagram check` and `trazo table check` find, and how both print them."""

from __future__ import annotations

from typing import Any

Issue = dict[str, Any]


def issue(level: str, code: str, element: str | None, message: str) -> Issue:
    return {"level": level, "code": code, "id": element, "message": message}


def format_issue(item: Issue) -> str:
    where = f" [{item['id']}]" if item.get("id") else ""
    return f"  {item['level']}: {item['code']}{where}: {item['message']}"


class Checked:
    """A diagram or a table with the issues found in it."""

    issues: list[Issue]

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i["level"] == "error"]

    @property
    def warnings(self) -> list[Issue]:
        return [i for i in self.issues if i["level"] == "warning"]


def report(name: str, checked: Checked) -> None:
    for item in checked.issues:
        print(format_issue(item))
    status = "FAIL" if checked.errors else "ok"
    print(f"{name}: {status} ({len(checked.errors)} error(s), {len(checked.warnings)} warning(s))")
