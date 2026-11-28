# Stage 3.3.2 — Research Decision Freeze and Implementation Specification

**Status:** READ-ONLY SPECIFICATION COMPLETE. NO SOURCE, TEST, SCHEMA, MIGRATION, DATABASE, OR OKB CHANGE WAS MADE.
**Date:** 2026-11-14
**Author role:** implementation auditor / specification writer (read-only)
**Stage instruction:** `instruction.md` — Stage 3.3.2
**Preceding audit:** `docs/audits/STAGE_3_3_1_EVIDENCE_AND_DESIGN_RECONCILIATION.md`

---

## 0. Scope, Method, and Evidence Basis

### 0.1 What this report is

This report converts the researcher's Stage 3.3.2 decisions (instruction sections 2.1–2.3) into an
implementation-ready specification. It separates:

* what the researcher has **decided** (authoritative, not reopened);
* what the inspected source **actually does today**;
* what is **proposed** operational detail awaiting approval;
* what genuinely **requires a researcher decision**;
* where existing documents or code **contradict** the new decisions.

It implements nothing and recommends no final numeric parameter.

### 0.2 Method

* Static source inspection of the working tree (Python `backend/app`, SQL backup schema, YAML weights).
* Read-only workbook inspection with `openpyxl` (`read_only=True`, `data_only=True`).
* Read-only Git inspection (`git show HEAD:...`) to compare the workbook `TECHNOLOGY` sheet.
* No database connection, no migration, no importer, no LLM call, no test, no formal experiment.
* No application code path was executed; therefore every "current behavior" statement below is a
  **source-code reading**, not an observed runtime result.

### 0.3 Working-tree basis

| Item | Value |
|---|---|
| Branch HEAD | `49afc0c` |
| Working tree | **dirty** (uncommitted work from earlier stages; all preserved untouched) |
| OKB workbook inspected | `data/occupational_knowledge_base_verified_v1_0.xlsx`, working-tree copy, 81,277 bytes, SHA-256 `612b5580440a11b2004cca509fdcc408f95fa7ecd1bd27423ed5c425c0ac2900` |
| `TECHNOLOGY` sheet parity | **re-verified in this stage**: HEAD copy (81,400 bytes) and working-tree copy have byte-identical sheet content (121 rows including header, all columns equal) |
| `TECHNOLOGY` content | 120 records, 120 distinct `technology_id`, 63 distinct `technology_name`, 7 distinct `occupation_id` |
| `CAREER_SKILL` content | 155 rows, confidence `high`=92 / `medium`=63, `evidence_class` `CORE`=134 / `SUPPORTING/COMPOSITE`=21 |
| Workbook vs HEAD | the `.xlsx` file is **already modified** in the working tree (`M`) by earlier stages; this stage changed nothing. Only the `TECHNOLOGY` sheet was proven identical to HEAD; other sheets may differ and were **not** compared in full |

### 0.4 Finding labels (fixed vocabulary, per instruction section 5)

| Label | Meaning in this report |
|---|---|
| **CONFIRMED** | Directly supported by an approved researcher decision or by inspected source. |
| **PROPOSED** | Engineering or methodological recommendation awaiting approval. |
| **UNRESOLVED** | Requires a researcher decision; alternatives and consequences are given. |
| **CONFLICT** | Existing document or implementation disagrees with an approved decision. |
| **NOT IMPLEMENTED** | Required behavior is absent from the inspected implementation. |
| **NOT VERIFIED** | Cannot be established through read-only inspection. |

### 0.5 Correction of a prior audit claim (important)

The Stage 3.3.1 report claimed at `E-14` / `F-17` that the OKB snapshot fingerprint "covers careers,
skills, and career-skill relations only" and that technology rows are not covered.

**That claim is wrong.** Inspected source:

* `backend/app/repositories/okb_repository.py:16-...` defines `OKB_SNAPSHOT_COMPONENTS`, and
  `"technologies"` is a component at `:66-73`, selecting
  `technology_id, technology_name, technology_type, occupation_id, source, source_period, geography,
  frequency_pct, evidence_note`, ordered by `technology_id`.
* `backend/app/evaluation/runner.py:212-237` fingerprints **all** components and documents technology
  coverage explicitly at `:215-220` (schema `okb_snapshot/2.0`, `:224`).

Therefore technology rows **are** already covered by the fingerprint. The stale statement is in
`docs/PROJECT_STATE.md:1340-1341` ("covers careers, skills, and career-skill relations only"), which
Stage 3.3.1 repeated instead of checking against `okb_repository.py`. This is recorded again as
`DOC-05` in section 10.

What remains genuinely **NOT VERIFIED** is different and must not be conflated: whether the
working-tree workbook's technology rows are identical to the rows in the run-time PostgreSQL database.
No database was opened in this stage.

### 0.6 What this report does not establish

| Statement | Status |
|---|---|
| Runtime database matches the workbook (technology or otherwise) | **NOT VERIFIED** |
| Actual LLM extraction behavior on real CVs (which evidence types it emits) | **NOT VERIFIED** |
| Current test suite status | **NOT VERIFIED** — no test was executed in this stage |
| Any evaluation metric value | **NOT VERIFIED** — no experiment was run |
| Whether any prior audit finding still holds, beyond those re-checked here | **NOT VERIFIED** |

---

## 1. Executive Summary

### 1.1 Verdict

**READY WITH CONDITIONS.**

The three research decisions are conceptually unambiguous and can be specified in engineering terms
without inventing research content. However, four items must be approved by the researcher before any
code is written, and two of them cannot be resolved by OpenCode at all:

1. the numerical value of `wT` and its stated methodological justification (`RD-08`);
2. approval of the operational evidence-acceptance criteria in section 3 (which checks are
   deterministic, which may be LLM-advisory);
3. approval of the candidate-vs-accepted evidence storage representation and of the `wT` integration
   into the frozen `compute_career_fit()` formula (`DOC-01`, `DOC-04`);
4. approval of the source-span retention fields and deletion timing (`RD-09`).

See section 14 for the full readiness argument.

### 1.2 The three authoritative decisions, as frozen

| ID | Decision | Label |
|---|---|---|
| `RD-01` | Evidence acceptance is expanded from activity-only to work experience, projects, education, certifications, and other relevant sources, each with its own acceptance criteria. | **CONFIRMED** |
| `RD-02` | Evidence **candidates** must be distinguished from **accepted** evidence; PASS → may become accepted, REVISE → not accepted while awaiting re-check, FAIL → must not contribute to `matched_evidenced`. | **CONFIRMED** |
| `RD-03` | A self-reported skill or an arbitrary LLM-generated evidence description must never automatically become accepted evidence. | **CONFIRMED** |
| `RD-04` | Exactly four skill-gap categories are preserved; a matched skill without accepted evidence may remain `matched_claimed_only`. | **CONFIRMED** |
| `RD-05` | Technology contributes to career fit together with competency; Formula B is the selected conceptual approach; all 120 TECHNOLOGY records are retained. | **CONFIRMED** |
| `RD-06` | Binary technology matching, at most once per canonical entity per career, no proficiency, `frequency_pct` never used as candidate score, technology kept separate from competency evidence and skill-gap classification, record ID never treated as canonical identity. | **CONFIRMED** |
| `RD-07` | A canonical technology catalog with an alias mapping is required. | **CONFIRMED** |
| `RD-08` | `wT` must be one fixed value, methodologically justified before formal experiments; its numerical value is **not yet approved**. | **CONFIRMED** (requirement) / **UNRESOLVED** (value) |
| `RD-09` | CV source spans are stored only temporarily during verification; afterwards the verification result and minimal traceability references are retained; exact fields, retention, and deletion behavior are still to be specified. | **CONFIRMED** (principle) / **UNRESOLVED** (fields and retention) |

### 1.3 Decision precedence applied in this report

`AGENTS.md` section 6.1 requires conflicts to be explained before consequential change. The precedence
used throughout is:

1. **This stage's instruction** (`instruction.md`, Stage 3.3.2) — newest authoritative decision set.
2. **Later researcher approvals** recorded in `docs/design-freeze.md` (T1), where they do not conflict
   with (1).
3. `docs/MASTER_SPEC.md` (original proposal) and older audit reports — historical, superseded where
   they conflict.

Consequences:

* Stage 3.3.1 recorded technology aggregation as **undecided** (`E-08`, `T-` findings). That state is
  **superseded**: Formula B is now chosen conceptually. Stage 3.3.1's *analysis* remains useful; its
  *open-decision status* does not.
* `docs/design-freeze.md:199-205` and `:408-413` exclude non-activity evidence **"absent separate
  approval"**. `RD-01` is that separate approval. The acceptance *principle* (nothing is accepted
  automatically) survives unchanged; only the scope exclusion is lifted.
* `docs/design-freeze.md` clauses that say technology "must not itself affect career-fit" are **not**
  covered by any escape clause and are directly superseded by `RD-05`.

### 1.4 Findings summary

Findings are identified by a stable ID range so every count is traceable to a specific row.

| Section | ID range | Findings | Labels used |
|---|---|---|---|
| 3 Evidence acceptance | `EA-01`…`EA-20` | 20 | CONFIRMED, PROPOSED, UNRESOLVED, CONFLICT, NOT IMPLEMENTED, NOT VERIFIED |
| 4 Verification/revision | `VR-01`…`VR-17` | 17 | CONFIRMED, PROPOSED, UNRESOLVED, CONFLICT, NOT IMPLEMENTED, NOT VERIFIED |
| 5 Technology scoring | `TS-01`…`TS-17` | 17 | CONFIRMED, PROPOSED, UNRESOLVED, CONFLICT, NOT IMPLEMENTED, NOT VERIFIED |
| 6 Canonical technology | `CT-01`…`CT-15` | 15 | CONFIRMED, PROPOSED, UNRESOLVED, NOT IMPLEMENTED, NOT VERIFIED |
| 7 `wT` methodology | `WT-01`…`WT-15` | 15 | CONFIRMED, PROPOSED, UNRESOLVED |
| 8 CV source span | `SP-01`…`SP-21` | 21 | CONFIRMED, PROPOSED, UNRESOLVED, CONFLICT, NOT IMPLEMENTED, NOT VERIFIED |
| 9 Evaluation/ablation | `EV-01`…`EV-25` | 25 | CONFIRMED, PROPOSED, UNRESOLVED, CONFLICT, NOT VERIFIED |
| 10 Documentation register | `DOC-01`…`DOC-18` | 18 | CONFIRMED, PROPOSED, CONFLICT, NOT VERIFIED |
| 11 Implementation impact | `IM-01`…`IM-10` | 10 | CONFIRMED, PROPOSED, UNRESOLVED, CONFLICT, NOT IMPLEMENTED, NOT VERIFIED |
| 12 Unresolved decisions | `UR-01`…`UR-23` | 23 | UNRESOLVED, CONFIRMED, CONFLICT |
| 13 Recommendations | `RC-01`…`RC-04` | 4 | PROPOSED, CONFIRMED |
| **Total** | — | **185** | — |

Counts are per identifier, not per label: one finding can carry a compound label (e.g. `RD-08` is
CONFIRMED as a requirement and UNRESOLVED in value). The report does not claim any finding is a validated
research result.

### 1.5 The five facts that most constrain implementation

1. **The evidence chain currently bypasses verification entirely.** `add_skill_evidence()` sets
   `evidence_status='linked'` unconditionally (`backend/app/repositories/user_repository.py:266`), and
   `compute_career_fit()` awards full weight to any `linked` skill
   (`backend/app/services/career_fit_service.py:178-180`), which becomes `matched_evidenced`
   (`backend/app/services/skill_gap_service.py:55-59`). No agent inspects user evidence rows.
2. **There is no evidence-candidate state.** `user_skills.evidence_status` is a `varchar(20)` defaulting
   to `'none'` with only `'none'` and `'linked'` ever written
   (`artifacts/backups/career_intelligence_schema.sql:521-531`; `:219`; `:266`). Candidate/accepted/failed
   is **NOT IMPLEMENTED**.
3. **Technology has no scoring seam.** `compute_career_fit(required_skills, user_skills, weights)` has
   no technology parameter (`career_fit_service.py:141-145`); technology is only retrieved as
   occupation-scoped context (`retrieval_service.py:168,180`), never per career, never deduplicated.
4. **Career-level technology requirements are structurally uneven.** `N_T,c` ranges from 10 (C09) to 38
   (C07), while competency weight `W_c` ranges from 7.65 (C04) to 21.00 (C06). The ratio `N_T/W_c`
   spans 0.73 (C05) to 4.26 (C07) — a **5.8× spread**. A single `wT` therefore cannot equalize how
   much technology matters across careers (section 7).
5. **Full span text is already persisted permanently.** In the frozen-bundle path each
   `evidence_spans` string is written verbatim into `user_skill_evidence.description`
   (`backend/app/agents/profile_agent.py:107-112` → `user_repository.py:256-267`), a column with no
   TTL, no span fields, and no deletion code anywhere in `backend/app`. `RD-09` is **CONFLICT** with
   current storage (section 8).

### 1.6 What Stage 3.4 may and may not do after approval

| May do | May not do without further approval |
|---|---|
| Implement the catalog, retrieval join, evidence state model, verifier checks, and tests specified here | Choose `wT` |
| Reuse the already-approved alias policy (`design-freeze.md:421-423`) | Relax the four skill-gap categories |
| Extend `compute_career_fit()` rather than duplicating it | Create a competing career-fit implementation |
| Add `evidence.*` verification checks | Route `evidence.*` failures into a revision loop before routing is extended (§4.6) |
| Correct stale documentation after explicit approval | Modify documents in this stage |

---

## 2. Authoritative Research Decisions

### 2.1 Evidence acceptance (`RD-01` – `RD-04`)

**Decision text (instruction 2.1), restated without narrowing it:**

* Sources that may generate evidence candidates: **work experience, projects, education,
  certifications, and other relevant sources**.
* Each source type needs its **own** acceptance criteria.
* **Candidates ≠ accepted evidence.**
* PASS: may become accepted evidence. REVISE: must be corrected and re-checked; not accepted while
  awaiting re-verification. FAIL: must not contribute to `matched_evidenced`.
* Self-report and arbitrary LLM-generated evidence descriptions never become accepted automatically.
* Exactly four categories: `matched_evidenced`, `matched_claimed_only`, `missing`,
  `unmatched_user_claims`.
* A matched skill without accepted evidence may remain `matched_claimed_only` **provided the candidate
  explicitly claims the skill and it matches a canonical KB skill**.

**What this changes in the current system (CONFIRMED by source):**

| Current behavior | File:line | Effect of the decision |
|---|---|---|
| Evidence is persisted straight to `user_skill_evidence` with no candidate state and no verification | `profile_agent.py:173-188` | Requires a candidate → verification → accepted lifecycle |
| Any evidence row flips the skill to `linked` | `user_repository.py:265-267` | Must become: only accepted evidence sets `linked` |
| `evidence_type` accepts `self-report` and `other` on equal footing | `profile_agent.py:47-49` | `self-report` must never by itself produce accepted evidence (`RD-03`) |
| Education/experience/project/certification rows are persisted but **never linked to skills** | `profile_agent.py:130-146` | These are the new evidence sources and need source linkage |
| The Verification Agent never reads user evidence | `verification_agent.py:630-688` | A new deterministic/semantic gate is required |

**Category preservation (CONFIRMED):** `RD-04` is already implemented as the only four output lists in
`classify_skill_gap()` (`skill_gap_service.py:100-157`) and mirrored by `_STATUS_MAP`
(`:55-59`). This report adds no fifth category, no priority, no tier, and no proficiency gap. A
technology mention never enters any of the four lists (`RD-06`).

**One subtlety that must survive implementation:** "candidate explicitly claims the skill" is a
*precondition for `matched_claimed_only`*, not for `matched_evidenced`. Accepted evidence may support
`matched_evidenced` even without a Skills-section claim — this is the existing approved rule
(`design-freeze.md:278-281`) and it is compatible with `RD-01`–`RD-03`. Any proposed acceptance matrix
that requires an explicit claim before evidence can be accepted would be a **new restriction** and is
therefore marked **UNRESOLVED** in section 3 (`EA-U2`).

### 2.2 Technology scoring (`RD-05` – `RD-08`)

**Decision text (instruction 2.2), restated without narrowing it:**

* Technology contributes to career fit **together with** competency.
* Formula B: an additional weighted technology requirement component.
* All 120 TECHNOLOGY records remain retained.
* Every technology may become a scoring requirement **when relevant through KB relationships**.
* Binary 1/0; at most once per canonical entity per career; repeats never increase score; no
  proficiency; `frequency_pct` never used as the candidate score; separate from competency evidence
  and skill-gap classification; `technology_id` is not canonical identity.
* A canonical catalog + alias mapping is required; name variants map to one identity.
* `wT` must be one fixed value, justified methodologically **before** experiments. **Value not
  approved.**

**What this changes (CONFIRMED by source):**

| Current behavior | File:line | Effect of the decision |
|---|---|---|
| No technology input to fit | `career_fit_service.py:141-145` | Formula must be extended |
| Technologies retrieved per occupation only, for context | `retrieval_service.py:168,180`; `occupation_repository.py:54-61` | Need career-level derivation + dedup |
| `technologies` is occupation-scoped, no career FK, no canonical ID, no alias table | `artifacts/backups/career_intelligence_schema.sql:301-311` | New catalog + mapping required |
| 120 IDs / 63 names; 30 names map to 2–7 IDs | workbook measurement (§5.4) | `technology_id` cannot be the scoring key |
| `frequency_pct` exists and ordering uses it | `occupation_repository.py:56-59` | Must not reach the score |
| Evaluation artifacts declare technology scoring unresolved | `backend/app/evaluation/runner.py:47-51` | Note becomes false on implementation |

