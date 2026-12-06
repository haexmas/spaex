# Contract: `.spaex/decisions.json`

> **Changed by spec 032**: see [`../../032-constitution-analyze/contracts/decisions-schema-v2.md`](../../032-constitution-analyze/contracts/decisions-schema-v2.md).

Committed, next to `.spaex/constitution.md`; the local overlay uses `.spaex/local/decisions.json`. Not edited by hand.

```json
{
  "schema_version": 1,
  "checked": {"source_hash": "<hex>", "prompt_hash": "<hex>"},
  "decisions": {
    "<finding key>": {
      "kind": "duplicate",
      "summary": "…",
      "passages": [
        {"scoped_id": "m1/f1", "text_hash": "<hex>", "text": "…"},
        {"scoped_id": "m2/f2", "text_hash": "<hex>", "text": "…"}
      ],
      "choice": {"kind": "keep", "kept": 0},
      "asked_at": "2026-11-22T10:00:00Z",
      "answered_at": "2026-11-22T10:00:12Z"
    }
  }
}
```

- `choice` is `{"kind":"keep","kept":<index into passages>}` or `{"kind":"keep_all"}`.
- A set of valid decisions must not keep and exclude overlapping lines in the same fragment. Conflicting saved choices make the composed constitution stale and stop install before publication; edit the choices and rerun install.
- `checked` is written only after a completed check; it is absent for a repo that never ran one. `checked.source_hash` is a hash over the exact text of every fragment (LF-canonicalized, whitespace kept; `state.fragments_fingerprint`), not the whitespace-normalized `source_hash` of the composed header, so an edit that only changes whitespace inside a passage runs the check again and cannot void a decision unnoticed. `prompt_hash` is the hash of the effective check prompt.
- Keys of `decisions` are sorted; the file is written atomically with the composed constitution (one transaction, `_commit_behavior_artifacts`).
- Load errors (not JSON, unknown `schema_version`) fail the install with a hint to restore from git, as `clarifications.json` does today.
- Validity and invalidation: data-model.md, "Decision".
