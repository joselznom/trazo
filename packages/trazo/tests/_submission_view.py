"""Shared setup for the browser tests of the Submission menu and view: a report the server answers with."""

from collections.abc import Callable
from typing import Any
from unittest.mock import patch

from _preview_browser import PreviewBrowserTestCase

from trazo import preview

Report = dict[str, Any]


class SubmissionReportCase(PreviewBrowserTestCase):
    REPORT: Report = {
        "kind": "article", "errors": 2, "warnings": 1,
        "journal": {"journal": "", "guidelines": "", "title_page": "manuscript", "declarations": "end"},
        "placements": "Title page in the manuscript · Declarations at the end of the manuscript",
        "groups": [
            {"id": "journal", "label": "Journal", "items": [
                {"status": "warn", "label": "Journal", "value": "Not set", "detail": "Set [submission] journal"}]},
            {"id": "limits", "label": "Limits", "items": [
                {"status": "error", "label": "Main text", "value": "120 / 100 words", "detail": "20 over the limit",
                 "doc": "manuscript"},
                {"status": "ok", "label": "Figures", "value": "2 / 6", "detail": "4 left", "doc": "manuscript",
                 "view": "figures"}]},
            {"id": "metadata", "label": "Metadata", "items": [
                {"status": "ok", "label": "Authors", "value": "Ana", "detail": "Edit manuscript/metadata.yaml",
                 "doc": "manuscript", "file": "manuscript/metadata.yaml", "block": "front"},
                {"status": "ok", "label": "Keywords", "value": "term", "detail": "Edit manuscript/metadata.yaml",
                 "doc": "manuscript", "file": "manuscript/metadata.yaml", "block": "keywords"}]},
            {"id": "declarations", "label": "Declarations", "items": [
                {"status": "info", "label": "Funding", "value": "", "detail": "Type into the journal's form",
                 "doc": "manuscript", "hash": "intro"},
                {"status": "ok", "label": "Data", "value": "", "detail": "Filled", "doc": "supplementary",
                 "file": "manuscript/supplementary/S1_methods.md", "line": 3, "edit": True, "hash": "intro"}]},
            {"id": "placeholders", "label": "Placeholders", "items": [
                {"status": "error", "label": "manuscript/main/01_introduction.md:3", "value": "[TODO: x]",
                 "detail": "", "file": "manuscript/main/01_introduction.md", "line": 3, "doc": "manuscript",
                 "edit": True, "section": "Introduction"}]}],
        "fields": [{"label": "Abstract", "text": "Objectives: one “quoted”.\n\nResults: two.", "form_only": False},
                   {"label": "Funding", "text": "Grant 42.", "form_only": True},
                   {"label": "Short title", "text": "", "form_only": False}],
    }

    def serve_report(self, report: Report | Callable[[bool, float | None], Report]) -> list[bool]:
        """GET /__submission answers `report`, or `report(fields, fresh)` if it
        is a function (without fields for ?fields=0); returns the asked fields flags."""
        asked: list[bool] = []

        def fake(fields: bool = True, fresh: float | None = None) -> Report:
            asked.append(fields)
            answer = report(fields, fresh) if callable(report) else report
            return {key: value for key, value in answer.items() if fields or key != "fields"}
        patcher = patch.object(preview, "submission_report", fake)
        patcher.start()
        self.addCleanup(patcher.stop)
        return asked
