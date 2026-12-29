// Type-checks and lints trazo's browser scripts, page by page, against baseline.json.
//
//   node check.mjs            fail on a finding the baseline does not have, or no longer needs
//   node check.mjs --update   drop fixed findings from the baseline and follow moved ones; it never adds one
//   node check.mjs --json     print the findings of the assets folder in $TRAZO_ASSETS
import { existsSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import { ESLint } from "eslint";
import ts from "typescript";
import tseslint from "typescript-eslint";
import { PAGES, RULES, TYPE_ERRORS } from "./config.mjs";
import { compare, tally } from "./baseline.mjs";

const HERE = import.meta.dirname;
const ASSETS = path.resolve(process.env.TRAZO_ASSETS ?? path.join(HERE, "../../../packages/trazo/src/trazo/assets"));
const BASELINE = path.join(HERE, "baseline.json");
const OPTIONS = {
  allowJs: true, checkJs: true, noEmit: true, strict: true, noImplicitAny: false, noUnusedLocals: true,
  target: ts.ScriptTarget.ES2023, lib: ["lib.es2023.d.ts", "lib.dom.d.ts", "lib.dom.iterable.d.ts"],
  module: ts.ModuleKind.Preserve, moduleDetection: ts.ModuleDetectionKind.Legacy, types: [],
};

function program(folders) {
  const files = folders.flatMap((entry) => {
    const at = path.join(ASSETS, entry);
    const scripts = entry.endsWith(".js") ? [at].filter(existsSync) : readdirSync(at).filter((f) => f.endsWith(".js")).map((f) => path.join(at, f));
    if (!scripts.length) throw new Error(`no scripts in ${at}: PAGES in config.mjs is out of date`);
    return scripts;
  });
  return { files, program: ts.createProgram([path.join(HERE, "globals.d.ts"), ...files], OPTIONS) };
}

function typeFindings(built) {
  return ts.getPreEmitDiagnostics(built).filter((d) => d.file && TYPE_ERRORS.has(d.code)).map((d) => ({
    file: d.file.fileName, line: d.file.getLineAndCharacterOfPosition(d.start).line + 1,
    rule: `TS${d.code}`, message: ts.flattenDiagnosticMessageText(d.messageText, " ").split(". Did you mean")[0],
  }));
}

async function lintFindings(built, files) {
  const eslint = new ESLint({
    cwd: ASSETS, overrideConfigFile: true, overrideConfig: [{
      files: ["**/*.js"], plugins: { ts: tseslint.plugin }, rules: RULES,
      linterOptions: { reportUnusedDisableDirectives: "error" },
      languageOptions: { sourceType: "script", parser: tseslint.parser, parserOptions: { programs: [built] } },
    }],
  });
  return (await eslint.lintFiles(files)).flatMap((r) => r.messages.map((m) => ({
    file: r.filePath, line: m.line, rule: m.ruleId ?? "parse", message: m.message.replace(/ on line \d+ column \d+/, "") })));
}

async function findings() {
  const seen = new Map();
  await Promise.all(PAGES.map(async (folders) => {
    const { files, program: built } = program(folders);
    for (const f of [...typeFindings(built), ...await lintFindings(built, files)]) {
      const file = path.relative(ASSETS, f.file).replaceAll("\\", "/");
      seen.set(`${file}:${f.line}:${f.rule}:${f.message}`, { ...f, file });
    }
  }));
  return [...seen.values()].sort((a, b) => a.file.localeCompare(b.file) || a.line - b.line || a.rule.localeCompare(b.rule));
}

const found = await findings();
if (process.argv.includes("--json")) {
  console.log(JSON.stringify(found));
} else {
  const baseline = JSON.parse(readFileSync(BASELINE, "utf8"));
  const { added, grown, fixed } = compare(baseline, found);
  if (process.argv.includes("--update") && !grown.length) {
    writeFileSync(BASELINE, `${JSON.stringify(tally(found), null, 1)}\n`);
    console.log(`baseline: ${found.length} known findings`);
  } else {
    for (const f of added) console.log(`${f.file}:${f.line}: ${f.rule}: ${f.message}`);
    if (grown.length) console.log("\nFix these: baseline.json only shrinks.");
    else if (added.length) console.log("\nThe baseline has these in another file. Fix them, or run `make js-baseline` if you only moved the code.");
    else if (fixed) console.log(`${fixed} known findings are gone: run \`make js-baseline\` and commit scripts/lint/js/baseline.json.`);
    else console.log(`browser scripts: nothing new (${found.length} known findings)`);
    process.exitCode = added.length || fixed ? 1 : 0;
  }
}
