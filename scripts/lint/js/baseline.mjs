export function tally(found) {
  const known = {};
  for (const { file, rule, message } of found) {
    const files = (known[rule] ??= {})[message] ??= {};
    files[file] = (files[file] ?? 0) + 1;
  }
  const sorted = (o) => (typeof o === "object" ? Object.fromEntries(Object.keys(o).sort().map((k) => [k, sorted(o[k])])) : o);
  return sorted(known);
}

const total = (files = {}) => Object.values(files).reduce((a, b) => a + b, 0);

export function compare(baseline, found) {
  const now = tally(found);
  const added = found.filter((f) => {
    const before = baseline[f.rule]?.[f.message];
    return total(now[f.rule][f.message]) > total(before) && now[f.rule][f.message][f.file] > (before?.[f.file] ?? 0);
  });
  const fixed = Object.entries(baseline).flatMap(([rule, messages]) => Object.entries(messages)
    .map(([message, files]) => Math.max(0, total(files) - total(now[rule]?.[message])))).reduce((a, b) => a + b, 0);
  return { added, fixed };
}
