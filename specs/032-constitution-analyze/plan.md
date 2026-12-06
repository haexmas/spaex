# Implementation Plan: Constitution Analysis as Its Own Step

**Branch**: `032-constitution-analyze` | **Date**: 2026-12-06 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/032-constitution-analyze/spec.md`

## Summary

The check of spec 030 leaves the install. `spaex install` renders the composed constitution from the fragments and the stored decisions and never calls a model or asks a question. A new command, `spaex analyze`, runs the model step on purpose: it looks only at findings that involve a fragment changed since its last analysis, reports duplicates without asking, asks about contradictions, and stores each answer for a pair of fixed passages (a list item or paragraph), so a regrouped or recut finding is not asked again. Status and `spaex constitution build --check` show what is not analyzed and which contradictions are open.

The design decisions and the alternatives are in [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.14 (`requires-python = ">=3.14,<3.15"`)

**Primary Dependencies**: standard library; `jsonschema`, `pyyaml`, `uv` as today. No new dependency.

**Storage**: files under `.spaex/` (`constitution.md`, `constitution.d/`, `decisions.json`), and their counterparts under `.spaex/local/`.

**Testing**: `pytest` (unit, integration, contract, behavior suites), `ruff`, `mypy`, as run by `.github/workflows/spec-007-ci.yml`. The model call is replaced in tests by the `stub_check` fixture of `tests/behavior/conftest.py`.

**Target Platform**: the spaex CLI on Linux, macOS and Windows.

**Project Type**: CLI.

**Performance Goals**: an install makes zero model calls (SC-005); status and the check command answer in under one second without a model call (SC-006).

**Constraints**: the composed constitution of a consumer without open contradictions and without excluded passages stays byte-identical (FR-014); decisions made under spec 030 keep their effect (FR-013); spaex itself, not the model, restricts findings to changed fragments (FR-007).

**Scale/Scope**: 15 to 40 fragments per consumer today; the 150 kB payload ceiling of `check_fragments` and its grouping stay.

## Constitution Check

*GATE: evaluated before Phase 0 and again after Phase 1. Result both times: pass, with one item for the operator.*

**Spec Kit constitution** (`.specify/memory/constitution.md`)

| Principle | Assessment |
| --------- | ---------- |
| I. Specifications are the product contract | Pass. The spec names the two decisions of spec 030 it reverses. |
| II. Plans must be traceable | Pass. Every decision in research.md cites the requirement it serves; the structure below maps decisions to files. |
| III. Cross-artifact consistency | Pass, with work: this feature changes contracts of spec 030 (`check-interface.md`, `decisions-schema.md`, `cli-surface-delta.md`). The contracts here state the delta, and spec 030 gets a "superseded in part by 032" note. |
| IV. Tasks must be independently verifiable | Pass. Each user story has its own test module (quickstart.md). |
| V. Scope is explicit | Pass. Publisher-side analysis, publisher-provided decisions and comparing project with local passages are out of scope. |

**spaex constitution** (`.spaex/constitution.md`)

| Rule | Assessment |
| ---- | ---------- |
| `speckit-workflow-adherence` | Pass. Specify, review, plan; the review gates of `.specify/workflows/speckit/workflow.yml` are observed. |
| `self-modifying-instructions-review-gated` | **For the operator.** The rule asks that a schema migration of a versioned config file run through an explicit migration verb that writes a sidecar, prints a diff and supports a dry run. `decisions.json` moves from schema version 1 to 2 (research R9). This plan makes the change happen only when the operator runs `spaex analyze`, never on install, and the file is tracked, so the change is a reviewable diff. It does not write a sidecar. Spec 030 changed the composed file's format in place on install; this plan is stricter than that precedent and looser than the rule's letter. See Complexity Tracking. |
| `general-coding`: files up to 500 lines | Pass by design. `orchestrate.py` (456) and `composer/invoke.py` (485) are near the limit, so the analysis goes into a new module and `orchestrate.py` shrinks. |
| `general-coding`: tests in separate files | Pass. |
| `ponytail` / graphify-first: extend what exists | Pass. `finding_key`, `validate_range`, `locate`, `check_fragments`, `ask.default_operator_decision` and `Decision` are reused; see the table under the source tree. The worktree has no graph snapshot, so the graph of the primary checkout (refreshed for this plan) is consulted before each new named artifact during implementation. |
| `conventional-commit-messages`, `pr-required-for-main`, `merge-strategy-no-squash` | Pass. One PR; the command-line break makes it `feat!`. |

## Project Structure

### Documentation (this feature)

```text
specs/032-constitution-analyze/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── analyze-command.md
│   ├── analysis-interface.md
│   ├── decisions-schema-v2.md
│   └── cli-surface-delta.md
└── tasks.md              # written by /speckit-tasks
```

### Source Code (repository root)

```text
src/spaex/behavior/
├── analysis.py            # NEW      what changed, run the analysis, filter, pairs, ask, store (R1, R3, R5, R7)
├── passages.py            # CHANGED  units of a fragment, widening a range to units (R4)
├── decisions.py           # CHANGED  schema 2: analysis state, open findings, pair coverage (R2, R6, R7, R9)
├── state.py               # CHANGED  "unanalyzed" and "open contradiction" in Assessment and diagnose (R2, R7)
├── orchestrate.py         # CHANGED  no model call; reports the unanalyzed count (R1)
├── ask.py                 # unchanged (the prompt is reused)
├── render.py              # unchanged (exclusion works on line ranges, which units are)
└── composer/
    ├── check.py           # CHANGED  payload marks changed fragments; jobs without one are skipped (R3)
    └── prompt.py          # CHANGED  one rule about changed fragments; prompt version bump (R3)
