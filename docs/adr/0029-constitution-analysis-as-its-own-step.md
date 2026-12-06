# ADR 0029: An install never asks; the analysis is its own step

**Status**: Accepted
**Date**: 2026-12-06
**Related**: Spec 032 (constitution analysis as its own step); changes ADR 0028 (verbatim composition, the check) in the points named below; Spec 029 (local scope)

## Context

ADR 0028 left one model step, the check, inside `spaex install`. It ran whenever any fragment changed, compared every fragment with every other, and put every finding to the operator. Three things followed in use:

1. An install stopped wherever nobody was at a terminal. A pin move could not be completed in CI or by an agent, and the stopped install had already delivered files and run install hooks.
2. A decision was keyed by the exact passages of its finding, and a passage was the line range the model picked. The same overlap reported with a third passage, or cut one line differently, was asked again. On 2026-12-06 a pin move that changed one fragment asked again about two unchanged ones.
3. Eleven distinct findings were recorded across six consumer repositories. All were duplicates. All twenty answers were "keep all", and no passage was ever excluded.

## Decision

1. **The model step leaves the install.** `spaex install`, `add` and `remove` render the constitution from the fragments and the stored decisions, call no model and ask nothing. `spaex analyze` is the only command that calls a model for findings.
2. **A duplicate is reported, not asked.** It can still be decided on request (`spaex analyze --decide`), because a consumer often cannot change a fragment at its source. A contradiction is asked as before.
3. **Only what changed is analyzed.** The store records the analyzed text per fragment. An analysis sends all fragments, and spaex itself drops every finding in which no passage lies in a new or changed fragment. The prompt is unchanged, so an upgrade leaves every existing consumer analyzed.
4. **A passage is a fixed unit** (a heading, a list item, a paragraph or a fenced code block), and a decision is about a pair of passages. A finding with more passages is its pairs; a pair with an excluded passage is moot. A decision made under ADR 0028 covers the pair of units its passages lie in and stays in the store unchanged.
5. **The store moves to schema version 2** (`analysis`, `open`). `spaex migrate decisions` prepares a `.migrated` sidecar and diff for review; `spaex analyze` requires the reviewed schema-2 store and writes analysis state. Everything else writes back the version it read.

## What this reverses

- ADR 0028 and spec 030: "duplicates are findings like contradictions". They are now reported without a question.
- ADR 0028 and spec 030: spaex "never writes a constitution that was not checked". An install now writes it unanalyzed; `spaex status` and `spaex constitution build --check` say so, and the latter fails on fragments that are not analyzed and on open contradictions.

## Consequences

- A pin move completes without an operator. Measured with three molecules: 1.4 seconds and no model call, where ADR 0028 stopped at a finding.
- A constitution can hold an undecided contradiction until someone runs the analysis. No contradiction has been found so far; the check command is the gate for a pipeline that wants one.
- The model still returns findings between unchanged fragments (three of four in the measured run). They cost output and are dropped; restricting them is not left to the model.
- `spaex constitution build --force` is removed in favour of `spaex analyze --all`: a breaking change of the command line.
- spaex 6.0 refuses a schema 2 store. A repository whose contributors run different versions stays on schema 1 until all have moved, by not running `spaex analyze`.
- A repository whose contributors run different versions stays on schema 1 until all have moved. `spaex migrate decisions` preserves a matching checked record in its candidate so a reviewed upgrade keeps fragments analyzed; the unchanged prompt lets that check remain valid.

## Alternatives considered

- **`spaex install --no-check`**: the default would still block, and every agent and pipeline would have to know the flag.
- **Sending only the changed fragments to the model**: cannot find a contradiction between a changed and an unchanged fragment, which is what an update is most likely to produce.
- **A prompt rule instead of the filter**: the model does not reliably follow it. The post-parse filter is authoritative and leaves the prompt unchanged, preserving analyzed state on upgrade.
- **Rewriting earlier decisions as pair decisions**: changes every key and with it the header hash of every consumer's constitution.
