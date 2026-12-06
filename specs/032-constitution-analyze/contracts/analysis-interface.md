# Contract: the model call of the analysis (delta to 030 `check-interface.md`)

## Input

Each fragment object gains one field:

```json
{ "id": "<molecule-id>/<fragment-id>", "changed": true, "lines": [ ... ] }
```

`changed` is true for a fragment that is not analyzed. All fragments are sent, changed or not, because a finding between a changed and an unchanged fragment needs both.

For a set above the byte ceiling the grouping of spec 030 applies unchanged; a group job or pair-of-groups job is run only when it contains a changed fragment.

## Prompt

One rule is added, and the prompt version changes (which marks every fragment as not analyzed once):

> Report a finding only when at least one of its passages lies in a fragment marked `"changed": true`.

The rest of the prompt, the output shape and the sentinels are unchanged.

## Output handling

The output shape is unchanged. After parsing, spaex:

1. validates every passage as in spec 030;
2. widens every passage to whole units;
3. drops every finding in which no passage lies in a changed fragment. This is the guarantee of FR-007; the prompt rule only reduces output.

A finding whose passages, after widening, come from fewer than two fragments is dropped.
