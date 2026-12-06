# Quickstart: verify the analysis as its own step

Run from the worktree with `uv run`. Every model call in the tests is the `stub_check` fixture; no test reaches a real runtime.

## 1. An install never waits (US1)

```sh
uv run pytest tests/behavior/integration/test_reproducibility.py tests/behavior/integration/test_install_end_to_end.py tests/behavior/integration/test_v1_migration.py -q
```

Expect: with changed fragments and no terminal, install succeeds, writes the new text, makes 0 stub calls and prints the "not analyzed" line; with nothing changed, the files and the output equal a recorded 6.0 run.

## 2. The analysis asks only about contradictions (US2)

```sh
uv run pytest tests/behavior/integration/test_findings_decisions.py tests/behavior/unit/test_ask.py -q
```

Expect: a duplicate is listed and not asked; a contradiction is asked once and applied; an analysis interrupted after the first of two answers asks only the second on the next run; without a terminal the exit code is 21 only with an open contradiction; `--decide` asks about a duplicate and excludes the passage that is not kept.

## 3. Only what changed is analyzed (US3)

```sh
uv run pytest tests/behavior/unit/test_analysis_scope.py tests/behavior/integration/test_source_hash_skip.py -q
```

Expect: after one fragment changed, a stub that returns one finding between two unchanged fragments and one involving the changed fragment yields a report with only the second; with nothing changed the stub is not called; a consumer that was never analyzed is analyzed as a whole.

## 4. A decided pair is not asked again (US4)

```sh
uv run pytest tests/behavior/unit/test_pair_decisions.py tests/behavior/unit/test_passage_units.py -q
```

Expect: a decision about A and B is not asked again when the stub reports A, B and C together, and only A–C and B–C are asked; a range inside a multi-line list item is recorded as the whole item; a decision made under spec 030 with a narrower range covers the pair of units it intersects; changing the text of A makes the pair askable again.

## 5. The state is visible (US5)

```sh
uv run pytest tests/behavior/integration/test_constitution_build_check.py tests/behavior/integration/test_status.py -q
```

Expect: status names the fragments that are not analyzed and counts open findings by kind; `constitution build --check` fails on either and makes 0 stub calls; after an analysis both are clean.

## 6. The recorded findings ask nothing (SC-002)

```sh
uv run pytest tests/behavior/unit/test_analysis_scope.py -q -k decided_pair_reported_again
```

Expect: duplicates, including one reported again with a third passage after an earlier "keep all", ask 0 questions and exclude nothing. The eleven findings recorded under spec 030 were all duplicates of this kind; replaying them against real consumer files is the manual check in the pull request.

## 7. Existing stores keep working (FR-013, FR-014)

```sh
uv run pytest tests/behavior/unit/test_decisions_schema_v2.py tests/behavior/integration/test_reproducibility.py -q
```

Expect: a schema 1 store is read; install writes it back as schema 1 with the constitution byte-identical. `spaex migrate decisions` writes a reviewable schema-2 sidecar that preserves the matching checked record. After reviewing and replacing the original with that sidecar, `spaex analyze` writes per-fragment schema-2 state; a passage excluded under spec 030 stays excluded.

## Whole suite

```sh
uv run pytest -q && uv run ruff check . && uv run mypy src
```
