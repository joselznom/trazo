"""Extract tracked changes, highlights and comment threads from a Word (.docx) file.

Combines OOXML inspection (`word/document.xml`, `word/comments.xml`,
`word/commentsExtended.xml`) with Pandoc (`--track-changes=all|accept`) so
resolved Word comments are filtered out, reply threads stay grouped, title-block
comments are never dropped, and `#ref-KEY` citation links remain visible.
"""

from __future__ import annotations

import difflib
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

from . import processes
from .project import PROJECT

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
W14 = "{http://schemas.microsoft.com/office/word/2010/wordml}"
W15 = "{http://schemas.microsoft.com/office/word/2012/wordml}"
TRACKED_RE = re.compile(r"\{\.(?:insertion|deletion|paragraph-insertion|paragraph-deletion|mark)\b")
COMMENT_ATTR_RE = re.compile(r"\{\.comment-(?:start|end)\b[^}]*\}")
PANDOC_TIMEOUT = 120.0


class WordError(Exception):
    """A Word file could not be read or converted."""


def _comment_quotes(document: ET.Element) -> dict[str, str]:
    active: dict[str, list[str]] = {}
    quotes: dict[str, str] = {}
    for elem in document.iter():
        tag = elem.tag
        if tag == f"{W}commentRangeStart":
            if cid := elem.attrib.get(f"{W}id"):
                active.setdefault(cid, [])
        elif tag == f"{W}commentRangeEnd":
            if (cid := elem.attrib.get(f"{W}id")) and cid in active:
                quotes[cid] = " ".join("".join(active.pop(cid)).split())
        elif tag in (f"{W}t", f"{W}delText") and elem.text and active:
            for buf in active.values():
                buf.append(elem.text)
        elif tag in (f"{W}tab", f"{W}br", f"{W}p") and active:
            for buf in active.values():
                if buf and not buf[-1].endswith(" "):
                    buf.append(" ")
    for cid, buf in active.items():
        quotes[cid] = " ".join("".join(buf).split())
    return quotes


def _comment_threads(archive: zipfile.ZipFile, document: ET.Element) -> tuple[list[dict[str, Any]], int]:
    names = set(archive.namelist())
    if "word/comments.xml" not in names:
        return [], 0
    quotes = _comment_quotes(document)
    extended: dict[str, tuple[str | None, bool]] = {}
    if "word/commentsExtended.xml" in names:
        ext_root = ET.fromstring(archive.read("word/commentsExtended.xml"))
        for entry in ext_root.findall(f".//{W15}commentEx"):
            if pid := entry.attrib.get(f"{W15}paraId"):
                extended[pid] = (entry.attrib.get(f"{W15}paraIdParent"), entry.attrib.get(f"{W15}done") == "1")

    comments_root = ET.fromstring(archive.read("word/comments.xml"))
    raw: list[dict[str, Any]] = []
    para_to_id: dict[str, str] = {}
    for elem in comments_root.findall(f".//{W}comment"):
        cid = elem.attrib.get(f"{W}id", "")
        para_ids = [pid for p in elem.findall(f".//{W}p") if (pid := p.attrib.get(f"{W14}paraId"))]
        for pid in para_ids:
            para_to_id[pid] = cid
        parent_para: str | None = None
        resolved = False
        for pid in para_ids:
            if pid in extended:
                parent_para, resolved = extended[pid]
        text = " ".join("".join(elem.itertext()).split())
        raw.append({
            "id": cid,
            "author": elem.attrib.get(f"{W}author", ""),
            "date": elem.attrib.get(f"{W}date", ""),
            "text": text,
            "quote": quotes.get(cid, ""),
            "parent_para": parent_para,
            "resolved": resolved,
        })

    by_id = {item["id"]: item for item in raw}

    def root_of(cid: str) -> str:
        seen = {cid}
        current = cid
        while (parent_para := by_id[current]["parent_para"]) and (parent_id := para_to_id.get(parent_para)):
            if parent_id in seen or parent_id not in by_id:
                break
            seen.add(parent_id)
            current = parent_id
        return current

    threads: dict[str, dict[str, Any]] = {}
    for item in raw:
        root_id = root_of(item["id"])
        if root_id == item["id"]:
            threads[root_id] = {
                "id": item["id"],
                "author": item["author"],
                "date": item["date"],
                "resolved": item["resolved"],
                "quote": item["quote"],
                "text": item["text"],
                "replies": [],
            }
    for item in raw:
        root_id = root_of(item["id"])
        if root_id != item["id"] and root_id in threads:
            threads[root_id]["replies"].append({
                "id": item["id"],
                "author": item["author"],
                "date": item["date"],
                "text": item["text"],
            })
    ordered = sorted(threads.values(), key=lambda t: (0, int(t["id"])) if t["id"].isdigit() else (1, t["id"]))
    return ordered, len(raw)


