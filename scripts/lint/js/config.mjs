// Each page's scripts share one global scope: checked together, never with another page's.
export const PAGES = [["app"], ["app/app.js", "table"], ["app/app.js", "diagram"], ["app/app.js", "preview"], ["mcp-app"]];

// Errors that name a value that is missing or not what the code thinks. Left out: property
// access on `Element` (TS2339 and kin), which is noise until the DOM lookups have types.
export const TYPE_ERRORS = new Set([
  2304, 2552, 2551, 18004, // a name nothing declares, or a misspelt one
  2531, 2532, 2533, 18047, 18048, 18049, 2721, 2722, 2723, // may be null or undefined
  2554, 2555, 2349, 2367, 2447, 2362, 2363, 2365, // wrong arguments, calls, comparisons and arithmetic
  2451, 2393, 2300, 2448, 2454, // declared twice, or used before it is declared
  6133, 6192, 6196, // never used
]);

export const RULES = {
  "require-atomic-updates": "error",
  "ts/no-floating-promises": "error",
  "ts/no-misused-promises": "error",
  "ts/await-thenable": "error",
  "ts/restrict-template-expressions": ["error", { allowNumber: true, allowBoolean: true, allowAny: true, allowNullish: false }],
  "ts/restrict-plus-operands": "error",
  "ts/no-base-to-string": "error",
  eqeqeq: ["error", "smart"],
  "no-loop-func": "error",
  "no-shadow": "error",
  "no-unmodified-loop-condition": "error",
  "no-useless-assignment": "error",
  "array-callback-return": "error",
  "no-self-compare": "error",
  "no-constant-condition": "error",
  "no-fallthrough": "error",
  "no-dupe-keys": "error",
  "no-unsafe-finally": "error",
  "no-empty": "error",
};
