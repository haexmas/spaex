# Contract: CLI surface changes (delta to 030 `cli-surface-delta.md`)

## `spaex install`, `spaex add`, `spaex remove`

- Never call a model and never ask about findings.
- Write the composed constitution from the fragments and the valid decisions.
- Exit code 21 is no longer produced by a finding. It remains for saved decisions that conflict with each other.
- Output, after the existing `composed …` or `reused …` line, when fragments are not analyzed:

  ```text
  3 fragment(s) not analyzed; run `spaex analyze`
  ```

- With nothing changed, output and files are byte-identical to 6.0.

## `spaex analyze`

New. See [analyze-command.md](analyze-command.md).

## `spaex migrate decisions [--local] [--dry-run|--check]`

Prepares a schema-2 decisions store in a `.migrated` sidecar, prints a deterministic diff, and never replaces the source file. Review and apply the sidecar before `spaex analyze`; `--dry-run` prints without writing, and `--check` exits 1 when migration is needed.

## `spaex constitution build`

- Never calls a model.
- `--force` is removed. `spaex analyze --all` runs the model step again.
- `--check` exits 0 only if the file equals a fresh render of the fragments and valid decisions, every fragment is analyzed, and no contradiction is open. It reports one of: "out of date", "version 1", "not analyzed" (with the fragments), "open contradiction" (with the passages). It never calls the model.

## `spaex status`

The constitution summary gains, in text and JSON:

| Field | Meaning |
| ----- | ------- |
| `unanalyzed_fragments` | scoped ids of the fragments that are not analyzed |
| `open_contradiction_count` | number of open contradictions |
| `open_duplicate_count` | number of open duplicates |

`format_version` of the JSON output increases by one.

## `spaex install --global`

Unchanged. The bootstrap block does not mention the check.
