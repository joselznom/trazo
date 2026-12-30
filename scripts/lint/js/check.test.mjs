import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { test } from "node:test";
import { compare, tally } from "./baseline.mjs";
import { PAGES } from "./config.mjs";

const CHECK = path.join(import.meta.dirname, "check.mjs");

const finding = (file, message = "Possibly null", rule = "TS18047") => ({ file, message, rule, line: 1 });

test("a known finding passes on another line", () => {
  assert.deepEqual(compare(tally([finding("a.js")]), [{ ...finding("a.js"), line: 80 }]), { added: [], grown: [], fixed: 0 });
});

test("a finding is new with another message, rule or count", () => {
  const baseline = tally([finding("a.js")]);
  for (const other of [finding("a.js", "Another"), finding("a.js", "Possibly null", "TS2304"), finding("a.js"), finding("b.js")]) {
    assert.ok(compare(baseline, [finding("a.js"), other]).added.length, JSON.stringify(other));
  }
});

test("a finding in another file is new, and only an update may move it", () => {
  const { added, grown } = compare(tally([finding("a.js")]), [finding("b.js")]);
  assert.equal(added.length, 1);
  assert.deepEqual(grown, []);
});

test("a page with no scripts is an error, not a clean result", () => {
  const assets = mkdtempSync(path.join(tmpdir(), "trazo-lint-"));
  try {
    for (const folder of PAGES.flat().filter((entry) => !entry.endsWith(".js"))) mkdirSync(path.join(assets, folder), { recursive: true });
    assert.throws(() => execFileSync("node", [CHECK, "--json"],
      { env: { ...process.env, TRAZO_ASSETS: assets }, stdio: "pipe", timeout: 60000 }), /no scripts in/);
  } finally {
    rmSync(assets, { recursive: true });
  }
});

test("a fixed finding is counted", () => {
  assert.equal(compare(tally([finding("a.js"), finding("a.js")]), [finding("a.js")]).fixed, 1);
});

test("the mistakes behind past fixes are reported", () => {
  const assets = mkdtempSync(path.join(tmpdir(), "trazo-lint-"));
  try {
    for (const entry of new Set(PAGES.flat())) {
      const script = path.join(assets, entry.endsWith(".js") ? entry : path.join(entry, "empty.js"));
      mkdirSync(path.dirname(script), { recursive: true });
      writeFileSync(script, "");
    }
    writeFileSync(path.join(assets, "preview", "a.js"), `"use strict";
async function save(state) { state.busy = await fetch("/x"); }
function open() { document.querySelector("main").focus(); save({}); neverDefined(); }
open();
`);
    const output = execFileSync("node", [CHECK, "--json"],
      { env: { ...process.env, TRAZO_ASSETS: assets }, encoding: "utf8", timeout: 60000 });
    const rules = new Set(JSON.parse(output).map((f) => f.rule));
    for (const rule of ["TS2531", "TS2304", "ts/no-floating-promises"]) assert.ok(rules.has(rule), `${rule} not in ${[...rules]}`);
  } finally {
    rmSync(assets, { recursive: true });
  }
});
