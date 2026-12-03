---
name: audit-ai-writing
user-invocable: false
description: "Audit manuscript prose, responses or docs for AI-writing tells and humanize on request: \"sounds AI-written\", \"humanize\", \"suena a IA\", \"revisa estilo IA\". Not for peer-review critique or preview comments."
---

# Audit AI Writing

Use Wikipedia's "Signs of AI writing" as a field guide, not a detector.
Describe passages as having "signals commonly associated with AI-generated
prose"; never claim text is AI-generated.

## Rules

- Preserve Pandoc citations, cross-references and `{{v:key}}` placeholders.
- Treat academic conventions as normal, not signals: passive voice,
  structured Methods/Results, technical terms and required headings.
- Quote the exact excerpt before naming a signal. Escalate when signals
  cluster or broaden claims beyond the evidence.

## High-signal patterns

- Stock vocabulary clusters: additionally, crucial, delve, enhance, foster,
  highlight (verb), interplay, intricate, landscape, meticulous, pivotal,
  robust, showcase, tapestry, testament, underscore; "serves as" / "stands
  as" for "is"; negative parallelisms ("not only X but also Y") and forced
  triplets; inflated significance or vague attributions ("studies suggest").
- Tool residue: `turn0search0`, `contentReference`, `oaicite`,
  `[attached_file:1]`, raw UTM parameters, chatbot disclaimers or em-dash
  overuse.

## Output

Report: verdict (no, low, moderate or high signal, with confidence) and
findings (severity, exact excerpt, signal, why it matters, concise fix).
Rewrite the prose only when the user asks for edits.
