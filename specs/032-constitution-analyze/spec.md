# Feature Specification: Constitution Analysis as Its Own Step

**Feature Branch**: `032-constitution-analyze`

**Created**: 2026-12-06

**Status**: Draft

**Input**: User description: "After every update the same questions can come up again and again. We need a better solution, something like Spec Kit's analyze: install all atoms first, then run an analysis that finds contradictions and settles them. When an update comes, only that part is added and the analysis runs again to settle what may be new."

## Why

Spec 030 made the composed constitution verbatim and left one model step, the check. Three properties of that check make it a recurring cost for the operator.

- **Any change checks everything again.** The check state is one hash over all fragments. One changed line in one fragment sends every fragment back to the model, including pairs in which nothing changed.
- **A decision only fits the identical finding.** A decision is keyed by the exact passages of its finding, and a passage is the line range the model happened to pick. When the next run groups three passages where the last one grouped two, or cuts a passage one line differently, the stored decision does not apply and the operator is asked again. Seen on 2026-12-06: a pin move that changed one fragment asked again about an overlap between two unchanged fragments, because the model now reported it together with a third passage.
- **The check blocks the install.** A finding stops `spaex install` wherever no operator is at a terminal. A pin move can therefore not be completed in CI or by an agent, and the stopped install has already delivered files and run install hooks.

What the operator was asked so far, taken from the decision files of six consumer repositories on 2026-12-06:

| Recorded findings | Contradictions | Duplicates | Answers | "keep all" | A passage excluded |
| ----------------- | -------------- | ---------- | ------- | ---------- | ------------------ |
| 11 distinct       | 0              | 11         | 20      | 20         | 0                  |

Every question was about a duplicate, and every answer was that both passages stay. Most are a language guideline restating a rule of the general guideline, which is intended: each molecule has to be complete when adopted alone.

## Changes to earlier decisions

This specification reverses two things spec 030 settled, and says so here because they were deliberate.

- Spec 030, clarification of 2026-11-22: "Are duplicates only a warning? No. Duplicates are findings like contradictions [...] because the composed constitution must be free of both." Under this specification a duplicate is reported and not asked. The operator can still decide one when they want to, with the same choices and the same effect; what ends is being asked about every one. The reason is the table above.
- Spec 030: spaex never writes a constitution that was not checked. Under this specification `spaex install` writes the constitution without a check, and the analysis is a separate step the operator starts.

## Terminology

The terms of spec 030 apply. This specification changes or adds:

- **Analysis**: the step that uses a language model to find contradictions and duplicates. It replaces the check of spec 030 and is started by its own command, never by an install.
- **Passage**: one complete heading, list item, paragraph, or fenced code block of a fragment body. Nested list items are separate units; indented continuation paragraphs remain part of their list item. A passage is a fixed unit of the fragment's text, not a line range chosen during the analysis.
- **Analyzed**: a fragment whose current text has been through an analysis together with the other fragments present at that time.
- **Open contradiction**: a contradiction the analysis reported and the operator has not decided.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - An install never waits for an operator (Priority: P1)

The operator moves a pin, adopts a molecule or removes one. The install completes: files are delivered, the constitution is written from the fragments and the decisions already made, and no model is called and no question is asked. This holds in a terminal, in CI and inside an agent session. When fragments changed, the install says that an analysis is due.

**Why this priority**: An install that can stop half way for a question is the reason a pin move cannot be automated today, and the reason a stopped install leaves delivered files without a record.

**Independent Test**: In a consumer with adopted molecules and no terminal attached, change a fragment and run install. It exits successfully, the constitution contains the new text, and no model call was made.

**Acceptance Scenarios**:

1. **Given** a consumer whose fragments changed, **When** install runs without a terminal, **Then** it succeeds, writes the constitution and reports how many fragments are not analyzed.
2. **Given** any install, adoption or removal, **When** it runs, **Then** no language model is called.
3. **Given** a consumer with decisions that exclude passages, **When** install runs after an unrelated fragment changed, **Then** the excluded passages stay excluded.
4. **Given** a consumer in which nothing changed, **When** install runs, **Then** its output and every file are byte-identical to today's.

---

### User Story 2 - The operator runs the analysis when they choose, and it asks only about contradictions (Priority: P1)

The operator runs the analysis command. It reports what it found. A contradiction is put to the operator as today: keep one passage or keep all. A duplicate is listed in the report and asks nothing. Each answer is saved when it is given, so an interrupted analysis loses none.