**Compatibility note (CONFIRMED):** `RD-06`'s "technology must remain separate from competency
evidence" is **consistent** with `design-freeze.md:54-57` (`a technology mention alone is not
competency evidence`), `:113-120`, and `:169-172` (first sentence). Only the clauses asserting that
technology must not affect *career fit* conflict (`DOC-01`, `DOC-02`).

### 2.3 CV source span (`RD-09`)

**Decision text (instruction 2.3):** spans are stored **temporarily during evidence verification**;
after verification the full span is **not** retained permanently; the verification result and minimal
traceability references are preserved; the exact minimal reference fields, retention policy, and
deletion behavior remain to be specified.

**This is a principle plus an explicit deferral — not a complete specification.** `design-freeze.md:435-436`
already deferred "source-span representation" to T3, so `RD-09` narrows that deferral without closing
it.

### 2.4 What is explicitly *not* decided and must not be invented

| Item | Status | Why it cannot be assumed |
|---|---|---|
| `wT` numeric value | **UNRESOLVED** | Instruction 2.2: "Do not invent or silently select `wT`." |
| `wT` unit/interpretation | **PROPOSED** in §7 | Formula B is conceptual; the unit must be fixed explicitly |
| Acceptance criteria per source | **PROPOSED** in §3 | Instruction 4.1 requests a proposal, not a decision |
| Who may PASS evidence (deterministic vs LLM) | **UNRESOLVED** `VR-U1` | Instruction 4.2 asks for analysis, not a decision |
| Max revision count for evidence | **UNRESOLVED** `VR-U2` | Instruction 4.2: "Do not invent the maximum revision count" |
| Span field set / retention period / deletion trigger | **UNRESOLVED** `SP-U1`, `SP-U2` | Instruction 2.3 and 4.6 |
| Candidate-evidence storage design | **UNRESOLVED** `EA-U1` | Schema change requires approval |
| Whether "other relevant sources" is an open or closed list | **UNRESOLVED** `EA-U3` | Decision names the category but not its boundary |
| Whether an evidence on/off ablation may be added | **UNRESOLVED** `EV-U2` | Frozen experiment set is B0/B2/B3/F |

---

## 3. Evidence Acceptance Matrix

### 3.1 What the implementation does today (source reading)

The current chain, in execution order:

1. `analysis.py:83-97` — bounded read, extract text, `redact_pii`, drop the raw text reference.
2. `career_workflow.py:617-618` — redact again; stored as `redacted_profile_text` in state.
3. `profile_agent.py:87-95` — redact a third time, then one LLM extraction call using the schema at
   `:44-57`. That schema has a flat `evidence[]` array with
   `evidence_type ∈ {education, project, work_experience, internship, certification, portfolio,
   github, self-report, other}` (`:47-49`), one free-text `description`, and an optional `url`.
4. `profile_agent.py:130-146` — education / experience / projects / certifications are persisted as
   **independent rows**; nothing links them to a skill.
5. `profile_agent.py:150-170` — skills are persisted with `evidence_status='none'`
   (`user_repository.py:219`).
6. `profile_agent.py:173-188` — each `evidence[]` item is attached to a `user_skill` row **only** by
   case/whitespace-insensitive match on the claimed-skill string; if no match, the item is silently
   skipped (`:176-181`).
7. `user_repository.py:250-267` — the insert is followed by an **unconditional**
   `UPDATE user_skills SET evidence_status='linked'`.
8. `career_fit_service.py:178-180` — `linked` ⇒ full weight; `skill_gap_service.py:55-59` ⇒
   `matched_evidenced`.

**Consequences:**

| Finding | Statement | Label |
|---|---|---|
| `EA-01` | There is no evidence candidate state, no acceptance gate, and no distinction between claimed and accepted evidence anywhere in the write path. | **NOT IMPLEMENTED** |
| `EA-02` | Any evidence row — including `self-report`, `other`, or an LLM-invented description — is sufficient to produce `matched_evidenced`. | **CONFLICT** with `RD-03` |
| `EA-03` | `user_skill_evidence` has no acceptance status, no verification outcome, no reason code, no span fields (`artifacts/backups/career_intelligence_schema.sql:485-494`). | **NOT IMPLEMENTED** |
| `EA-04` | Education / experience / project / certification rows are persisted but never used as evidence for any skill. | **NOT IMPLEMENTED** |
| `EA-05` | `user_skill_evidence.source_table` and `source_id` exist (`:489-490`) but `ProfileAgent` never populates them (`profile_agent.py:182-187`), so no evidence row points back to the education/experience/project/certification row it came from. | **NOT IMPLEMENTED** |
| `EA-06` | `backend/app/repositories/evidence_repository.py` is an **OKB** evidence reader (`skill_source_evidence`, `career_skills.evidence_source`), not a user-evidence reader. It must not be mistaken for a user-evidence store. | **CONFIRMED** |
| `EA-07` | The four skill-gap categories are exactly those required by `RD-04` and are produced in one place. | **CONFIRMED** |
| `EA-08` | Rejection of duplicate credit is partial: `add_skill_evidence` de-duplicates on `(user_skill_id, evidence_type, description, url)` (`user_repository.py:245-264`), which suppresses exact repeats but not paraphrased duplicates or the same span cited for two skills. | **NOT IMPLEMENTED** (full duplicate policy) |
| `EA-09` | Whether a real LLM emits `self-report` versus `work_experience` for a given CV sentence is not observable without running a live call. | **NOT VERIFIED** |

### 3.2 Proposed acceptance states

The decision fixes the **outcomes** (PASS / REVISE / FAIL) but not their **storage**. Proposed state
model (all `PROPOSED`; storage choice is `EA-U1`):

| Candidate state | Meaning | May contribute to `matched_evidenced`? | `evidence_status` effect |
|---|---|---|---|
| `candidate` | Extracted, associated with a canonical skill and a source record, not yet checked | No | stays `none` |
| `accepted` (PASS) | All applicable checks passed | **Yes** | set `linked` |
| `revise` (REVISE) | Correctable defect; awaiting re-check | No | stays `none` |
| `rejected` (FAIL) | Must not contribute | No | stays `none`, reason recorded |

**Invariant (PROPOSED, derived from `RD-04`):** the skill remains explicitly claimed, so a rejected or
revise-pending evidence candidate leaves the requirement in `matched_claimed_only` — never `missing`,
never `unmatched_user_claims`. This is what `compute_career_fit()` already does for `evidence_status='none'`
(`career_fit_service.py:181-183`), so no fit-formula change is needed for this part.

**Alternative storage designs (`EA-U1`, UNRESOLVED):**

| Option | Description | Advantage | Cost / risk |
|---|---|---|---|
| A | Add `acceptance_status` + reason to `user_skill_evidence` | Smallest change; evidence row remains the unit | Alters an existing table; rejected candidates must still be persisted to be auditable |
| B | New `evidence_candidate` table; accepted rows copied/linked to `user_skill_evidence` | Clean audit trail; lazy acceptance | Two-table consistency; risk of drift between candidate and accepted rows |
| C | Keep `user_skill_evidence` immutable as the candidate log; add `accepted_evidence` relation keyed by `evidence_id` | Existing rows cannot be silently flipped; acceptance is explicit | New join in every read path (`user_service` → `career_fit_service`) |

No option is recommended as decided; the researcher must choose. All three preserve `RD-04`.

### 3.3 Acceptance matrix — Work experience

| Criterion | Proposed rule | Rationale | Label |
|---|---|---|---|
| What may generate a candidate | An `user_experience` row whose description contains a responsibility, action, or deliverable that uses/applies a canonical skill | The decision names work experience; the row is the stable source | **PROPOSED** |
| Minimum information | Employer, role title, and a description span that names or clearly entails the activity; dates optional but, if present, must be internally consistent | Matches existing persisted fields (`schemas/user.py:29-36`); avoids inventing a new requirement | **PROPOSED** |
| Relevance to a canonical skill | The span describes the candidate **performing or producing** the skill's object (e.g. "built ETL pipelines in Python" → a programming skill), not merely working near it | Prevents co-occurrence credit | **PROPOSED** |
| Checks before PASS | (1) user owns the experience row; (2) span is extractively grounded in that row; (3) canonical `skill_id` exists in the KB; (4) semantic relevance holds; (5) no duplicate credit for the same source row + skill; (6) not `self-report` | Deterministic (1,3,5,6) + semantic (2,4) | **PROPOSED** |
| Acceptable | "Backend intern, PT X, 2025: implemented REST endpoints in Node.js and wrote SQL queries" → matching canonical skills with evidence | Multiple skills may draw on one experience row; each gets one credit | **PROPOSED** |
| Insufficient | "Worked at PT X as a developer" (no activity); "Familiar with Python" listed under a job heading | No performed activity, or it is a self-report restated | **PROPOSED** |
| Incomplete | Missing description → no candidate can be generated (not a FAIL; nothing to verify) | Nothing to accept or reject | **PROPOSED** |
| Ambiguous | Two roles at the same employer, span attributable to either, or a team-delivered outcome with unclear individual contribution → `REVISE` | Requires correction, not rejection | **PROPOSED** |
| Unsupported | Span does not exist in the source row or names a tool absent from the text → `FAIL` | Hallucinated support must never score | **PROPOSED** |
| Contradictory | Dates impossible, role contradicts the claimed seniority, or two sources assert incompatible facts → `FAIL` with reason; if the conflict is correctable → `REVISE` | Preserves evidence integrity | **PROPOSED** |

### 3.4 Acceptance matrix — Projects

| Criterion | Proposed rule | Rationale | Label |
|---|---|---|---|
| Candidate source | `user_projects` row (title, description, url, role) with an activity or artifact that applies the skill | Decision names projects explicitly | **PROPOSED** |
| Minimum information | Title + description; a URL is **not** required (requiring one would invent a rule) | `schemas/user.py:39-...` has no mandatory URL | **PROPOSED** |
| Relevance | The candidate built, designed, or operated the skill's object in the project, not merely listed it among technologies used by the project | Project "Tech stack" lists are a common false-positive source | **PROPOSED** |
| Checks before PASS | Same six checks as work experience, applied to the project row; plus: a project `role` of "observer"/"documentation only" (if such values occur) must not by itself support a technical skill | Prevents stack-list inflation | **PROPOSED** |
| Acceptable | "Capstone: built a Flask API with PostgreSQL and deployed via Docker" → web framework, database, container skills | Demonstrated artifact | **PROPOSED** |
| Insufficient | "Technologies: Python, Java, C++" with no described work; course project copied from a template with no candidate contribution | No evidence of performance | **PROPOSED** |
| Incomplete | Title only, no description → no candidate | — | **PROPOSED** |
| Ambiguous | Group project with unclear individual contribution → `REVISE` | Correctable | **PROPOSED** |
| Unsupported / contradictory | As work experience | — | **PROPOSED** |

### 3.5 Acceptance matrix — Education

| Criterion | Proposed rule | Rationale | Label |
|---|---|---|---|
| Candidate source | `user_education` row: degree, field of study, coursework/thesis text in `description` | Education is named by the decision | **PROPOSED** |
| Minimum information | Institution + degree/field; the skill-relevant statement must be in `description` (coursework, thesis, capstone) | An institution name alone cannot support a technical skill | **PROPOSED** |
| Relevance | Completed coursework/thesis that **exercised** the skill (e.g. "Database Systems — designed and normalized a schema in PostgreSQL") | Course *attendance* is not skill evidence | **PROPOSED** |
| Checks before PASS | Ownership; grounding of the coursework statement; canonical skill; semantic relevance; single credit per (education row, skill); not self-report | Same gate as above | **PROPOSED** |
| Acceptable | "BSc Informatics; thesis: anomaly detection with Scikit-learn on network logs" | Demonstrated applied work | **PROPOSED** |
| Insufficient | "BSc Informatics" (no coursework/thesis text); "studied Python" as a bare line | Degree alone does not evidence specific skills | **PROPOSED** |
| Incomplete | No `description` → no candidate | — | **PROPOSED** |
| Ambiguous | Course title maps to several skills ("Data Structures") → `REVISE` unless the description disambiguates | Course-title ambiguity is real | **PROPOSED** |
| Unsupported / contradictory | As above; additionally a degree claimed but not in the record is a claim defect, not evidence | — | **PROPOSED** |

**Important open question (`EA-U3`):** does a **certification** or a **degree** count as *evidence* of a
skill, or only as *context*? `RD-01` names certifications and education as evidence sources, so this
report treats them as sources of candidates. Whether a certificate's mere existence (issuer + title)
is sufficient without any described application is **UNRESOLVED** — see `EA-U4` in section 12.

### 3.6 Acceptance matrix — Certifications

| Criterion | Proposed rule | Rationale | Label |
|---|---|---|---|
| Candidate source | `user_certifications` row: name, issuer, credential URL, dates | Named by the decision | **PROPOSED** |
| Minimum information | Certification name + issuer; credential URL optional | `schemas/user.py:...` allows both to be null except `name` | **PROPOSED** |
| Relevance | The certification's scope demonstrably covers the canonical skill (e.g. "AWS Certified Solutions Architect" → cloud platform skills), **not** any skill merely adjacent to the vendor | Vendor adjacency causes over-credit | **PROPOSED** |
| Checks before PASS | Ownership; certification name/issuer present; KB skill exists; semantic scope match; not expired at verification time **if** `expiry_date` is present; not self-report | Expiry handling is a **new** rule → `EA-U5` | **PROPOSED** |
| Acceptable | "Microsoft Certified: Azure Administrator Associate", issuer Microsoft, credential URL present | Scope is explicit in the title | **PROPOSED** |
| Insufficient | "Python course certificate" from an unknown issuer with no scope text; a certificate for a *different* technology | Unverifiable scope | **PROPOSED** |
| Incomplete | Name only, no issuer → `REVISE` (issuer is needed to judge scope) | — | **PROPOSED** |
| Ambiguous | Multi-topic certification ("IT Fundamentals") → `REVISE`; only skills named in the certification scope may pass | — | **PROPOSED** |
| Unsupported | Credential URL points to a different credential, or title not in the record → `FAIL` | — | **PROPOSED** |

### 3.7 Acceptance matrix — Other relevant sources

| Criterion | Proposed rule | Rationale | Label |
|---|---|---|---|
| Candidate source | Existing enum values `internship`, `portfolio`, `github`, `other` (`profile_agent.py:47-49`), plus any future source the researcher approves | Reuses the existing vocabulary; no new enum invented | **PROPOSED** |
| Minimum information | A locatable source (portfolio/GitHub URL, publication reference, or an explicit `other` description) **and** a described activity | A bare link is not evidence | **PROPOSED** |
| Relevance | The activity at the source applies the skill; the link alone is not sufficient | — | **PROPOSED** |
| Checks before PASS | Ownership; resolvability of the reference (format-valid URL or citation, not necessarily fetched); grounded activity description; canonical skill; semantic relevance; not self-report | Network fetching is **not** proposed (privacy, SSRF, reproducibility) | **PROPOSED** |
| Acceptable | GitHub URL + "implemented the auth module in this repository" | Locatable + activity | **PROPOSED** |
| Insufficient | A GitHub profile URL with no repository or activity; "see my portfolio" | — | **PROPOSED** |
| Incomplete / ambiguous / unsupported / contradictory | Incomplete → no candidate or `REVISE`; ambiguous → `REVISE`; unsupported → `FAIL`; contradictory → `FAIL`/`REVISE` | — | **PROPOSED** |

**`EA-U3` (UNRESOLVED):** "other relevant sources" has no boundary. Two options:

* **Closed list** — only the four enum values already present. Pro: deterministic, testable. Con: may
  exclude legitimate sources (volunteering, publications, bootcamps).
* **Open list with an allowlist maintained in config** — Pro: extensible without code change. Con: the
  allowlist becomes a research artifact that needs approval and versioning.

### 3.8 How accepted evidence is distinguished from claims and candidates

| Layer | Stored where today | Distinguishing property |
|---|---|---|
| Claim | `user_skills.claimed_skill` (always retained) | A statement by the candidate; never evidence by itself |
| Evidence candidate | `user_skill_evidence` row (today: indistinguishable from accepted) | Associated with a source record and a span; not yet checked |
| Accepted evidence | Must become an explicit state (`EA-U1`) | Passed all applicable checks; the **only** input that may set `evidence_status='linked'` |
| Verification finding | `VerificationResult.checks` (`schemas/verification.py:10-30`) | Audit record of why acceptance was granted or refused |

**Design rule (PROPOSED):** `evidence_status` must be a **derived** field — recomputed from the set of
accepted evidence, never written directly by an agent. This removes the current unconditional
`UPDATE ... 'linked'` (`user_repository.py:266`) as the single point of over-credit.

### 3.9 Section 3 finding ledger

| ID | Statement | Label |
|---|---|---|
| `EA-01` | No candidate state / acceptance gate | **NOT IMPLEMENTED** |
| `EA-02` | Any evidence ⇒ `matched_evidenced` | **CONFLICT** |
| `EA-03` | No acceptance fields in `user_skill_evidence` | **NOT IMPLEMENTED** |
| `EA-04` | Four named source tables unused as evidence | **NOT IMPLEMENTED** |
| `EA-05` | `source_table`/`source_id` never populated | **NOT IMPLEMENTED** |
| `EA-06` | `evidence_repository` is OKB-only | **CONFIRMED** |
| `EA-07` | Exactly four categories, one producer | **CONFIRMED** |
| `EA-08` | Duplicate-credit policy incomplete | **NOT IMPLEMENTED** |
| `EA-09` | LLM emission behavior on real CVs | **NOT VERIFIED** |
| `EA-10` | `RD-01` names the five source families | **CONFIRMED** |
| `EA-11` | Per-source criteria are absent from code and docs | **NOT IMPLEMENTED** |
| `EA-12` | Four-category output already implemented | **CONFIRMED** |
| `EA-13` | Claimed-only fallback already produces `matched_claimed_only` | **CONFIRMED** |
| `EA-14` | Acceptance matrix in §3.3–3.7 | **PROPOSED** |
| `EA-15` | State model in §3.2 | **PROPOSED** |
| `EA-16` | Derived `evidence_status` | **PROPOSED** |
| `EA-17` | Storage design A/B/C | **UNRESOLVED** |
| `EA-18` | Certificate/degree sufficiency | **UNRESOLVED** |
| `EA-19` | "Other sources" boundary | **UNRESOLVED** |
| `EA-20` | Explicit claim as a precondition for acceptance | **CONFLICT** with a newly proposed restriction (see `EA-U2`) |

---

## 4. Verification and Revision Contract

### 4.1 Required lifecycle

```
Evidence Candidate → Verification → PASS → accepted evidence → evidence_status='linked' → matched_evidenced
                                  → REVISE → not accepted → re-check after correction → …
                                  → FAIL → not accepted → evidence_status stays 'none' → matched_claimed_only
