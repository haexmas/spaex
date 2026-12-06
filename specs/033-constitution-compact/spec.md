# Feature Specification: Keeping the Composed Constitution Small

**Feature Branch**: `033-constitution-compact`

**Created**: 2026-12-06

**Status**: Draft. Depends on spec 032 (analysis as its own step), which stores the duplicates it finds.

**Input**: User description: "Would something like compact make sense, the way LLMs compact their context when it gets too large? When the rules get too big because there are many duplicates, for example. It is not only about my constitution here and now but in general: it will tend to grow."

## Why

Every adopted fragment is in the composed constitution, word for word (spec 030), and an agent reads the whole file at the start of every session. Molecules come from many authors and are combined freely, so the file grows with every adoption, and much of the growth repeats what is already there: every language guideline restates parts of a general guideline, every author brings their own "write clean code".

Measured on 2026-12-06 across six consumer repositories of one author:

| Repository | Composed size | Recorded duplicates | Removable by resolving them |
| ---------- | ------------- | ------------------- | --------------------------- |
| largest    | 824 lines, 60 kB | 3 | 1.9 % |
| smallest   | 329 lines, 25 kB | 4 | 2.7 % |
| range of all six | | 2 to 5 | 1.2 % to 3.9 % |

In the largest file the size comes from whole molecules (one at 21 %, two more at 18 % and 14 %, three language guidelines together at 28 %), not from duplicates. That is one author's curated set; with molecules of many authors the share of overlap will be larger. Three things are needed for a constitution that keeps growing: resolving overlap without asking about each case, making resolved text actually leave the file, and seeing the growth.

Rewriting or summarising the text with a model, the way an agent compacts its context, is ruled out. That is what the composer before spec 030 did, and it measurably lost rules. Everything here removes or omits whole passages that an author wrote; nothing is reworded.

## Terminology

The terms of specs 030 and 032 apply. This specification adds:

- **Resolution by priority**: deciding a duplicate without asking, by keeping the passage of the molecule with the higher effective priority. Effective priority follows spaex's existing ascending order, so a lower numeric value has higher precedence; equal values tie.
- **Elided passage**: an excluded passage whose text is left out of the composed constitution and replaced by a one-line reference to where it can be read.
- **Size budget**: a size, set per project, above which status warns.

## Size measurement

All sizes are UTF-8 bytes. The budget applies to the complete rendered constitution, including its header, fragment markers, exclusion comments or elision references. The per-molecule size is the UTF-8 byte count of that molecule's rendered fragment content; shared document overhead is reported only in the total. Excluded size counts the source text of excluded passages, whether it remains in a comment or is elided. Elided size counts the source text omitted from the rendered constitution. Potential savings for open duplicates count each passage once: within each connected group of overlapping duplicate findings, the estimate is the total source-text size minus the largest passage's size.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Duplicates resolve themselves by priority (Priority: P1)

The operator adopts several molecules from different authors. The analysis finds that two of them say the same thing. The operator has opted into resolution by priority for duplicates: the passage of the molecule with the higher effective priority stays, the other is excluded, and nobody is asked. The operator can see every such resolution and override any of them.

**Why this priority**: Asking about every duplicate does not scale to molecules of many authors, and keeping all of them lets the file grow without bound.

**Independent Test**: Adopt two molecules with a duplicate passage and different priorities, with resolution by priority switched on. After the analysis, the lower-priority passage is excluded, nothing was asked, and status lists the resolution.

**Acceptance Scenarios**:

1. **Given** resolution by priority is on and two duplicate passages come from molecules of different priority, **When** the analysis runs, **Then** the higher-priority passage stays, the other is excluded, and nothing is asked.
2. **Given** the two molecules have the same priority, **When** the analysis runs, **Then** the duplicate is reported and left open, as in spec 032.
3. **Given** a resolution by priority, **When** the operator decides that duplicate explicitly, **Then** the operator's decision applies and the automatic one no longer does.
4. **Given** resolution by priority is off (the default), **When** the analysis runs, **Then** duplicates behave exactly as in spec 032.
5. **Given** any finding of kind contradiction, **When** resolution by priority is on, **Then** the contradiction is still put to the operator; priority never decides a contradiction.

---

### User Story 2 - Excluded text leaves the file the agent reads (Priority: P1)

A passage is excluded, by the operator or by priority. Today it stays in the composed constitution inside a comment, so the agent still reads all of it. With elision on, the composed constitution holds one line in its place that names the kept passage and where the excluded text can be read. The full text stays available in the materialized fragments.

**Why this priority**: Excluding a duplicate today saves the agent nothing. Without this story, User Story 1 removes no bytes.

**Independent Test**: Exclude one passage of ten lines with elision on. The composed constitution is nine lines shorter, holds a single reference line, and the materialized fragment still contains the ten lines.

**Acceptance Scenarios**:

1. **Given** elision is on and a passage is excluded, **When** the constitution is rendered, **Then** the passage's text does not appear in it, and one line names the kept passage and the fragment file that holds the excluded text.
2. **Given** elision is off (the default), **When** the constitution is rendered, **Then** excluded passages appear as comments, byte for byte as in spec 030.
3. **Given** an elided passage, **When** the operator traces it, **Then** trace shows its text and where it came from, read from the materialized fragment.
4. **Given** the same fragments, decisions and settings, **When** the constitution is rendered twice, **Then** both renders are byte-identical.

