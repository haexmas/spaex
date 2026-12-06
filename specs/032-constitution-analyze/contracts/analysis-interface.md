# Contract: the model call of the analysis (delta to 030 `check-interface.md`)

## Input

Each fragment object gains one field:

```json
{ "id": "<molecule-id>/<fragment-id>", "changed": true, "lines": [ ... ] }
```

`changed` is true for a fragment that is not analyzed. All fragments are sent, changed or not, because a finding between a changed and an unchanged fragment needs both.

For a set above the byte ceiling the grouping of spec 030 applies unchanged; a group job or pair-of-groups job is run only when it contains a changed fragment.

## Prompt

The prompt, output shape, sentinels, and prompt version are unchanged. spaex filters findings after parsing; this preserves analyzed state for matching schema-1 checked records during upgrade.

## Output handling

The output shape is unchanged. After parsing, spaex:

1. validates every passage as in spec 030;
2. widens every passage to whole units;
3. drops every finding in which no passage lies in a changed fragment. This is the guarantee of FR-007.

A finding whose passages, after widening, come from fewer than two fragments is dropped.