```

### 4.2 What exists today

| Mechanism | File:line | Behavior |
|---|---|---|
| Outcome vocabulary | `backend/app/schemas/verification.py:7` | `Literal["PASS", "FAIL", "REVISE"]` |
| Check record | `schemas/verification.py:10-14` | `check`, `status`, `reason`, `source_ids` |
| Result record | `schemas/verification.py:23-30` | overall status, checks, unsupported claims, required revisions, LLM error info |
| Deterministic checks | `verification_agent.py:630-638` | `recommendation.*`, `skill_gap.*`, `roadmap.*` only |
| KB-provenance checks | `verification_agent.py:642-688` | `evidence.occupational_context` and `evidence.provenance_references` — these concern **OKB** provenance, not user CV evidence |
| Aggregation | `verification_agent.py:694-699` | any FAIL ⇒ FAIL; else any REVISE ⇒ REVISE; else PASS |
| Revision owner mapping | `workflows/career_workflow.py:345-376` | only `recommendation.` / `skill_gap.` / `roadmap.` prefixes and three unsupported-claim components |
| Decision | `workflows/career_workflow.py:378-416` | PASS-all ⇒ `VERIFIED`; no target ⇒ `VERIFICATION_FAILED`; at cap ⇒ `REVISION_LIMIT_REACHED` |
| Revision execution | `career_workflow.py:128-131` | agents have no feedback-taking interface; the same agent is re-run and downstream stages regenerate |
| Cap | `core/config.py:47`, `:62`; `career_workflow.py:137`, `:664` | default **2**, configurable via `CAREER_API_MAX_REVISIONS`, minimum 0 |
| First-pass status preserved | `career_workflow.py:334-337` | `first_pass_verification_status` kept for reporting |

### 4.3 Findings on the current contract

| ID | Statement | Label |
|---|---|---|
| `VR-01` | No user-evidence verification exists. The verifier never reads `user_skill_evidence` or the four source tables. | **NOT IMPLEMENTED** |
| `VR-02` | `REVISE` exists in the schema and is emitted for semantic-review unavailability (`verification_agent.py:471-478`, `:542-548`, `:584-605`) and for a missing occupational context (`:644-649`), but never for user evidence. | **CONFIRMED** |
| `VR-03` | `evidence.occupational_context` returning REVISE produces **no revision target**, because `_revision_target` only matches `recommendation.`/`skill_gap.`/`roadmap.`; the run therefore terminates as `VERIFICATION_FAILED` (`career_workflow.py:354-359`, `:398-404`). | **CONFIRMED** |
| `VR-04` | Any new `evidence.*` check would inherit that terminal behavior unless `_revision_target` and the graph are extended. | **CONFLICT** with `RD-02`'s "REVISE must be corrected and checked again" |
| `VR-05` | The revision loop re-runs the same agent **without passing the finding text**; an agent cannot "correct" a specific defect unless it happens to produce a different output. | **CONFIRMED** (documented at `career_workflow.py:128-131`) |
| `VR-06` | Maximum revision count is configurable, default 2, minimum 0. | **CONFIRMED** |
| `VR-07` | After the cap the run ends `REVISION_LIMIT_REACHED` and the last verification findings are preserved in state. | **CONFIRMED** |
| `VR-08` | The verifier recomputes the entire skill gap from `profile.skills` and compares full `model_dump()` equality (`verification_agent.py:321-340`). Any change to the fitted score must therefore reach the verifier too, or every run fails `skill_gap.deterministic_result`. | **CONFIRMED** |
| `VR-09` | Because agents take no feedback, an `evidence` revision target would require either a new agent method or an orchestration-level correction step. | **NOT IMPLEMENTED** |
| `VR-10` | Whether a re-run of the Profile Agent would produce a different extraction on the same CV is not observable without a live LLM call. | **NOT VERIFIED** |
| `VR-11` | The verifier's final-state validation covers recommendation/gap/roadmap consistency, not evidence acceptance. | **NOT IMPLEMENTED** |

### 4.4 Which component should perform which check (analysis, per instruction 4.2)

| Check | Nature | Proposed owner | Notes |
|---|---|---|---|
| Source record exists and belongs to the user | Deterministic (already available: `user_id` on every source row) | Evidence gate (service layer) | No LLM |
| Canonical `skill_id` exists in KB | Deterministic | Evidence gate | Reuse `rs.get_all_skills()` |
| `evidence_type` is on the allowed list and is not `self-report` | Deterministic | Evidence gate | `RD-03` |
| Evidence row points to a real source row (`source_table`,`source_id`) | Deterministic | Evidence gate | Infrastructure exists, unused (`EA-05`) |
| Span text is extractively present in the redacted CV text | Deterministic (exact/normalized substring) | Evidence gate | Requires the temporary span store (§8) |
| One credit per (source row, canonical skill) | Deterministic | Evidence gate | Extends `EA-08` |
| Does the span describe the candidate **performing** the skill? | Semantic | LLM **proposes**, deterministic gate records | See `VR-U1` |
| Does a certification's scope cover the skill? | Semantic | LLM proposes; deterministic gate requires issuer + name | Certification scope is not in the KB |
| Contradiction between sources (dates, roles) | Deterministic where structured; semantic otherwise | Both | Deterministic checks first |

**`VR-U1` (UNRESOLVED):** may an LLM result alone constitute PASS? The instruction asks explicitly
whether a deterministic acceptance gate is required. `RD-02`/`RD-03` require that no self-report or
arbitrary LLM description becomes accepted automatically, which is satisfied by either:

* **Option 1 (recommended as the safer reading):** LLM may only propose; a deterministic gate must
  confirm all structural checks before acceptance. Consequence: LLM false positives cannot create
  `matched_evidenced`.
* **Option 2:** LLM verdict is authoritative when the structural gate passes. Consequence: simpler,
  but an LLM hallucination becomes accepted evidence, which conflicts with `RD-03`'s intent.

The researcher must choose. This report does not assume either.

### 4.5 How PASS becomes accepted evidence (PROPOSED)

1. The gate writes/updates the candidate's acceptance state (`EA-U1` design) — never
   `evidence_status` directly.
2. `evidence_status` is recomputed from the accepted set (`EA-16`).
3. `compute_career_fit()` then produces the same three statuses as today; `matched_evidenced` can only
   arise from accepted evidence.
4. A verification check (`evidence.acceptance_integrity`, PROPOSED) asserts:
   every `linked` skill has ≥1 accepted evidence row; no `linked` skill has only rejected/revise rows;
   every accepted row references an existing source row.

### 4.6 REVISE routing and the maximum revision count

* **Today:** `evidence.*` findings are unmapped → terminal `VERIFICATION_FAILED` (`VR-03`).
* **Required for `RD-02`:** an `evidence` revision target, routed to the evidence gate / Profile Agent,
  then re-verified. Only the responsible component is re-run (`AGENTS.md` §6.2), then downstream stages
  regenerate.
* **What must not be invented:** the maximum count. Today's *actual* behavior is default 2
  (`core/config.py:47,62`), configurable down to 0. Whether evidence revisions share that budget, or get
  their own, is `VR-U2` (UNRESOLVED). Consequence of sharing: a CV with many weak candidates could
  exhaust the budget before recommendation/roadmap defects are addressed. Consequence of a separate
  budget: more LLM calls and a new termination condition to test.

### 4.7 How FAIL is prevented from contributing to `matched_evidenced`

| Step | Current | Required | Label |
|---|---|---|---|
| Evidence insert does not imply `linked` | unconditional `UPDATE` (`user_repository.py:266`) | only accepted evidence implies `linked` | **CONFLICT** |
| Fit gives no credit for non-accepted evidence | full credit for `linked` (`career_fit_service.py:178-180`) | unchanged once `linked` is correct | **CONFIRMED** (mechanism), **NOT IMPLEMENTED** (gate) |
| Rejected evidence is auditable | nothing recorded | outcome + reason + reason code retained | **NOT IMPLEMENTED** |
| Four-category integrity | already correct | unchanged | **CONFIRMED** |

### 4.8 Section 4 finding ledger

| ID | Statement | Label |
|---|---|---|
| `VR-12` | `PASS/FAIL/REVISE` vocabulary exists and aggregates as specified | **CONFIRMED** |
| `VR-13` | Lifecycle in §4.1 | **PROPOSED** |
| `VR-14` | Check ownership table in §4.4 | **PROPOSED** |
| `VR-15` | `evidence.acceptance_integrity` check | **PROPOSED** |
| `VR-16` | LLM authority for PASS | **UNRESOLVED** |
| `VR-17` | Evidence revision budget | **UNRESOLVED** |

---

## 5. Technology Scoring Specification

### 5.1 The existing competency formula (CONFIRMED, exact)

`backend/app/services/career_fit_service.py:141-210`:

```
for each required skill i:
    weight_i       = base_i × conf_i                    # :168-170
    base_i         = 1.0 if evidence_class == 'CORE' else 0.5
    conf_i         = {'high':1.0, 'medium':0.85, 'low':0.7}.get(kb_confidence, 1.0)
    contribution_i = 0                                   if no user match        # :174-176
                   = weight_i                            if evidence_status='linked'   # :178-180
                   = weight_i × 0.5                      if claimed only          # :181-183
                   × (1 + 0.1) capped at weight_i        if self-reported proficiency # :191-195
fit_score = Σ contribution_i / Σ weight_i                # :204
fit_score = clamp(fit_score, 0, 1)                       # :205
```

Weights are loaded from `backend/config/scoring_weights.yaml:19-51` with identical inline defaults
(`career_fit_service.py:39-45`). The recommendation agent calls this function once per career and sorts
by `(-fit_score, career_id)` (`career_recommendation_agent.py:151`, `:182`, `:194-197`).

**Two properties matter for Formula B:**

1. Every `contribution_i ≤ weight_i`, so `0 ≤ C_c ≤ W_c`. This is what makes the combined formula
   bounded.
2. `C_c` and `W_c` are in **weight units**, not percentages. `W_c` is the sum of KB-side weights and
   does not depend on the user; `C_c` is the user-specific contribution.

### 5.2 Formula B as decided (`RD-05`)

```
CareerFit(c) = 100 × (C_c + wT × T_c) / (W_c + wT × N_T,c)
```

| Symbol | Meaning | Source of truth |
|---|---|---|
| `C_c` | Existing competency contribution for career `c` | `compute_career_fit().total_contribution` |
| `W_c` | Existing total competency requirement weight | `compute_career_fit().total_weight` |
| `T_c` | Count of **unique canonical technologies** required by `c` and supported by the CV | §6 catalog + user technology set |
| `N_T,c` | Count of unique canonical technology requirements for `c` | §5.4 derivation |
| `wT` | Fixed technology weight, in the same units as `core_weight` | **UNRESOLVED value** (`RD-08`) |

### 5.3 Reconciliation with the current formula (CONFIRMED mathematically, PROPOSED implementation)

**Unit consistency.** Because `C_c` and `W_c` are sums of per-skill weights whose CORE/high value is
`1.0`, `wT` must be expressed **in those same weight units**. `wT = 0.1` means *one supported
technology is worth one tenth of one CORE/high requirement*. If an implementer instead computes
`C_c`/`W_c` as percentages (0–100) before applying Formula B, `wT` must be multiplied by 100; mixing the
two conventions silently rescales the technology term by 100×. The specification therefore requires:

* arithmetic is performed in weight units (`0..W_c`, `0..N_T`);
* the single `× 100` is applied only at the end;
* `wT` is stored once, in weight units, in `scoring_weights.yaml` (PROPOSED) — not duplicated in code.

**Bound proof.** Since `0 ≤ C_c ≤ W_c` and `0 ≤ T_c ≤ N_T,c`:

* upper bound: `(W_c + wT·N_T) / (W_c + wT·N_T) = 1` → 100%;
* lower bound: `0`;
* the expression is monotonically increasing in `T_c` and in each individual technology;
* `T_c = 0` does **not** imply score 0 (competency is untouched);
* `N_T,c = 0` reduces the expression to `100 × C_c / W_c` (no division by zero; see §5.6).

**Asymmetry that must be documented (CONFIRMED by source, PROPOSED to disclose).** Competency has two
states below full credit — `claim_only_multiplier = 0.5` and the proficiency bonus
(`career_fit_service.py:181-195`) — while `RD-06` gives technology a **single binary** state with no
proficiency bonus. Consequences:

* a claimed-but-unevidenced competency earns 50% of its weight; an unsupported technology earns 0;
* a self-reported proficiency can raise competency contribution by up to 10% but never a technology;
* technology is therefore strictly **evidence-gated** while competency is not. This is consistent with
  `RD-06`, but it means the two terms are not interchangeable "units of credit" and the thesis text must
  not claim they are.

### 5.4 Deriving `N_T,c` from the approved KB (PROPOSED algorithm, read-only verified)

```
N_T,c = | { canon(record.technology_name)
           | occupation ∈ career_occupations(c)
           , record ∈ technologies(occupation) } |