---

### User Story 3 - The size and its causes are visible (Priority: P2)

The operator, or a pipeline, asks how large the constitution is and what makes it large: size per molecule, how much is excluded or elided, how much the open duplicates would save. Above a size budget the project sets, status warns and the check command can fail.

**Why this priority**: Growth across many adoptions is gradual; without a number nobody notices it until agents are slowed down.

**Independent Test**: In a project with a budget below its current size, status shows the size per molecule and a warning, and the check command fails when asked to enforce the budget.

**Acceptance Scenarios**:

1. **Given** any project with a composed constitution, **When** status runs, **Then** it shows the total size, the size per molecule, excluded and elided source-text sizes, and the size the open duplicates would save if resolved.
2. **Given** a size budget is set and exceeded, **When** status runs, **Then** it warns and names the largest molecules.
3. **Given** a pipeline that enforces the budget, **When** the check command runs above the budget, **Then** it fails without calling a model.
4. **Given** no budget is set, **When** status runs, **Then** it reports sizes and warns about nothing.

---

### Edge Cases

- A duplicate spans more than two molecules: the passage of the highest priority stays; with a tie at the top, the duplicate stays open.
- A consumer overrides a molecule's priority in its manifest: the effective priority decides, as everywhere else in spaex.
- Priorities change between pins: resolutions by priority are recomputed on the next analysis; operator decisions are not.
- A resolution by priority would exclude a passage the operator explicitly kept elsewhere: the operator's decision wins and the duplicate stays open.
- Elision is turned off again: the excluded passages reappear as comments on the next render.
- The local constitution of spec 029 follows its own settings; a project setting does not change a developer's local document.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Nothing in this feature may reword, summarise or reorder an author's text. Passages are kept, excluded or elided whole.
- **FR-002**: A project MUST be able to turn on resolution by priority for duplicates. It MUST be off by default.
- **FR-003**: With it on, a duplicate between passages of molecules with different effective priorities MUST be resolved by keeping the highest-priority passage, without asking. A tie at the highest priority MUST leave the duplicate open.
- **FR-004**: Resolution by priority MUST NOT apply to contradictions.
- **FR-005**: An explicit decision by the operator MUST take precedence over a resolution by priority, for the same pair and for any pair in which the operator kept a passage.
- **FR-006**: Every resolution by priority MUST be recorded so that it can be listed, traced and overridden, and MUST be distinguishable from an operator decision.
- **FR-007**: A project MUST be able to turn on elision. It MUST be off by default. With it on, an excluded passage MUST be replaced in the composed constitution by a single line that names the kept passage and the location of the excluded text.
- **FR-008**: The full text of every elided passage MUST remain available to the operator and to trace.
- **FR-009**: Rendering MUST stay a pure function of the fragments, the decisions, the resolutions and the settings: the same inputs MUST give a byte-identical file.
- **FR-010**: Status MUST report UTF-8 byte sizes for the complete rendered constitution, each molecule's rendered fragment content, excluded source text, elided source text, and the potential savings from resolving open duplicate groups as defined above.
- **FR-011**: A project MUST be able to set a size budget. Status MUST warn above it; the check command MUST be able to fail above it. Neither may call a model.
- **FR-012**: With resolution by priority and elision at their defaults, composition and decision behavior MUST remain byte-identical to spec 032. Status adds the size measurements required by FR-010; that additive report is the only default output change.

### Key Entities

- **Resolution by priority**: an automatic decision about one duplicate pair, derived from effective priorities; recorded apart from operator decisions.
- **Project setting**: whether resolution by priority and elision are on, and the size budget.
- **Size report**: total, per molecule, excluded and elided source text, and potential savings.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: With resolution by priority on, the operator is asked zero questions about duplicates between molecules of different priority.
- **SC-002**: With elision on, every excluded passage reduces the composed constitution by its own size minus at most one line.
- **SC-003**: No passage text in the composed constitution differs from the text its author wrote, in 100% of renders.
- **SC-004**: An operator can see in under one second, without a model call, which molecules make the constitution large and how much resolving the open duplicates would save.
- **SC-005**: Projects that keep priority resolution and elision off have the same composition and decision behavior as spec 032; status shows the additive size report.

## Assumptions

- Spec 032 is in place: duplicates are found by `spaex analyze`, stored as open findings, and decisions are per pair of fixed passages.
- Effective priority already expresses which molecule a project trusts more; reusing it needs no new concept. Projects that disagree with the result override single decisions or priorities.
- An agent does not need an excluded passage's text when the kept passage gives the same instruction, so leaving it out of the file is safe; the reference line keeps it findable.
- Loading guidance only when a task needs it (a language guideline only for work in that language) would reduce size more than anything here. It is a separate and larger feature and out of scope.
- Measuring an agent's behaviour with and without elided text is out of scope; the requirement is that no instruction is lost, which FR-001 and the kept passage ensure.
