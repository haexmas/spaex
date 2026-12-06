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
    "<key>": { "...": "as in schema 1" }
  }
}
```

| Key | Change |
| --- | ------ |
| `schema_version` | `2` |
| `checked` | removed; `analysis` replaces it |
| `analysis.fragments` | new: per analyzed fragment, the hash of its scoped id, modality and canonical body at the time |
| `open` | new: the undecided findings of the last analysis, sorted by kind, then by the first passage |
| `decisions` | unchanged in shape and keying; a new entry has exactly two passages |

## Reading and writing

- Both schema versions are read. A file with any other version is refused as today.
- `spaex install`, `add`, `remove` and `spaex constitution build` write the version they read. They change only `decisions` (dropping entries whose passages no longer exist) and, in schema 2, `analysis.fragments` and `open` in the same way.
- `spaex analyze` writes schema 2.
- A schema 1 file read by this version: `checked` equal to the current fragments and prompt means every fragment is analyzed; anything else means none is.
- spaex 6.0 refuses a schema 2 file. A consumer whose team mixes versions stays on schema 1 until everyone has moved, by not running `spaex analyze`.

## Header of the composed constitution

Unchanged. `build_input_hash` still covers the key and choice of every valid decision, so a consumer that makes no new decision keeps its header byte for byte.