```

i.e. career → `career_occupations` → `technologies.occupation_id` → canonical identity → set. This
reuses the existing retrieval seam (`retrieval_service.py:162-180`,
`occupation_repository.py:54-61`) and adds canonicalization + career-level deduplication, which do not
exist today.

Measured on the approved workbook (SHA-256 in §0.3):

| Career | Required skills | `W_c` | Technology rows reachable | `N_T,c` (unique names) | Inflation if rows were counted |
|---|---|---|---|---|---|
| C01 | 15 | 15.00 | 25 | 25 | 0 |
| C02 | 14 | 14.00 | 24 | 24 | 0 |
| C03 | 18 | 15.30 | 49 | 31 | +18 |
| C04 | 9 | 7.65 | 19 | 19 | 0 |
| C05 | 15 | 15.00 | 11 | 11 | 0 |
| C06 | 21 | 21.00 | 19 | 19 | 0 |
| C07 | 21 | 8.92 | 44 | 38 | +6 |
| C08 | 15 | 12.75 | 14 | 14 | 0 |
| C09 | 12 | 12.00 | 10 | 10 | 0 |
| C10 | 15 | 15.00 | 17 | 17 | 0 |
| **Total** | **155** | **136.62** | **232** | **208** | **+24** |

**`TS-01` (CONFIRMED):** counting raw technology rows instead of canonical identities would inflate
`N_T` by 24 across the 10 careers (+11.5%), concentrated in C03 (+18, +58%) and C07 (+6, +16%). This is
exactly the error `RD-06` forbids ("do not treat a technology record ID as a canonical technology
identity").

**`TS-02` (CONFIRMED):** only **7 of 22** occupations mapped to careers carry TECHNOLOGY rows
(O01, O02, O03, O04, O05, O07, O08). The other 15 contribute no technology requirements. Technology
coverage is therefore inherited from a small, uneven subset of each career's occupations. This is a KB
coverage property, not an implementation defect, but it explains why `N_T` varies so much (§7.3) and
must be disclosed as a construct-validity limitation (cf. experiment E9 in
`docs/evaluation/EXPERIMENT_SPEC.md:88`).

**`TS-03` (CONFIRMED):** technology rows are ordered by `frequency_pct` DESC in the only fetch function
(`occupation_repository.py:56-59`). Ordering must never be allowed to leak into the score; `T_c` is a
set cardinality, so order is irrelevant by construction.

### 5.5 Technology matching (binary, per `RD-06`)

| Rule | Specification | Label |
|---|---|---|
| Binary | `support(k) = 1` if the CV (redacted, evidence-backed) supports canonical technology `k`, else `0` | **CONFIRMED** |
| At most once | `T_c` = the number of distinct `k` in `requirements(c)` where `support(k) = 1`; repeated mentions of the same `k` produce one count | **CONFIRMED** |
| No proficiency | The technology term has no multiplier analogous to `proficiency_modifier` | **CONFIRMED** |
| No `frequency_pct` | Never used as a score, weight, prior, or tie-breaker | **CONFIRMED** |
| Separate from competency | No technology may create/modify a skill claim, skill evidence, gap category, or `matched_evidenced` | **CONFIRMED** |
| Evidence requirement | A technology mention alone is **not** sufficient to set `support(k)=1`; it must itself be evidence-accepted under §3 | **PROPOSED** (see `TS-U1`) |

**`TS-U1` (UNRESOLVED):** does `support(k)` require the same PASS gate as skills, or is "mentioned in
an accepted activity span" sufficient? The decision says technology must not create competency
evidence, but it does not say what validates a technology mention. Options:

* **(a)** reuse the evidence gate: technology `k` is supported only if some accepted evidence span
  mentions it. Consequence: consistent with `RD-03`, but couples the two pipelines at the acceptance
  gate (still separate outputs).
* **(b)** independent technology acceptance with its own rules. Consequence: more faithful to "separate
  pipeline", but duplicates verification machinery.

### 5.6 Careers with zero technology requirements

No career in the approved workbook has `N_T = 0` (minimum 10, C09). The formula still has to be defined:
if `N_T,c = 0`, `wT × N_T,c = 0` and the expression reduces to `100 × C_c / W_c`; `W_c ≥ 7.65` for all
10 careers, so no division by zero. The implementation must not special-case a zero into "technology
failed" or "fit = 0".

### 5.7 Effect of unequal catalog sizes (CONFIRMED measurement)

Technology share of the denominator, `wT·N_T / (W_c + wT·N_T)`:

| Career | `W_c` | `N_T` | wT=0.05 | wT=0.10 | wT=0.20 | wT=0.50 |
|---|---|---|---|---|---|---|
| C01 | 15.00 | 25 | 7.7% | 14.3% | 25.0% | 45.5% |
| C02 | 14.00 | 24 | 7.9% | 14.6% | 25.5% | 46.2% |
| C03 | 15.30 | 31 | 9.2% | 16.8% | 28.8% | 50.3% |
| C04 | 7.65 | 19 | 11.0% | 19.9% | 33.2% | 55.4% |
| C05 | 15.00 | 11 | 3.5% | 6.8% | 12.8% | 26.8% |
| C06 | 21.00 | 19 | 4.3% | 8.3% | 15.3% | 31.1% |
| C07 | 8.92 | 38 | 17.6% | 29.9% | 46.0% | 68.0% |
| C08 | 12.75 | 14 | 5.2% | 9.9% | 18.0% | 35.4% |
| C09 | 12.00 | 10 | 4.0% | 7.7% | 14.3% | 29.4% |
| C10 | 15.00 | 17 | 5.4% | 10.2% | 18.5% | 36.2% |

Maximum Formula-B score for a candidate with **all** competencies and **zero** technologies:

| Career | wT=0.05 | wT=0.10 | wT=0.20 | wT=0.50 |
|---|---|---|---|---|
| C01 | 92.3% | 85.7% | 75.0% | 54.5% |
| C02 | 92.1% | 85.4% | 74.5% | 53.8% |
| C03 | 90.8% | 83.2% | 71.2% | 49.7% |
| C04 | 89.0% | 80.1% | 66.8% | 44.6% |
| C05 | 96.5% | 93.2% | 87.2% | 73.2% |
| C06 | 95.7% | 91.7% | 84.7% | 68.9% |
| C07 | 82.4% | 70.1% | 54.0% | 32.0% |
| C08 | 94.8% | 90.1% | 82.0% | 64.6% |
| C09 | 96.0% | 92.3% | 85.7% | 70.6% |
| C10 | 94.6% | 89.8% | 81.5% | 63.8% |

**`TS-04` (CONFIRMED):** because ranking compares careers with each other
(`career_recommendation_agent.py:194-197`), the unequal technology share means the technology term is
**not score-neutral across careers**. At `wT = 0.1`, an identical candidate with perfect competency and
no technologies can score 93.2% for C05 but 70.1% for C07 — a 23.1-point spread attributable only to the
career's technology catalog size. This is the single most important interpretive consequence of
`RD-05` and must be stated in the thesis and tested by the weight-sensitivity experiment (E8).

**Worked example** (`wT = 0.05`, `C_c = 0.8·W_c`, half the technologies supported): scores range
74.7% (C07) to 79.1% (C05). The technology term compresses the *level* but, because shares differ,
can also change *order* between careers for candidates who are strong in competency but uneven in
technology.

### 5.8 Effect on bounds, determinism, and ranking

| Property | Assessment | Label |
|---|---|---|
| Bounded `[0, 100]` | Proven in §5.3 | **CONFIRMED** |
| Deterministic | Set cardinalities and fixed weights only; no ordering, no LLM, no randomness | **CONFIRMED** |
| Tie-break unchanged | `(-fit_score, career_id)` still applies; larger differences reduce ties but do not change the rule | **CONFIRMED** |
| Rounding unchanged | `fit_score=round(...,4)` (`career_recommendation_agent.py:182`); rounding must be applied **after** the combined formula | **PROPOSED** |
| Recommendation/verifier consistency | The verifier recomputes the gap and compares full dumps (`verification_agent.py:321-340`), so the verifier must receive the same technology inputs as the engine | **CONFIRMED** (requirement) / **NOT IMPLEMENTED** |
| `ScoreBreakdownOut` must expose the new terms | The public schema (`schemas/career_fit.py:13-21`) has no `T_c`, `N_T`, `wT`; adding them changes the API contract and evaluation adapters | **PROPOSED** (schema change needs approval) |

### 5.9 Provenance of technology requirements

`technologies` has `source`, `source_period`, `geography`, `frequency_pct`, `evidence_note`
(`career_intelligence_schema.sql:301-311`) but **no `provenance_id`** and no FK to `provenance`. There is
no canonical technology table to attach provenance to. `design-freeze.md:81-83` requires
provenance-backed technology mapping. Therefore:

**`TS-05` (NOT IMPLEMENTED):** technology requirements are traceable to an occupation record and a
market source string, but not to a `provenance` row. If the thesis must claim provenance for every
scoring input, a provenance link is required. This is an open design issue, not a decision made here.

### 5.10 Section 5 finding ledger

| ID | Statement | Label |
|---|---|---|
| `TS-06` | Existing formula and weights, exactly as quoted | **CONFIRMED** |
| `TS-07` | `compute_career_fit` has no technology input | **NOT IMPLEMENTED** |
| `TS-08` | `wT` in weight units, `×100` applied once | **PROPOSED** |
| `TS-09` | Bound proof | **CONFIRMED** |
| `TS-10` | Derivation algorithm in §5.4 | **PROPOSED** |
| `TS-11` | Career-level dedup/canonicalization absent | **NOT IMPLEMENTED** |
| `TS-12` | Zero-`N_T` behavior defined | **PROPOSED** |
| `TS-13` | Technology requirement `N_T` cannot be derived per career today | **NOT IMPLEMENTED** |
| `TS-14` | Technology matching validation rule | **UNRESOLVED** |
| `TS-15` | Technology provenance link | **NOT IMPLEMENTED** |
| `TS-16` | Runtime technology rows vs workbook | **NOT VERIFIED** |
| `TS-17` | `TECHNOLOGY_NOTE` in the runner becomes false on implementation | **CONFLICT** |

---

## 6. Canonical Technology and Alias Design

### 6.1 What exists today (CONFIRMED by source and workbook)

| Fact | Evidence |
|---|---|
| `technologies` is occupation-scoped: `technology_id` PK, `occupation_id` FK, no career key, no canonical key, no alias table | `career_intelligence_schema.sql:301-311` |
| 120 records / 120 IDs / 63 names | workbook, re-verified §0.3 |
| 30 names have 2–7 IDs (Python, AWS, Azure: 7 IDs each; SQL: 6; Oracle Java, Git, Linux: 4) | workbook measurement |
| 47 names appear in ≥2 careers; Python, AWS, Azure in all 10 | workbook measurement |
| `technology_type` has inconsistent granularity: `Container` (2) vs `Container/orchestration` (2); `Database` (3) vs `Database/query` (7); `Web technology` (4) / `Web/API` (3) / `Web framework` (5) | workbook measurement |
| No code creates, reads, or validates a canonical technology identity | repository-wide search: only `technology_id` appears, in the OKB readers (`okb_repository.py:66-73`), the occupation fetch (`occupation_repository.py:54-61`), and the retrieval schema (`schemas/retrieval.py:99`) |

**`CT-01` (NOT IMPLEMENTED):** there is no canonical technology catalog, no alias mapping, and no
career-level technology requirement entity.

**`CT-02` (CONFIRMED):** the *policy* for aliases is already approved in
`docs/design-freeze.md:421-423` — global catalog, explicit aliases, NFKC/case-fold/whitespace
normalization, **exact matching**, **validation errors on cross-ID alias collisions**, and **no fuzzy
canonical assignment**. `RD-07` therefore does not reopen the policy; it requires the missing artifact.

### 6.2 Proposed catalog structure (PROPOSED — conceptual, not DDL)

| Entity | Key fields | Purpose |
|---|---|---|
| `technology_catalog` | `tech_key` (stable, e.g. `TECH-PYTHON`), `display_name`, `technology_type` (normalized), `status` (`active`/`category`/`retired`), `created_from` | One row per canonical technology |
| `technology_alias` | `alias_id`, `tech_key` FK, `alias_text`, `alias_normalized`, `match_mode` (`normalized` / `token_exact`), `note` | All accepted surface forms; `alias_normalized` unique **within** a `tech_key`, never across keys |
| `technology_record_map` | `technology_id` PK, `tech_key` FK, `note` | Maps the 120 approved OKB records to canonical keys **without editing the OKB** |
| `career_technology_requirement` | `career_id`, `tech_key`, derived `occupation_ids` | The requirement set; derived deterministically (§5.4) or materialized with a derivation fingerprint |

**Design rules:**

* The OKB is not modified. `technology_record_map` is an overlay.
* `career_technology_requirement` must be **derivable** from
  `career_occupations × technologies × technology_record_map`; if materialized, it must be invalidated by
  the same OKB fingerprint that already covers all four inputs (`okb_repository.py:16-73`,
  `runner.py:212-237`).
* No user-side technology table is designed in this report (`TS-U2`), because `RD-06` does not decide
  whether technology mentions are persisted or derived per request.

**`TS-U2` (UNRESOLVED):** storage of user technology support — persisted mention/acceptance rows, or a
derived set recomputed from accepted evidence at scoring time. Derived is simpler and avoids another
retention surface (relevant to §8); persisted is auditable and faster. The researcher must choose.

### 6.3 Alias normalization (CONFIRMED policy, PROPOSED mechanics)

Approved normalization (`design-freeze.md:421-423`): NFKC → case-fold → whitespace collapse → exact
match. Proposed additions that do **not** loosen the approved policy:

1. **Token-boundary matching only.** No substring or prefix matching. This is required by the actual
   data: `Linux` is a substring of `Red Hat Enterprise Linux`; `Git` of `GitHub`; `Azure` of
   `Azure DevOps Services`; `SQL` of `MySQL`, `PostgreSQL`, `NoSQL`.
2. **Short-token guard.** `R` (1 char), `Go` (2 chars), `C#`, `C++` must use `token_exact` mode with
   case sensitivity preserved for the single-letter forms; otherwise ordinary prose ("go", "r") would
   create false matches.
3. **Vendor prefixes are aliases, not separate entities.** `Oracle Java` ← `Java`;
   `Jenkins CI` ← `Jenkins`; `Amazon Web Services AWS` ← `AWS`, `Amazon AWS`;
   `RESTful API` ← `REST API`; `pandas` ← `Pandas`.
4. **No automatic merging.** Every alias is an explicit catalog entry. Collisions (one normalized alias
   pointing at two `tech_key`s) are **validation errors**, per the approved policy.
5. **Type normalization is separate from identity.** `Container` vs `Container/orchestration` etc. must
   be collapsed in `technology_catalog.technology_type`, but type is descriptive and never affects
   scoring.

### 6.4 Ambiguity cases present in the approved data (CONFIRMED)

| Case | Example | Required treatment |
|---|---|---|
| Different strings, same entity | `Oracle Java` vs a CV writing `Java` | Alias, otherwise a Java-competent candidate scores 0 on Java for C01–C07 |
| Prefix collision | `Git` vs `GitHub` | Exact-token matching; both are distinct entities |
| Substring collision | `Linux` vs `Red Hat Enterprise Linux` | Exact-token matching |
| Family vs instance | `SQL` vs `MySQL`/`PostgreSQL`/`NoSQL` | Distinct keys; a CV saying "SQL" must not credit all three |
| Category, not product | `Firewall software`, `NoSQL` | Mark `status='category'`; decide whether categories may score (`CT-U1`) |
| Case-only difference | `pandas` (lowercase in OKB) | Case-folded alias, display name preserved |
| Vendor-qualified cloud services | `Azure DevOps Services` vs `Microsoft Azure` | Distinct keys; no prefix credit |

**`CT-U1` (UNRESOLVED):** may a **category** string (`Firewall software`, `NoSQL`) be a scoring
requirement, or only a product may be? Credit for "Firewall software" is weaker evidence than credit for
`Splunk Enterprise`. Options: keep as requirements (current data implies yes), exclude categories, or
model category credit as partial — the last would violate `RD-06`'s binary rule, so it is not proposed.

**`CT-U2` (UNRESOLVED):** who approves alias merges and their provenance? `design-freeze.md:421-423`
requires explicit aliases but not an approval workflow. Without one, alias curation silently becomes an
unreviewed research artifact.

### 6.5 Duplicate scoring prevention (CONFIRMED requirement, PROPOSED mechanics)

1. Score on `tech_key`, never on `technology_id` or raw string.
2. `T_c` is a **set cardinality** over `requirements(c)`, so a CV mentioning `AWS` and
   `Amazon Web Services AWS` counts once.
3. A CV mentioning `Python` in three experiences counts once (repeats never increase score).
4. Two `career_occupations` paths to the same `tech_key` (e.g. C07 via O01 and O08) count once — this is
   where the raw-row inflation of `TS-01` (+24) originates.
5. Technology credit never enters `matched_evidenced`, `matched_claimed_only`, `missing`, or
   `unmatched_user_claims`.

### 6.6 Validation tests required (PROPOSED)

| Test | Assertion |
|---|---|
| Catalog completeness | Every one of the 120 `technology_id` values maps to exactly one `tech_key` |
| Alias uniqueness | No `alias_normalized` maps to two `tech_key`s |
| Alias coverage | Every `tech_key` has ≥1 alias and one display name |
| Short-token safety | `R`, `Go`, `C#`, `C++` resolve only via `token_exact` |
| Derivation | Every `career_technology_requirement` row traces to ≥1 `occupation_id` |
| Dedup | `N_T` equals the distinct-`tech_key` count, not the raw row count (C03 = 31, not 49; C07 = 38, not 44) |
| Separation | No skill-gap output changes when a technology mention is added or removed |
| Determinism | Two derivations over the same snapshot produce identical sets |

### 6.7 Section 6 finding ledger

| ID | Statement | Label |
|---|---|---|
| `CT-03` | Catalog/alias entities absent | **NOT IMPLEMENTED** |
| `CT-04` | Alias policy (normalization, exact match, collision errors) already approved | **CONFIRMED** |
| `CT-05` | Proposed catalog structure in §6.2 | **PROPOSED** |
| `CT-06` | Token-boundary + short-token guard | **PROPOSED** |
| `CT-07` | Explicit alias list for the 63 approved names | **PROPOSED** |
| `CT-08` | Category strings as requirements | **UNRESOLVED** |
| `CT-09` | Alias approval authority | **UNRESOLVED** |
| `CT-10` | User technology storage | **UNRESOLVED** |
| `CT-11` | Validation suite in §6.6 | **PROPOSED** |
| `CT-12` | `technologies` has no career FK and no canonical key | **CONFIRMED** |
| `CT-13` | Runtime catalog parity with workbook | **NOT VERIFIED** |
| `CT-14` | A technology normalizer module does not exist | **NOT IMPLEMENTED** |
| `CT-15` | `frequency_pct` is market frequency, not a candidate signal (workbook `evidence_note`: "Employer-posting evidence; not a universal mandatory requirement") | **CONFIRMED** |

---

## 7. Methodological Analysis of `wT`

This section analyzes and constrains `wT`; it does **not** choose it (`RD-08`).

### 7.1 Conceptual roles

| Dimension | Competency term | Technology term |
|---|---|---|
| What it measures | Whether the candidate possesses the career's required capabilities | Whether the candidate has used the specific tools the labour market associates with the career's occupations |
| Knowledge-base grounding | `career_skills` (155 curated relationships, evidence class + confidence) | `technologies` (120 market-signal records, 7 occupations, no importance weight) |
| Granularity | Per canonical skill, weighted by CORE/SUPPORTING × confidence | Per canonical technology, binary, equal weight |
| Claimed states | Claimed-only (×0.5) and proficiency bonus (up to +10%) | None — evidence-gated binary |
| Validated? | Curated, approved as the OKB | Market signals; `evidence_note` says not mandatory requirements |

**`WT-01` (CONFIRMED):** the OKB contains **no** field expressing how important a technology is to a
career (`career_intelligence_schema.sql:301-311`; `frequency_pct` is posting frequency, and the workbook
itself disclaims it as a requirement). `wT` therefore **cannot be derived from the data**; it is a
value judgment that must be justified externally. This is why `RD-08` requires methodological
justification before experiments.

### 7.2 The unit anchor (PROPOSED)

The only defensible interpretation that keeps Formula B dimensionally consistent (§5.3) is:

> `wT` = the credit, in competency-weight units, of one supported canonical technology, where one
> CORE/high requirement is worth `1.0`.

Equivalences implied by that anchor:

| `wT` | vs one CORE/high (1.0) | vs one CORE/medium (0.85) | vs one SUPPORTING/high (0.5) | vs a claimed-only CORE/medium (0.425) |
|---|---|---|---|---|
| 0.05 | 5.0% | 5.9% | 10.0% | 11.8% |
| 0.10 | 10.0% | 11.8% | 20.0% | 23.5% |
| 0.20 | 20.0% | 23.5% | 40.0% | 47.1% |
| 0.50 | 50.0% | 58.8% | 100.0% | 117.6% |

The last column matters: at `wT = 0.5`, a single supported technology outweighs an entire
claimed-only CORE/medium skill. That is a strong statement about what the researcher intends technology
to mean, and it should be made deliberately, not by accident.

### 7.3 Unequal `N_T` makes a single `wT` non-neutral across careers (CONFIRMED)

The ratio `N_T / W_c` spans **0.73 (C05)** to **4.26 (C07)** — a 5.8× spread. To give each career the
*same* technology share of its denominator, `wT` would have to be career-specific:

| Career | `wT` for 5% share | `wT` for 10% share | `wT` for 20% share |
|---|---|---|---|
| C01 | 0.032 | 0.067 | 0.150 |
| C02 | 0.031 | 0.065 | 0.146 |
| C03 | 0.026 | 0.055 | 0.123 |
| C04 | 0.021 | 0.045 | 0.101 |
| C05 | 0.072 | 0.152 | 0.341 |
| C06 | 0.058 | 0.123 | 0.276 |
| C07 | 0.012 | 0.026 | 0.059 |
| C08 | 0.048 | 0.101 | 0.228 |
| C09 | 0.063 | 0.133 | 0.300 |
| C10 | 0.046 | 0.098 | 0.221 |

**`WT-02` (CONFIRMED):** a single fixed `wT` (as required by `RD-08`) necessarily makes technology
more consequential in some careers than others. The researcher is not choosing only "how much
technology matters" but also **which careers' technology catalogs are large enough to be decisive**.
Because `RD-05`/`RD-08` fix Formula B and a single weight, the alternatives are not Formula variants —
they are interpretive disclosures and sensitivity tests (E8).