src/spaex/cli/
├── analyze.py             # NEW      `spaex analyze` (R8, R10, R11, R12)
├── main.py                # CHANGED  registers the command; removes `constitution build --force`
├── behavior_commands.py   # CHANGED  `--check` semantics, messages (R10)
└── install.py             # CHANGED  message about unanalyzed fragments (R10)
src/spaex/install/local_publish.py   # CHANGED  same message for the local document
src/spaex/report/          # CHANGED  status shows unanalyzed fragments and open findings (R10)
docs/adr/0029-constitution-analysis-as-its-own-step.md   # NEW  records the two reversals of spec 030
README.md                  # CHANGED  "The composed constitution" section (FR-015)
specs/030-verbatim-composition/spec.md   # CHANGED  note: superseded in part by 032
tests/behavior/unit/        # NEW  test_passage_units.py, test_analysis_scope.py, test_pair_decisions.py,
                            #      test_decisions_schema_v2.py; CHANGED test_state.py, test_ask.py,
                            #      test_orchestrate_transaction.py
tests/behavior/integration/ # NEW  test_install_makes_no_model_call.py, test_analyze_command.py,
                            #      test_analyze_incremental.py, test_analyze_replays_recorded_findings.py;
                            #      CHANGED test_install_end_to_end.py, test_constitution_build_check.py,
                            #      test_fragment_drift.py, test_reproducibility.py, test_composition_scales.py
```

| New artifact | Reuses |
| ------------ | ------ |
| units of a fragment | `canonical_lines`, the fence handling of `validate_range` |
| pair key | `finding_key` unchanged, applied to two passages |
| asking | `ask.default_operator_decision` unchanged |
| applying a decision | `render.excluded_ranges` and `render` unchanged |
| running the model | `check_fragments`, `run_check`, `invoke_raw` with one more field in `CheckInput` |
| a stored decision | `Decision`, `PassageRef`, `Choice` unchanged |

**Structure Decision**: Single project. Everything that decides what is asked and stored lives in `analysis.py`, `passages.py` and `decisions.py`, which have no model dependency and are tested without a stub; `composer/` keeps only what talks to the model.

## Complexity Tracking

| Deviation | Why it is needed | Simpler alternative and why it was rejected |
| --------- | ---------------- | ------------------------------------------- |
| `decisions.json` changes its schema version without a migration verb and sidecar (`self-modifying-instructions-review-gated`) | The store needs the per-fragment analysis state and the open findings (FR-007, FR-012). | Keeping schema 1 and adding keys: spaex 6.0 drops unknown keys on its next write, so the state would vanish silently. A separate `spaex migrate` verb: a second command the operator has to know for one file whose change `spaex analyze` already makes on purpose and visibly. |
| A breaking command-line change (`constitution build --force` removed) | Its meaning, "run the check again", belongs to `spaex analyze --all`. | Keeping `--force` as an alias: `constitution build` would keep a path that calls the model, against FR-003. |
