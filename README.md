# spaex — reproducible coding harnesses for any repo and development environment

**Status**: `5.0.0` (external skills remain standard skill content, declared as structured `external_skills` metadata and installed through an explicit consumer-selected adapter, not a molecule hook; see [Spec 018](specs/018-skills-externalization/)). Portmanteau of `spec` and `haex`. See [docs/adr/0011-rename-to-spaex.md](docs/adr/0011-rename-to-spaex.md) for the rename decision and [specs/014-rename-to-spaex/](specs/014-rename-to-spaex/) for the full spec.

## What it is

spaex composes a coding harness for a single repo out of reusable pieces (MCPs, constitutions, slash commands, dev-environment files, and external skill references, collectively "molecules"). You declare which molecules you want in `.spaex/manifest.json`. All spaex-owned project state lives under `.spaex/`; `spaex install` writes participating runtime files deterministically, pinned by SHA. Two consecutive `spaex install` runs on unchanged inputs produce byte-identical output.

## What you can do today

- `spaex add <source-url> <molecule-ids...>`: adopt one or more molecules from a publisher repo into `.spaex/manifest.json` and install them in one invocation. `add` only adds: when the source resolves to a newer revision, molecules already adopted from it are kept and re-pinned to that revision (listed in the output); only `spaex remove` retracts a molecule.
- `spaex remove <molecule-ids...>`: retract one or more molecules from `.spaex/manifest.json` and re-run install (files that only the retracted molecule contributed are deleted).
- `spaex install`: publish adopted molecules atomically into their participating roots. Writes `.spaex/install.lock`.
- `spaex analyze`: look for contradictions and duplicates between the fragments that are new or changed, report duplicates and ask about contradictions (see [The composed constitution](#the-composed-constitution)). The only command that calls a model.
- `spaex migrate decisions`: prepare a schema-2 decisions store as a `.migrated` sidecar and print a diff; review and apply the sidecar before running `spaex analyze` on a schema-1 store. Supports `--dry-run`, `--check`, and `--local`.
- `spaex constitution show`: print the effective spaex constitution to stdout, assembled from adopted molecules per `install.lock`.
- `spaex status`: summarize the repository's active composition — every pinned/installed molecule, what its atoms materialized into, the composed constitution, and any drift between the manifest, the install lock, and the constitution. Read-only.
- `spaex trace <path>`: print which molecule(s) wrote a given file, or every recorded file under a directory. Read-only.
- `spaex skills install`: activate the consumer's `skill_installation` policy for pending `external_skills` references, prompting once (interactively) if none is persisted yet, then running the selected adapter. `spaex install` never does this on its own.
- `spaex skills configure`: change the persisted `skill_installation` policy (mode, adapter, scope, agents) without installing anything or removing already-installed skills.
- `spaex add --local …` / `spaex remove --local …`: adopt or retract molecules for this checkout only (see [Local scope](#local-scope)).

## The composed constitution

`spaex install` writes `.spaex/constitution.md` itself ([Spec 030](specs/030-verbatim-composition/), [ADR 0028](docs/adr/0028-verbatim-composition.md), format version 2). Nothing is summarized or reworded by a language model:

- Every behavior fragment of every adopted molecule appears once, unchanged (CRLF becomes LF, nothing else), in a block `<!-- spaex-fragment id="<molecule>/<fragment>" -->` … `<!-- /spaex-fragment -->`, in order of the scoped id. The same fragments and decisions give a byte-identical file on any machine, and a deleted file is recreated without a model call.
- `spaex install` calls no model and asks nothing ([Spec 032](specs/032-constitution-analyze/), [ADR 0029](docs/adr/0029-constitution-analysis-as-its-own-step.md)). It renders the file from the fragments and the decisions already made, also in CI and inside an agent session, and says how many fragments are not analyzed.
- `spaex analyze` is the step that uses a model. It looks for contradictions and duplicates between passages of different fragments and never writes text. It only raises findings that involve a fragment that is new or changed since its last analysis; spaex enforces this itself, whatever the model returns. Nothing changed means no model call.
- A **contradiction** is put to you: keep the first passage, keep the second, or keep all. The passage you do not keep is commented out in place (`<!-- spaex-excluded kept="…" … -->`, text unchanged apart from escaping a line that is exactly `-->`), so the file the agent reads is coherent. A **duplicate** is listed and not asked; `spaex analyze --decide` asks about duplicates too, for the case that you want one of them gone and cannot change its source.
- A passage is a fixed unit of a fragment: a heading, a list item, a paragraph or a fenced code block. Nested list items are separate units; indented continuation paragraphs stay with their item. An answer is stored in `.spaex/decisions.json` for a pair of passages, bound to their exact text. The same pair reported again, alone or in a larger group, is not asked again; a change to one of the two passages normally triggers a new question. Legacy decisions from schema 1 can cover a whole passage while storing only part of its text, so a change to the unstored remainder may still leave that older decision in effect.
- Without a terminal `spaex analyze` reports, asks nothing, and exits 21 only when a contradiction is open. If the model cannot be reached, the analysis fails and changes nothing; installs are unaffected.
- `spaex constitution build --check` compares the file with a fresh render without calling the model, and fails when fragments are not analyzed or a contradiction is open. `spaex status` shows both. `spaex analyze --all` analyzes every fragment again.

`spaex migrate decisions` prepares `.spaex/decisions.json` schema 2 as `.spaex/decisions.json.migrated`. Review the printed diff, then replace the original with the sidecar before running `spaex analyze`. The migration preserves earlier decisions and a matching schema-1 checked record. Schema 2 is not readable by spaex 6.0, so migrate only when all contributors have upgraded. Use `spaex migrate decisions --local` for the local store.

**Moving from format version 1** (clause lists with `_[from …]_` provenance): run `spaex install` once. The file is rewritten as version 2, `.spaex/clarifications.json` and `.spaex/.stale` are removed, and the old free-text answers are not carried over, because they cannot be applied to passages; run `spaex analyze` once. Rerun `spaex install --global` so the agent instruction block (version 4) matches. `spaex status --json` reports `fragment_count`, `fragments_by_molecule`, `decision_count` and `excluded_passage_count` instead of `clause_counts`.

## Local scope

Every adoption above is **project scope**: recorded in the committed `.spaex/manifest.json` and shared with the whole team. `spaex add --local <source-url> <molecule-ids>` adopts molecules for one developer in one checkout instead ([Spec 029](specs/029-local-molecule-scope/), [ADR 0027](docs/adr/0027-local-molecule-scope.md)):

- The adoption lives in the uncommitted overlay `.spaex/local/manifest.json`; `.spaex/manifest.json` and every project output stay byte-identical.
- Nothing local reaches git, and no committed ignore file is edited. Files under `.spaex/local/` are hidden by a self-ignoring `.spaex/local/.gitignore`. Local files elsewhere (exclusive atoms, files a local hook or the local Spec Kit run created) are listed in a spaex-owned, per-worktree block in git's `info/exclude`.
- Local behavior fragments compose into `.spaex/local/constitution.md`, which agents read after `.spaex/constitution.md` (bootstrap block version 4: rerun `spaex install --global`). Project rules prevail on conflict.
- Project scope always wins. A molecule already adopted in project scope cannot be adopted locally, and a later project adoption shadows the local entry. A local write to a project-owned or git-tracked path, including one made by a local install hook, refuses the install and is reverted.
- `spaex status`, `spaex trace` and `spaex constitution show` label every molecule, file and section with its scope (`status` JSON `format_version: 3`; `trace` JSON `format_version: 2`).

`info/exclude` is shared by all worktrees of a clone, so a local entry from one worktree also hides an untracked file at the same path in the others. A spaex version without local scope drops `.spaex/local/` on its next install; recreate it with `spaex add --local`.

### Technical workaround for a repository whose team does not use spaex

Local scope needs a project manifest to exist: `spaex add --local` refuses without `.spaex/manifest.json`, and the bootstrap block makes that file the condition for an agent to look for a constitution at all. The following steps were verified as a technical workaround, but they do not settle whether a local manifest can authorize external molecule content. The current opt-in rule forbids inheriting external harness content when the per-project allowlist is empty. Do not use this workaround to adopt external molecules until [Spec 031 FR-014](specs/031-local-only-scope/spec.md#functional-requirements) is resolved.

Once that policy question is resolved, the technical steps are:

1. Add `.spaex/` to the repository's `.gitignore` and commit that line. It is the one change the team sees.
2. Create a placeholder project manifest, `.spaex/manifest.json`, with an empty adoption list. The line from step 1 hides it:

   ```json
   {
     "spaex_version": "4",
     "identity": "com.example.team-repository",
     "compounds": []
   }
   ```

3. Adopt in local scope: `spaex add --local <source-url> <molecule-ids>`.

Git then reports nothing. Local files outside `.spaex/` are excluded by the block in `info/exclude` described above, and agents read `.spaex/local/constitution.md` because a project manifest exists.

When the team later adopts spaex, it removes the ignore line and commits a project manifest of its own. A pull then replaces the placeholder (git overwrites an ignored file) and the local adoptions stay installed.

[Spec 031](specs/031-local-only-scope/) describes local scope without a project manifest, which would make steps 1 and 2 unnecessary. It is recorded for later and not implemented.

## Molecule install-hooks

A molecule may declare an optional `install_hook` in its `manifest.json`. `spaex install` invokes it as a normal subprocess (arbitrary code, consumer-user permissions, full environment inheritance) after any required atom materialization and before publishing the install.lock generation; hook-only molecules run without atom materialization. Per-molecule `on_failure: "abort" | "warn"` selects between transaction rollback and continue-with-`hook_status`-recorded. Consumers can opt out for a single invocation via `spaex install --no-install-hooks` (or `spaex add --no-install-hooks` / `spaex remove --no-install-hooks`; both also accept `--speckit-agents` and `--no-speckit-integrations` for their internal install). See [docs/install-hooks.md](docs/install-hooks.md) for the full contract: declaration schema, execution semantics, the four failure kinds, idempotency, non-reversibility, and the trust model.

## Atom-category conventions

The v4 molecule-manifest schema treats `atoms{}` as an open `Dict[str, List[str]]` map. Publishers pick category names by convention. Common categories today: `behavior`, `slash_commands`, `agents`, `mcps`. The legacy `constitution` category remains readable for older molecules but is not the canonical way to contribute policy.

**Environment-config files** (`flake.nix`, `Dockerfile`, `devcontainer.json`, `.envrc`, `shell.nix`, etc.) can be declared under any category name a publisher chooses. The retired `skill` and `skills` categories are the one exception: a skill may still live in the publisher repository, but is declared as a structured `external_skills` reference and installed only through an explicit, consumer-selected adapter (`spaex skills install`), never a molecule `install_hook`. Spec 014 makes no other naming commitment here; multi-environment vocabulary (dev/staging/prod), consumer-side selection, and orchestration verbs are the scope of Spec 015 (planned; see [docs/plans/2026-09-07-slot-015-multi-environment-placeholder.md](docs/plans/2026-09-07-slot-015-multi-environment-placeholder.md)).

### Activating an adopted Nix devShell

A molecule that delivers `flake.nix`/`.envrc` under an environment-config
category (e.g. `com.github.haexmas.atoms.nix-devshell-base`) only writes
those files; it does not — and should not — provision Nix or direnv
themselves, since that needs interactive root access spaex should not
attempt unattended. Three preconditions are easy to miss on a fresh
machine after `spaex install`:

1. **Flakes must be enabled.** A default Nix install has `nix-command`
   and `flakes` behind the `experimental-features` flag — without it,
   `nix develop`/direnv's `use flake` fail with `experimental Nix
   feature 'nix-command' is disabled`. Enable it per-user, no root
   needed:

   ```bash
   mkdir -p ~/.config/nix
   echo "experimental-features = nix-command flakes" >> ~/.config/nix/nix.conf
   ```

2. **direnv itself must be installed** (Nix does not bring it in):
   `sudo pacman -S direnv`, `sudo apt install direnv`,
   `brew install direnv`, or `nix profile install nixpkgs#direnv`.

3. **direnv must be hooked into your shell**, then open a new shell:

   ```bash
   # bash (~/.bashrc) / zsh (~/.zshrc)
   eval "$(direnv hook bash)"   # or: zsh

   # fish (~/.config/fish/config.fish)
   direnv hook fish | source
   ```

With all three in place, `cd` into the consumer repo and run
`direnv allow` once; direnv builds the devShell and loads its tools into
`PATH` automatically on every subsequent `cd`. Without direnv,
`nix develop` (with flakes enabled per step 1) drops into an equivalent
shell manually.

## Install

**Once published to PyPI (upcoming with the `v5.0.0` tag):**

```bash
pipx install spaex
```

**From a local checkout (development):**

```bash
git clone https://github.com/haexmas/spaex.git
cd spaex
pip install -e '.[dev]'
```

Requires Python 3.14.x and Git 2.30+ on `$PATH`. spaex includes `uv` for
isolated, pinned CLI provisioning; `jsonschema` and `pyyaml` are the other
runtime dependencies.

### External skills

Molecules may keep standard `SKILL.md` directories in the publisher
repository, including `haexmas/atoms`. They are not copied by spaex's atom
materializer. A molecule declares them as structured `external_skills`
metadata: a repository, a full 40-character revision SHA, and a
repository-relative skill path (co-located with the molecule or elsewhere).
No `install_hook` is required or used for skill installation.

```json
"external_skills": [
  {
    "repository": "https://github.com/haexmas/atoms",
    "revision": "0123456789abcdef0123456789abcdef01234567",
    "path": "skills/example-skill"
  }
]
```

Normal `spaex install` never installs or materializes a referenced skill; its
structured declaration remains in the pinned molecule manifest as metadata,
reported as pending. Installation is a separate, explicit, consumer-selected
operation: run `spaex skills install` to choose a mode, adapter, scope, and
agents (persisted under `skill_installation` in `.spaex/manifest.json`) and
invoke the adapter, or `spaex skills configure` to change that policy without
installing. See the [Spec 018 design](specs/018-skills-externalization/spec.md)
and its [consumer policy contract](specs/018-skills-externalization/contracts/consumer-manifest-skill-installation.v1.md)
for the full command and policy semantics.

After `spaex install` completes, `.spaex/install.lock` is present and byte-identical across two consecutive runs.

## The spaex vocabulary at a glance

- **Compound** (`.spaex/manifest.json.compounds[]`): a `(source, revision)` pair with a list of adopted `molecules[]`. The consumer's allowlist.
- **Molecule**: a published, reverse-DNS-identified bundle that a publisher declares in its root `manifest.json` under `molecules{}`.
- **Atom**: a single delivered file, grouped under a category key in a molecule's `manifest.json` `atoms{}` map.

This vocabulary (compounds -> molecules -> atoms) is the clean-cut spaex format. There is no migration command or legacy manifest fallback.

## Multi-device delegation

Not part of spaex. That is a separate project: [haex-vault](https://github.com/haex-space/haex-vault) (Nostr + iroh + MCP agent plane, single-user first). spaex is deliberately scoped to one repo, one device.

## Environment variable

`spaex` honors `$SPAEX_STATE` for the per-invocation publisher-clone state directory. Unset falls back to `~/.local/share/spaex/`. `spaex install` fetches every pinned revision that is missing there, so a fresh machine needs network access to the publishers once.

## Documentation

- Every spec under [specs/](specs/) is authoritative for the mechanism it introduces.
- Design plans under [docs/plans/](docs/plans/) capture pre-spec requirements.
- Architecture Decision Records under [docs/adr/](docs/adr/) record decisions that reshape the system.
- The constitution at [.specify/memory/constitution.md](.specify/memory/constitution.md) is the non-negotiable invariant set every spec, plan, and implementation MUST respect.