**`WT-03` (CONFIRMED):** C07 is the extreme case on both axes: lowest competency weight (`W_c = 8.92`,
because all 21 of its skills are `SUPPORTING/COMPOSITE`) and the largest technology catalog
(`N_T = 38`). At `wT = 0.1`, 29.9% of C07's denominator is technology and a perfect-competency/no-tech
candidate scores 70.1%; at `wT = 0.5` the share is 68.0% and the ceiling 32.0%. Any `wT` choice must be
evaluated against this career specifically.

### 7.4 Consequences table for candidate values (CONFIRMED arithmetic)

Reusing §5.7, in words:

| `wT` | Technology share range across careers | Max penalty for zero technology | Interpretation |
|---|---|---|---|
| 0.05 | 3.5% – 17.6% | 3.5 – 17.6 pts | Technology is secondary but visible in tech-heavy careers |
| 0.10 | 6.8% – 29.9% | 6.8 – 29.9 pts | Technology is a substantial minority component in most careers; one tech = 10% of a CORE skill |
| 0.20 | 12.8% – 46.0% | 12.8 – 46.0 pts | Technology approaches parity with competency in tech-heavy careers |
| 0.50 | 26.8% – 68.0% | 26.8 – 68.0 pts | Technology dominates C07 and equals a SUPPORTING/high skill everywhere |

**Simple worked example** — C01 (`W_c = 15`, `N_T = 25`), candidate with `C_c = 12` (80%) and 10
supported technologies:

| `wT` | Score |
|---|---|
| 0.05 | (12 + 0.5) / (15 + 1.25) = **76.9%** |
| 0.10 | (12 + 1.0) / (15 + 2.50) = **74.3%** |
| 0.20 | (12 + 2.0) / (15 + 5.00) = **70.0%** |

The same candidate's *rank* relative to other careers depends on each career's share, not only on level.

### 7.5 A transparent selection procedure (PROPOSED)

1. **State the unit explicitly** ("one technology = `wT` × one CORE requirement") and freeze that
   interpretation in the thesis text.
2. **Elicit the intended ratio from domain expertise** — for example, ask practitioners/academics to
   rate "how much does demonstrated use of one relevant tool count relative to demonstrating one core
   competency?" Record the elicitation instrument, respondents, and result. This is required because
   no OKB field supplies the ratio (`WT-01`).
3. **Compute the consequence tables** (this section) for the elicited value and for ±50% around it.
4. **Check against the intended meaning of `RD-05`** ("together with competency", not "instead of").
   A value that makes technology the majority of any career's denominator (as 0.5 does for C07) is in
   tension with that wording.
5. **Freeze one value** in `backend/config/scoring_weights.yaml` with a dated rationale comment, and add
   it to the run metadata (`weights_used` is already emitted in `ScoreBreakdownOut`,
   `schemas/career_fit.py:21`).
6. **Do not change it after seeing evaluation outcomes** (`RD-08`; `MASTER_SPEC.md:548-550` forbids
   unexplained weights and `EXPERIMENT_SPEC.md:88` makes weight sensitivity an exploratory analysis,
   not a tuning loop).

### 7.6 Candidate ranges and their risks (reasoned, not selected)

| Range | Advantages | Disadvantages / risks |
|---|---|---|
| `< 0.05` | Keeps competency dominant; minimal ranking disturbance | Maximum technology effect < 3.5 pts even for C07; the technology contribution may be judged decorative and fail to demonstrate the research contribution |
| `0.05 – 0.10` | One tech = 5–10% of a CORE skill; technology share stays ≤ 17.6–29.9%; defensible as "secondary but real" | Cross-career asymmetry still yields a 3.5%–17.6% (or 6.8%–29.9%) share spread; requires disclosure |
| `0.10 – 0.20` | Technology clearly affects scores; still below competency for most careers | At 0.20, C07 reaches 46% technology share — near parity; ranking becomes catalog-size sensitive |
| `≥ 0.50` | Maximally visible technology effect | One tech = one SUPPORTING/high skill; C07 becomes 68% technology; contradicts "together with competency"; high risk of confounding the ablation |

**`WT-04` (PROPOSED):** the *defensible band* for "technology contributes together with competency" is
approximately **0.05–0.20**, and 0.5 should be treated as a stress-test value rather than a candidate
default. The specific number still requires the elicitation in step 2.

### 7.7 What the researcher must supply for approval

| Needed information | Why | Status |
|---|---|---|
| A stated semantic ratio ("one technology ≈ X% of one core competency") | The unit anchor cannot be inferred from data | **UNRESOLVED** `WT-U1` |
| The elicitation or documentary basis for that ratio | `RD-08` requires methodological justification | **UNRESOLVED** |
| Acceptance of unequal technology share across careers | It follows mathematically from a single `wT` | **UNRESOLVED** |
| Decision on whether technology may ever outweigh competency for a career | Defines the ceiling for the value | **UNRESOLVED** |

### 7.8 Section 7 finding ledger

| ID | Statement | Label |
|---|---|---|
| `WT-05` | `wT` cannot be derived from the OKB | **CONFIRMED** |
| `WT-06` | Unit anchor "one tech = `wT` × CORE/high" | **PROPOSED** |
| `WT-07` | Unequal technology share is unavoidable with one fixed `wT` | **CONFIRMED** |
| `WT-08` | C07 is doubly extreme (lowest `W_c`, highest `N_T`) | **CONFIRMED** |
| `WT-09` | Selection procedure in §7.5 | **PROPOSED** |
| `WT-10` | Defensible band 0.05–0.20 | **PROPOSED** |
| `WT-11` | No value is selected by this report | **CONFIRMED** (compliance with `RD-08`) |
| `WT-12` | Tuning on evaluation outcomes is forbidden | **CONFIRMED** |
| `WT-13` | Domain-expert/documentary justification is required | **CONFIRMED** (requirement) / **UNRESOLVED** (content) |
| `WT-14` | Interaction with `claim_only_multiplier` at high `wT` | **CONFIRMED** |
| `WT-15` | The final number | **UNRESOLVED** |

---

## 8. CV Source Span Lifecycle

### 8.1 The decision and what it leaves open

`RD-09` fixes a **principle**: span text may exist only for as long as verification needs it; afterwards
the verification result plus minimal traceability references are retained. It explicitly leaves three
things open: the field set, the retention policy, and the deletion behavior. `design-freeze.md:435-436`
already deferred "source-span representation" to T3, so this is a narrowing of a deferral, not a new
policy invented here.

### 8.2 Where span-like text exists today (CONFIRMED by source)

| Stage | Location | What is held | Lifetime today |
|---|---|---|---|
| Upload & extraction | `analysis.py:83-93`; `cv_text_extraction_service.py:32-37` | full CV text + metadata (`format`, `size_bytes`, `page_count`, `character_count`) | in-memory; `content` cleared in `finally` (`:92-93`, `:118-120`), raw reference dropped (`:97`) |
| PII redaction | `analysis.py:95`; `pii_redaction_service.py:62-68`, `:80-83` | redacted text only; replacement **tokens**, matched values not returned | in-memory; `RedactionResult` has no match list |
| Workflow input | `analysis.py:103` → `career_workflow.py:617-618` | `redacted_profile_text` in graph state (re-redacted a second time) | until `result.pop(...)` at `:640` |
| LLM extraction | `profile_agent.py:87-95`, schema `:44-57` | one flat `evidence[]` list with free-text `description` + optional `url` | in-memory |
| Output redaction | `profile_agent.py:122` (`redact_structured_value`) | redacted structured dict | in-memory |
| Persistence | `profile_agent.py:182-187` → `user_repository.py:256-268` | `user_skill_evidence.description` (**`text`, no size bound, no TTL**) | **permanent** |
| Frozen-bundle path | `profile_agent.py:107-112` | each `evidence_spans[i]` string becomes `description` **verbatim**, `evidence_type="other"` | **permanent** (same insert) |
| Workflow return | `career_workflow.py:640-641` | `redacted_profile_text` and `input_profile_bundle` are **popped** before returning | discarded |
| Analysis log | `analysis_log_service.py:108-123`; `:270` | document **metadata only**, no filename, no text; claims stored as `claim_sha256` | permanent (safe) |
| Evaluation artifact | `runner.py:726-730` | `profile_result`, `redacted_profile_text`, `input_profile_bundle` excluded from raw output | discarded |

**`SP-01` (CONFIRMED):** every stage before persistence deliberately minimises retention — bounded read,
`content = b""`, `extraction = None`, `result.pop(...)`, metadata-only logging, hashed claims,
artifact exclusion. The **single** exception is `user_skill_evidence.description`.

**`SP-02` (CONFLICT with `RD-09`):** `user_skill_evidence.description` is `text`
(`career_intelligence_schema.sql:491`) with no TTL, no span boundaries, no page/offset, and no deletion
path. In the frozen-bundle path the stored value is the **verbatim** `evidence_spans` string
(`profile_agent.py:107-112`), i.e. full CV sentences retained indefinitely. `RD-09` says the full span
must not be retained permanently. Current behavior retains it permanently.

**`SP-03` (CONFIRMED):** no deletion, purge, retention, or TTL code exists anywhere in `backend/app`.
A repository-wide search for `DELETE FROM`, `delete(`, `purge`, `retention`, `ttl` returned **no**
occurrences. Retention today is "forever by omission".

**`SP-04` (NOT IMPLEMENTED):** there is no span representation at all — no `span_start`/`span_end`, no
`page`/`line`/`offset`, no `span_hash`, no `source_span_id`. `user_skill_evidence` has only
`evidence_type`, `source_table`, `source_id`, `description`, `url`, `created_at`
(`:485-494`). `RD-09`'s "minimal traceability references" therefore have nowhere to live yet.

**`SP-05` (CONFIRMED):** the raw CV text itself is **not** persisted by any code path inspected. Only
redacted derivatives are. The retention problem is therefore confined to *span/description text*, not to
the original document.

**`SP-06` (CONFIRMED):** `source_table` and `source_id` — the columns that would carry the minimal
reference — are declared (`:489-490`) but never written: `ProfileAgent` calls `add_skill_evidence`
without them (`profile_agent.py:182-187`). This is the same defect as `EA-05`, restated here because it
directly blocks `RD-09`'s "minimal traceability references".

### 8.3 Consequence of deleting spans after verification

This is the central operational difficulty of `RD-09` and must not be glossed over.

The revision loop can re-verify (`career_workflow.py:378-416`). If a span is deleted at the end of the
first verification pass, a subsequent `REVISE` on the same evidence has **nothing to re-check**: the
verifier can confirm a rejection but not re-derive acceptance. Also, a second analysis for the same user
(`/analysis/profile`, `analysis.py:123-137`) reuses the **persisted** profile and never re-extracts, so
any evidence accepted in run 1 must remain accepted in run 2 without the span.

| Option | Span kept until | Consequence | Label |
|---|---|---|---|
| A | end of the **first** verification pass | Cheapest retention; a later `REVISE`/re-run cannot re-verify the same evidence — acceptance must be treated as final | **PROPOSED** |
| B | end of the **whole run** (terminal status reached) | Revision loop works; retention bounded by one request; re-analysis of a persisted profile relies on stored acceptance | **PROPOSED** |
| C | end of an explicit **retention window** after the run | Supports audit and re-verification; introduces a scheduled deletion job that does not exist today | **PROPOSED** |

**`SP-U2` (UNRESOLVED):** which of A/B/C, and what the window is. Instruction 2.3 forbids inventing a
retention period; it does **not** forbid stating the consequences. Consequence of choosing B: the
`user_skill_evidence` row can no longer carry the text at all, so acceptance must be materialised
somewhere that survives — which is exactly the "accepted evidence" state of `EA-U1`. The three open
designs are therefore coupled: **`SP-U2` cannot be decided independently of `EA-U1`.**

### 8.4 Proposed minimal traceability reference (`PROPOSED`, fields `UNRESOLVED`)

What must survive deletion, at minimum, to keep the thesis claim "this `matched_evidenced` came from a
real CV statement" auditable without the statement itself:

| Field | Why | Persist? |
|---|---|---|
| `evidence_id` | Stable reference already exists | yes |
| `user_skill_id` / `skill_id` | Which requirement the evidence supported | yes |
| `evidence_type` | Which source family (`work_experience`, `project`, …) | yes |
| `source_table` + `source_id` | Exact source row (`user_experience` / `user_projects` / …) | yes (currently never written, `SP-06`) |
| `acceptance_status` + `reason_code` | The verification outcome (`EA-U1`) | yes |
| `verified_at`, `verifier_version` (or rule-set version) | Reproducibility, matches the manifest requirement in `REPRODUCIBILITY_SPEC.md:23-34` | yes |
| `span_hash` (e.g. sha256 of the normalised span) | Proves *which* span was checked without retaining it; also detects silent CV changes | **PROPOSED** |
| `span_start` / `span_end` (char offsets) | Reconstructable only while the source text exists; useless after deletion | optional |
| `page_number` / `line_number` | Human-auditable pointer into the original document | **PROPOSED** — but the original document is not retained either (§8.2) |
| `description` (full span) | **The field that must be removed or truncated** | **no** |

**`SP-U1` (UNRESOLVED):** which subset is "minimal". Trade-off: a hash-only reference is private but not
human-auditable; a page/line reference is auditable but leaks location information and is meaningless
once the document is discarded. Instruction 2.3 names "minimal traceability references" without defining
minimality.

### 8.5 Proposed verification check for span handling

| Check | Assertion | Label |
|---|---|---|
| `evidence.span_retention` | After a run reaches a terminal status, no `user_skill_evidence.description` contains more than the approved retained form (hash only, or empty) | **PROPOSED** |
| `evidence.span_grounding` | Each accepted evidence's span is a normalised substring of the redacted CV text used for that run | **PROPOSED** (requires the span to be alive at check time — reinforces option B) |
| `evidence.reference_integrity` | Every accepted evidence has non-null `source_table`+`source_id` pointing at a row owned by the user | **PROPOSED** |

### 8.6 Section 8 finding ledger

| ID | Statement | Label |
|---|---|---|
| `SP-07` | All pre-persistence stages minimise retention | **CONFIRMED** |
| `SP-08` | `user_skill_evidence.description` permanently stores span/description text | **CONFLICT** with `RD-09` |
| `SP-09` | No deletion/retention/TTL code exists | **CONFIRMED** |
| `SP-10` | No span fields exist in schema | **NOT IMPLEMENTED** |
| `SP-11` | Raw CV text is not persisted | **CONFIRMED** |
| `SP-12` | `source_table`/`source_id` never written | **NOT IMPLEMENTED** |
| `SP-13` | Deletion-after-first-pass breaks re-verification | **PROPOSED** (analysis) |
| `SP-14` | Retention options A/B/C | **PROPOSED** |
| `SP-15` | Minimal reference field set | **PROPOSED** |
| `SP-16` | Retention trigger + window | **UNRESOLVED** `SP-U2` |
| `SP-17` | Definition of "minimal" | **UNRESOLVED** `SP-U1` |
| `SP-18` | Coupling between `SP-U2` and `EA-U1` | **CONFIRMED** (architectural consequence) |
| `SP-19` | Span checks in §8.5 | **PROPOSED** |
| `SP-20` | Whether the evaluation corpus may retain bundle spans separately from the product DB | **UNRESOLVED** |
| `SP-21` | Actual content of `description` produced by a live LLM on a real CV | **NOT VERIFIED** |

---

## 9. Evaluation and Ablation Implications

### 9.1 Precondition: nothing here can be measured yet

`docs/PROJECT_STATE.md:1333-1334` states that **no validated annotation corpus exists**, so no
effectiveness metric can be reported. This stage ran no experiment and opened no evaluation database.
Every metric statement in this section is therefore a **design-level prediction**, never a result.

**`EV-01` (CONFIRMED):** the experiment set is frozen at **B0, B2, B3, F**
(`backend/app/evaluation/runner.py:45`; `backend/app/evaluation/configurations.py:29-...`) and the
comparison matrix is **C1 = F vs B0**, **C2 = F vs B3**, **C3 = B2 vs B3**
(`docs/evaluation/EXPERIMENT_SPEC.md:11-13`).

### 9.2 Which experiment each decision touches

| Experiment (`EXPERIMENT_SPEC.md:79-89`) | Touched by `RD-01`–`RD-04` (evidence) | Touched by `RD-05`–`RD-08` (technology) | Why |
|---|---|---|---|
| E1 extraction / normalization / **evidence attribution rate by type** | **Yes** | No | The metric explicitly counts evidence attribution by `evidence_type` (`:99`); acceptance adds a pass/fail dimension to it |
| E2 recommendation quality (`Hit@k`, `nDCG@k`) | Indirectly (via `evidence_status`) | **Yes** | Fit scores change → ranking changes (`career_recommendation_agent.py:194-197`) |
| E3 skill-gap quality (`status_macro_f1`, `over_credit_rate`) | **Yes — primary** | No (by `RD-06`) | `matched_evidenced` vs `matched_claimed_only` is exactly the split that acceptance moves |
| E4a verification detection | **Yes** | No | New `evidence.*` checks enlarge the verifier's fault surface |
| E4b revision behaviour | **Yes** | Indirectly | `evidence` revision targets are new (§4.6) |
| E5a output stability | **Yes** | **Yes** | If an LLM may grant PASS (`VR-U1`), stability degrades; `wT` rescales scores → reordering |
| E5b traceability | **Yes** | Possibly | Stricter references and span retention affect the lineage metrics (`METRICS_IMPLEMENTATION.md:172-176`) |
| E6 roadmap coverage | **No (predicted)** | No | See §9.4 — acceptance moves skills between `matched_evidenced` and `matched_claimed_only`, not into `missing` |
| E7 operational metrics | Slight | Slight | Extra deterministic work + possibly one extra LLM pass for semantic acceptance |
| E8 weight sensitivity | No | **Yes — primary** | `wT` becomes a swept parameter; a single value still has to be pre-frozen (`RD-08`) |
| E9 KB validity audit | No | **Yes** | Technology coverage is a KB-validity property (`TS-02`: 7 of 22 occupations carry technology rows) |