**Why this priority**: This is where the operator's time goes today, and all of it so far went to duplicates that were kept.

**Independent Test**: Analyze a consumer whose fragments contain one duplicate and one contradiction. The duplicate appears in the report without a question; the contradiction is asked once; the answer is applied to the constitution.

**Acceptance Scenarios**:

1. **Given** fragments with a duplicate and no contradiction, **When** the operator runs the analysis, **Then** it lists the duplicate, asks nothing and ends successfully.
2. **Given** fragments with a contradiction, **When** the operator runs the analysis in a terminal, **Then** it shows the passages, takes the answer, stores it and applies it to the constitution as spec 030 defines.
3. **Given** an analysis with two contradictions that is interrupted after the first answer, **When** it is run again, **Then** only the second contradiction is asked.
4. **Given** no terminal, **When** the analysis runs, **Then** it reports every finding, asks nothing, and exits with a failure only when a contradiction is open.
5. **Given** a reported duplicate the operator wants resolved, **When** they ask to decide that finding, **Then** they get the choices of spec 030, and the passage they do not keep is excluded in the constitution.

---

### User Story 3 - After an update only what changed is analyzed (Priority: P1)

A pin move changes one fragment. The next analysis raises only findings that involve that fragment. What was analyzed before and has not changed is not raised again, whatever the model returns.

**Why this priority**: Without it every update is a new chance to be asked about the whole constitution.

**Independent Test**: Analyze a consumer, change one fragment, analyze again with a model that reports a finding between two unchanged fragments and one involving the changed fragment. Only the second reaches the report.

**Acceptance Scenarios**:

1. **Given** an analyzed consumer in which one fragment changed, **When** the analysis runs, **Then** every finding it reports has at least one passage in the changed fragment.
2. **Given** the same consumer, **When** the model returns a finding whose passages all lie in unchanged fragments, **Then** that finding is dropped and neither reported nor asked.
3. **Given** an analyzed consumer in which nothing changed, **When** the analysis runs, **Then** it calls no model and reports that everything is analyzed.
4. **Given** a consumer that was never analyzed, **When** the analysis runs, **Then** all fragments are analyzed together.

---

### User Story 4 - A decided contradiction is not asked again (Priority: P2)

The operator decided a contradiction between two passages. Later analyses report the same two passages again: alone, together with a third, or as part of a larger group. The operator is not asked about that pair again. They are asked only when one of the two passages has changed its text, or about a pair that was never decided.

**Why this priority**: It makes an answer last. It ranks below the first three stories because with those in place only contradictions are asked at all, and none has been found so far.

**Independent Test**: Decide a contradiction between passages A and B. Run an analysis in which the model reports A, B and a third passage C together. The operator is asked about A with C and B with C, not about A with B.

**Acceptance Scenarios**:

1. **Given** a decision about passages A and B, **When** a later analysis reports A and B again, **Then** nothing is asked.
2. **Given** that decision, **When** a later analysis reports A, B and C together, **Then** only the pairs without a decision are asked.
3. **Given** that decision, **When** the text of A changes, **Then** the decision no longer applies and the pair can be asked again.
4. **Given** a model that names a line range inside a list item, **When** the finding is recorded, **Then** it refers to the whole list item.

---

### User Story 5 - The state of the analysis is visible and can gate a pipeline (Priority: P2)

The operator, or a pipeline, can see without a model call whether everything is analyzed and whether a contradiction is open, and can fail a build on either.

**Why this priority**: Once the install no longer enforces the analysis, something else has to make a skipped analysis visible.

**Independent Test**: In a consumer with one fragment not analyzed, status names it and the check command fails; after the analysis both report a clean state.

**Acceptance Scenarios**:

1. **Given** fragments that are not analyzed, **When** status runs, **Then** it names them and says how to analyze.
2. **Given** an open contradiction, **When** the check command of spec 030 runs, **Then** it fails and names the passages, without calling a model.
3. **Given** everything analyzed and no open contradiction, **When** the check command runs, **Then** it succeeds.

---

### Edge Cases

