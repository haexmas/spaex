# Data Model: Constitution Analysis as Its Own Step

Only what this feature adds or changes. Everything else is the model of spec 030.

## Unit (a fixed passage)

A contiguous block of lines of one fragment body that is one of:

| Kind | Extent |
| ---- | ------ |
| list item | the line that starts the item and its indented continuation paragraphs; nested list items are separate units |
| paragraph | consecutive non-blank lines that are none of the other kinds |
| heading | one line |
| fenced code block | from the opening fence to the closing fence |

- Units of a fragment do not overlap and cover every non-blank line.
- A unit is identified by its fragment's scoped id and its exact text, like a passage of spec 030 (`scoped_id`, `text_hash`).
- A line range from the model is widened to the smallest run of whole units that contains it.

## Finding

Unchanged in shape: `kind` (`contradiction` or `duplicate`), `summary`, two or more passages from different fragments. New: every passage is a run of whole units.

A finding is **in scope** for an analysis when at least one of its passages lies in a fragment that is new or changed since that fragment was last analyzed. Findings out of scope are dropped before anything is reported or asked.

## Pair

Two passages of one finding. A finding with n passages has n·(n−1)/2 pairs. The pair key is `finding_key` over the two passages.

A pair is **decided** when a valid decision covers it:

- a decision made under this feature with the same pair key, or
- a decision made under spec 030 that has, for each of the two passages, a passage in the same fragment whose line range intersects it.

A pair is **moot** when a decision excludes a whole passage. A partially excluded passage remains actionable; the operator cannot choose to keep that passage again, but can keep the other passage or keep all. A moot pair is neither asked nor counted as open.

## Decision

Stores `kind`, `summary`, `passages`, `choice`, `asked_at`, and `answered_at`. New decisions have exactly two passages and `match_mode: "exact"`; existing schema-2 decisions without that field retain overlap matching for spec 030 compatibility. Existing decisions with more passages stay as they are.

Validity is unchanged: every passage text still occurs exactly once in its fragment.

## Open finding

A finding of the last analysis for which at least one pair is neither decided nor moot. Stored with its passages so that status and the check command can show it without a model call.

| Kind | Effect while open |
| ---- | ----------------- |
| duplicate | none; listed in reports |
| contradiction | `spaex analyze` and `spaex constitution build --check` fail |

Lifecycle:

```text
reported ──► open ──► closed by a decision
               │
               └────► reduced to surviving passages while an undecided pair remains; otherwise dropped
```

## Analysis state

Replaces `checked` of spec 030.

| Field | Meaning |
| ----- | ------- |
| `prompt_hash` | hash of the effective analysis prompt of the last analysis |
| `fragments` | for each fragment that was analyzed: the hash of its text at that time |

A fragment is **not analyzed** when it has no entry, its current hash differs from the entry, or the prompt hash differs from the current one. A fragment that was removed loses its entry.

```text
not analyzed ──(spaex analyze completes)──► analyzed ──(text or prompt changes)──► not analyzed
```

An analysis that is interrupted while asking keeps the answers given and leaves the fragments it was analyzing as analyzed, with the unanswered contradictions open: the model call is not repeated, only the questions.

## Store (`decisions.json`)

| Schema 1 (spec 030) | Schema 2 |
| ------------------- | -------- |
| `checked: {source_hash, prompt_hash}` | `analysis: {prompt_hash, fragments: {<scoped id>: <hash>}}`; migration may retain `checked` until the first analysis |
| `decisions` | `decisions` (with optional `match_mode` for pair matching) |
| | `open: [finding, ...]` |

Reading accepts both. `spaex migrate decisions` prepares schema 2 in a reviewable sidecar while preserving `checked`; `spaex analyze` requires the reviewed store and writes per-fragment analysis. Other commands keep the version they read. When `checked` equals the current fragments and prompt, all current fragments are analyzed; otherwise none is. A schema-2 decision without `match_mode` uses legacy passage-overlap matching; new pair decisions use their exact pair key.