**`EV-02` (CONFIRMED):** `RD-06`'s separation rule gives a clean, falsifiable test: **implementing
technology scoring must not change any skill-gap output.** For any fixed profile, the four category
lists must be byte-identical with `wT = 0` and `wT = 0.1`. If they differ, `RD-06` has been violated.
This is the strongest single regression test implied by the freeze.

### 9.3 The reference-label problem for evidence acceptance

`docs/evaluation/METRICS_IMPLEMENTATION.md:117-121` defines reference statuses as exactly
`matched_evidenced`, `matched_claimed_only`, `missing`. `docs/evaluation/evaluation.md:142` (RISK-07)
records that the system currently sets `linked` for **any** evidence row, including `self-report`, and
mitigates this with **dual reference policies S and E** plus the over-credit rate.

**`EV-03` (CONFIRMED):** dual reference policies are the correct instrument for `RD-03`. Under policy
**E** (strict), a self-report-only skill is reference-`matched_claimed_only`; under policy **S**, it is
reference-`matched_evidenced`. A stricter acceptance gate should therefore:

| Metric | Expected direction vs policy **E** | Expected direction vs policy **S** |
|---|---|---|
| `skill_gap.over_credit_rate` | decreases | decreases |
| `status_macro_f1` | increases | **decreases** |
| `skill_gap.matched_evidenced.recall` | increases | decreases |
| `skill_gap.matched_claimed_only.recall` | increases | decreases |

**`EV-04` (CONFIRMED):** the improvement is therefore **only demonstrable against policy E**. Reporting
a single aggregate F1 without naming the reference policy would let the same change look like a
regression. The thesis must report both policies, exactly as RISK-07 already requires.

**`EV-05` (CONFLICT):** `evaluation.md:142` states, in its residual column, *"The definition is frozen,
so no behaviour change is proposed."* `RD-01` and `RD-03` **are** that behaviour change. This is the
evaluation document's own record contradicting the new decision; it must be updated (as documentation,
with approval) or the thesis cannot cite RISK-07 unchanged. See `DOC-07`.

### 9.4 Predicted non-effect: the roadmap

`missing` is defined by absence of a canonical user skill, not by absence of evidence
(`skill_gap_service.py:71-99`); the roadmap is built from `missing`
(`design-freeze.md:299-317`). Therefore stricter evidence acceptance should **not** change the missing
set, and roadmap content should be **stable**.

**`EV-06` (PROPOSED, testable):** `RD-01`–`RD-04` should leave `skill_gap.missing.*` and
`roadmap.coverage` unchanged for a fixed profile. If they do move, the implementation has reclassified
claims as missing — a direct violation of `AGENTS.md` §5 and `RD-04`. This should be an explicit
regression test, not an assumption.

### 9.5 Technology scoring and the ablation set

`RD-05` changes the **fit score** used by B2, B3 and F. B0 is the LLM-only baseline
(`configurations.py:30-...`) with no OKB and no deterministic matching, so it has **no technology
term at all**.

**`EV-07` (CONFLICT / methodological risk):** after implementation, **C1 (F vs B0)** no longer isolates
"multi-agent structure" — it also carries the entire technology-scoring contribution, because B0 cannot
have one. The same applies to C3 (B2 vs B3) only insofar as both share the same fit function (they do,
so C3 stays clean). The thesis text must attribute C1 to "KB-grounded hybrid system vs LLM-only", not to
technology specifically.

**`EV-U2` (UNRESOLVED) — is a technology ablation permitted?** The frozen set contains no
technology-off configuration, and `configurations.py` has no field expressing it (fields at `:15-26`).
Two routes:

| Route | Description | Consequence |
|---|---|---|
| **(a) No new configuration** | Use **E8** and sweep `wT` including `wT = 0` | Mathematically `wT = 0` is exactly "technology excluded" (`§5.6`); obtains the ablation inside the already-approved experiment; requires E8's protocol to declare `wT = 0` in its grid |
| **(b) Add a configuration** | e.g. `F−T` = F without the technology term | Clean naming, but changes the frozen comparison matrix and needs a new column in every results table and a new approved experiment |

Route (a) is the lower-risk option and is **PROPOSED** here; the researcher must approve whether the
E8 grid may include `wT = 0`, because that grid is part of the pre-declared design.

### 9.6 `wT` and E8: a hard ordering constraint

**`EV-08` (CONFLICT, methodological):** E8 measures *"the effect of all weight settings on ranking and
status"* (`EXPERIMENT_SPEC.md:88`). Once implemented, E8 will show which `wT` produces which ranking.
`RD-08` requires the value to be frozen **before** formal experiments. Therefore:

* E8 must be declared **descriptive** (a sensitivity report), never a selection procedure;
* the chosen `wT` must be recorded, with its justification, before E8 is run;
* if E8 later shows an unacceptable distortion, the correct action is to report it as a limitation —
  not to re-pick `wT` and re-run.

