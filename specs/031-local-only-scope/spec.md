# Feature Specification: Local Scope Without a Project Manifest

**Feature Branch**: `031-local-only-scope`

**Created**: 2026-12-06

**Status**: Draft, deferred. Recorded for later; not scheduled for implementation.

**Input**: User description: "Local scope (spec 029) exists so that a developer can use their own rules without imposing them on the team. Today it only works in a repository that already has a committed `.spaex/manifest.json`: `spaex add --local` refuses without one, and the bootstrap block tells agents to look for that file only. In a team repository that does not use spaex, the developer would have to commit a manifest, which is exactly the imposition local scope was meant to avoid, or create a placeholder manifest and hide it from git by hand. Local adoption must work in a repository that has no project manifest, with nothing committed and nothing visible to the team."

## Why this is deferred

The operator's need (personal molecules in a team repository) can be met today without any change to spaex, at the price of one visible line in the team's ignore file. Verified on 2026-12-06 with spaex 5.4.2 and with the source of 6.0.0:

1. Add `.spaex/` to the repository's committed `.gitignore` (and `graphify-out/` when the graphify molecule is wanted).
2. Create a placeholder project manifest with an empty adoption list. The line from step 1 hides it.
3. Adopt in local scope as spec 029 describes.

Git then reports nothing, files outside `.spaex/` are excluded by spec 029's own mechanism, and agents read the constitutions because a project manifest exists. When the team later commits a project manifest of its own and removes the ignore line, the developer's pull succeeds: git replaces the ignored placeholder with the team's file, and the local adoptions stay installed.

The operator accepts that line in the team's ignore file for now. What this feature adds on top is the case where even that is unwanted: no committed change at all, no placeholder, and no file spaex leaves at a path the team will later use. It is worth building when a team repository must stay completely untouched, or when the placeholder step turns out to be forgotten or done wrong in practice.

## Terminology

This specification uses the terms of spec 029:

- **Project scope**: adoptions recorded in the committed `.spaex/manifest.json` (the **project manifest**), shared with everyone who clones the repository.
- **Local scope**: adoptions recorded in the uncommitted `.spaex/local/manifest.json` (the **local manifest**), for one developer in one checkout.
- **Local-only checkout**: a checkout that has a local manifest and no project manifest. This specification introduces it.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Adopt personal molecules in a repository that does not use spaex (Priority: P1)

A developer works in a team repository. The team keeps its agent instructions in the usual instruction files and has never heard of spaex. The developer wants their own rules in this checkout as well: the same molecules they use in their private projects. They run the local adoption command once. The molecules are installed for this checkout, and nothing about it is visible to the team: no new file appears in the repository's status, no tracked file changes, and nothing has to be committed, ignored or cleaned up by hand.

**Why this priority**: This is the purpose of the feature. Without it, local scope cannot be used in the one place it was designed for: a repository whose team has not opted in.

**Independent Test**: In a git repository with no spaex files, run the local adoption command for one molecule. The molecule's content is installed, and the repository's status is byte-identical to its status before the command.

**Acceptance Scenarios**:

1. **Given** a git repository without a project manifest, **When** the developer adopts a molecule in local scope, **Then** the command succeeds, the molecule is recorded in the local manifest, and its content is installed in this checkout.
2. **Given** the same repository after that adoption, **When** the developer asks git for the repository's status, **Then** it reports no added, modified or untracked path.
3. **Given** the same repository after that adoption, **When** the developer inspects the directory that holds spaex's state, **Then** no project manifest and no other project-scope file has been created.
4. **Given** a git repository without a project manifest, **When** the developer runs the adoption command without asking for local scope, **Then** the command refuses exactly as it does today and creates nothing.

---

### User Story 2 - Agents apply the developer's local rules in a local-only checkout (Priority: P1)

The developer has installed the global bootstrap block, so their agent runtimes know to look for a spaex constitution when they enter a repository. In a local-only checkout the agent finds and follows the developer's local constitution. In a repository with neither manifest the agent applies no spaex rules at all, as today.

**Why this priority**: A local adoption that installs rules no agent reads delivers nothing. The bootstrap block currently makes the project manifest the condition for looking at all, so a local-only checkout would be skipped.

**Independent Test**: With the updated bootstrap block installed, open an agent session in a local-only checkout that carries a local behavior rule; the agent reads the local constitution. Open one in a repository with no spaex files; the agent reads none.

**Acceptance Scenarios**:

