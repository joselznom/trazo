# Writing on the page: click into a paragraph, type, save with Cmd+Enter; the Markdown changes
# and the rebuilt page shows the words. Needs the example article (the default launch).
import json

SOURCE = "manuscript/main/01_introduction.md"
PARAGRAPH = 'p[data-label="Introduction ¶2"]'
ANCHOR = "still works."
ADDED = "Verification adds this sentence."

version = run.status()["manuscript"]["version"]
page.goto("/")
page.wait_for(f"document.querySelector('{PARAGRAPH}')")
page.click_after(PARAGRAPH, ANCHOR)
page.wait_for(f"document.querySelector('{PARAGRAPH}').classList.contains('pv-writing')")
page.type(" " + ADDED)
page.shot("typing")
page.key("Enter", "meta")
run.wait(lambda: ADDED in run.read(SOURCE), f"{SOURCE} gets the typed sentence")
check(run.read(SOURCE).count(ADDED) == 1, "the sentence is written once")
diff = run.diff()
changed = [line for line in diff.splitlines() if line[:1] in "+-" and line[:3] not in ("+++", "---")]
check(len(changed) == 2, f"one line changed, nothing else:\n{diff}")
run.wait(lambda: run.status()["manuscript"]["version"] > version, "the preview rebuilds the manuscript")
page.goto("/")
page.wait_for(f"document.querySelector('{PARAGRAPH}').textContent.includes({json.dumps(ADDED)})")
page.shot("after-rebuild", PARAGRAPH)
