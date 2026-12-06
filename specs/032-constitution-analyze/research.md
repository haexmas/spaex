# Research: Constitution Analysis as Its Own Step

Every decision below was made against the code of spec 030 as it stands on `main` (6.0.1). File names refer to `src/spaex/`.

## R1. Where the model call goes

**Decision**: `behavior/orchestrate.run` loses the model call. It renders the constitution from the fragments and the valid decisions and writes it. A new command, `spaex analyze`, owns the call. Its logic lives in a new module `behavior/analysis.py`; `orchestrate.py` (456 lines) and `composer/invoke.py` (485 lines) are close to the 500-line limit and take no new responsibility.

**Rationale**: `run` is called from three places (`cli/install.py`, `install/local_publish.py`, `cli/behavior_commands.py`). Removing the call there makes FR-001 true for all three at once. `_check_and_decide` moves to the new module in changed form.

**Alternatives considered**: a flag `spaex install --no-check`. Rejected: the default would still block, and an agent or CI would have to know the flag.

## R2. What "analyzed" means

**Decision**: The store records, per fragment, the hash of the text that was last analyzed, plus the hash of the analysis prompt. A fragment is new or changed when its current hash differs from the recorded one or none is recorded. The per-fragment hash is the line `fragments_fingerprint` already builds for each fragment (scoped id, modality, SHA-256 of the canonical body).

**Rationale**: FR-007 needs to know which fragments changed, and today's single hash over all fragments (`Checked.source_hash`) cannot say. Reusing the existing line keeps the "whitespace inside a passage counts" property of `fragments_fingerprint`.

**Alternatives considered**: deriving the change from git history. Rejected: the store has to be self-contained, and a consumer may not have the previous pin's commit.

## R3. Restricting the analysis to what changed

**Decision**: The model receives all fragments, each marked as changed or unchanged, with a rule to report only findings that involve a changed fragment. After parsing, spaex drops every finding in which no passage belongs to a changed fragment. For a set larger than the byte ceiling, the existing grouping of `check_fragments` is kept and jobs without a changed fragment are skipped.

**Rationale**: A contradiction between a changed and an unchanged fragment can only be found when the model sees both, so the unchanged ones have to be in the payload. The filter after parsing is the FR-007 guarantee and avoids changing prompt hashes for existing consumers.

**Alternatives considered**: sending only the changed fragments. Rejected: it cannot find a contradiction with an unchanged fragment, which is the case an update is most likely to produce.

## R4. A passage is a fixed unit

**Decision**: `passages.py` splits a fragment body into units: a list item with indented continuation paragraphs, a paragraph, a heading line, or a fenced code block. A nested list item is a separate unit. A line range reported by the model is widened to the units it touches. New findings and new decisions refer to units only.

**Rationale**: Today a passage is whatever range the model cites, so the same instruction gets a different `text_hash` from run to run. Units are a function of the fragment text alone. `validate_range` already refuses ranges that cut a code fence; units never do.

**Alternatives considered**: normalising the model's range by trimming blank lines. Rejected: it does not help when the model cites one line less of a multi-line bullet.

## R5. Decisions per pair

**Decision**: A new decision is about exactly two unit passages and is keyed with the existing `finding_key` over those two. A finding with more than two passages is handled as its pairs. A pair is skipped when a whole passage is excluded by an earlier decision. A partially excluded unit stays actionable, but the operator cannot choose to keep that unit again.

**Rationale**: FR-010. The skip rule keeps a three-way contradiction consistent: after "keep A" for (A, B), B is excluded and (B, C) is moot. Without it, pairwise answers could ask to keep and exclude the same passage, which `render.excluded_ranges` reports as an error today.

**Alternatives considered**: keeping one decision per finding and matching by subset. Rejected: a finding that grows by one passage would need a new decision for the whole group, which is the re-asking this feature removes.

## R6. Decisions made under spec 030

**Decision**: Existing decisions stay in the store unchanged and keep their effect on the text. For the question "is this pair decided?", an existing decision covers a pair of units when, for each of the two units, it has a passage in the same fragment whose line range intersects the unit.