This is the same rule already written in `backend/config/scoring_weights.yaml:9-16`
("NOT scientifically validated … open research question") and `MASTER_SPEC.md:546-550` ("Do not
hard-code unexplained weights … Record the weights used for every experiment").

### 9.7 Reproducibility: a new fingerprint gap

The OKB fingerprint covers 13 components including `technologies`, `tasks`, `career_skills`
(`okb_repository.py:16-73`; schema `okb_snapshot/2.0` at `runner.py:224`). A **new** canonical catalog,
alias table, and record mapping (§6.2) would live **outside** those tables.

**`EV-09` (CONFLICT with reproducibility requirement):** changing a catalog row, an alias, or a
record→catalog mapping would change career-fit scores **without changing the OKB fingerprint**. The run
manifest would then claim identical inputs for different results. `REPRODUCIBILITY_SPEC.md:23-34`
requires a KB fingerprint or content version per run; `:58-65` requires a "hash or manifest of the
imported KB tables". A **catalog fingerprint** (count + sha256 over catalog/alias/mapping rows) must be
added to the manifest, or the catalog must be added as a snapshot component. Neither exists today.

**`EV-10` (CONFIRMED):** `runner.py:47-51` (`TECHNOLOGY_NOTE`) asserts in **every** artifact that no
technology weight or formula is applied. On implementation that statement becomes false; artifacts
would carry a factually wrong provenance note. Same finding as `TS-17`, restated for its evaluation
consequence.

**`EV-11` (CONFIRMED):** because B2/B3/F share one frozen bundle (`runner.py:496-517`), evidence
acceptance must be implemented **inside the shared path**. If it were implemented only in F, C2/C3
would change for two reasons at once (verification **and** acceptance), destroying the comparison.

### 9.8 Reporting requirements this stage adds

| Requirement | Rationale | Label |
|---|---|---|
| Report both reference policies S and E for every E3 metric | `EV-04` | **PROPOSED** |
| Report the technology share of the denominator per career (§5.7) alongside any score table | `TS-04` | **PROPOSED** |
| Report `wT` plus `core_weight`, `supporting_weight`, `claim_only_multiplier`, `proficiency_modifier` for every run | `MASTER_SPEC.md:550`; `ScoreBreakdownOut.weights_used` (`schemas/career_fit.py:21`) | **PROPOSED** |
| Report catalog fingerprint and catalog row counts | `EV-09` | **PROPOSED** |
| Report evidence-acceptance statistics (candidates, PASS/REVISE/FAIL counts, by source type) | Makes `RD-02` measurable; supplies E1's evidence-attribution dimension | **PROPOSED** |
| Report span-retention compliance (no full spans after terminal status) | `SP-19` | **PROPOSED** |
| State clearly that no expert validation exists (`evaluation.md:138`, OP-12) | Existing constraint, unchanged | **CONFIRMED** |

### 9.9 What cannot be claimed after this stage

| Claim | Status |
|---|---|
| That stricter acceptance improves any metric | **NOT VERIFIED** — no corpus, no run |
| That the technology term improves ranking quality | **NOT VERIFIED** — no corpus, no run |
| That the chosen `wT` is "correct" | **UNRESOLVED** — value unapproved |
| That the catalog improves reproducibility | **NOT VERIFIED** — `EV-09` gap remains open until implemented |
| That E8 will be interpretable | **NOT VERIFIED** — depends on the grid being pre-declared |

### 9.10 Section 9 finding ledger

| ID | Statement | Label |
|---|---|---|
| `EV-12` | Experiment set and comparison matrix frozen at B0/B2/B3/F; C1/C2/C3 | **CONFIRMED** |
| `EV-13` | Technology separation is testable as "gap output invariant to `wT`" | **PROPOSED** |
| `EV-14` | Dual reference policies are the right instrument for `RD-03` | **CONFIRMED** |
| `EV-15` | Improvement is demonstrable only against policy E | **CONFIRMED** (analytical consequence) |
| `EV-16` | `evaluation.md:142` residual contradicts the new decision | **CONFLICT** |
| `EV-17` | Roadmap should be unchanged by acceptance changes | **PROPOSED** |
| `EV-18` | C1 is confounded by the technology term | **CONFLICT** (methodological) |
| `EV-19` | Technology ablation routes (a)/(b) | **UNRESOLVED** `EV-U2` |
| `EV-20` | E8 must be descriptive, not selective | **CONFLICT** (ordering constraint) |
| `EV-21` | Catalog/alias changes escape the OKB fingerprint | **CONFLICT** |
| `EV-22` | `TECHNOLOGY_NOTE` becomes false | **CONFIRMED** |
| `EV-23` | `skill_gap.unmatched_claim_recall` is already separate from status macro-F1 and needs no change under `RD-04` | **CONFIRMED** |
| `EV-24` | Reporting requirements in §9.8 | **PROPOSED** |
| `EV-25` | Any metric value | **NOT VERIFIED** |

---

## 10. Documentation Conflict Register

### 10.1 Authority order applied

Same as §1.3: **Stage 3.3.2 instruction (newest)** → **later approved decisions in
`docs/design-freeze.md`** → `MASTER_SPEC.md` and older audits (historical). Nothing in this register was
edited; this stage made **no** documentation change.

### 10.2 Direct conflicts

| ID | Location | What the document says | Conflicting decision | Nature of conflict | Required action (with approval) | Label |
|---|---|---|---|---|---|---|
| `DOC-01` | `docs/design-freeze.md:169-172` | "Technology recognition does not itself produce a canonical competency claim, evidence, **career-fit contribution**, or skill-gap result." | `RD-05` (technology contributes to career fit) | **Direct, on "career-fit contribution" only.** The claim/evidence/gap exclusions survive intact (`RD-06`) | Rewrite that clause to permit a career-fit contribution while keeping claim/evidence/gap exclusion | **CONFLICT** |
| `DOC-02` | `docs/design-freeze.md:185-193` | "These contextual references never create competency evidence or **directly affect career-fit/skill-gap**." | `RD-05` | **Direct on "career-fit"**; "skill-gap" part survives | Same rewrite as `DOC-01`; keep the alias/normalization text (it is the approved `RD-07` policy) | **CONFLICT** |
| `DOC-03` | `docs/design-freeze.md:282-285` | "Technology recognition or technology-to-competency candidates must **not directly change fit** or gap calculations. Any competency effect must be mediated by a valid canonical competency claim/evidence…" | `RD-05` / `RD-06` | **Direct on fit**; the mediation rule for *competency effects* survives, and the gap exclusion survives | Rewrite to: technology affects fit **only** through the separate `T_c` term; it never mediates a competency claim | **CONFLICT** |
| `DOC-04` | `docs/design-freeze.md:269-272` | "`compute_career_fit()` is the sole source … **Do not change its formula or scoring rules as part of this design freeze.**" | `RD-05` (Formula B) | **Direct** — Formula B is a formula change | Requires an explicit researcher statement that the T1 freeze on the formula is superseded for the technology term only; the "sole source of truth" rule itself must be **preserved** (extend in place, never fork) | **CONFLICT** |
| `DOC-05` | `docs/PROJECT_STATE.md:1335-1339` | "Their contribution to the career-recommendation percentage is an **unresolved research decision**; the runner applies no weight or formula… Final scoring is therefore not fully aligned…" | `RD-05`/`RD-06`/`RD-08` (Formula B chosen; only `wT` value open) | **Stale, not wrong at the time.** Partially resolved: the *approach* is decided, the *value* is not | Update after implementation: approach decided; `wT` value pending; note that no formula is applied **yet** | **CONFLICT** (stale status) |
| `DOC-06` | `docs/PROJECT_STATE.md:1340-1341` | "OKB snapshot fingerprinting covers careers, skills, and career-skill relations only" | Source (`okb_repository.py:16-73`, `runner.py:212-237`) | **Factually wrong now** — 13 components including `technologies`, `tasks`, `provenance` | Correct the sentence; it is not a decision, it is an outdated description | **CONFLICT** |
| `DOC-07` | `backend/app/evaluation/runner.py:47-51` | `TECHNOLOGY_NOTE`: "…no weight or scoring formula is applied here." | `RD-05` implementation | **Becomes false on implementation**; emitted into **every** artifact | Replace with the applied formula + `wT` + catalog fingerprint, or remove | **CONFLICT** (after implementation) |
| `DOC-08` | `docs/evaluation/evaluation.md:142` (RISK-07 residual) | "The definition is frozen, so **no behaviour change is proposed**." | `RD-01`, `RD-03` | **Direct** — the decision *is* the behaviour change | Update the residual to point at the new evidence-acceptance gate; keep the risk itself (it stays true until implemented) | **CONFLICT** |
| `DOC-09` | `docs/audits/STAGE_3_3_1_EVIDENCE_AND_DESIGN_RECONCILIATION.md` (`E-14`, `F-17`) | Fingerprint covers careers/skills/career-skill relations only; technology not covered | `okb_repository.py:66-73`, `runner.py:212-237` | **Prior audit error**, corrected in §0.5 | Correct in the next report revision; do not propagate | **CONFLICT** (self-correction) |
| `DOC-10` | `docs/design-freeze.md:418-420` | "at most one accepted credit per stable **Activity ID**/canonical Skill ID pair" | `RD-01` (non-activity sources) | **Scope gap, not contradiction** — the rule names only Activity IDs | Generalize the dedup key to (source row, canonical skill) for every accepted source type | **CONFLICT** (incomplete rule) |
| `DOC-11` | `docs/MASTER_SPEC.md:525-550` | Conceptual score = weighted combination of four components (skill coverage, proficiency, evidence confidence, semantic similarity); "Do not hard-code unexplained weights" | `RD-05` adds a fifth component (technology) | **Minor** — the spec is conceptual and explicitly exemplary, but the list is not amended | Record technology as an additional component and cite the justification requirement of `RD-08` | **CONFLICT** (spec drift) |
| `DOC-12` | `docs/MASTER_SPEC.md:800-831` (`A–D` ablation) vs `runner.py:45` (`B0,B2,B3,F`) | Master spec proposes "LLM + Verification" with `KB = OFF`; the runner has no such configuration | Pre-existing mismatch, unrelated to this stage | **Pre-existing**, but blocks `EV-U2` route (b) cleanly naming a technology-off configuration | Reconcile in the evaluation documents, not here | **CONFLICT** (pre-existing) |

### 10.3 Clauses that are *satisfied*, not violated

These look like conflicts but are escape clauses the new decisions already meet. Stating this prevents an
unnecessary documentation rewrite.

| Location | Clause | Why it is satisfied | Label |
|---|---|---|---|
| `design-freeze.md:199-207` | "No non-activity evidence-processing pipeline is authorized **unless an explicit verification mechanism is separately approved**." | `RD-01` names the sources; `RD-02` specifies the candidate→PASS/REVISE/FAIL verification mechanism. The condition is met **in principle**; the concrete criteria remain `PROPOSED` (§3) and need approval before implementation | **CONFIRMED** |
| `design-freeze.md:435-436` | "T3 detail: finalize … source-span representation" | `RD-09` narrows this deferral without closing it (§8) | **CONFIRMED** |
| `design-freeze.md:421-423` | Global catalog, explicit aliases, NFKC/case-fold/whitespace, exact match, cross-ID collisions are validation errors, no fuzzy assignment | Identical to `RD-07`; §6.3 adds mechanics without loosening any constraint | **CONFIRMED** |
| `design-freeze.md:54-57` | "a technology mention alone is not competency evidence" | Preserved verbatim by `RD-06` | **CONFIRMED** |
| `design-freeze.md:113-120` | Technology claims and competency claims are distinct | Preserved | **CONFIRMED** |
| `design-freeze.md:174-178` | Claims without accepted evidence may be `matched_claimed_only`; technologies never converted into either category | Preserved by `RD-04`/`RD-06` | **CONFIRMED** |
| `design-freeze.md:278-281` | Accepted activity-derived evidence may support `matched_evidenced` even without an explicit Skills-section claim | Preserved; constrains `EA-U2` (an explicit claim must not become a precondition for acceptance) | **CONFIRMED** |
| `design-freeze.md:424-427` | OKB reproducibility snapshot = stable ID + SHA-256 of deterministically ordered exports + source hash + import metadata | Requires extension, not replacement, for the new catalog (`EV-09`) | **CONFIRMED** |
| `AGENTS.md` §4 | "`compute_career_fit()` is the single source of truth … Do not create a competing implementation" | `RD-05` requires **extending** this function; a parallel calculator would violate it | **CONFIRMED** |
| `AGENTS.md` §5 | Four skill-gap categories; no priority tiers; unmatched claims are not missing | Preserved by `RD-04`/`RD-06` | **CONFIRMED** |
| `AGENTS.md` §6.1 | Step 9 deterministic and authoritative; Step 10 explains but does not modify; Step 11 uses gap results | Unaffected by any decision in this stage | **CONFIRMED** |
| `MASTER_SPEC.md:154-172` | A claimed skill without evidence must not automatically be considered absent | Preserved: non-accepted evidence ⇒ `matched_claimed_only`, never `missing` | **CONFIRMED** |
| `METRICS_IMPLEMENTATION.md:117-121` | Reference statuses are exactly three; `unmatched_user_claims` measured separately | Consistent with `RD-04`; no metric change needed | **CONFIRMED** |

### 10.4 Documentation update order (PROPOSED, requires approval)

If the researcher approves the freeze, updates should happen in this order so no document briefly
describes a system that contradicts another:

1. `docs/design-freeze.md` — add a supersession note for `DOC-01`, `DOC-02`, `DOC-03`, `DOC-04`
   (the original text should be **retained as superseded history**, matching the existing convention at
   `:428-431`).
2. `docs/evaluation/evaluation.md` — update RISK-07's residual (`DOC-08`).
3. `docs/PROJECT_STATE.md` — correct `DOC-05`, `DOC-06`.
4. `backend/app/evaluation/runner.py` — `TECHNOLOGY_NOTE` (`DOC-07`) at implementation time, not before.
5. `docs/MASTER_SPEC.md` — do **not** rewrite the original proposal; add a pointer note only
   (`DOC-11`, `DOC-12`).
6. This report's §0.5 correction propagates to the Stage 3.3.1 report (`DOC-09`) only if that file is
   revised.

**`DOC-13` (PROPOSED):** the register above is the complete set found by inspection; documents not listed
were either not read in full or contain no conflicting clause. `docs/PROJECT_STATE.md` is 1,400+ lines
and was searched by pattern, not read exhaustively — a full-document pass is **NOT VERIFIED** here.

### 10.5 Section 10 finding ledger

| ID | Statement | Label |
|---|---|---|
| `DOC-14` | Twelve direct conflicts/deficiencies recorded (`DOC-01`…`DOC-12`) | **CONFIRMED** |
| `DOC-15` | Thirteen clauses confirmed compatible | **CONFIRMED** |
| `DOC-16` | No document was modified in this stage | **CONFIRMED** |
| `DOC-17` | Update order in §10.4 | **PROPOSED** |
| `DOC-18` | Completeness of the register | **NOT VERIFIED** (pattern-based search) |

---

## 11. Implementation Impact Map

### 11.1 Sequencing constraint (read this first)

**`IM-01` (CONFIRMED, critical):** the technology term and the verifier must change **in the same
change-set**. `VerificationAgent._verify_skill_gap` recomputes the whole gap from `profile.skills` and
`skills_by_career` and compares full `model_dump()` equality
(`verification_agent.py:321-340`). If `compute_career_fit()` gains a technology term and the verifier's
recomputation does not receive the same technology inputs, **every** run fails
`skill_gap.deterministic_result` and terminates as `VERIFICATION_FAILED`. There is no partial-rollout
option for the formula.

### 11.2 Impact map

| # | Area | File / symbol | Required change | Depends on | Blast radius | Label |
|---|---|---|---|---|---|---|
| 1 | Canonical catalog DDL | `backend/scripts/migrations/` (pattern: `2026_11_13_001_widen_okb_source_name.sql`) | New tables `technology_catalog`, `technology_alias`, `technology_record_map`, `career_technology_requirement` (§6.2) | Approval of `EA-U1`-independent catalog (§6) | New schema surface; no existing table altered | **NOT IMPLEMENTED** |
| 2 | Evidence acceptance DDL | same | Acceptance status + reason on `user_skill_evidence` **or** a new relation (§3.2 option A/B/C) | `EA-U1` | Alters or adds around a user data table | **NOT IMPLEMENTED** |
| 3 | Span lifecycle DDL | same | Retained-reference fields; removal/truncation of `description` (§8.4) | `SP-U1`, `SP-U2` | Touches stored user data; needs a data-migration decision for existing rows | **NOT IMPLEMENTED** |
| 4 | Catalog build | new script under `backend/scripts/` (pattern: `import_kb.py`) | Deterministically map 120 `technology_id` → 63 `tech_key` + aliases; idempotent; emit counts + hash | (1) | A wrong mapping silently changes every score | **NOT IMPLEMENTED** |
| 5 | Snapshot coverage | `okb_repository.py:16-73` `OKB_SNAPSHOT_COMPONENTS`; `runner.py:212-237` | Add catalog/alias/map components, or a separate catalog fingerprint in the manifest; version bump beyond `okb_snapshot/2.0` (`runner.py:224`) | (1) | Changes every recorded fingerprint → all prior artifacts become "old snapshot" | **NOT IMPLEMENTED** |
| 6 | Retrieval | `occupation_repository.py:54-61`; `retrieval_service.py:162-180` | Career-level technology set (§5.4) with canonicalisation + dedup; keep the occupation-level reader unchanged | (1),(4) | Two functions with similar names; must not conflate | **NOT IMPLEMENTED** |
| 7 | Fit formula | `career_fit_service.py:141-210`; `DEFAULT_WEIGHTS:39-45` | Add optional technology inputs; compute `T_c`, `N_T,c`; denominator `W_c + wT·N_T`; keep the function the **sole** calculator | (6), `wT` | Highest-risk change in the system; 4 dedicated test modules | **NOT IMPLEMENTED** |
| 8 | Weights config | `backend/config/scoring_weights.yaml:19-51` | Add one `technology_weight` key with a dated placeholder comment; do not change the five existing values | `RD-08` value | YAML and inline defaults must stay in sync | **UNRESOLVED** (value) |
| 9 | Recommendation agent | `career_recommendation_agent.py:122-197` | Fetch requirements per career, pass them, expose the new breakdown terms; ranking rule unchanged | (6),(7) | Ranking output changes for every profile | **NOT IMPLEMENTED** |
| 10 | Public schemas | `schemas/career_fit.py:13-21` (`ScoreBreakdownOut`) | Add `technology_*` fields; optional new `matched_technologies` | (7) | API contract; API tests construct `ScoreBreakdownOut` directly (`test_api_analysis.py:41`) | **NOT IMPLEMENTED** |
| 11 | Profile extraction | `profile_agent.py:44-57` (schema), `:87-95`, `:173-188` | Emit technology claims separately (`RD-06`); write `source_table`/`source_id` (`EA-05`); stop deriving acceptance | (2),(3) | Every CV path and the frozen-bundle path | **NOT IMPLEMENTED** |
| 12 | Evidence write path | `user_repository.py:250-268` | Remove the unconditional `evidence_status='linked'`; make status derived; add acceptance read/write helpers | (2) | This single line is the current over-credit source | **CONFLICT** |
| 13 | Profile read path | `user_service.py::get_user_full_profile` | Include user technology support in the profile object consumed by fit **and** verifier | (6),(12) | The verifier compares against the same object (`VR-08`) | **NOT IMPLEMENTED** |
| 14 | Skill gap | `skill_gap_service.py:55-59`, `:71-157` | **No change to classification.** Must be regression-tested for invariance under acceptance changes and under `wT` | (12) | If it changes at all, `RD-04`/`RD-06` are violated | **CONFIRMED** (must stay) |
| 15 | Skill-gap narrative | `skill_gap_agent.py` prompts/wording | Verify the wording for `matched_claimed_only` still matches stricter acceptance; no vocabulary addition | (12) | Prompt drift could re-introduce "verified" language | **NOT VERIFIED** (needs review at implementation) |
| 16 | Verifier | `verification_agent.py:297-346`, `:630-688` | Add `evidence.*` checks (§4.4, §8.5); pass technology inputs into the recomputation | (7),(13) | `IM-01`; also changes E4a fault surface | **NOT IMPLEMENTED** |
| 17 | Orchestration | `career_workflow.py:345-416` | Map `evidence.` findings to a revision target; add the gate node; dispose spans at terminal status (`:640-641`) | (16) | New terminal-path behaviours to test | **NOT IMPLEMENTED** |
| 18 | Analysis logging | `analysis_log_service.py:108-123`, `:256-290` | Log acceptance counts by source type and `wT`; keep the no-text rule | (12),(17) | Must not reintroduce span text into logs | **PROPOSED** |
| 19 | Evaluation artifacts | `runner.py:47-51`, `:212-241`; `configurations.py:15-26` | Replace `TECHNOLOGY_NOTE`; add catalog fingerprint; add a technology/evidence capability flag | (5),(7) | Artifact schema change | **NOT IMPLEMENTED** |
| 20 | Documentation | §10.4 list | Apply the approved documentation updates | all | — | **PROPOSED** |

### 11.3 Existing tests that will fail by design (must be extended, not deleted)

| Test module | Why it breaks | Correct handling |
|---|---|---|
| `backend/tests/test_scoring_weights_config.py:10-27` | Asserts `loaded == EXPECTED` with exactly five keys, and `load_scoring_weights() == DEFAULT_WEIGHTS` | Add `technology_weight` to `EXPECTED`, the YAML, and `DEFAULT_WEIGHTS` **together**; the exact-equality guard must be preserved, never loosened |
| `backend/tests/test_career_fit_independent_verification.py:31-67` | Independently recomputes `total_contribution / total_weight` | Extend the independent recomputation to Formula B; keeping an **independent** calculator is the entire point of this test |
| `backend/tests/test_artifact_contract.py:172-179` | Recomputes `fit_score` from documented weights with ±5e-5 tolerance | Include the technology terms and `wT` in the recomputation |
| `backend/tests/test_api_analysis.py:41-72` | Constructs `ScoreBreakdownOut` positionally/nominally | Update constructors; assert the new fields appear in the response |
| `backend/tests/test_profile_idempotency.py`, `test_profile_agent_smoke.py` | Persistence assertions assume `linked` after any evidence | Assert the **new** rule (only accepted evidence ⇒ `linked`) |
| `backend/tests/test_verification_agent_unit.py` | No `evidence.*` checks exist | Add cases for PASS/REVISE/FAIL evidence findings and for the recomputation-parity requirement |
| `backend/tests/test_okb_snapshot_unit.py` | Component list is asserted implicitly | Add the catalog component; assert fingerprint changes when a catalog row changes |
| `backend/tests/test_skill_gap_service_unit.py`, `test_skill_gap_agent_unit.py`, `test_skill_gap_privacy.py` | Should **not** break | If they do, `RD-06` separation is broken — treat as a defect, not a test update |
| `backend/tests/test_experiment_runner.py` | `TECHNOLOGY_NOTE` may be asserted | Update the expected note together with the artifact change |

**`IM-02` (CONFIRMED):** the test suite contains **no** test for technology scoring, evidence acceptance,
alias resolution, span retention, or catalog fingerprinting. Every one of those behaviours is currently
untested because the behaviour does not exist.

### 11.4 New tests required (PROPOSED)

| Test | Asserts |
|---|---|
| Formula B boundedness | `0 ≤ score ≤ 1` for random inputs including `T_c = 0`, `N_T = 0`, `wT = 0` |
| Monotonicity | Adding one supported technology never lowers the score; removing one never raises it |
| Dedup | A CV with `AWS` + `Amazon Web Services AWS` + 3 repeats scores as one; C03 uses 31, not 49 |
| Separation invariant | Skill-gap output identical for `wT = 0` and `wT = 0.1` on the same profile (`EV-02`) |
| Claimed-only floor | Rejected/REVISE evidence leaves the skill `matched_claimed_only`, never `missing` |
| Acceptance gate | `self-report` and LLM-invented descriptions can never produce `linked` |
| Source linkage | Every accepted evidence has a resolvable `source_table`+`source_id` owned by the user |
| Alias safety | `Git` ≠ `GitHub`, `SQL` ≠ `MySQL`, `R`/`Go` never match prose |
| Catalog completeness | All 120 `technology_id` map to exactly one `tech_key`; no alias collides across keys |
| Fingerprint | Catalog change ⇒ manifest fingerprint change (`EV-09`) |
| Span retention | After terminal status no full span text remains (`SP-19`) |
| Verifier parity | Passing technology inputs to the verifier reproduces the engine's score exactly (`IM-01`) |

### 11.5 What must not be touched

| Item | Reason |
|---|---|
| `skill_gap_service.classify_skill_gap()` categories or ordering | `AGENTS.md` §5, `RD-04` |
| `llm_client.py`, model, provider, credentials | `AGENTS.md` §6 |
| The five existing weight values | Not part of this decision; changing them would confound E8 |
| `career_fit_service` as the single calculator | `AGENTS.md` §4; `RD-05` extends it, never forks it |
| The OKB workbook and imported OKB tables | Read-only research artifact; the catalog is an overlay (§6.2) |
| `user_skill_evidence` historical rows without a migration decision | Existing user data; requires an explicit data-migration approval |

### 11.6 Section 11 finding ledger

| ID | Statement | Label |
|---|---|---|
| `IM-03` | Formula and verifier must ship together | **CONFIRMED** |
| `IM-04` | Impact map in §11.2 (20 areas) | **PROPOSED** |
| `IM-05` | Nine existing modules will need legitimate updates | **CONFIRMED** |
| `IM-06` | No test exists for the five new behaviours | **CONFIRMED** |
| `IM-07` | New test set in §11.4 | **PROPOSED** |
| `IM-08` | Six protected items in §11.5 | **CONFIRMED** |
| `IM-09` | Migration mechanics (no Alembic; raw SQL scripts exist) | **CONFIRMED** |
| `IM-10` | Exact migration content | **NOT VERIFIED** (to be designed in Stage 3.4) |

---

## 12. Unresolved Research Decisions

Every item below requires a **researcher** decision. None is decided by this report. Section-level IDs are
preserved so earlier sections stay traceable.

### 12.1 Consolidated register

| UR ID | Section ID | Question | Blocks | Severity |
|---|---|---|---|---|
| `UR-01` | `WT-U1` (`RD-08`) | What is the numerical value of `wT`, and on what methodological basis? | Any formula implementation; E8 | **Critical** |
| `UR-02` | `EA-U1` | How is candidate-vs-accepted evidence stored? | Acceptance gate, span retention, verifier | **Critical** |
| `UR-03` | `EA-U2` | Must a skill be explicitly claimed before its evidence can be accepted? | Acceptance gate design; could silently add a restriction | High |
| `UR-04` | `EA-U3` | Is "other relevant sources" a closed enum or an approved open allowlist? | Evidence source boundary; E1 attribution | Medium |
| `UR-05` | `EA-U4` | Does a certification's or degree's mere existence evidence a skill? | Certification/education criteria | High |
| `UR-06` | `EA-U5` | Is certification expiry evaluated? | Certification criteria | Low |
| `UR-07` | `VR-U1` | May an LLM verdict alone grant PASS? | Verifier design; E5a stability | **Critical** |
| `UR-08` | `VR-U2` | Does evidence revision share the existing cap (`max_revisions`, default 2)? | Orchestration; termination | High |
| `UR-09` | `SP-U1` | Which traceability fields are "minimal"? | Schema; auditability claim | High |
| `UR-10` | `SP-U2` | When exactly are spans deleted, and is there a retention window? | Schema; privacy claim; re-verification | **Critical** |
| `UR-11` | `SP-20` | May the evaluation corpus retain bundle spans separately from the product DB? | Corpus design; reproducibility vs privacy | Medium |
| `UR-12` | `TS-U1` | What validates a technology mention (reuse the evidence gate vs its own rules)? | Technology scoring; `TS-U1` | High |
| `UR-13` | `TS-U2` | Are user technology supports persisted or derived per request? | Storage; retention surface | Medium |
| `UR-14` | `CT-U1` | May a **category** string (`Firewall software`, `NoSQL`) be a scoring requirement? | Catalog content; fairness | Medium |
| `UR-15` | `CT-U2` | Who approves alias merges, and is that approval recorded? | Catalog curation as a research artifact | Medium |
| `UR-16` | `EV-U2` | Is a technology-off ablation permitted? | Experiment design | High |
| `UR-17` | `EV-U2(a)` | May the E8 grid include `wT = 0`? | Ablation without a new configuration | High |
| `UR-18` | `TS-02`/`UR-18` | Is a career's technology set "complete" when only 7 of 22 occupations carry technology rows? | Construct validity; cross-career fairness | **Critical** |
| `UR-19` | new | Is the catalog stored in the database or as a versioned file? | Fingerprint, approval workflow, migration | Medium |

### 12.2 `UR-01` — the value of `wT`

| Option | Consequence (from §5.7, §7.3) | Notes |
|---|---|---|
| `< 0.05` | Max technology effect across careers < ~3.5 points; C07 share 17.6% | Risk: the technology contribution may be judged non-substantive |
| `0.05` | Share 3.5%–17.6%; one tech = 5% of a CORE/high skill | Most conservative "together with competency" reading |
| `0.10` | Share 6.8%–29.9%; no-tech ceiling 70.1% (C07) to 93.2% (C05) | Largest asymmetry still clearly secondary |
| `0.20` | Share 12.8%–46.0%; C07 near parity | Harder to defend as "together with" |
| `0.50` | Share 26.8%–68.0%; one tech = one SUPPORTING/high skill | Stress-test value, not a candidate default |

Required alongside the number: the **semantic ratio** ("one supported technology ≈ X% of one core
competency") and the elicitation/documentary basis (`RD-08`). No value is proposed here.

### 12.3 `UR-02` — evidence storage

| Option | Consequence |
|---|---|
| A: add `acceptance_status`/reason to `user_skill_evidence` | Smallest change; existing rows need a backfill decision (they are currently all implicitly "accepted"); rejected candidates must still be persisted to be auditable |
| B: separate `evidence_candidate` table + accepted copy | Clean audit; two-table drift risk; the accepted copy is the one that must survive span deletion |
| C: immutable candidate log + `accepted_evidence` relation | Strongest auditability; every read path needs a join; largest implementation effort |

Coupled to `UR-10`: under any option that deletes the span, acceptance must live in a place that does not
depend on the span text.

### 12.4 `UR-03` — explicit claim as a precondition

| Option | Consequence |
|---|---|
| **No** (recommended reading of existing approvals) | Matches `design-freeze.md:278-281` (accepted evidence may support `matched_evidenced` without a Skills-section claim). Consequence: a CV describing "built a Flask API" can evidence a web-framework skill even without a skills list — which is the point of `RD-01` |
| **Yes** | Would require an explicit claim in a skills section. Consequence: contradicts the approved clause above and silently narrows `RD-01`; evidence found only in experience text could never reach `matched_evidenced` |

This report treats "Yes" as a **new restriction** that the researcher has not approved; it must not be
introduced by an implementer.

### 12.5 `UR-07` — LLM authority for PASS

| Option | Consequence |
|---|---|
| Deterministic gate is mandatory; LLM may only propose | `RD-03` intent preserved; LLM false positives cannot create `matched_evidenced`; E5a stability improves; some genuinely valid evidence may be rejected |
| LLM verdict authoritative once structural checks pass | Simpler; but an LLM hallucination becomes accepted evidence — in tension with `RD-03` |

### 12.6 `UR-10` — span deletion timing

Options A (end of first verification pass), B (end of run), C (retention window) are set out in §8.3 with
their consequences. The decisive trade-off: **A** is cheapest but makes re-verification impossible; **B**
supports the revision loop and keeps retention bounded by one request; **C** supports audit but requires a
deletion job that does not exist today. Instruction 2.3 forbids inventing a period, so no window length is
proposed.

### 12.7 `UR-18` — technology coverage is a knowledge-base property, not an implementation detail

Only **7 of 22** occupations carry `TECHNOLOGY` rows (`TS-02`), so 5 careers inherit technology
requirements from a single occupation and 2 careers inherit from two. Consequences of accepting the data
as-is:

* `N_T` measures *catalog size*, not *how much technology matters* for a career (`WT-01`);
* careers whose occupations lack technology rows receive a smaller technology denominator and are
  structurally advantaged for low-technology candidates;
* the thesis cannot claim that `N_T` reflects occupational technology importance.

Alternatives: (i) accept as-is and disclose as a construct-validity limitation (bounded by E9); (ii) extend
OKB technology coverage — a research-data task, not an implementation task; (iii) report technology
sub-scores only for covered careers. The researcher must choose; this report does not.

### 12.8 `UR-19` — catalog as database table or versioned file

| Option | Consequence |
|---|---|
| DB table (with `technology_record_map`) | Queryable joins, FK enforcement, consistent with the rest of the schema; requires a migration and a seed script; approval history lives outside version control unless mirrored |
| Versioned file (e.g. YAML/JSON loaded at startup) | Diffable and reviewable in version control, easy to fingerprint, easy to approve; no FK integrity; must be embedded into the manifest explicitly |

### 12.9 What is *not* unresolved

For clarity, the following are **decided** and must not be re-opened by an implementer: Formula B as the
approach (`RD-05`); binary, once-per-entity, no-proficiency, no-`frequency_pct` technology matching
(`RD-06`); exactly four skill-gap categories (`RD-04`); evidence candidates are not accepted evidence
(`RD-02`); self-report never auto-accepted (`RD-03`); technology never affects skill-gap (`RD-06`);
`compute_career_fit()` remains the only fit calculator (`AGENTS.md` §4); spans are not retained
permanently (`RD-09`).

### 12.10 Section 12 finding ledger

| ID | Statement | Label |
|---|---|---|
| `UR-20` | Nineteen open decisions registered | **UNRESOLVED** |
| `UR-21` | Five are critical: `UR-01`, `UR-02`, `UR-07`, `UR-10`, `UR-18` | **UNRESOLVED** |
| `UR-22` | Decided items in §12.9 | **CONFIRMED** |
| `UR-23` | `UR-03` "yes" would be an unapproved restriction | **CONFLICT** |

---

## 13. Recommended Decisions for Researcher Approval

Each recommendation is **PROPOSED**. None has been applied. For each, the basis is an existing approved
decision or inspected source — not a new research claim.

### 13.1 Recommendations

| ID | Resolves | Recommendation | Basis | If not approved |
|---|---|---|---|---|
| `REC-01` | `UR-02` | Adopt **option C**: keep `user_skill_evidence` immutable as the candidate log, add an explicit acceptance relation keyed by `evidence_id` | `design-freeze.md:61-63` already requires extracted records to remain immutable; option A would mutate them | Acceptance cannot be audited without mutating existing rows → conflicts with an approved clause |
| `REC-02` | `UR-07` | The deterministic gate is **mandatory**; an LLM may only propose | `RD-03` forbids automatic acceptance from LLM-generated descriptions; `design-freeze.md:416-417` forbids new numeric thresholds without approval | An LLM hallucination could set `matched_evidenced` |
| `REC-03` | `UR-08` | Evidence revisions **share** the existing cap (`max_revisions`, default 2, configurable) | `VR-06` (existing behaviour); adding a second budget invents a termination rule the instruction forbids | Early `REVISION_LIMIT_REACHED` on evidence-heavy CVs must be disclosed as a limitation |
| `REC-04` | `UR-03` | Accept that accepted evidence may support `matched_evidenced` **without** an explicit skills-section claim | `design-freeze.md:278-281` (approved) | Adding the precondition narrows `RD-01` and contradicts an approved clause |
| `REC-05` | `UR-04` | Keep the source list **closed** to the five existing families (`work_experience`, `project`, `education`, `certification`, `internship`/`portfolio`/`github`/`other`) plus an approved-allowlist mechanism for additions | Reuses the existing enum (`profile_agent.py:47-49`); no new vocabulary invented | An open list makes the acceptance surface unbounded and untestable |
| `REC-06` | `UR-05` | A certification or degree evidences only skills its **scope text names or clearly entails**; existence alone is never sufficient | `RD-03`, `RD-02` | Over-credit returns through the certificate path |
| `REC-07` | `UR-06` | Do **not** evaluate certification expiry | Not required by `RD-01`; introducing it would be an unapproved rule | Expired certifications could be credited; disclose as a limitation |
| `REC-08` | `UR-10` | Delete spans at the **end of the run** (option B), including on failure/limit-reached termination | Supports the revision loop; keeps retention bounded by one request; no invented period | Option A breaks re-verification; option C needs a deletion job that does not exist |
| `REC-09` | `UR-09` | Retain `{evidence_id, user_skill_id, evidence_type, source_table, source_id, acceptance_status, reason_code, verified_at, rule_set_version, span_sha256}`, and **truncate or null** `description` | `RD-09` "minimal traceability references"; `REPRODUCIBILITY_SPEC.md:23-34` | Without a hash the thesis cannot demonstrate *which* text was checked |
| `REC-10` | `UR-12`, `UR-13` | Technology support is validated by the **same accepted-evidence gate**, and the accepted `tech_key` is stored on the acceptance record; no separate technology pipeline, no mention text retained | `RD-06` separation of outputs; avoids a second retention surface | A second pipeline duplicates verification machinery and doubles the audit surface |
| `REC-11` | `UR-14` | Category strings remain **requirements** with `status='category'`; no partial credit | Binary rule in `RD-06` forbids partial; removing them would alter the OKB by interpretation | Careers would silently lose requirements |
| `REC-12` | `UR-15`, `UR-19` | Catalog + aliases live in DB tables seeded from a **version-controlled, researcher-approved** file; every alias carries a rationale | `design-freeze.md:185-193` requires an explicit alias list and recorded provenance; `:424-427` requires fingerprinting | Alias curation becomes an unreviewed artifact |
| `REC-13` | `UR-16`, `UR-17` | Permit `wT = 0` inside the **E8** grid as the technology-off ablation; add no new configuration | Frozen matrix (`EV-01`); `wT = 0` is mathematically exact exclusion (§5.6) | A new configuration changes the approved design and every results table |
| `REC-14` | `UR-18` | Accept current technology coverage, disclose it as a construct-validity limitation, and bound it by E9 | Only 7 of 22 occupations carry technology rows (`TS-02`); extending the OKB is a separate data task | Claiming `N_T` reflects occupational importance would be unsupported |
| `REC-15` | `UR-01` | Approve the **selection procedure** in §7.5 now; do not approve a number until the elicitation/documentary basis exists | `RD-08` requires methodological justification before experiments | Implementation of the formula remains blocked |
| `REC-16` | `DOC-01`–`DOC-04` | Explicitly supersede the T1 formula freeze **for the technology term only**, preserving "single source of truth" | `RD-05`; `AGENTS.md` §4 | Implementing Formula B would violate the current freeze document |
| `REC-17` | §10.4 | Apply documentation updates in the stated order, keeping superseded text as recorded history | `design-freeze.md:428-431` convention | Documents would contradict each other during implementation |

### 13.2 What approval of `REC-01`…`REC-17` would unblock

| Blocked item | Unblocked by | Remaining dependency |
|---|---|---|
| Catalog + alias schema and seed | `REC-12`, `REC-11` | None |
| Catalog fingerprint in the manifest | `REC-12` | None |
| Evidence gate (deterministic part) | `REC-01`, `REC-02`, `REC-05`, `REC-06` | `UR-09`/`UR-10` for the retained fields |
| Span lifecycle implementation | `REC-08`, `REC-09` | Migration decision for existing rows |
| Formula B implementation | `REC-16` | **`UR-01` (the value) — still blocking** |
| Technology-off ablation | `REC-13` | E8 protocol amendment |
| Documentation corrections | `REC-17` | None |

### 13.3 What approval would **not** authorise

Approving the recommendations does not authorise: choosing `wT` without the elicitation; adding a fifth
skill-gap category; changing the five existing weights; changing the LLM provider; editing the OKB
workbook; or any change to `compute_career_fit()` that forks it from the single calculator.

### 13.4 Section 13 finding ledger

| ID | Statement | Label |
|---|---|---|
| `RC-01` | Seventeen recommendations recorded | **PROPOSED** |
| `RC-02` | `REC-01` is grounded in the existing immutability clause | **CONFIRMED** |
| `RC-03` | Formula implementation stays blocked after all recommendations | **CONFIRMED** |
| `RC-04` | No recommendation alters a frozen research decision | **CONFIRMED** |

---

## 14. Stage 3.4 Readiness Assessment

### 14.1 Verdict

> ## READY WITH CONDITIONS

Stage 3.4 can start **only after** the five blockers in §14.2 are resolved by the researcher. Of those,
one (`B1`, the value of `wT`) is a research parameter that cannot be supplied by an implementer, and one
(`B4`, span retention) has schema consequences that must be settled before any migration is written.

Without those approvals the system is **NOT READY** for formula or acceptance implementation, because an
implementer would have to invent research content — which `instruction.md` §2.2 and `AGENTS.md` explicitly
forbid.

### 14.2 Blockers

| ID | Blocker | Owner | Unblocks | Consequence of proceeding without it |
|---|---|---|---|---|
| `B1` | `wT` value **and** its methodological justification (`UR-01`, `REC-15`) | Researcher | Formula B (§11.2 row 7), E8 | Any number is an invented research parameter; `RD-08` is violated |
| `B2` | Approval of the acceptance criteria per source **and** the PASS authority (`UR-02`, `UR-07`, `REC-01`, `REC-02`) | Researcher | Evidence gate, verifier checks, span lifecycle | An LLM verdict could silently become accepted evidence (`RD-03` violation) |
| `B3` | Approval of the storage design and of the T1 formula-freeze supersession (`UR-02`, `DOC-04`, `REC-01`, `REC-16`) | Researcher | Migrations, `compute_career_fit()` change | Implementing Formula B would contradict `design-freeze.md:269-272` |
| `B4` | Approval of retained-reference fields and deletion timing (`UR-09`, `UR-10`, `REC-08`, `REC-09`) | Researcher | Schema for spans, migration of existing rows | Full CV spans remain permanently stored, contradicting `RD-09` |
| `B5` | Approval of the technology-off ablation route (`UR-16`, `UR-17`, `REC-13`) | Researcher | E8 design, ablation claim | The thesis cannot claim a technology ablation inside the frozen design |

`B1`–`B4` are the four conditions named in §1.1. `B5` affects claims, not the implementation itself, so it
is listed separately.

### 14.3 Readiness by capability

| Capability | Status | Why |
|---|---|---|
| Canonical catalog + alias design | **READY** (design complete) | §6 specifies entities, normalization, alias policy, dedup, and tests; approval of `REC-12` is procedural |
| Technology derivation `N_T,c` | **READY** (design complete) | §5.4 algorithm is deterministic and verified against the workbook |
| Catalog fingerprint | **READY** (design complete) | `EV-09` states exactly what must be added |
| Evidence acceptance gate (deterministic part) | **READY WITH CONDITIONS** | Criteria proposed (§3), but `B2` approval and `REC-01` storage choice are required |
| Evidence acceptance gate (semantic part) | **NOT READY** | Depends on `UR-07` (LLM authority) |
| Span lifecycle | **NOT READY** | `B4`; also blocked on `UR-02` per §8.3 |
| Formula B implementation | **NOT READY** | `B1` + `B3` |
| Verifier `evidence.*` checks | **READY WITH CONDITIONS** | Design complete in §4.4/§8.5; needs `B2` |
| Revision routing for `evidence.*` | **READY WITH CONDITIONS** | `VR-03`/`VR-04` identify the exact code seam (`career_workflow.py:345-376`); needs `REC-03` |
| Ablation / E8 amendment | **NOT READY** | `B5`; also no corpus exists (`PROJECT_STATE.md:1333-1334`) |
| Documentation corrections | **READY** | §10 register is complete enough to execute after approval |

### 14.4 Entry criteria for Stage 3.4

Stage 3.4 must not start until **all** of the following are recorded:

- [ ] `B1` — `wT` frozen with a written justification (not tuned on results).
- [ ] `B2` — acceptance criteria approved per source type, and the PASS authority decided.
- [ ] `B3` — storage design chosen; T1 formula-freeze supersession explicitly recorded.
- [ ] `B4` — retained fields and deletion timing chosen; treatment of existing `user_skill_evidence` rows decided.
- [ ] `B5` — ablation route decided (needed before any E8 amendment, not before coding).
- [ ] `REC-01`…`REC-17` accepted, rejected, or amended explicitly — no silent adoption.
- [ ] A single writer confirms one stage at a time, per `AGENTS.md` §2.

### 14.5 Suggested Stage 3.4 order once approved (not implemented here)

1. **Catalog and fingerprint** — DDL, seed, snapshot component, tests. *No dependency on `wT`.*
2. **Retrieval derivation** — career-level technology set with canonicalisation and dedup, plus the
   invariance test (`EV-02`).
3. **Formula B and verifier, in one change-set** — `IM-01` forbids splitting these.
4. **Evidence gate** — deterministic checks, acceptance storage, derived `evidence_status`.
5. **Span lifecycle** — retained-reference write, truncation at terminal status, retention test.
6. **Orchestration** — `evidence.` revision target and terminal-path tests.
7. **Artifacts and telemetry** — replace `TECHNOLOGY_NOTE`, add catalog fingerprint, log acceptance
   statistics.
8. **Documentation** — §10.4 order.

Steps 1–2 are the only ones that could start before `B1` is resolved; everything from step 3 onward is
blocked by it.

### 14.6 Exit criteria for Stage 3.4 (definition of done)

| Criterion | Evidence |
|---|---|
| Catalog complete over all 120 records, all aliases validated | Test output, counts |
| `T_c`/`N_T` dedup proven (C03 = 31, C07 = 38, not 49/44) | Test output |
| Formula bounded and monotone; `wT = 0` reproduces the pre-change score exactly | Test output |
| Skill-gap output invariant to `wT` (§9.2 `EV-02`) | Test output |
| Rejected/REVISE evidence never yields `matched_evidenced` | Test output |
| No full span text survives terminal status | Test output |
| Verifier recomputation parity (`IM-01`) | Test output |
| Existing regression suites pass, with the nine modules from §11.3 **extended, not weakened** | Test output |
| No new skill-gap category, priority, or proficiency gap exists | Code review |
| `compute_career_fit()` remains the only calculator | Code review |

### 14.7 Residual risks that approval does not remove

| Risk | Effect | Mitigation available |
|---|---|---|
| Technology coverage is 7 of 22 occupations (`UR-18`) | `N_T` reflects catalog size, not occupational importance | Disclose; bound with E9; OKB extension is a separate data task |
| A single `wT` is non-neutral across careers (`WT-02`) | Identical candidates score differently by career | Disclose the per-career share table (§5.7) in every score report |
| No annotation corpus exists (`PROJECT_STATE.md:1333-1334`) | No effectiveness claim is possible yet | Annotation is a separate stage |
| No expert validation (`evaluation.md:138`) | Occupational validity unassessed | State the limitation; never fabricate validation |
| C1 confounded by the technology term (`EV-18`) | F-vs-B0 cannot isolate technology | Attribute C1 correctly in the thesis text |
| LLM extraction behaviour is unobserved here (`EA-09`, `VR-10`) | Real CV evidence types may differ from the schema | Observe during Stage 3.4 smoke testing, not by assumption |

### 14.8 Compliance statement for this stage

| Requirement | Status |
|---|---|
| No application source code modified | **Complied** |
| No tests modified or added | **Complied** |
| No schema, migration, or database write | **Complied** |
| No importer, rebuild, or synchronization run | **Complied** |
| No live LLM call and no formal experiment | **Complied** |
| No OKB workbook change | **Complied** — this stage wrote nothing to it; the workbook was already `M` before this stage, and the `TECHNOLOGY` sheet was re-verified identical to HEAD |
| No existing design or research document modified | **Complied** |
| Exactly one new report created | **Complied** — `docs/audits/STAGE_3_3_2_RESEARCH_DECISION_FREEZE.md` |
| Existing user changes preserved | **Complied** — working tree left as found; nothing staged, committed, stashed, or reverted |
| No invented research decision, `wT`, criterion, cap, or retention period | **Complied** — all such items are `UNRESOLVED` with alternatives and consequences |
| Tests executed | **None** — no test was run in this stage, so no test result is claimed |
| Database opened | **No** — runtime parity with the workbook is `NOT VERIFIED` |

### 14.9 Stage status

**Stage 3.3.2 deliverable complete. Stopping here.**

Stage 3.4 has **not** been started, no code has been written, and no decision in §13 has been applied.
The next action belongs to the researcher: resolve `B1`–`B5` (or instruct a different set of decisions),
then explicitly authorise Stage 3.4 to begin.