- A fragment is removed: decisions and open contradictions that involve only its passages are dropped; the rest stay.
- The analysis prompt is overridden or changed: everything counts as not analyzed, and decisions already made still apply, so only undecided pairs are asked.
- The model is unavailable or answers in an invalid form: the analysis fails and changes nothing. Installs are unaffected.
- A decision file written under spec 030 refers to line ranges: it stays valid for the pairs it names; a "keep all" decision has no effect on the constitution in either scheme.
- A passage the operator excluded changes its text upstream: it is no longer excluded, counts as not analyzed, and the next analysis can raise it again.
- The local constitution of spec 029 is analyzed on its own under the same rules, as it is checked on its own today. Project passages and local passages are not compared with each other.
- Two passages in the same fragment say the same thing: not a finding, as in spec 030; findings are between different fragments.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Install, adoption and removal MUST NOT call a language model and MUST NOT ask the operator about findings, with or without a terminal.
- **FR-002**: Install MUST write the composed constitution from the current fragments and the stored decisions, and MUST report the number of fragments that are not analyzed when there are any.
- **FR-003**: There MUST be a separate command that runs the analysis. It is the only command that calls a language model for findings.
- **FR-004**: The analysis MUST report duplicates without asking about them. A duplicate without a decision excludes no passage and MUST NOT make any command fail.
- **FR-004a**: The operator MUST be able to decide any reported finding on request, a duplicate included, with the choices of spec 030. Such a decision is stored and applied exactly like the answer to a contradiction. The consumer cannot be expected to change a fragment at its source: molecules come from other authors and are combined freely.
- **FR-005**: The analysis MUST put every contradiction without a decision to the operator, with the choices of spec 030, and MUST store each answer at the moment it is given.
- **FR-006**: Without a terminal the analysis MUST report all findings, ask nothing, and fail only when a contradiction is open.
- **FR-007**: The analysis MUST raise a finding only when at least one of its passages belongs to a fragment that is new or changed since that fragment was last analyzed. spaex MUST enforce this itself and MUST NOT rely on the model to observe it.
- **FR-008**: When no fragment is new or changed and the analysis prompt is unchanged, the analysis MUST NOT call a model.
- **FR-009**: A passage MUST be a complete heading, list item, paragraph, or fenced code block of a fragment body. Nested list items are separate units; indented continuation paragraphs remain part of their list item. A location reported by the model MUST be widened to the passages it touches.
- **FR-010**: A decision MUST apply to a pair of passages, identified by their fragments and exact texts. A finding with more than two passages MUST be treated as its pairs, and only pairs without a decision are asked.
- **FR-011**: A decision MUST stop applying when the text of one of its passages changes, and only then.
- **FR-012**: Status MUST show which fragments are not analyzed and which contradictions are open. The check command of spec 030 MUST fail on either, without calling a model.
- **FR-013**: Decisions recorded under spec 030 MUST keep their effect: a passage excluded today stays excluded as long as its text is unchanged.
- **FR-014**: For a consumer without open contradictions and without excluded passages, the composed constitution MUST be byte-identical before and after this feature.
- **FR-015**: The documentation MUST describe the analysis as its own step, state that an install no longer guarantees an analyzed constitution, and name the command that checks it.

### Key Entities

- **Passage**: a fixed unit of a fragment's text (heading, list item, paragraph, or fenced code block), identified by its fragment and its exact text.
- **Finding**: a contradiction or a duplicate between passages of different fragments. Contradictions are asked by default; duplicates can be decided with `--decide`.
- **Decision**: the operator's answer about one pair of passages.
- **Analysis state**: per fragment, the text that was last analyzed. It tells which fragments are new or changed, and replaces the single hash over all fragments.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A pin move completes without an operator in 100% of cases, including in CI and in an agent session. Today it stops whenever the check reports a finding.
- **SC-002**: Replaying the eleven findings recorded so far, the operator is asked zero questions. Under spec 030 they were asked twenty.
- **SC-003**: After a change to one fragment, the analysis raises no finding in which every passage belongs to an unchanged fragment, in 100% of runs.
- **SC-004**: A decided contradiction is asked again only after one of its passages changed, in 100% of runs, however the model groups or cuts its findings.
- **SC-005**: An install makes zero model calls. Today a changed fragment costs one call of 15 to 30 seconds per install.
- **SC-006**: Whether a consumer is fully analyzed can be read and gated on in under one second, without a model call.

## Assumptions

- Duplicates are worth seeing and rarely worth deciding, so they are not asked. Deciding one stays possible on request, because a consumer often cannot change a fragment at its source.
- A constitution that contains an undecided contradiction for a while is acceptable, as long as status and the check command show it. This replaces spec 030's guarantee that every written constitution was checked.
- The analysis still uses the model runtimes of spec 030, selected the same way.
- Finding contradictions inside a publisher repository, before any consumer adopts its molecules, is a natural next use of the analysis and out of scope here.
- Decisions provided by a publisher together with its molecules are out of scope.
