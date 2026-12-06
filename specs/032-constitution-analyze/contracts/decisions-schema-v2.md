# Contract: `decisions.json`, schema version 2 (delta to 030 `decisions-schema.md`)

```json
{
  "schema_version": 2,
  "analysis": {
    "prompt_hash": "<sha256>",
    "fragments": {
      "<molecule-id>/<fragment-id>": "<sha256>"
    }
  },
  "open": [
    {
      "kind": "contradiction",
      "summary": "<one sentence>",
      "passages": [
        { "scoped_id": "<molecule-id>/<fragment-id>", "text_hash": "<sha256>", "text": "<passage>" },
        { "scoped_id": "<molecule-id>/<fragment-id>", "text_hash": "<sha256>", "text": "<passage>" }
      ]
    }
  ],
  "decisions": {
    "<key>": {
      "kind": "contradiction",
      "summary": "<one sentence>",
      "passages": ["...", "..."],
      "choice": { "kind": "keep", "kept": 0 },
      "asked_at": "<timestamp>",
      "answered_at": "<timestamp>",
      "match_mode": "exact"
    }
  }
}
```

| Key | Change |
| --- | ------ |
| `schema_version` | `2` |
| `checked` | retained only in the reviewed migration sidecar when converting a matching schema-1 store; removed when the first analysis state is saved |
| `analysis.fragments` | new: per analyzed fragment, the hash of its scoped id, modality and canonical body at the time |
| `open` | new: the undecided findings of the last analysis, sorted by kind, then by the first passage |
| `decisions` | new pair decisions have exactly two passages and `match_mode: "exact"`; older schema-2 entries without the field keep passage-overlap matching |

## Reading and writing

- Both schema versions are read. A file with any other version is refused as today.
- A missing file is an empty store in schema 2: a store that does not exist yet has nothing to migrate, and `spaex migrate decisions` says so.
- `spaex install`, `add`, `remove` and `spaex constitution build` write the version they read. They change only `decisions` (dropping entries whose passages no longer exist) and, in schema 2, `analysis.fragments` and `open` in the same way.
- `spaex migrate decisions` prepares a schema-2 `.migrated` sidecar and preserves `checked` during migration. `spaex analyze` requires the reviewed schema-2 file and then writes per-fragment analysis. New decisions use exact pair-key matching; older schema-2 decisions without `match_mode` retain legacy overlap matching.
- A schema 1 file read by this version: `checked` equal to the current fragments and prompt means every fragment is analyzed; anything else means none is.
- spaex 6.0 refuses a schema 2 file. A consumer whose team mixes versions stays on schema 1 until everyone has moved, by not running `spaex analyze`.

## Header of the composed constitution

Unchanged. `build_input_hash` still covers the key and choice of every valid decision, so a consumer that makes no new decision keeps its header byte for byte.
