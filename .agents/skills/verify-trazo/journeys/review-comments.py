import json

PARAGRAPH = 'p[data-label="Abstract ¶1"]'
QUOTE = "minimal template for drafting academic papers"
NOTE = "Name the artifact types in one sentence."


def comments() -> list[dict]:
    return json.loads(run.read(".trazo/review/comments.json"))


def highlighted(name: str) -> str:
    return f"(CSS.highlights.get('{name}')?.size || 0) + (CSS.highlights.get('{name}-sel')?.size || 0) > 0"


check(QUOTE in run.read("manuscript/main/00-abstract.md"), "needs the example article")
check(not (run.paper / ".trazo/review/comments.json").exists(), "the paper already has comments; launch a fresh run")
page.goto("/")
page.wait_for(f"document.querySelector('{PARAGRAPH}')")
page.shot("before")

page.select_text(PARAGRAPH, QUOTE)
page.wait_for("!document.querySelector('.pv-fab').hidden")
page.shot("selection-toolbar")
page.click('.pv-fab button[data-select="comment"]')
page.wait_for("!document.querySelector('.pv-editor').hidden")
page.click(".pv-editor textarea")
page.type(NOTE)
page.shot("composer")
page.click('.pv-editor button[data-op="save"]')
page.wait_for(f"[...document.querySelectorAll('.pv-card.open')].some(c => c.textContent.includes({json.dumps(NOTE)}))")
page.wait_for(highlighted("pv-open"))
page.shot("comment-open")

run.wait(lambda: any(c["quote"] == QUOTE for c in comments()), "the comment reaches .trazo/review/comments.json")
stored = next(c for c in comments() if c["quote"] == QUOTE)
check(stored["status"] == "open", f"stored status {stored['status']}")
check(stored["para"] == "Abstract ¶1", f"stored paragraph {stored['para']}")
listed = run.trazo("preview", "comments")
check(listed.returncode == 0 and NOTE in listed.stdout, f"`trazo preview comments` does not list it: {listed.stdout}")

answered = run.trazo("preview", "resolve", stored["id"], "Listed them in the abstract.")
check(answered.returncode == 0, answered.stderr)
page.wait_for("document.querySelector('.pv-card.review')")
page.wait_for(highlighted("pv-review"))
page.shot("agent-replied")

page.click('.pv-card.review button[data-op="resolve"]')
run.wait(lambda: next(c for c in comments() if c["id"] == stored["id"])["status"] == "done",
         "Resolve on the page stores status done")
page.wait_for("!document.querySelector('.pv-card.review')")
page.shot("resolved")

page.goto("/")
page.click('.pv-cfilter button[data-filter="resolved"]')
page.wait_for(f"[...document.querySelectorAll('.pv-card.done')].some(c => c.textContent.includes({json.dumps(NOTE)}))")
page.shot("resolved-after-reload")
run.keep(".trazo/review/comments.json")
