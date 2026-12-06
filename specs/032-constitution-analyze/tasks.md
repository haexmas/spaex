# Tasks: Constitution Analysis as Its Own Step

**Input**: Design documents from `specs/032-constitution-analyze/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: Required. Where a test listed below would have repeated an existing suite, the existing suite was changed instead; the quickstart names the files that hold each scenario. Every behaviour change is written as a failing test first (the repository's `general-coding` rule and the quickstart scenarios). Test code lives in its own files.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no dependency on an unfinished task)
- **[Story]**: the user story the task belongs to (US1 to US5)

## Phase 1: Setup

- [x] T001 Run `uv run pytest -q`, `uv run ruff check .` and `uv run mypy src` on the untouched branch and note the counts as the baseline

## Phase 2: Foundational (blocks every user story)

**Purpose**: fixed passages, the store's new state, and "not analyzed" as a notion. No command changes yet.

- [x] T002 [P] Write failing tests for units (list item with continuation and nested lines, paragraph, heading, fenced code block, widening a range, no overlap, every non-blank line covered) in `tests/behavior/unit/test_passage_units.py`
- [x] T003 Implement `units` and `widen_to_units` in `src/spaex/behavior/passages.py`, reusing `canonical_lines` and the fence handling of `validate_range` (R4)
- [x] T004 [P] Write failing tests for the store: read schema 1 and 2, write back the version read, `analysis` and `open` round-trip, refusal of other versions, in `tests/behavior/unit/test_decisions_schema_v2.py`
- [x] T005 Implement `AnalysisState`, `OpenFinding` and schema 2 in `src/spaex/behavior/decisions.py`, plus the review-gated `spaex migrate decisions` sidecar workflow; preserve legacy `checked` state through migration (R2, R7, R9)
- [x] T006 Extend `tests/behavior/unit/test_state.py` with failing tests: fragments not analyzed (no entry, changed text, changed prompt), schema 1 `checked` mapped to "all analyzed" or "none"
- [x] T007 Implement `unanalyzed` and `open_contradictions` on `Assessment` and the "not analyzed" and "open contradiction" diagnoses in `src/spaex/behavior/state.py` (R2, R7)

**Checkpoint**: units, store and state are in place and tested; no behaviour of a command has changed.

## Phase 3: User Story 1 - An install never waits for an operator (Priority: P1) 🎯 MVP

**Goal**: install, add and remove write the constitution without a model call and without a question.

**Independent Test**: quickstart 1.

- [x] T008 [P] [US1] Write failing tests in `tests/behavior/integration/test_install_makes_no_model_call.py`: changed fragments without a terminal succeed with 0 stub calls and the "not analyzed" line; excluded passages stay excluded; an unchanged consumer is byte-identical to a recorded 6.0 result
- [x] T009 [US1] Remove the model call from `run` in `src/spaex/behavior/orchestrate.py`; report `unanalyzed_count` in `BehaviorOutcome`; write the store back in the version read (R1, R9)
- [x] T010 [US1] Print the "not analyzed" line in `src/spaex/cli/install.py`, `src/spaex/install/local_publish.py` and `src/spaex/cli/behavior_commands.py` (contracts/cli-surface-delta.md)
- [x] T011 [US1] Bring `tests/behavior/unit/test_orchestrate_transaction.py`, `tests/behavior/integration/test_install_end_to_end.py`, `test_fragment_drift.py`, `test_reproducibility.py` and `test_composition_scales.py` in line with an install that does not check

**Checkpoint**: a pin move completes without an operator.

## Phase 4: User Story 2 - The analysis asks only about contradictions (Priority: P1)

**Goal**: `spaex analyze` reports findings, asks about contradictions, stores each answer when given.

**Independent Test**: quickstart 2.

- [x] T012 [P] [US2] Write failing tests in `tests/behavior/integration/test_analyze_command.py`: duplicate listed and not asked; contradiction asked once and applied; interrupted run resumes with the second question only; no terminal exits 21 only with an open contradiction; `--decide` asks about a duplicate and excludes the passage not kept
- [x] T013 [US2] Create `src/spaex/behavior/analysis.py`: run the model step through `check_fragments`, merge with stored open findings, ask through `ask.default_operator_decision`, save analysis state before questions and each answer separately, then render the constitution (R1, R7, R8)
- [x] T014 [US2] Create `src/spaex/cli/analyze.py` (report format, `--decide`, `--all`, `--local`, exit codes), add the migration CLI in `src/spaex/cli/migrate.py`, and register both in `src/spaex/cli/main.py` (contracts/analyze-command.md, R11, R12)
- [x] T015 [US2] Adjust `tests/behavior/unit/test_ask.py` and the fixtures in `tests/behavior/conftest.py` to the new call site of the prompt

**Checkpoint**: the operator can analyze on purpose; duplicates no longer ask.

## Phase 5: User Story 3 - After an update only what changed is analyzed (Priority: P1)

**Goal**: only findings involving a changed fragment are raised.

**Independent Test**: quickstart 3.

- [x] T016 [P] [US3] Write failing tests in `tests/behavior/unit/test_analysis_scope.py` and `tests/behavior/integration/test_analyze_incremental.py`: a finding between unchanged fragments is dropped whatever the stub returns; nothing changed means 0 stub calls; a never-analyzed consumer is analyzed whole; group jobs without a changed fragment are skipped
- [x] T017 [US3] Add `changed` to `CheckInput` and skip jobs without a changed fragment in `src/spaex/behavior/composer/check.py` (contracts/analysis-interface.md, R3)
- [x] T018 [US3] Keep the prompt unchanged; filter findings involving unchanged fragments after parsing in `src/spaex/behavior/analysis.py` so existing checked state stays valid on upgrade
- [x] T019 [US3] Filter findings to those in scope and record the analyzed fragments in `src/spaex/behavior/analysis.py` (FR-007, FR-008)

**Checkpoint**: an update can only raise what it touched.

## Phase 6: User Story 4 - A decided contradiction is not asked again (Priority: P2)

**Goal**: decisions hold per pair of fixed passages.

**Independent Test**: quickstart 4.

- [x] T020 [P] [US4] Write failing tests in `tests/behavior/unit/test_pair_decisions.py`: A–B decided, then A, B, C reported asks only A–C and B–C; a pair with an excluded passage is moot; a spec 030 decision with a narrower range covers the pair of units it intersects; a changed passage text reopens the pair
- [x] T021 [US4] Implement pair decomposition, the moot rule and coverage by spec 030 decisions in `src/spaex/behavior/analysis.py` and `src/spaex/behavior/decisions.py` (R5, R6)
- [x] T022 [US4] Widen every reported passage to units before filtering and keying in `src/spaex/behavior/analysis.py` (R4, FR-009)

**Checkpoint**: an answer lasts until one of its passages changes.

## Phase 7: User Story 5 - The state is visible and can gate a pipeline (Priority: P2)

**Goal**: status and the check command show what is not analyzed and what is open.

**Independent Test**: quickstart 5.

- [x] T023 [P] [US5] Extend `tests/behavior/integration/test_constitution_build_check.py` and `tests/behavior/integration/test_status.py` with failing tests: `--check` fails on "not analyzed" and on an open contradiction with 0 stub calls; status lists the fragments and counts open findings by kind; `--force` is gone
- [x] T024 [US5] Change `--check` and remove `--force` in `src/spaex/cli/behavior_commands.py` and `src/spaex/cli/main.py` (contracts/cli-surface-delta.md)
- [x] T025 [US5] Add `unanalyzed_fragments`, `open_contradiction_count` and `open_duplicate_count` to the status report in `src/spaex/report/` and raise its JSON `format_version`

**Checkpoint**: a skipped analysis is visible and can fail a build.

## Phase 8: Polish and cross-cutting work

- [x] T026 [P] Write `tests/behavior/integration/test_analyze_replays_recorded_findings.py`: the eleven findings recorded under spec 030 as stub output ask 0 questions and exclude nothing (SC-002)
- [x] T027 [P] Write `docs/adr/0029-constitution-analysis-as-its-own-step.md` with the two reversals of spec 030 and the schema decision
- [x] T028 [P] Rewrite "The composed constitution" in `README.md` for the analysis as its own step and add `spaex analyze` to "What you can do today" (FR-015)
- [x] T029 [P] Add a "superseded in part by spec 032" note to `specs/030-verbatim-composition/spec.md` and its three affected contracts
- [x] T030 Run every scenario of `specs/032-constitution-analyze/quickstart.md`, then `uv run pytest -q`, `uv run ruff check .` and `uv run mypy src`; compare with the baseline of T001
- [x] T031 Check every changed or new source file against the 500-line limit and the repository's constitution; split where needed

## Dependencies

- Phase 2 blocks everything else.
- US1 (Phase 3) needs only Phase 2 and is the MVP.
- US2 (Phase 4) needs Phase 2; it is independent of US1 in code but pointless without it.
- US3 (Phase 5) and US4 (Phase 6) extend `analysis.py` from US2 and are done in that order, because US4 keys on the units that US3's filter already sees.
- US5 (Phase 7) needs Phase 2 and the open findings of US2.
- Phase 8 comes last; T026 needs US2 to US4.

## Parallel opportunities

The test-writing tasks marked [P] (T002, T004, T008, T012, T016, T020, T023) touch different files and can be written ahead of their implementation. T027 to T029 are documents and independent of each other. Implementation tasks in `analysis.py` (T013, T019, T021, T022) are sequential.

## Implementation strategy

1. Phase 2, then US1: installs stop blocking. This alone removes the reason a pin move needs an operator, and can be released on its own if the rest slips; until US2 exists there would be no way to analyze, so US1 and US2 ship together.
2. US3, then US4: the analysis gets cheap to repeat and its answers last.
3. US5 and Phase 8: visibility, documents, the replay of the recorded findings.
