# Contract: `spaex analyze`

```text
spaex analyze [--decide] [--all] [--local]
```

| Option | Effect |
| ------ | ------ |
| (none) | Analyze the project constitution: fragments that are not analyzed, against all fragments. Ask about open contradictions. |
| `--decide` | Also ask about open duplicates. With nothing to analyze, this makes no model call. |
| `--all` | Treat every fragment as not analyzed. |
| `--local` | Analyze the local constitution of spec 029 and its own store instead. |

Before analysis, a schema-1 decisions store must be migrated and reviewed with `spaex migrate decisions`; use `--local` on that command for the local store. `spaex analyze` refuses to upgrade the store in place.

## Behaviour

1. Determine the fragments that are not analyzed. If there are none and `--all` is not given, make no model call.
2. Otherwise call the model once per job (one job, or the group jobs of a large set that contain a changed fragment).
3. Widen every reported passage to units, drop findings out of scope, and merge what remains with the open findings already stored.
4. Print the report.
5. In a terminal: ask about every open contradiction, pair by pair, skipping decided and moot pairs; with `--decide`, about open duplicates as well. Store each answer when it is given.
6. Save the analyzed fragments and current open findings in the migrated schema-2 store before asking questions. Save each answer separately when it is given. After questions finish or are interrupted, call `orchestrate.run` to render the constitution. These writes are separate: analysis state and answers remain saved if rendering is interrupted or fails.

## Report

One block per kind, contradictions first:

```text
analyzed 3 fragment(s) against 15

contradictions (1)
  1. <summary>
     <scoped id>, lines 12-14
     <scoped id>, lines 30-31

duplicates (2)  not asked; decide with `spaex analyze --decide`
  1. <summary>
     <scoped id>, lines 5-7
     <scoped id>, lines 123-125
  2. ...
```

With nothing to report: `analyzed 3 fragment(s) against 15: no findings`. With nothing to analyze: `everything is analyzed`, followed by the open findings if any.

## Exit codes

| Code | When |
| ---- | ---- |
| 0 | no contradiction is open at the end |
| 21 | a contradiction is open at the end: no terminal, or the operator declined to answer |
| 30 to 34 | the model runtime failed, as for the check of spec 030; nothing is written |

A duplicate never changes the exit code.

## Without a terminal

The command reports, asks nothing, records the analysis state and the open findings, and exits 21 only when a contradiction is open.
