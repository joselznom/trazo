"""The Declarations group of the submission report when a declaration includes other files."""

import shutil
import unittest

from _submission_project import COUNTS, SubmissionProject

from trazo import submission_check


@unittest.skipUnless(shutil.which("pandoc"), "needs Pandoc")
class IncludedDeclarationTests(SubmissionProject, unittest.TestCase):
    def test_declaration_completeness_expands_includes_and_keeps_source_location(self):
        self.write("empty.md", "")
        self.write("manuscript/declarations/declarations.md",
                   "# Declarations\n\n## Ethics {#decl-ethics}\n\n!include empty.md\n")
        self.bind(self.project())
        item = self.groups(submission_check.report(lambda: dict(COUNTS)))["declarations"][0]
        self.assertEqual((item["status"], item["detail"]), ("error", "Empty"))
        self.assertEqual((item["file"], item["line"], item["hash"]),
                         ("manuscript/declarations/declarations.md", 3, "decl-ethics"))

    def included_placeholders(self, grant):
        self.write("parts/grant.md", grant)
        self.write("parts/funder.md", "By [TODO: funder].\n")
        self.write("manuscript/declarations/declarations.md", "# Declarations\n\n## Funding {#decl-funding}\n\n"
                   "!include parts/grant.md\n\n!include parts/funder.md\n")
        self.bind(self.project())
        groups = self.groups(submission_check.report(lambda: dict(COUNTS)))
        self.assertEqual([(item["value"], item["detail"]) for item in groups["declarations"]],
                         [("[TODO: number]", "Contains a placeholder")])
        return [item["label"] for item in groups["placeholders"] if item["file"].startswith("parts/")]

    def test_a_placeholder_included_by_a_declaration_is_reported_once(self):
        self.write("parts/nested.md", "Part of [TODO: programme].\n")
        self.assertEqual(self.included_placeholders("Grant [TODO: number].\n\n!include parts/nested.md\n"), [])

    def test_placeholders_after_an_included_heading_ends_the_declaration_are_reported(self):
        found = self.included_placeholders("Grant [TODO: number].\n\n## Notes\n\n[TODO: other section]\n")
        self.assertLessEqual({"parts/grant.md:5", "parts/funder.md:1"}, set(found))

    def test_a_commented_include_is_reported_when_the_declaration_has_another_placeholder(self):
        self.write("parts/data.md", "Data at [TODO: url].\n")
        self.write("manuscript/main/01_intro.md", "# Introduction\n\n!include parts/data.md\n")
        self.assertEqual(self.included_placeholders("Grant [TODO: number].\n\n<!--\n!include parts/data.md\n-->\n"),
                         ["parts/data.md:1"])

    def test_a_placeholder_the_declaration_only_includes_in_a_comment_is_reported(self):
        self.write("parts/data.md", "Data at [TODO: url].\n")
        self.write("manuscript/main/01_intro.md", "# Introduction\n\n!include parts/data.md\n")
        self.write("manuscript/declarations/declarations.md", "# Declarations\n\n## Data {#decl-data}\n\n"
                   "Available.\n\n<!--\n!include parts/data.md\n-->\n")
        self.bind(self.project())
        groups = self.groups(submission_check.report(lambda: dict(COUNTS)))
        self.assertEqual([item["detail"] for item in groups["declarations"]], ["Filled"])
        self.assertIn(("parts/data.md:1", "[TODO: url]"),
                      [(item["label"], item["value"]) for item in groups["placeholders"]])


if __name__ == "__main__":
    unittest.main()