**Rationale**: FR-013 and FR-014. `build_input_hash` in the header of the composed file covers the key and choice of every valid decision; leaving the old decisions untouched leaves that hash, and therefore the file, byte-identical.

**Alternatives considered**: rewriting old decisions as pair decisions on units. Rejected: it changes every key, so every consumer's constitution header would change on upgrade.

## R7. Findings that are reported and not decided

**Decision**: The store keeps the undecided findings of the last analysis ("open findings") with their passages. When a passage is removed, retain the finding's surviving passages if at least one undecided pair remains; drop it only when fewer than two passages survive or every pair is decided or moot. A duplicate stays open without consequence. An open contradiction makes `spaex analyze` and `spaex constitution build --check` fail.

**Rationale**: FR-012 requires status and the check command to show open contradictions without a model call, and FR-004a requires deciding a reported duplicate later; both need the finding to be stored. The store is tracked in git, so open findings are visible in review.

**Alternatives considered**: keeping open findings only in the composer log. Rejected: the log is ignored by git and truncated on every run.

## R8. Deciding a duplicate on request

**Decision**: `spaex analyze --decide` asks about every open finding, duplicates included, with the prompt of spec 030 (`behavior/ask.py`). Without the flag only contradictions are asked. `--decide` on its own makes no model call when nothing changed.

**Rationale**: FR-004a with the smallest surface. The prompt and the way a decision is applied are unchanged.

**Alternatives considered**: addressing one finding by number (`--decide 3`). Rejected for now: the numbering would have to be stable across runs; asking through all open findings and answering "keep all" is cheap.

## R9. The store's format

**Decision**: `decisions.json` moves to `schema_version` 2: `analysis` (prompt hash and per-fragment hashes) replaces `checked`, and `open` is added. `spaex migrate decisions` writes a schema-2 candidate to `.migrated`, prints its deterministic diff, and supports `--dry-run` and `--check`. It preserves the schema-1 `checked` record in the candidate as a migration bridge; once reviewed and installed, `spaex analyze` reads that state and writes per-fragment analysis. Installs preserve the version they read. The prompt version is unchanged so a matching checked record remains analyzed during upgrade.

**Rationale**: Keeps an install free of format changes (FR-014). The change of format happens through a command the operator runs on purpose, and its result is a diff of a tracked file.

**Alternatives considered**: adding the new keys under `schema_version` 1. Rejected: spaex 6.0 would silently drop them on its next write. Upgrading in `spaex analyze` was rejected because it would bypass the review gate for a versioned store.

**From version 1**: when `checked` matches the current fragments and prompt, every current fragment counts as analyzed. Otherwise none does and the first analysis covers everything; with R6 and FR-004 that asks nothing unless there is a contradiction.

## R10. The commands that change

**Decision**:

- `spaex install`, `add`, `remove`: no model call; print `N fragment(s) not analyzed, run spaex analyze` when N > 0.
- `spaex analyze [--decide] [--all] [--local]`: new. `--all` treats every fragment as changed.
- `spaex constitution build --force` is removed; `spaex analyze --all` replaces it.
- `spaex constitution build --check`: fails on "not analyzed" (today "unchecked") and on an open contradiction.
- `spaex status`: adds the not-analyzed fragments and the open findings by kind.

**Rationale**: FR-001, FR-003, FR-012. Removing `--force` is a breaking change of the command line and makes this a major release.

## R11. Exit codes

**Decision**: `spaex analyze` exits 0 when no contradiction is open, 21 (`BEHAVIOR_SEMANTIC_REFUSE`) when one is open and not decided, and 30 to 34 for runtime failures as today. A duplicate never changes the exit code.

**Rationale**: Reuses the codes of spec 030; a pipeline that already treats 21 as "operator needed" keeps working, now for `analyze` only.

## R12. The local document

**Decision**: `spaex analyze --local` analyzes the local constitution of spec 029 with its own store, as `local_publish.compose_local_behavior` does today. Without `--local` the project document is analyzed. Project and local passages are not compared.

**Rationale**: Matches today's behaviour; comparing the two scopes is a new feature.