1. **Given** a local-only checkout with a local constitution and a runtime carrying the updated bootstrap block, **When** the agent starts in that checkout, **Then** it reads the local constitution and treats it as the developer's own rules for this checkout.
2. **Given** a repository with neither a project manifest nor a local manifest, **When** the agent starts there, **Then** the bootstrap block gives it nothing to read.
3. **Given** a checkout with both a project manifest and local adoptions, **When** the agent starts there, **Then** it reads the project constitution first and the local one after it, and the project constitution prevails on conflict, as spec 029 defines.
4. **Given** a runtime that still carries the previous bootstrap block, **When** the developer checks the global installation, **Then** the check reports that the block is outdated and how to upgrade it.

---

### User Story 3 - Everyday commands work in a local-only checkout (Priority: P2)

After the first adoption the developer keeps working: they install again after changing a pin, look at what is installed and where a file came from, print the effective constitution, and eventually remove a molecule. Each of these works in a local-only checkout the way it works for local scope in a repository that has a project manifest. Removing the last local molecule leaves the repository as git saw it before the first adoption.

**Why this priority**: The first adoption is useless if the next command refuses for lack of a project manifest. It ranks below the first two stories because those establish that the mode exists at all.

**Independent Test**: In a local-only checkout, run install twice, then status, trace, constitution show and local remove. Every command succeeds; the second install changes nothing; after the remove, the repository's status equals its status before any adoption.

**Acceptance Scenarios**:

1. **Given** a local-only checkout, **When** the developer runs install twice without changing anything, **Then** both succeed and the second changes no file.
2. **Given** a local-only checkout, **When** the developer asks for the status, the origin of a file or the effective constitution, **Then** each command answers for local scope and reports that no project scope is present, without an error.
3. **Given** a local-only checkout with one local molecule, **When** the developer removes it in local scope, **Then** everything that adoption installed is removed, and git reports the same status as before the first adoption.
4. **Given** a repository with neither manifest, **When** the developer runs install or a local remove, **Then** the command refuses with the same diagnostic as today.

---

### User Story 4 - The team adopts spaex later (Priority: P2)

Some time after the developer started using local scope, the team decides to use spaex and commits a project manifest. The developer pulls. The pull succeeds, the checkout is now an ordinary one with both scopes, and from then on project scope prevails as spec 029 defines.

**Why this priority**: A local-only checkout must not block the repository's own future. If the mode left files at paths the team later commits, the developer's next pull would fail, and they would have to find and delete spaex's leftovers by hand.

**Independent Test**: Create a local-only checkout, then bring in a commit that adds a project manifest and its installed files. The update succeeds without a conflict over spaex's files, and the next install treats both scopes as spec 029 describes.

**Acceptance Scenarios**:

1. **Given** a local-only checkout, **When** a commit that adds a project manifest and its installed project files is pulled, **Then** the pull succeeds without any conflict over a file spaex created.
2. **Given** that checkout after the pull, **When** the developer runs install, **Then** the project molecules are installed from project scope and the local molecules remain installed from local scope.
3. **Given** a molecule the developer adopted locally and the team now adopts in project scope, **When** the developer runs install, **Then** it is installed from project scope only and the local entry is reported as shadowed, as spec 029 defines.

---

### Edge Cases

