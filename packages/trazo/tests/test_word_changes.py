"""Tests for Word (.docx) review extraction (`trazo review word`)."""

import io
import json
import shutil
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path

import _support  # noqa: F401  (sets TRAZO_ROOT before trazo is imported)

from trazo import review, word_changes

CONTENT_TYPES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Override PartName="/word/document.xml" '
    'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
    '<Override PartName="/word/comments.xml" '
    'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.comments+xml"/>'
    '</Types>'
)
ROOT_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" '
    'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
    'Target="word/document.xml"/>'
    '</Relationships>'
)
DOC_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" '
    'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/comments" '
    'Target="comments.xml"/>'
    '</Relationships>'
)


def make_docx(path: Path, body_xml: str, comments_xml: str = "", extended_xml: str = "") -> Path:
    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml">'
        f'<w:body>{body_xml}</w:body></w:document>'
    )
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("[Content_Types].xml", CONTENT_TYPES)
        archive.writestr("_rels/.rels", ROOT_RELS)
        archive.writestr("word/_rels/document.xml.rels", DOC_RELS)
        archive.writestr("word/document.xml", document)
        if comments_xml:
            archive.writestr("word/comments.xml", comments_xml)
        if extended_xml:
            archive.writestr("word/commentsExtended.xml", extended_xml)
    return path


class WordChangesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="trazo-word-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_extracts_open_threads_filters_resolved_and_catches_tracked_changes(self):
        body = (
            '<w:p><w:pPr><w:pStyle w:val="Title"/></w:pPr>'
            '<w:commentRangeStart w:id="1"/>'
            '<w:r><w:t>Study Title</w:t></w:r>'
            '<w:commentRangeEnd w:id="1"/><w:r><w:commentReference w:id="1"/></w:r></w:p>'
            '<w:p>'
            '<w:r><w:t xml:space="preserve">We enrolled </w:t></w:r>'
            '<w:del w:id="10" w:author="Ana" w:date="2026-11-10T10:00:00Z">'
            '<w:r><w:delText>40</w:delText></w:r></w:del>'
            '<w:ins w:id="11" w:author="Ana" w:date="2026-11-10T10:01:00Z">'
            '<w:r><w:t>42</w:t></w:r></w:ins>'
            '<w:r><w:t xml:space="preserve"> </w:t></w:r>'
            '<w:commentRangeStart w:id="2"/>'
            '<w:r><w:rPr><w:highlight w:val="yellow"/></w:rPr><w:t>patients</w:t></w:r>'
            '<w:commentRangeEnd w:id="2"/><w:r><w:commentReference w:id="2"/></w:r>'
            '<w:commentRangeStart w:id="3"/><w:commentRangeEnd w:id="3"/>'
            '<w:r><w:commentReference w:id="3"/></w:r>'
            '</w:p>'
        )
        comments = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w:comments xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
            'xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml">'
            '<w:comment w:id="1" w:author="Jose" w:date="2026-11-01T09:00:00Z">'
            '<w:p w14:paraId="AAAA0001"><w:r><w:t>Shorten title?</w:t></w:r></w:p></w:comment>'
            '<w:comment w:id="2" w:author="Ana" w:date="2026-11-10T10:05:00Z">'
            '<w:p w14:paraId="BBBB0002"><w:r><w:t>Check inclusion criteria.</w:t></w:r></w:p></w:comment>'
            '<w:comment w:id="3" w:author="Jose" w:date="2026-11-10T10:10:00Z">'
            '<w:p w14:paraId="CCCC0003"><w:r><w:t>Confirmed in Methods.</w:t></w:r></w:p></w:comment>'
            '</w:comments>'
        )
        extended = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w15:commentsEx xmlns:w15="http://schemas.microsoft.com/office/word/2012/wordml">'
            '<w15:commentEx w15:paraId="AAAA0001" w15:done="1"/>'
            '<w15:commentEx w15:paraId="BBBB0002" w15:done="0"/>'
            '<w15:commentEx w15:paraId="CCCC0003" w15:paraIdParent="BBBB0002" w15:done="0"/>'
            '</w15:commentsEx>'
        )
        docx = make_docx(self.tmp / "reviewed.docx", body, comments, extended)

        report = word_changes.extract(docx)
        self.assertEqual(report["counts"]["insertions"], 1)
        self.assertEqual(report["counts"]["deletions"], 1)
        self.assertEqual(report["counts"]["highlights"], 1)
        self.assertEqual(report["counts"]["total_comments"], 3)
        self.assertEqual(report["counts"]["open_threads"], 1)
        self.assertEqual(report["counts"]["resolved_threads"], 1)

        threads = report["comments"]
        self.assertEqual(len(threads), 1)
        self.assertEqual(threads[0]["id"], "2")
        self.assertEqual(threads[0]["quote"], "patients")
        self.assertEqual(threads[0]["text"], "Check inclusion criteria.")
        self.assertEqual(len(threads[0]["replies"]), 1)
        self.assertEqual(threads[0]["replies"][0]["id"], "3")
        self.assertEqual(threads[0]["replies"][0]["text"], "Confirmed in Methods.")

        self.assertTrue(any("{.insertion" in line and "{.deletion" in line for line in report["tracked_lines"]))

        all_report = word_changes.extract(docx, all_comments=True)
        self.assertEqual([t["id"] for t in all_report["comments"]], ["1", "2"])
        self.assertEqual(all_report["comments"][0]["quote"], "Study Title")
        self.assertTrue(all_report["comments"][0]["resolved"])

    def test_base_diff_catches_untracked_edits_and_cli_json_works(self):
        base = make_docx(
            self.tmp / "base.docx",
            '<w:p><w:r><w:t>Original methods paragraph.</w:t></w:r></w:p>',
        )
        edited = make_docx(
            self.tmp / "edited.docx",
            '<w:p><w:r><w:t>Revised methods paragraph with clarity.</w:t></w:r></w:p>',
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = review.main(["word", str(edited), "--base", str(base), "--json"])
        self.assertEqual(code, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(data["counts"]["insertions"], 0)
        self.assertTrue(any("-Original methods paragraph." in line for line in data["diff"]))
        self.assertTrue(any("+Revised methods paragraph with clarity." in line for line in data["diff"]))

    def test_invalid_file_raises_word_error(self):
        bad = self.tmp / "not-a-docx.docx"
        bad.write_text("plain text", encoding="utf-8")
        with self.assertRaises(word_changes.WordError):
            word_changes.extract(bad)


if __name__ == "__main__":
    unittest.main()
