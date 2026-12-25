# Changelog

## [7.0.6](https://github.com/haexmas/spaex/compare/v7.0.5...v7.0.6) (2026-12-25)


### Bug Fixes

* **cli:** refuse invalid input instead of printing a traceback ([c8828db](https://github.com/haexmas/spaex/commit/c8828db029e3179eeade850c14a9d8e0802d9aac))
* **composer:** exchange utf-8 with the composer runtime ([a8317ce](https://github.com/haexmas/spaex/commit/a8317ced661ce06964b292d595c06caf556176da))
* **constitution:** fail the check when a published constitution is missing ([00ff038](https://github.com/haexmas/spaex/commit/00ff0381584c672d15550e419f89bd5a39aa0daa))
* **git:** ignore the repository a git hook exports ([b5acde6](https://github.com/haexmas/spaex/commit/b5acde67bb8af4bbbc2e5e3872a289c93cc8346c))
* **git:** keep the cached trees of nested molecule paths apart ([4eb24af](https://github.com/haexmas/spaex/commit/4eb24affe50120d6a0183671d48d3f9527ad2539))
* **git:** retry a refused ssh login as the git user ([40ddf47](https://github.com/haexmas/spaex/commit/40ddf47058a21b60f35ec83b915e45e5b30d3556))
* **install:** fetch pinned revisions the machine does not have yet ([2442d96](https://github.com/haexmas/spaex/commit/2442d96f68d98303ff402f73fb6d9d5b836b8d2c))
* **install:** record every resolved molecule in install.lock ([b5864ba](https://github.com/haexmas/spaex/commit/b5864ba82210dbd468f2a783c44229c0946ec7cd))
* **install:** repair missing generated files and make rollback safe ([e0c968f](https://github.com/haexmas/spaex/commit/e0c968fa4bf1f0b6d1f1682cc35db097374c0f3c))
* **install:** start no program with the repository a git hook exports ([3db655d](https://github.com/haexmas/spaex/commit/3db655ddaf28f082cdca9a246c5e1b573189acaf))
* **io:** keep file permissions on atomic replace ([d1f91ff](https://github.com/haexmas/spaex/commit/d1f91ffffafba33985e2185aab7b5fde6ba84681))
* **status:** accept only a constitution a molecule published ([90ca8b9](https://github.com/haexmas/spaex/commit/90ca8b981c38ed41bd88d57d8af47ba913bcfb5e))
* **status:** do not call a verbatim constitution stale ([b81c4c2](https://github.com/haexmas/spaex/commit/b81c4c28da4291905fd2b95a6c0f797cfcd30c92))

## [7.0.5](https://github.com/haexmas/spaex/compare/v7.0.4...v7.0.5) (2026-12-14)


### Bug Fixes

* **review-state:** retain duplicate key error context ([3663fd3](https://github.com/haexmas/spaex/commit/3663fd358125156d7a42a79e0c362e197425ff16))

## [7.0.4](https://github.com/haexmas/spaex/compare/v7.0.3...v7.0.4) (2026-12-13)


### Bug Fixes

* **review-state:** preserve duplicate-key diagnostic ([d917121](https://github.com/haexmas/spaex/commit/d91712142ba4b7272cdc9bdb766e478aa5cc7080))

## [7.0.3](https://github.com/haexmas/spaex/compare/v7.0.2...v7.0.3) (2026-12-13)


### Bug Fixes

* **review-state:** preserve ledger compatibility and cleanliness ([da46b4d](https://github.com/haexmas/spaex/commit/da46b4dd29d31c8e528fda82df3a31f1e74ee2b9))
* **review-state:** reject duplicate keys and update fixtures ([83b39c5](https://github.com/haexmas/spaex/commit/83b39c5dd0fbbc8e42180bb437ddf46865836cb9))

## [7.0.2](https://github.com/haexmas/spaex/compare/v7.0.1...v7.0.2) (2026-12-12)


### Bug Fixes

* **review-state:** include untracked files in cleanliness check ([3dfbeef](https://github.com/haexmas/spaex/commit/3dfbeef9fa9e0d8c05e14a91e5dbe0d9a67beef9))
* **review-state:** serialize ledger updates across worktrees ([4326612](https://github.com/haexmas/spaex/commit/4326612f09017f9126df3b19673ed04d97a6da07))
* **spaex:** adopt corrected review ledger rules ([43f2279](https://github.com/haexmas/spaex/commit/43f2279f777b270d45a38c967d34c486f5032ad8))

## [7.0.1](https://github.com/haexmas/spaex/compare/v7.0.0...v7.0.1) (2026-12-06)


### Bug Fixes

* **behavior:** start a missing decisions store on schema 2 ([b2f264a](https://github.com/haexmas/spaex/commit/b2f264aab1c9cbedaf302c2efd3f7190e1896ef1))


### Documentation

* **behavior:** clarify decisions store schema ([4ed0472](https://github.com/haexmas/spaex/commit/4ed047272fc95536c8c7f536ed4453044a26329b))

## [7.0.0](https://github.com/haexmas/spaex/compare/v6.0.1...v7.0.0) (2026-12-06)


### ⚠ BREAKING CHANGES

* **behavior:** `spaex constitution build --force` is removed; use `spaex analyze --all`. An install no longer stops at a finding (exit 21 now comes from `spaex analyze`). `spaex analyze` writes `.spaex/decisions.json` in schema version 2, which spaex 6.0 refuses. The JSON output of `spaex status` moves to `format_version` 3.

### Features

* **behavior:** analyze the constitution as its own step ([22d3f74](https://github.com/haexmas/spaex/commit/22d3f748f60ec164032a3dac5375f452f1fa2f5a))


### Bug Fixes

* **behavior:** address analysis review findings ([1e5cdb1](https://github.com/haexmas/spaex/commit/1e5cdb18b1c0415d619ee0a207011de80da56826))
* **behavior:** satisfy lint after CLI split ([ad13873](https://github.com/haexmas/spaex/commit/ad138733440e5577a5996b10b10b3ff77fdc88d6))


### Documentation

* **spec-032:** break the analysis feature into tasks ([a55d556](https://github.com/haexmas/spaex/commit/a55d5566c72acdc5c003bbc18ef09157ddbf409f))
* **spec-032:** plan the analysis as its own step ([4322710](https://github.com/haexmas/spaex/commit/4322710c1f4e8948110e06050cbceeb58ef95672))
* **spec-032:** specify constitution analysis as its own step ([cbc113b](https://github.com/haexmas/spaex/commit/cbc113b24c61a7bfbb5b5575a7dde3419639def1))
* **spec-033:** clarify priority and size reporting ([f4375f4](https://github.com/haexmas/spaex/commit/f4375f4d085d4410cc9027a7d7541a814cc03277))
* **spec-033:** specify keeping the composed constitution small ([c60bfa4](https://github.com/haexmas/spaex/commit/c60bfa48c58bfe474237f1e0f7e75d233d44202b))

## [6.0.1](https://github.com/haexmas/spaex/compare/v6.0.0...v6.0.1) (2026-12-06)


### Documentation

* **readme:** clarify local scope policy status ([c963cb5](https://github.com/haexmas/spaex/commit/c963cb57e2f31d331dba1dfc6a0e50a99b6ae378))
* **readme:** describe local scope in a repository whose team does not use spaex ([fad9b21](https://github.com/haexmas/spaex/commit/fad9b21be22352a401403af583a9961f22193aa4))
* **spec-031:** specify local scope without a project manifest ([627c137](https://github.com/haexmas/spaex/commit/627c137577f7df93e7e9e360b580535fb358e58f))

## [6.0.0](https://github.com/haexmas/spaex/compare/v5.5.0...v6.0.0) (2026-11-22)


### ⚠ BREAKING CHANGES

* .spaex/constitution.md has format version 2 (fragment blocks instead of clauses); the first install asks the findings anew and removes clarifications.json and .stale; the map-reduce composer, the add-time plausibility mode, the composer-prompt override and the clause grammar are gone; the bootstrap block is version 4 (rerun spaex install --global); spaex status --json reports fragment_count, fragments_by_molecule, decision_count and excluded_passage_count instead of clause_counts.

### Features

* render the constitution verbatim and ask the operator about findings ([74e59b0](https://github.com/haexmas/spaex/commit/74e59b0288c82b42f0fa5286b9bc0ad567d1eb86))


### Bug Fixes

* **behavior:** address PR review findings ([e85530f](https://github.com/haexmas/spaex/commit/e85530feb67dcd4cf65bea7c9e2b797ed69cba13))
* **behavior:** align regression checks with review fixes ([49b558a](https://github.com/haexmas/spaex/commit/49b558a5ec62a2a0a287db44811385449ef444bf))
* **behavior:** clear remaining CI findings ([e9044c0](https://github.com/haexmas/spaex/commit/e9044c0e802fe670eceb2758b01d5d967ead5402))
* **behavior:** normalize line endings in freshness checks ([d9f14b9](https://github.com/haexmas/spaex/commit/d9f14b964fdceaff1c3d49e7dc859204014280f9))
* **behavior:** preserve LF output across platforms ([67a2817](https://github.com/haexmas/spaex/commit/67a2817923ea4441d62e911a4ce59d39ce0fbfe7))

## [5.5.0](https://github.com/haexmas/spaex/compare/v5.4.7...v5.5.0) (2026-11-22)


### Features

* **behavior:** add passages, decisions, verbatim rendering and the check parser ([663d9f4](https://github.com/haexmas/spaex/commit/663d9f47300205d37e91a0d59efbbdbdebcf2fa6))


### Bug Fixes

* **behavior:** address review findings in composition ([cb46600](https://github.com/haexmas/spaex/commit/cb46600563600d7ca0920c19fc23ca0443b2f7b3))

## [5.4.7](https://github.com/haexmas/spaex/compare/v5.4.6...v5.4.7) (2026-11-22)


### Documentation

* **spec-030:** ADR 0028 and supersede the composer ADRs ([f518af1](https://github.com/haexmas/spaex/commit/f518af173d9be883caebc5ecf57c1a4f70c14f1d))
* **spec-030:** clarify escaped exclusions ([4fa097a](https://github.com/haexmas/spaex/commit/4fa097acd54c096951220f0fb0fbdc29398c9069))
* **spec-030:** findings are always put to the operator and applied by commenting out ([75b8ccb](https://github.com/haexmas/spaex/commit/75b8ccb94a5a627178ae20428cc38b7970572eec))
* **spec-030:** keep the review wording on line endings and header metadata ([61fa929](https://github.com/haexmas/spaex/commit/61fa929f64456bef9435a27c3d2c8ad7c34ed1ae))
* **spec-030:** mark the superseded contracts ([154d902](https://github.com/haexmas/spaex/commit/154d902bf1ea92d9909547f658f4c71aeae7436b))
* **spec-030:** plan, research, data model, contracts and tasks ([df38f9b](https://github.com/haexmas/spaex/commit/df38f9b19ed939cba2a77ccf83bb504a2401f434))

## [5.4.6](https://github.com/haexmas/spaex/compare/v5.4.5...v5.4.6) (2026-11-22)


### Documentation

* **spec-030:** address review findings ([6142b1d](https://github.com/haexmas/spaex/commit/6142b1d9121245065781383991ed9c573fa6a709))
* **spec-030:** clarify verbatim rendering contract ([c326799](https://github.com/haexmas/spaex/commit/c32679931f351272ea95e50f924474f18b5c572d))
* **spec-030:** spec for verbatim constitution composition ([dee8795](https://github.com/haexmas/spaex/commit/dee879541f092b47ff5cc861e69d98ced2b6c577))

## [5.4.5](https://github.com/haexmas/spaex/compare/v5.4.4...v5.4.5) (2026-11-22)


### Documentation

* name the app haex-vault instead of holzi ([118099d](https://github.com/haexmas/spaex/commit/118099da3b0b70a0cea9c0aaaa958a138ab7d425))

## [5.4.4](https://github.com/haexmas/spaex/compare/v5.4.3...v5.4.4) (2026-10-19)


### Bug Fixes

* **add:** hint `spaex remove --local` when a local carried-over molecule is gone ([f51e677](https://github.com/haexmas/spaex/commit/f51e67764acc85e83e0da1cc8c4850555263d766))


### Documentation

* **spec:** call step 6 of the 013 add contract merge or re-pin ([28186b3](https://github.com/haexmas/spaex/commit/28186b37f1871941804b5c3d45a5faf28ab5a4db))

## [5.4.3](https://github.com/haexmas/spaex/compare/v5.4.2...v5.4.3) (2026-10-15)


### Bug Fixes

* **add:** enforce local singleton rules ([556568e](https://github.com/haexmas/spaex/commit/556568e9a0fb7f65784f73d81acbdcaaf2784cbe))
* **add:** keep adopted molecules when re-pinning a source ([f201de4](https://github.com/haexmas/spaex/commit/f201de4746111223f2afa91992104adc59040c9f))


### Reverts

* run release-please with GITHUB_TOKEN again ([f7249e1](https://github.com/haexmas/spaex/commit/f7249e188b0edd4123b2884b81ac20b6c2637479))


### Documentation

* **spec:** amend 013 so add keeps adopted molecules on re-pin ([d420ebf](https://github.com/haexmas/spaex/commit/d420ebfdb4c4a461df378aafd647643c6bbf5bc2))

## [5.4.2](https://github.com/haexmas/spaex/compare/v5.4.1...v5.4.2) (2026-10-13)


### Bug Fixes

* **speckit:** install agent skills in fresh clones ([b4fd460](https://github.com/haexmas/spaex/commit/b4fd4608b2e58ff69a8bb1252d882a15d2baa74b))
* **speckit:** restore missing integration files through upgrade ([b816eff](https://github.com/haexmas/spaex/commit/b816eff721be141af073da74705fe00b27d1a645))

## [5.4.1](https://github.com/haexmas/spaex/compare/v5.4.0...v5.4.1) (2026-10-13)


### Bug Fixes

* **release:** bump uv.lock in the release commit itself ([05b52e6](https://github.com/haexmas/spaex/commit/05b52e6182b86c6e726e5f3ac83c0887f5a3c9d3))

## [5.4.0](https://github.com/haexmas/spaex/compare/v5.3.2...v5.4.0) (2026-10-13)


### Features

* **local-scope:** add and remove molecules in local scope ([9462976](https://github.com/haexmas/spaex/commit/946297601b05e9439d99b339c27d6182a3026887))
* **local-scope:** add overlay model, schema and git exclude block ([dc9784f](https://github.com/haexmas/spaex/commit/dc9784f738e11607fb53b917972e0cce52448e9e))
* **local-scope:** compose local behavior rules and bump bootstrap block to v3 ([e2ab67e](https://github.com/haexmas/spaex/commit/e2ab67edad53c3f7a392baa7f6d115cb64510ea1))
* **local-scope:** label scope in status, trace and constitution show ([7e11db3](https://github.com/haexmas/spaex/commit/7e11db3ef53096ac9ee9c64126820780ac3cc911))
* **local-scope:** plan and publish local scope during install ([cc0e43f](https://github.com/haexmas/spaex/commit/cc0e43f6343a2185b7185f869f9ad5edab4e6daf))


### Bug Fixes

* **cli:** forward reinstall controls for local remove ([a383716](https://github.com/haexmas/spaex/commit/a383716b6c7161e670f4199835d3181cade91118))
* **local-scope:** address CodeRabbit review findings ([d28cce7](https://github.com/haexmas/spaex/commit/d28cce7be689be5076b95f498623737c7bf212da))
* **local-scope:** guard ignored spaex side effects ([eb2c98d](https://github.com/haexmas/spaex/commit/eb2c98dec17d472b0853b56058a38296b0e96629))
* **local-scope:** keep shadowed overlay, project-owned files and crash convergence ([7711feb](https://github.com/haexmas/spaex/commit/7711feb957d294fcf4d95e8819b36834e5c16077))
* **local-scope:** restore git index after guarded hooks ([184667e](https://github.com/haexmas/spaex/commit/184667eb0733e2c3bde695a3b352bfa21a754816))
* **tests:** make local scope checks portable ([9bd2d7c](https://github.com/haexmas/spaex/commit/9bd2d7c7a705c05872a9f4c54358a644fea1aa8e))


### Documentation

* **local-scope:** document local scope and align spec 029 artifacts with the implementation ([c957278](https://github.com/haexmas/spaex/commit/c9572787e2c04080d8c13c638b84c60f0857e2c7))
* **spec:** add tasks for spec 029 local molecule scope ([68c9a47](https://github.com/haexmas/spaex/commit/68c9a476773be11221e4b6c9f2051b56bc0668d0))

## [5.3.2](https://github.com/haexmas/spaex/compare/v5.3.1...v5.3.2) (2026-10-13)


### Bug Fixes

* **cli:** keep skill_installation policy across add and remove ([a81b163](https://github.com/haexmas/spaex/commit/a81b16392305a90364a962681a24c04fae4267e3))
* **cli:** let spaex remove forward Spec Kit and hook controls ([7ebc86a](https://github.com/haexmas/spaex/commit/7ebc86a1e67d237515cd5399c64c40316352fa40))

## [5.3.1](https://github.com/haexmas/spaex/compare/v5.3.0...v5.3.1) (2026-10-12)


### Bug Fixes

* **speckit:** bootstrap repos without .specify before integration install ([8ceac58](https://github.com/haexmas/spaex/commit/8ceac5884bb410181acfc2dcb2d93671944cb704))


### Documentation

* **speckit:** document bootstrap agent-tool flag ([ac8bcf0](https://github.com/haexmas/spaex/commit/ac8bcf078d18f95615e84cc963de537f3c124e7a))

## [5.3.0](https://github.com/haexmas/spaex/compare/v5.2.3...v5.3.0) (2026-09-28)


### Features

* **manifest:** make molecule version authoritative ([255bd42](https://github.com/haexmas/spaex/commit/255bd42e11ba46745ea725f9c3ca0536f8e9d950))

## [5.2.3](https://github.com/haexmas/spaex/compare/v5.2.2...v5.2.3) (2026-09-25)


### Bug Fixes

* **ci:** auto-sync uv.lock on the release-please PR branch ([0e0e16d](https://github.com/haexmas/spaex/commit/0e0e16d1c5680d422473af66be2621b9085d6877))
* **ci:** dispatch release.yml instead of calling it as a reusable workflow ([dde84ae](https://github.com/haexmas/spaex/commit/dde84aee2761d87e89a05e45d8ec36b5bbd6805c))
* sync uv.lock with pyproject.toml version (5.2.1 -&gt; 5.2.2) ([c2ca37a](https://github.com/haexmas/spaex/commit/c2ca37adecff2198c2eb93b1250d961d0d4d5a32))

## [5.2.2](https://github.com/haexmas/spaex/compare/v5.2.1...v5.2.2) (2026-09-24)


### Bug Fixes

* refresh Spec Kit bootstrap and bundled workflow with current specify-cli ([7bec792](https://github.com/haexmas/spaex/commit/7bec79268fa560b52a01592f2221571b0625bdd1))
* sync uv.lock with pyproject.toml version (5.2.0 -&gt; 5.2.1) ([e0fef9a](https://github.com/haexmas/spaex/commit/e0fef9afdf801c32701b0893aaae8dcb35835ea2))

## [5.2.1](https://github.com/haexmas/spaex/compare/v5.2.0...v5.2.1) (2026-09-24)


### Bug Fixes

* **ci:** chain PyPI publish off release-please outputs ([bed46be](https://github.com/haexmas/spaex/commit/bed46be72cc09f7e9092649ca845a56763412d9d))
* **ci:** synchronize uv lockfile with package version ([1e6ec05](https://github.com/haexmas/spaex/commit/1e6ec05752be771e46eeabb5caf021d8a93ac5f4))

## [5.2.0](https://github.com/haexmas/spaex/compare/v5.1.2...v5.2.0) (2026-09-23)


### Features

* **spec-018:** consumer-controlled skill_installation and spaex skills commands ([ff2277f](https://github.com/haexmas/spaex/commit/ff2277fbcb6cda14cc7f56e0366f473be09c3342))
* **spec-018:** structured external skill references (Phases 2-4) ([422718b](https://github.com/haexmas/spaex/commit/422718ba2f9df50fa7d89e14cf372652070dbfe9))
* **spec-028:** foundational pin-flattening, path-ownership and generation-consistency helpers ([78070c8](https://github.com/haexmas/spaex/commit/78070c8aad65cde1989e700e0176d1926c1d9b3b))
* **spec-028:** implement spaex status (Phase 3, User Story 1) ([5793fd8](https://github.com/haexmas/spaex/commit/5793fd863754edc07cc96d83d1c450817cad6100))
* **spec-028:** implement spaex trace path resolution and CLI (T023-T028) ([9c3b541](https://github.com/haexmas/spaex/commit/9c3b541cd060a47fe2d589d28fdbf283e6015ae0))
* **spec-028:** populate spaex status drift detection (Phase 6, US4) ([fa990e4](https://github.com/haexmas/spaex/commit/fa990e4f8201b68b8818f8b3a55fc788cc7354bf))


### Bug Fixes

* **ci:** keep uv lockfile synchronized ([4b487f1](https://github.com/haexmas/spaex/commit/4b487f1d26f3e28d0282b71c7ba8aa170a899d0b))
* **spec-028:** address status review findings ([578a754](https://github.com/haexmas/spaex/commit/578a75489275f5228c7199ead018965f6bd4ede5))
* **spec-028:** address trace review findings ([ab93759](https://github.com/haexmas/spaex/commit/ab9375982679a721d87773bea6e8c32b3859c6c1))


### Documentation

* add docstrings to behavior trace, install lock, and test helpers ([eb57e74](https://github.com/haexmas/spaex/commit/eb57e748b4ce75e454cdf866923dc1fe8ebe2320))
* close roadmap Phase B without a spec, record Phase C's actual spec number ([f193576](https://github.com/haexmas/spaex/commit/f1935768e8f8cbab0e73444200925738af8e7ff5))
* remove roadmap Phase E, no longer wait for Phase D to decide ([2366d92](https://github.com/haexmas/spaex/commit/2366d9251029fe2bd5ce7d0eb5bf3bbdecc017ae))
* **spec-018:** align external skill documentation ([2c84eee](https://github.com/haexmas/spaex/commit/2c84eeea05b3261a7bb3cdc3208198d8bf4b6452))
* **spec-028:** address PR review findings ([7ce56bd](https://github.com/haexmas/spaex/commit/7ce56bdb0f03d151e0cae55c1311a402a71998c0))
* **spec-028:** polish and close out composition status and provenance query ([5795844](https://github.com/haexmas/spaex/commit/579584434202d8c6416cc78adcf77bd28ed34776))
* **spec-028:** spec, plan, and tasks for composition status and provenance query ([269a6e1](https://github.com/haexmas/spaex/commit/269a6e14c270470f6c1e398a123a41b4de790386))

## [5.1.2](https://github.com/haexmas/spaex/compare/v5.1.1...v5.1.2) (2026-09-21)


### Documentation

* **plans:** bring plan status up to date and drop presets ([a8793c8](https://github.com/haexmas/spaex/commit/a8793c854545e224285f0c8e1d5b14e80b5cbaac))

## [5.1.1](https://github.com/haexmas/spaex/compare/v5.1.0...v5.1.1) (2026-09-19)


### Bug Fixes

* **ci:** address pull request review findings ([0a8c4d2](https://github.com/haexmas/spaex/commit/0a8c4d295e9973043a43f1e9c95ac99d4030625f))
* **release:** let manual dispatch target main via a version input ([1564488](https://github.com/haexmas/spaex/commit/1564488979b7c08e1a84aa42dc79319f0a99f5dd))
* **speckit:** repair drifted claude/codex integrations instead of skipping them ([7a24af9](https://github.com/haexmas/spaex/commit/7a24af97ffe1e98ea72212bd957eb0a585366ff8))

## [5.1.0](https://github.com/haexmas/spaex/compare/v5.0.0...v5.1.0) (2026-09-19)


### Features

* **composer:** deterministic fragment-to-batch partitioning ([9d3764a](https://github.com/haexmas/spaex/commit/9d3764acf0b2113617611e064328ea14cc617a9e))
* **composer:** dispatch batch calls concurrently ([398c6f3](https://github.com/haexmas/spaex/commit/398c6f398b832abe06276f45a4a6c61941b5a00f))
* **composer:** implement SPAEX_LLM_MODEL for the CLI-only path ([a64d28a](https://github.com/haexmas/spaex/commit/a64d28ac158ea22539a2622096c1634aa0dbcad8))
* **composer:** JSON-lines composer log, scaffold batching/reduce modules ([11bac0d](https://github.com/haexmas/spaex/commit/11bac0d0ee20648731ea0ff040f22ca9e8585b78))
* **composer:** log invocation progress and surface host load on timeout ([5e5c035](https://github.com/haexmas/spaex/commit/5e5c0354eb6cb9e456092f70cda07f08b419f221))
* **composer:** map-reduce composition (Spec 026 US1 MVP) ([a202b5f](https://github.com/haexmas/spaex/commit/a202b5f92540c403d53765bb79c958bc282dcf6b))
* **spec-027:** implement generic atom-category delivery and removal ([8396896](https://github.com/haexmas/spaex/commit/83968967ee5a017c89f030b424eccb3cdef645ba))


### Bug Fixes

* **behavior:** log the composed body when completeness check fails ([0632307](https://github.com/haexmas/spaex/commit/06323079ce1db97ba5461c91dcedb30c5d9ab6f5))
* **behavior:** require clause-shaped provenance citations ([90c63d8](https://github.com/haexmas/spaex/commit/90c63d8fa7c53659dec9a35fb9a69f903958290b))
* **behavior:** verify composer output completeness before publish ([65e9275](https://github.com/haexmas/spaex/commit/65e927597c66df5392a68086b5bcc6750661e12b))
* **composer:** align composition ceilings with spec ([c47ef34](https://github.com/haexmas/spaex/commit/c47ef34f0f2a4a9812561468ca4a01e87ddc0db4))
* **composer:** align merge ceiling documentation ([6357b34](https://github.com/haexmas/spaex/commit/6357b34abe08fbc2abe03beea33e409d6aea25ad))
* **composer:** decouple merge ceiling from batching ceiling ([9c6217d](https://github.com/haexmas/spaex/commit/9c6217dfb33f45a0377c03670ba7461351051cba))
* **composer:** don't reject a molecule for fragment count alone ([145a0eb](https://github.com/haexmas/spaex/commit/145a0ebfd87f4ab66d944a53b720c5a624d2b676))
* **composer:** enforce complete batch size limits ([7da874b](https://github.com/haexmas/spaex/commit/7da874bde3dfe79923055a891529f74ca362bb7b))
* **composer:** give merge steps their own byte ceiling ([e28eb66](https://github.com/haexmas/spaex/commit/e28eb66b240d13aacf1456a344c6ee6dd25a6c3d))
* **composer:** guard os.getloadavg for win32 typeshed stub ([40eb64b](https://github.com/haexmas/spaex/commit/40eb64bfd99bc721c09206fe2cb1ff11b3d0a289))
* **composer:** handle missing load average support ([6f39fbb](https://github.com/haexmas/spaex/commit/6f39fbb4d1de5fcdecfb88993024fb43b1343f64))
* **composer:** harden parallel dispatch diagnostics ([d2c9149](https://github.com/haexmas/spaex/commit/d2c9149353de585a9aacc21ea0cc0c3adba397c2))
* **composer:** increase default timeout to 300 seconds ([e414820](https://github.com/haexmas/spaex/commit/e4148200be90b2c6e7760d55a495f6f37934ebf9))
* **composer:** preserve batch clarification completeness context ([a56e69e](https://github.com/haexmas/spaex/commit/a56e69e46933f5ca4c3193fdabdb6e5da8f91ee3))
* **composer:** raise default Composer timeout to 900s ([d521ec3](https://github.com/haexmas/spaex/commit/d521ec3fbe493b8f455bf45e8b50feaff7d9cf66))
* **composer:** raise the default fragment-count batch guard from 12 to 200 ([2bcd80f](https://github.com/haexmas/spaex/commit/2bcd80ff10c6cdb8aac82c57bebba559eaad78a2))
* **composer:** tell the LLM every input fragment needs a citation ([e235556](https://github.com/haexmas/spaex/commit/e235556498daa794e0db344e0d85a3c3a54e8641))
* **composer:** tighten batch byte ceiling, fix dispatch cancellation bug ([7fe4a00](https://github.com/haexmas/spaex/commit/7fe4a00c12216bb969cd83458d04d61a5df8db1c))
* **composer:** treat merge ceiling as a sanity backstop, not tuning ([113a846](https://github.com/haexmas/spaex/commit/113a8465272a938c0c12d5366283ebfdb36e73fe))
* **composer:** verify batch completeness right after each batch call ([0b41fb8](https://github.com/haexmas/spaex/commit/0b41fb838a7c5eaaaedf6d12e5daf75707602602))
* **install:** preserve composer.log across generation rollback ([a5a955d](https://github.com/haexmas/spaex/commit/a5a955db71a142db1e37c9c56072da8a9e2864ed))
* **install:** preserve configured composer logs during rollback ([e200e62](https://github.com/haexmas/spaex/commit/e200e629ffaaba6392b6b948b32566b981da7134))
* **review:** address PR 144 findings ([676446f](https://github.com/haexmas/spaex/commit/676446fa8f31f5109d5e37a505007595aebd239a))
* **spec-027:** address CodeRabbit review findings ([3dd1dae](https://github.com/haexmas/spaex/commit/3dd1dae897114ea6f5d0087a6169310c07bcd0b5))
* **spec-027:** address CodeRabbit review findings on generic atom delivery ([2c0c3fb](https://github.com/haexmas/spaex/commit/2c0c3fb48e119bf19496e9af722adfd79ea9f52e))
* **tests:** update batch ceiling comment ([c842fc7](https://github.com/haexmas/spaex/commit/c842fc77feadd4ee162878d37ded6a8646110a72))


### Documentation

* **adr:** record independent merge ceiling ([e117ff6](https://github.com/haexmas/spaex/commit/e117ff60341c9bcd557f942fe1e07dce2e7d0902))
* **composer:** align invocation contract with cli-only mode ([3b61efa](https://github.com/haexmas/spaex/commit/3b61efac6f289914ca3807087153eb74ae44d50f))
* document first-time Nix flakes/direnv activation setup ([d5543f1](https://github.com/haexmas/spaex/commit/d5543f1a76af3889e5810fa497fb3d56d1eaf55e))
* record spec 026 and the composer scaling incident in the design record ([9ebe172](https://github.com/haexmas/spaex/commit/9ebe17249100b4bee54c67401d6f11e392588fe0))
* **spec-026:** address review findings ([e51e0df](https://github.com/haexmas/spaex/commit/e51e0df17323d882b14cc4c5756e42df892861ed))
* **spec-026:** confirm T020 against this project's real fragment set ([a6ebab5](https://github.com/haexmas/spaex/commit/a6ebab5a698c28ccecacd8e7dc002e96f1ec1279))
* **spec-026:** confirm T020 dogfood build after today's composer fixes ([1e471eb](https://github.com/haexmas/spaex/commit/1e471eba21e48a7a2effb028aaae9aedf5d497d1))
* **spec-026:** cross-reference contract and record ADR 0022 ([f92f216](https://github.com/haexmas/spaex/commit/f92f2160a891e6d7a739f8740683bbdb1e5933a5))
* **spec-026:** spec, plan, and tasks for reliable fragment composition ([987a083](https://github.com/haexmas/spaex/commit/987a0830f190465578b1ad72f0ef1a89fec622d3))
* **spec-027:** spec, plan, and tasks for generic atom-category delivery ([24b49e8](https://github.com/haexmas/spaex/commit/24b49e8538ebb5b00b2aefdcf610a5d044dd4cfd))