- The directory is not a git repository: local scope works there as spec 029 defines, since there is nothing to exclude from. A missing project manifest does not change that.
- A local molecule delivers a file at a path the repository already tracks (the team has its own file of that name): the adoption refuses before writing anything, as spec 029 defines for project-owned and tracked paths.
- The developer creates a project manifest by hand in a local-only checkout: from the next command on the checkout is an ordinary one with both scopes.
- Several linked worktrees of one clone: each has its own local manifest; the shared exclusion behaviour of spec 029 applies unchanged.
- A release of spaex that predates this feature is run in a local-only checkout: it refuses for lack of a project manifest and therefore leaves the local state untouched.
- The local manifest exists but is empty or lists no molecule: the checkout counts as local-only; commands succeed and report that nothing is adopted.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: A developer MUST be able to adopt molecules in local scope where no project manifest exists, with the same command and options they use where one exists.
- **FR-002**: Adopting in local scope without a project manifest MUST NOT create a project manifest, a project install record, a project constitution or any other project-scope file.
- **FR-003**: Nothing spaex creates or changes in a local-only checkout may be reported by git as added, modified or untracked. No committed ignore file may be edited to achieve this.
- **FR-004**: Nothing spaex creates in a local-only checkout may occupy a path that a later project-scope adoption writes or commits, so that a commit introducing a project manifest and its installed files can be pulled without a conflict over spaex's own files.
- **FR-005**: Install, local remove, status, trace and constitution show MUST work in a local-only checkout and behave for local scope as they do where a project manifest exists. Status and constitution show MUST state that no project scope is present.
- **FR-006**: Removing the last local molecule in a local-only checkout MUST remove everything local scope installed there and leave the repository's status, as git reports it, identical to its status before the first adoption.
- **FR-007**: The global bootstrap block MUST tell an agent to look for a spaex constitution when either a project manifest or a local manifest exists, and to read the local constitution on its own when there is no project constitution. Its version MUST change so that an installed older block is recognised as outdated.
- **FR-008**: In a repository with neither a project manifest nor a local manifest, every command MUST behave exactly as it does today, including its diagnostics.
- **FR-009**: A project-scope command (adoption or removal without the local option) in a repository without a project manifest MUST refuse exactly as it does today. This feature does not create project manifests.
- **FR-010**: In a checkout that has a project manifest, every output of every command MUST be byte-identical to what it is without this feature, apart from the bootstrap block's new text and version.
- **FR-011**: Every refusal that spec 029 defines for local scope (a write to a tracked or project-owned path, a malformed exclusion block, a side effect of a local install hook on tracked or project-owned files) MUST apply unchanged in a local-only checkout.
- **FR-012**: When a project manifest appears in a checkout that was local-only, the next command MUST treat it as an ordinary checkout with both scopes, with project scope prevailing as spec 029 defines, and without any migration step.
- **FR-013**: The documentation of local scope MUST state that a project manifest is not required, and that agents need the updated bootstrap block to read local rules in a local-only checkout.
- **FR-014**: The relation between this feature and the constitution's rule on opting in to external sources MUST be settled before planning. [NEEDS CLARIFICATION: the rule says a project without a manifest "MUST NOT inherit any external harness content" and that the allowlist entry comes "through a reviewable commit or PR". A local-only checkout gets external content without any committed allowlist. Is the local manifest the developer's own allowlist for their checkout, as ADR 0027 already treats it where the project allowlist is empty, or must the rule be amended first?]

### Key Entities

- **Project manifest**: the committed record of what a repository adopts for everyone. Its absence is no longer a reason to refuse local scope.
- **Local manifest**: the uncommitted record of what one developer adopts in one checkout. On its own it now makes a checkout a spaex checkout, for that developer only.
- **Local-only checkout**: a checkout with a local manifest and no project manifest. It has local installed content and a local constitution, and no project-scope state at all.
- **Bootstrap block**: the versioned text in a runtime's global instruction file that tells an agent when to look for a spaex constitution and which ones to read.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In a repository that has never used spaex, a developer adopts a personal molecule with one command and no manual step before or after it. Today this takes two manual steps before the command and leaves a line in the team's committed ignore file (see "Why this is deferred").
- **SC-002**: After that adoption, and after every later command in the local-only checkout, git reports zero added, modified or untracked paths caused by spaex.
- **SC-003**: After the last local molecule is removed, the repository's status as git reports it is identical to its status before the first adoption.
- **SC-004**: A commit that introduces a project manifest and its installed files can be pulled into a local-only checkout without a conflict over spaex's files in 100% of the tested cases, and the developer's local molecules are still installed afterwards.
- **SC-005**: For a checkout that has a project manifest, every command produces byte-identical output with and without this feature, the bootstrap block excepted.
- **SC-006**: An agent runtime with the updated bootstrap block reads the local constitution in a local-only checkout and reads nothing in a repository with neither manifest.

## Assumptions

- The developer runs spaex themselves; the team neither installs nor notices it. Team members without the bootstrap block are unaffected, as today.
- A local-only checkout needs no project identity. The identity recorded in a project manifest describes the project for everyone and is not required for one developer's local adoptions.
- The git exclusion mechanism of spec 029 (a self-ignoring local directory and a block in the clone's exclude file) remains the way local files are kept out of version control. This feature adds no second mechanism.
- Developers who already installed the bootstrap block upgrade it once with the existing global installation command, as they did when spec 029 changed it.
- A team-wide way to distribute rules (emitting project instruction files for people without the bootstrap block) is out of scope.
- Creating a project manifest for a repository that has none remains a manual, reviewable act and is out of scope.
- Which rule prevails when a developer's local rules contradict the team's own instruction files is out of scope here. Spec 029 settles it only between the two spaex constitutions.
