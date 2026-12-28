// The browser check blocks what is new, forgets what is fixed, and sees the mistakes it was written for.
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { test } from "node:test";
import { compare, shrink } from "./baseline.mjs";

const finding = (file, message = "Possibly null", rule = "TS18047") => ({ file, message, rule, line: 1 });

test("a known finding passes on another line", () => {
  assert.deepEqual(compare(shrink([finding("a.js")]), [{ ...finding("a.js"), line: 80 }]), { added: [], fixed: 0 });
});

test("a finding is new with another message, rule or count", () => {
  const baseline = shrink([finding("a.js")]);
  for (const other of [finding("a.js", "Another"), finding("a.js", "Possibly null", "TS2304"), finding("a.js"), finding("b.js")]) {
    assert.ok(compare(baseline, [finding("a.js"), other]).added.length, JSON.stringify(other));
  }
});

test("a finding may move to another file with its code", () => {
  assert.deepEqual(compare(shrink([finding("a.js")]), [finding("b.js")]).added, []);
});

test("a fixed finding is counted", () => {
  assert.equal(compare(shrink([finding("a.js"), finding("a.js")]), [finding("a.js")]).fixed, 1);
});

test("the mistakes behind past fixes are reported", () => {
  const assets = mkdtempSync(path.join(tmpdir(), "trazo-lint-"));
  try {
    mkdirSync(path.join(assets, "preview"));
    writeFileSync(path.join(assets, "preview", "a.js"), `"use strict";
async function save(state) { state.busy = await fetch("/x"); }
function open() { document.querySelector("main").focus(); save({}); neverDefined(); }
open();
`);
    const output = execFileSync("node", [path.join(import.meta.dirname, "check.mjs"), "--json"],
      { env: { ...process.env, TRAZO_ASSETS: assets }, encoding: "utf8", timeout: 60000 });
    const rules = new Set(JSON.parse(output).map((f) => f.rule));
    for (const rule of ["TS2531", "TS2304", "ts/no-floating-promises"]) assert.ok(rules.has(rule), `${rule} not in ${[...rules]}`);
  } finally {
    rmSync(assets, { recursive: true });
  }
});
