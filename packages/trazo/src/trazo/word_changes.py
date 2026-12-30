"""Extract tracked changes, highlights and comment threads from a Word (.docx) file.

Combines OOXML inspection (`word/document.xml`, `word/comments.xml`,
`word/commentsExtended.xml`) with Pandoc (`--track-changes=all|accept`) so
resolved Word comments are filtered out, reply threads stay grouped, title and
author edits are preserved, and `#ref-KEY` citation links remain visible.
"""

from __future__ import annotations

import difflib
import json
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

from . import processes
from .project import PROJECT

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
W14 = "{http://schemas.microsoft.com/office/word/2010/wordml}"
W15 = "{http://schemas.microsoft.com/office/word/2012/wordml}"
TRACKED_CLASSES = frozenset({"insertion", "deletion", "paragraph-insertion", "paragraph-deletion", "mark"})
COMMENT_CLASSES = frozenset({"comment-start", "comment-end"})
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


def _comment_text(elem: ET.Element) -> str:
    paragraphs = [" ".join("".join(p.itertext()).split()) for p in elem.findall(f".//{W}p")]
    nonempty = [p for p in paragraphs if p]
    if nonempty:
        return "\n".join(nonempty)
    return " ".join("".join(elem.itertext()).split())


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
        raw.append({
            "id": cid,
            "author": elem.attrib.get(f"{W}author", ""),
            "date": elem.attrib.get(f"{W}date", ""),
            "text": _comment_text(elem),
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


def _node_classes(node: dict[str, Any]) -> list[str]:
    if node.get("t") not in ("Span", "Div"):
        return []
    content = node.get("c")
    if isinstance(content, list) and content and isinstance(content[0], list) and len(content[0]) >= 2:
        classes = content[0][1]
        if isinstance(classes, list):
            return [str(c) for c in classes]
    return []


def _strip_comment_nodes(node: Any) -> Any:
    if isinstance(node, list):
        out: list[Any] = []
        for item in node:
            if isinstance(item, dict) and COMMENT_CLASSES.intersection(_node_classes(item)):
                continue
            out.append(_strip_comment_nodes(item))
        return out
    if isinstance(node, dict):
        return {k: _strip_comment_nodes(v) for k, v in node.items()}
    return node


def _has_tracked(node: Any) -> bool:
    if isinstance(node, dict):
        if TRACKED_CLASSES.intersection(_node_classes(node)):
            return True
        return any(_has_tracked(v) for v in node.values())
    if isinstance(node, list):
        return any(_has_tracked(item) for item in node)
    return False


def _run_pandoc(argv: list[str], *, text_input: str | None = None, label: str) -> str:
    try:
        result = processes.run(argv, input=text_input, text=True, timeout=PANDOC_TIMEOUT)
    except (OSError, processes.Timeout) as exc:
        raise WordError(f"pandoc failed on {label}: {exc}") from exc
    if result.returncode:
        detail = (result.stderr or result.stdout).strip()
        raise WordError(f"pandoc exited with {result.returncode} on {label}: {detail}")
    return str(result.stdout)


def _tracked_markdown_lines(path: Path, pandoc: list[str]) -> list[str]:
    raw_json = _run_pandoc([*pandoc, "--track-changes=all", str(path), "-t", "json"], label=str(path))
    try:
        ast: dict[str, Any] = json.loads(raw_json)
    except ValueError as exc:
        raise WordError(f"pandoc returned invalid JSON for {path}: {exc}") from exc
    clean_meta: dict[str, Any] = _strip_comment_nodes(ast.get("meta", {}))
    clean_blocks: list[Any] = _strip_comment_nodes(ast.get("blocks", []))
    filtered_meta = {k: v for k, v in clean_meta.items() if _has_tracked(v)}
    filtered_blocks = [block for block in clean_blocks if _has_tracked(block)]
    if not filtered_meta and not filtered_blocks:
        return []
    filtered_ast = {
        "pandoc-api-version": ast["pandoc-api-version"],
        "meta": filtered_meta,
        "blocks": filtered_blocks,
    }
    argv = [*pandoc, "-f", "json", "-t", "markdown", "--wrap=none"]
    if filtered_meta:
        argv.append("--standalone")
    rendered = _run_pandoc(argv, text_input=json.dumps(filtered_ast), label=str(path))
    return rendered.strip().splitlines()


def _accepted_markdown(path: Path, pandoc: list[str]) -> list[str]:
    argv = [*pandoc, "--track-changes=accept", "--standalone", str(path), "-t", "markdown", "--wrap=none"]
    return _run_pandoc(argv, label=str(path)).splitlines()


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

    moved = {start.attrib.get(f"{W}name") for side in ("moveFrom", "moveTo")
             for start in document.iter(f"{W}{side}RangeStart")}
    counts = {
        "insertions": len(document.findall(f".//{W}ins")),
        "deletions": len(document.findall(f".//{W}del")),
        "moves": len(moved) or max(len(document.findall(f".//{W}{side}")) for side in ("moveFrom", "moveTo")),
        "highlights": len(document.findall(f".//{W}highlight")),
        "total_comments": total_comments,
        "open_threads": sum(1 for t in threads if not t["resolved"]),
        "resolved_threads": sum(1 for t in threads if t["resolved"]),
    }
    shown_threads = threads if all_comments else [t for t in threads if not t["resolved"]]

    pandoc_cmd = pandoc if pandoc is not None else PROJECT.command("pandoc")
    tracked_lines = _tracked_markdown_lines(path, pandoc_cmd)

    diff_lines: list[str] = []
    if base_path is not None:
        base = Path(base_path)
        if not base.is_file():
            raise WordError(f"base file {base} does not exist")
        base_md = _accepted_markdown(base, pandoc_cmd)
        new_md = _accepted_markdown(path, pandoc_cmd)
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
            lines.append(f"  [{thread['id']}] {state} | {thread['author']} ({thread['date']})")
            if thread["quote"]:
                lines.append(f"    on: {thread['quote']!r}")
            for part in thread["text"].splitlines():
                lines.append(f"    {part}")
            for reply in thread["replies"]:
                reply_lines = reply["text"].splitlines() or [""]
                lines.append(f"    reply [{reply['id']}] {reply['author']}: {reply_lines[0]}")
                for cont in reply_lines[1:]:
                    lines.append(f"      {cont}")
    if report["tracked_lines"]:
        lines.append(f"\nTracked-change / highlight blocks ({len(report['tracked_lines'])} lines):")
        for item in report["tracked_lines"]:
            lines.append(f"  {item}")
    if report["diff"]:
        lines.append("\nDiff against base:")
        lines.extend(report["diff"])
    return "\n".join(lines)