def _strip_comment_spans(line: str) -> str:
    while match := COMMENT_ATTR_RE.search(line):
        close = match.start() - 1
        if close < 0 or line[close] != "]":
            break
        depth, pos = 1, close - 1
        while pos >= 0 and depth > 0:
            if line[pos] == "]":
                depth += 1
            elif line[pos] == "[":
                depth -= 1
            pos -= 1
        if depth != 0:
            break
        line = line[: pos + 1] + line[match.end() :]
    return line


def _pandoc_markdown(path: Path, mode: str, pandoc: list[str]) -> list[str]:
    command = [*pandoc, f"--track-changes={mode}", str(path), "-t", "markdown", "--wrap=none"]
    try:
        result = processes.run(command, text=True, timeout=PANDOC_TIMEOUT)
    except (OSError, processes.Timeout) as exc:
        raise WordError(f"pandoc failed on {path}: {exc}") from exc
    if result.returncode:
        detail = (result.stderr or result.stdout).strip()
        raise WordError(f"pandoc exited with {result.returncode} on {path}: {detail}")
    return str(result.stdout).splitlines()


def extract(
    docx_path: str | Path,
    *,
    base_path: str | Path | None = None,
    all_comments: bool = False,
    pandoc: list[str] | None = None,
) -> dict[str, Any]:
    """Inspect `docx_path` and optionally diff accepted text against `base_path`."""
    path = Path(docx_path)
    if not path.is_file():
        raise WordError(f"{path} does not exist")
    try:
        with zipfile.ZipFile(path) as archive:
            if "word/document.xml" not in archive.namelist():
                raise WordError(f"{path} is not a Word document (missing word/document.xml)")
            document = ET.fromstring(archive.read("word/document.xml"))
            threads, total_comments = _comment_threads(archive, document)
    except (zipfile.BadZipFile, ET.ParseError, OSError) as exc:
        raise WordError(f"cannot read {path}: {exc}") from exc

    counts = {
        "insertions": len(document.findall(f".//{W}ins")),
        "deletions": len(document.findall(f".//{W}del")),
        "moves": len(document.findall(f".//{W}moveFrom")) + len(document.findall(f".//{W}moveTo")),
        "highlights": len(document.findall(f".//{W}highlight")),
        "total_comments": total_comments,
        "open_threads": sum(1 for t in threads if not t["resolved"]),
        "resolved_threads": sum(1 for t in threads if t["resolved"]),
    }
    shown_threads = threads if all_comments else [t for t in threads if not t["resolved"]]

    pandoc_cmd = pandoc if pandoc is not None else PROJECT.command("pandoc")
    all_lines = _pandoc_markdown(path, "all", pandoc_cmd)
    tracked_lines = [clean for line in all_lines if TRACKED_RE.search(clean := _strip_comment_spans(line))]

    diff_lines: list[str] = []
    if base_path is not None:
        base = Path(base_path)
        if not base.is_file():
            raise WordError(f"base file {base} does not exist")
        base_md = _pandoc_markdown(base, "accept", pandoc_cmd)
        new_md = _pandoc_markdown(path, "accept", pandoc_cmd)
        diff_lines = list(difflib.unified_diff(
            base_md, new_md, fromfile=base.name, tofile=path.name, n=1, lineterm="",
        ))

    return {
        "file": str(path),
        "base": str(base_path) if base_path is not None else None,
        "counts": counts,
        "comments": shown_threads,
        "tracked_lines": tracked_lines,
        "diff": diff_lines,
    }


def format_report(report: dict[str, Any]) -> str:
    """Plain-text summary for CLI output."""
    c = report["counts"]
    lines = [
        f"Word review: {report['file']}",
        (f"Tracked changes: {c['insertions']} insertion(s), {c['deletions']} deletion(s), "
         f"{c['moves']} move(s), {c['highlights']} highlight(s)"),
        (f"Comments: {c['open_threads']} open thread(s), {c['resolved_threads']} resolved "
         f"({c['total_comments']} total)"),
    ]
    if report["comments"]:
        lines.append("\nComments:")
        for thread in report["comments"]:
            state = "resolved" if thread["resolved"] else "open"
            header = f"  [{thread['id']}] {state} | {thread['author']} ({thread['date']})"
            lines.append(header)
            if thread["quote"]:
                lines.append(f"    on: {thread['quote']!r}")
            lines.append(f"    {thread['text']}")
            for reply in thread["replies"]:
                lines.append(f"    reply [{reply['id']}] {reply['author']}: {reply['text']}")
    if report["tracked_lines"]:
        lines.append(f"\nTracked-change / highlight paragraphs ({len(report['tracked_lines'])}):")
        for item in report["tracked_lines"]:
            lines.append(f"  {item}")
    if report["diff"]:
        lines.append("\nDiff against base:")
        lines.extend(report["diff"])
    return "\n".join(lines)
