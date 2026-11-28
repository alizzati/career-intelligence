# Stage 3.3.1 - Evidence Integrity and Design-Freeze Reconciliation

**Status:** READ-ONLY INVESTIGATION COMPLETE. NO SOURCE, TEST, DATABASE, OR OKB CHANGE WAS MADE.
**Date:** 2026-11-13
**Author role:** implementation auditor (read-only)
**Stage instruction:** `instruction.md` - Stage 3.3.1
**Preceding audit:** `docs/audits/STAGE_3_3_E2E_AUDIT.md`

---

## 0. Scope, method, and evidence basis

### 0.1 Question this report answers

Before Stage 3.4 can start, three things must be settled or explicitly parked:

1. What the system *actually* does with CV-derived skill evidence today, end to end.
2. Whether that behavior is permitted by the researcher's approved decisions.
3. What a binary technology contribution to career fit would require, and which parts of it
   are still undecided and therefore must not be invented.

### 0.2 Method

* Static source inspection of the working tree (no execution of application code paths).
* Read-only workbook inspection with `openpyxl` (`read_only=True`, `data_only=True`).
* Read-only Git inspection (`git show HEAD:<path>`, `git diff`) for documents deleted in the
  working tree but present at HEAD.
* No database connection was opened. No migration, import, or sync was run.
* No LLM call was made. No test was executed. No formal experiment was run.

Any statement that a behavior "is" a certain way is therefore a **source-code reading**, not an
observed runtime result. Runtime parity with the deployed database is explicitly **NOT VERIFIED**
(section 10.2).

### 0.3 Working-tree basis (important)

| Item | Value |
|---|---|
| Branch HEAD | `49afc0c` ("move to another place") |
| Working tree | **dirty**: uncommitted Stage 3.2.8 changes (23 modified paths, of which 18 are backend code/tests; 15 deleted docs; 19 untracked paths) |
| OKB workbook inspected | `data/occupational_knowledge_base_verified_v1_0.xlsx`, working-tree copy, 81,277 bytes, SHA-256 `612b5580440a11b2004cca509fdcc408f95fa7ecd1bd27423ed5c425c0ac2900` |
| OKB workbook at HEAD | 81,400 bytes, SHA-256 `ee069ebb79514c4b1576928e08104f7a9a9e3ed4c3bb62831029b44adb6ce2cf` |
| TECHNOLOGY sheet parity | **identical** between HEAD and working tree (120 rows, 120 IDs, 63 names) |
| Sheets that differ uncommitted | `OCCUPATION` (5 changed rows), `COMPETENCY_UNIT` (37), `STATUS_AUDIT` (1), `TASK` (1) |

Two consequences for this report:

* Technology findings in section 5 are **stable across HEAD and the working tree**, because the
  `TECHNOLOGY` sheet did not change.
* `docs/PROJECT_STATE.md` contains **no record of Stage 3.2.8 or Stage 3.3.1**. The documented
  project state is therefore **stale relative to the code this report audits**. This is itself a
  documentation finding (DOC-17).

### 0.4 Finding labels (fixed vocabulary, per instruction section 6)

| Label | Meaning |
|---|---|
| **CONFIRMED** | Supported by source code or an existing explicit decision. |
| **CONFLICT** | Implementation or documentation contradicts an established decision. |
| **UNRESOLVED** | Requires a researcher decision. |
| **NOT IMPLEMENTED** | Required behavior does not exist. |
| **NOT VERIFIED** | Insufficient evidence to establish behavior (e.g., needs a DB or a runtime run). |

### 0.5 Naming convention for findings

* `E-nn` - executive-summary findings (section 1).
* `L-nn` - lifecycle trace gaps (section 2).
* `M-nn` - matrix observations (section 3).
* `F-nn` - exact source-code findings (section 4).
* `T-nn` - technology-scoring findings (section 5).
* `DOC-nn` - documentation conflicts (section 6).
* `DR-nn` - decisions required from the researcher (section 7).
* `P-nn` - proposed changes, not implemented (section 8).
* `TC-nn` - proposed tests (section 9).

---

## 1. Executive summary

### 1.1 Headline

The deterministic core is in good shape: `compute_career_fit()` is a single, pure, unit-testable
calculator; the four skill-gap categories are implemented exactly; the ranking is deterministic;
and the Verification Agent never mutates the outputs it judges.

The **evidence-admission layer is not in good shape**. The system currently treats *any* persisted
evidence row as verified evidence, because evidence acceptance is not a decision anywhere in the
code - it is an unconditional `UPDATE` statement. In parallel, the stage instruction now asks for a
technology contribution that the approved design freeze forbids and the calculator cannot accept.

Both are **blocking for Stage 3.4**, and neither can be fixed by choosing a default in code: one
needs a small but explicit evidence-state contract, and the other needs the researcher's
aggregation decision.

### 1.2 Findings

| # | Finding | Label |
|---|---|---|
| E-01 | `user_repository.add_skill_evidence()` sets `user_skills.evidence_status='linked'` for every evidence row, regardless of `evidence_type`, source, or any verification result. | **CONFLICT** |
| E-02 | Nothing in the profile path checks extracted facts or evidence descriptions against the source CV text. The extraction prompt *requests* fidelity; no code *verifies* it. | **NOT IMPLEMENTED** |
| E-03 | `ProfileAgent.run_from_bundle()` - the path used by the B3/F evaluation configuration - synthesizes `evidence_type="other"` rows from CV spans and therefore marks those claims `linked` on persistence. The experimental pipeline is affected by the same admission defect as production. | **CONFLICT** |
| E-04 | `user_skills.evidence_status` carries only `'none'` and `'linked'`. Claimed, verified, rejected, and unresolved evidence are indistinguishable downstream, so no later component can honor PASS/REVISE/FAIL. | **NOT IMPLEMENTED** |
| E-05 | The database has **no CHECK constraint** on `evidence_status` (only `DEFAULT 'none'`), and `user_skill_evidence` has no acceptance/verification column. The schema cannot store an acceptance outcome today. | **NOT IMPLEMENTED** |
| E-06 | `compute_career_fit(required_skills, user_skills, weights)` has **no technology parameter and no technology term**. Technology cannot affect fit through the frozen calculator. | **CONFIRMED** |
| E-07 | The stage instruction says technology is *intended* to contribute to the career-fit percentage; `docs/design-freeze.md` says a technology signal "must not itself affect career-fit or skill-gap" and that technology recognition produces no "career-fit contribution". These are incompatible. | **CONFLICT** |
| E-08 | "Each unique technology entity at most once" cannot be executed on the current data, because no canonical technology entity exists: 120 rows, 120 IDs, but only 63 names; 30 names map to 2-7 IDs; technology rows are occupation-scoped with no career foreign key. | **UNRESOLVED** |
| E-09 | There is no `TechnologyClaim`, no technology normalizer, no global technology catalog table, and no alias table. `master_checklist_pra_ablation.md` already records "no global technology catalog or alias mechanism (T5 blocker)". | **NOT IMPLEMENTED** |
| E-10 | The Verification Agent's evidence checks are KB-only (`evidence.occupational_context`, `evidence.provenance_references`). No check compares a user's evidence to the CV, and no check validates evidence acceptance. | **NOT IMPLEMENTED** |
| E-11 | The evaluation baseline (`backend/app/evaluation/baseline_inference.py`) enforces exact evidence-span containment and category/evidence consistency, while the production profile path enforces neither. Production and evaluation therefore apply **different** evidence semantics. | **CONFLICT** |
| E-12 | The "self-report counts as linked" behavior is not incidental: it is asserted by `test_profile_agent_smoke.py` (`assert typo_skill.evidence_status == "linked"  # has a self-report evidence row`) and accepted as frozen in `docs/evaluation/evaluation.md` RISK-07. Aligning code with the current decision therefore also requires updating an established test expectation. | **CONFLICT** |
| E-13 | Activity-derived skill candidate generation does not exist. Experience/Projects text never produces skill candidates, so the approved PASS-gated activity pipeline has no implementation to gate. | **NOT IMPLEMENTED** |
| E-14 | Technology rows are not covered by the OKB snapshot fingerprint (which covers careers, skills, and career-skill relations only). If technology enters scoring, run reproducibility silently stops covering a scoring input. | **NOT IMPLEMENTED** |
| E-15 | `technologies.frequency_pct` is occupation-market frequency from employer postings, not user mention frequency, and the workbook's own `evidence_note` says it is "not a universal mandatory requirement". It must never be used as a score or multiplier. | **CONFIRMED** |

### 1.3 Verdict

**Stage 3.4 is not ready to start.** Two decisions (evidence acceptance contract, technology
aggregation) and two implementation prerequisites (evidence state representation, technology
catalog/identity) are outstanding. Details and the minimum viable path are in sections 7-10.

---

## 2. Evidence lifecycle - structured trace

### 2.1 Actual call chain (verified by source reading)

```
API/CV route (frontend -> backend)
  |
  |  redacted CV text / frozen profile bundle
  v
CareerWorkflow._profile_analysis                  backend/app/workflows/career_workflow.py:214
  |-- raw text  -> ProfileAgent.run              backend/app/agents/profile_agent.py:87
  |-- bundle    -> ProfileAgent.run_from_bundle  backend/app/agents/profile_agent.py:98
  |-- no input  -> user_service.get_user_full_profile (no re-extraction)   :238
  v
ProfileAgent.persist_extracted                    backend/app/agents/profile_agent.py:120
  |-- redact_structured_value                     :122
  |-- normalize_skill (deterministic-first)       backend/app/agents/skill_normalizer.py:51
  |-- user_service.add_user_skill   -> evidence_status='none'   user_repository.py:211
  |-- user_service.add_skill_evidence -> evidence_status='linked'  user_repository.py:250
  v
PostgreSQL: user_skills, user_skill_evidence       (no acceptance column; no CHECK constraint)
  v
user_service.get_user_full_profile                (attaches evidence rows to each skill)
  v
CareerRecommendationAgent.run                     backend/app/agents/career_recommendation_agent.py:151
  |-- UserSkillInput(skill_id, evidence_status, proficiency)   :132-135
  |-- RequiredSkillInput(skill_id, evidence_class, kb_confidence)  :144-148
  v
compute_career_fit(required, user, weights)       backend/app/services/career_fit_service.py:141
  v
skill_gap_service.classify_skill_gap              backend/app/services/skill_gap_service.py:71
  |-- matched-linked        -> matched_evidenced
  |-- matched-claimed-only  -> matched_claimed_only
  |-- missing               -> missing
  |-- skill_id IS NULL      -> unmatched_user_claims
  v
SkillGapAgent / LearningRoadmapAgent (consume only)
  v
VerificationAgent.run                             backend/app/agents/verification_agent.py:613
  checks: recommendation.*, skill_gap.*, roadmap.*, semantic.occupational_claims,
          evidence.occupational_context, evidence.provenance_references
```

### 2.2 Step-by-step trace

Each row reports: input -> output, the exact code location, the acceptance rule actually applied,
determinism, CV traceability, and whether the next component can distinguish claimed / verified /
rejected / unresolved.

| # | Step | Input -> Output | Location | Actual rule | Deterministic? | CV trace retained? | Next component can distinguish claim / verified / rejected / unresolved? |
|---|---|---|---|---|---|---|---|
| 1 | CV text intake + PII redaction | raw CV text -> redacted text | `pii_redaction_service.redact_pii`, called at `profile_agent.py:88` | Redaction only; no extraction checks | Yes | Partial - raw text is redacted before the LLM and not persisted by the extractor path | N/A |
| 2 | LLM extraction | redacted text + skill catalog -> JSON facts | `profile_agent.py:90-95`, prompt `:33-60` | Prompt says "do not invent"; **no output/source check** | **No** (LLM) | **No** - descriptions are free text; no span offsets, no character ranges, no claim-to-source link | **No** |
| 3 | Skill normalization | claimed string -> `skill_id` or `None` + method | `skill_normalizer.py:51-95` | exact -> alias/case-normalized -> fuzzy >= 0.88 -> LLM ID if present in catalog; else `None` | Yes (fuzzy threshold is deterministic) | Yes for the claim string; the LLM-suggested ID is accepted if it exists in the catalog | Partially - `NormalizationResult.method` records *how*, but the method is not persisted |
| 4 | Activity-derived candidates | Experience/Projects -> canonical skill candidates | **does not exist** | none | N/A | N/A | **No** |
| 5 | Candidate verification PASS/REVISE/FAIL | candidate -> accepted/rejected | **does not exist** for activity candidates; `VerificationAgent` has no such check | none | N/A | N/A | **No** |
| 6 | Evidence persistence + status | evidence dict -> `user_skill_evidence` + `evidence_status` | `profile_agent.py:173-188`, `user_repository.py:250-268` | **Every evidence row -> `'linked'`**; a skill with zero rows stays `'none'` | Yes | Only the free-text `description`; `source_table`/`source_id` are `NULL` on the extraction path | **No** - only two states exist |
| 7 | Evidence retrieval | `user_skill_id` -> evidence list | `user_service.get_user_full_profile`; `user_repository.fetch_skill_evidence` | Returns all rows, unfiltered | Yes | No - `description`/`url` only | **No** - `evidence_count` is exposed, type/acceptance is not |
| 8 | Career fit | requirements + user skills -> score | `career_fit_service.py:141-210` | `linked` = full weight, `none` = 0.5 x weight, absent = 0; proficiency bonus capped at weight | Yes | No | **No** |
| 9 | Skill-gap classification | fit details + user skills -> four categories | `skill_gap_service.py:71-157` | 1:1 mapping from fit status; `skill_id IS NULL` -> `unmatched_user_claims` | Yes | No | **No** - a promoted claim and a truly verified skill are identical |
| 10 | Verification Agent | all outputs + profile + KB context | `verification_agent.py:613-707` | canonical IDs, deterministic score equality, category membership, roadmap coverage, KB provenance, semantic review of generated text | Deterministic parts: yes; semantic part: LLM | Not applicable - it never sees the CV text | **No** - there is no evidence-acceptance check to report on |

### 2.3 Lifecycle boundary defects

| # | Defect | Where it breaks | Label |
|---|---|---|---|
| L-01 | The claim -> evidence -> source-text relationship is not persisted. `mention_id` is produced by the frozen-bundle extractor and echoed in `SkillNormalizationReport` (`profile_agent.py:157-159`) but never stored. | Step 2-6 boundary | **NOT IMPLEMENTED** |
| L-02 | Evidence admission is a side effect of insertion, not a decision. | Step 6 | **CONFLICT** |
| L-03 | The evidence *type taxonomy* exists only as a string (`user.py:58 evidence_type: str`, DB `varchar(30)`); nothing constrains or interprets it. | Step 6-8 | **NOT IMPLEMENTED** |
| L-04 | `run_from_bundle` invents the type `"other"` for every span and sets `candidate_skill_id=None`, so the Stage 3 evaluation path has zero LLM normalization coverage and uniform, uninformative evidence typing (`profile_agent.py:98-117`). | Step 2-3 | **CONFLICT** (uniform type) / **CONFIRMED** (no LLM normalization) |
| L-05 | Re-submission creates a second `user_skills` row whenever the claim string differs even in casing, because the uniqueness key is `(user_id, claimed_skill)` on the raw string (`user_repository.py:220`; constraint at `artifacts/backups/career_intelligence_schema.sql:893`). Duplicate-credit prevention therefore cannot rely on this key. | Step 6 | **CONFIRMED** |
| L-06 | The Verification Agent cannot detect any of L-01..L-05 because it receives persisted structured outputs, never the CV text. | Step 10 | **NOT IMPLEMENTED** |
| L-07 | `PROJECT_STATE.md` has no Stage 3.2.8 record, so the documented lifecycle is the pre-3.2.8 one. | documentation | **CONFLICT** |

---

## 3. Evidence acceptance and classification matrix

### 3.1 What is implemented today (verified by source reading)

`'linked'` is assigned when **at least one** `user_skill_evidence` row exists. Nothing else matters.

| Evidence row present | `evidence_type` | Persisted row? | Resulting `evidence_status` | Gap category when the skill matches a requirement | Contribution in fit |
|---|---|---|---|---|---|
| Education record only, no evidence row | n/a | no | `'none'` | `matched_claimed_only` | 0.5 x weight (+ proficiency, capped) |
| `evidence_type='self-report'` | any string | yes | **`'linked'`** | **`matched_evidenced`** | full weight |
| `evidence_type='project'` | project | yes | `'linked'` | `matched_evidenced` | full weight |
| `evidence_type='other'` with `description` = an arbitrary LLM sentence | other | yes | `'linked'` | `matched_evidenced` | full weight |
| `evidence_type='other'` with `description` = an exact CV span (from `run_from_bundle`) | other | yes | `'linked'` | `matched_evidenced` | full weight |
| Row invented by the LLM with no CV support | any | yes | `'linked'` | `matched_evidenced` | full weight |
| Every declared evidence type | - | - | **all treated identically** | - | - |

Corroborating test expectation (`backend/tests/test_profile_agent_smoke.py`):

```
:106  assert typo_skill.evidence_status == "linked"  # has a self-report evidence row
:189  assert db.evidence_status == "linked", f"B1 NOT FIXED: ..."
```

`M-01` **CONFLICT** - the implemented truth table above contradicts `docs/design-freeze.md`
"APPROVED - evidence acceptance" (`:142-150`) and the stage instruction section 1.B.

### 3.2 Approved acceptance policy (design freeze), and its implementation status

Source: `docs/design-freeze.md:185-262` and `:405-421`.

| Candidate / evidence origin | Required verification | PASS | REVISE | FAIL | Implemented? |
|---|---|---|---|---|---|
| Activity -> Skill candidate (Experience/Projects derived) | four independent checks: source traceability, semantic relevance, inference validity, evidence sufficiency | may create **agent-derived** `CompetencyEvidence`; skill then supports `matched_evidenced` even without an explicit Skills-section claim | **not a pass**: no evidence credit; requires explicit revision and re-verification | no evidence credit; finding recorded | **NOT IMPLEMENTED** (no activity pipeline, no check) |
| Explicit competency claim with supporting artifact but **not** an activity candidate (education, certificate, project record) | per approved boundary: **not** automatically accepted | n/a - not authorized in scope | n/a | n/a | **NOT IMPLEMENTED / CONFLICT** (current code auto-accepts every such record) |
| Self-reported skill ("I know X") | none, by definition | n/a | n/a | n/a | **CONFLICT** (currently `linked`) |
| LLM-generated evidence description not grounded in CV | none | n/a | n/a | n/a | **CONFLICT** (currently `linked`) |
| Technology mention (tool name) | none | n/a - may never create competency evidence | n/a | n/a | **NOT IMPLEMENTED** (no technology intake) |
| Technology -> competency link | must be provenance-backed in the KB | may inform explanation only | n/a | n/a | **NOT IMPLEMENTED** (no link table) |

`M-02` **CONFIRMED** - the PASS/REVISE/FAIL consequence table is fully specified in
`design-freeze.md:238-262`; it needs no new policy invention, only implementation.
`M-03` **CONFLICT** - the current code path implements the *opposite* default (accept everything).

### 3.3 Gap-category mapping, as implemented

| Claim state | Canonical `skill_id` | Evidence state | Category | Notes |
|---|---|---|---|---|
| claimed, no evidence | present | `'none'` | `matched_claimed_only` | correct per frozen decision |
| claimed, any evidence | present | `'linked'` | `matched_evidenced` | **too permissive (M-01)** |
| not claimed | - | - | `missing` | correct |
| claimed, unmapped | `NULL` | `'none'` or `'linked'` | `unmatched_user_claims` | correct; never converted to `missing` |
| claimed + **rejected** evidence | present | *no representation* | collapses to `matched_evidenced` (if any other row exists) or `matched_claimed_only` | **cannot express rejection** |
| claimed + **pending REVISE** | present | *no representation* | same collapse | **cannot express pending** |

`M-04` **NOT IMPLEMENTED** - the frozen four-category vocabulary is correct and must not change, but
the *input* state space it depends on is too small to express the approved verification outcomes.
The correct fix is upstream of the categories, not a fifth category.

### 3.4 Minimum state contract required to implement the approved policy

This is a **proposal**, not an implementation. It preserves the four categories exactly.

| State (evidence row level) | Written by | Counts as full evidence? | Resulting category (skill matched) |
|---|---|---|---|
| `unverified` (default for new extractor rows) | profile extraction | no | `matched_claimed_only` |
| `accepted` (only after PASS of the applicable check) | acceptance gate | yes | `matched_evidenced` |
| `pending` (REVISE outcome) | verification | no | `matched_claimed_only` + pending marker |
| `rejected` (FAIL outcome) | verification | no; row retained | `matched_claimed_only` + rejected marker |

`M-05` **UNRESOLVED** - whether non-activity artifact types (education/certificate/project record)
may ever reach `accepted` is *not* authorized by the current freeze (`design-freeze.md:142-150`,
`:199-205`). Until the researcher expands the boundary, only activity-derived evidence may become
`accepted`.

---

## 4. Exact source-code findings

Format: location -> observed behavior -> consequence. All line numbers refer to the working tree.

### 4.1 Profile extraction and persistence

**F-01 - `ProfileAgent.persist_extracted()`, `backend/app/agents/profile_agent.py:120-190`**
Behavior: iterates `extracted["evidence"]` and calls `us.add_skill_evidence(...)` for every entry
whose `claimed_skill` matches a persisted claim (`:173-187`). No validation of `evidence_type`, no
source check, no acceptance call, no rejection path. Evidence that does not match a claim is
silently dropped (`:176-181`) - correctly not fabricated, but also not reported.
Label: **CONFLICT**.
Consequence: every extracted evidence item becomes verified evidence; the Stage 3.3 Issue 1 remains
open. `result.evidence_persisted` counts writes, so a dropped evidence item is invisible in the run
summary.

**F-02 - `ProfileAgent.run()`, `profile_agent.py:87-96`**
Behavior: one LLM call; the returned JSON is fed directly to `persist_extracted`. The prompt
(`:33-60`) instructs "do not invent", and asks for `candidate_skill_id` only from the supplied
catalog. No structural schema validation of the LLM response is applied before persistence, and no
field is checked against the CV.
Label: **NOT IMPLEMENTED** (source-span check), **CONFIRMED** (prompt-level only).
Consequence: a fabricated skill or evidence sentence is persisted with the same authority as a real one.

**F-03 - `ProfileAgent.run_from_bundle()`, `profile_agent.py:98-117`**
Behavior: converts frozen `skill_mentions` into claims with `candidate_skill_id=None` (`:103`), and
turns each `evidence_spans` string into an evidence row with `evidence_type="other"` (`:108-111`).
Label: **CONFLICT**.
Consequence: (a) the B3/F evaluation pipeline marks span-backed claims `linked`, so the treatment
arm inherits the same over-credit defect as the baseline comparison; (b) because the type is always
`"other"`, any future type-based acceptance rule would be blind on the evaluation path; (c)
`mention_id` is carried on the report object but never persisted, so the mention -> evidence link is
lost.

**F-04 - `ProfileAgent` module docstring vs behavior, `profile_agent.py:1-21`**
Behavior: docstring claims the agent will "never upgrade a bare skill claim to a 'verified' skill".
Label: **CONFIRMED inconsistency** (documentation vs identical code, not a behavioral claim).
Consequence: the promised invariant is not enforced anywhere; it is currently only true if the LLM
returns no evidence.

### 4.2 Repository / persistence

**F-05 - `add_skill_evidence()`, `backend/app/repositories/user_repository.py:250-268`**
Behavior: insert-or-fetch a row, then unconditionally
`UPDATE user_skills SET evidence_status='linked' WHERE user_skill_id = :usid` (`:266`).
`source_table`/`source_id` are accepted but `NULL` on the extraction path.
Label: **CONFLICT**.
Consequence: admission is implicit; there is no place in the code where an acceptance outcome could
be recorded, and no idempotency issue (the insert is deduplicated by `_EVID_MATCH`), but also no
rejection/veto path.

**F-06 - `create_user_skill()`, `user_repository.py:211-233`**
Behavior: inserts `evidence_status='none'`, `confidence='unknown'`; `ON CONFLICT (user_id,
claimed_skill) DO NOTHING`; returns the existing row on conflict.
Label: **CONFIRMED**.
Consequence: claims start correctly as claims. But `confidence` is never updated anywhere, so the
`user_skills.confidence` column is dead weight and must not be mistaken for an acceptance signal.

**F-07 - Schema, `artifacts/backups/career_intelligence_schema.sql:521-533`, `:485-494`**
Behavior: `user_skills.evidence_status varchar(20) DEFAULT 'none' NOT NULL` (`:528`); **no CHECK constraint**;
`user_skill_evidence` (`:485-494`) has `evidence_type`, `source_table`, `source_id`,
`description`, `url` and **no acceptance/verification/status column**.
Label: **NOT IMPLEMENTED** (acceptance storage), **CONFIRMED** (current shape).
Consequence: the DB would silently accept `'verified'`, `'rejected'`, or a typo like `'lnked'`;
consumers only test `== 'linked'`, so such values degrade silently to "no evidence". Any
evidence-state change therefore needs a migration plus a CHECK constraint plus consumer updates -
which is a schema change requiring explicit approval (`AGENTS.md` section 8).

### 4.3 Scoring and classification

**F-08 - `compute_career_fit()`, `backend/app/services/career_fit_service.py:141-210`**
Behavior: inputs are exactly `RequiredSkillInput(skill_id, evidence_class, kb_confidence)` and
`UserSkillInput(skill_id, evidence_status, proficiency)`; `evidence_status == 'linked'` -> full
weight, anything else -> `claim_only_multiplier` (0.5), no match -> 0. Weights come from
`DEFAULT_WEIGHTS`/`config/scoring_weights.yaml`. Score = `sum(contribution)/sum(weight)`, clamped to
[0,1].
Label: **CONFIRMED** (no technology input), **CONFIRMED** (single source of truth).
Consequence: technology contribution cannot be added without either changing this signature or
wrapping it; `AGENTS.md` section 4 and section 6.1 forbid creating a competing implementation, so
this is a design decision, not a coding choice.

**F-09 - `career_recommendation_agent.py:132-155`**
Behavior: builds `UserSkillInput` from **all** persisted user skills and calls
`compute_career_fit` once per canonical career. Technologies are not read at all in this module.
Label: **CONFIRMED**.
Consequence: no hidden technology influence on ranking; also no place where a technology signal
could enter without a new retrieval call and an explicit design decision.

**F-10 - `classify_skill_gap()`, `backend/app/services/skill_gap_service.py:71-157`**
Behavior: recomputes fit through the same calculator (`:95`), maps statuses 1:1 via `_STATUS_MAP`
(`:56-58`), builds `unmatched_user_claims` from `skill_id is None` (`:135-141`).
Label: **CONFIRMED** (frozen categories preserved), **CONFIRMED** (no duplicate matching logic).
Consequence: the category layer is trustworthy; its inputs are not.

### 4.4 Verification

**F-11 - `VerificationAgent.run()`, `backend/app/agents/verification_agent.py:613-707`**
Behavior: deterministic checks are `recommendation.canonical_careers`,
`recommendation.metadata`, `{prefix}.skill_categories`, `{prefix}.deterministic_score`,
`recommendation.ranking`, `skill_gap.canonical_career`, `skill_gap.deterministic_result`,
`skill_gap.narrative_categories`, `roadmap.valid_skill_items`, `roadmap.gap_coverage`,
`roadmap.source_skill_gap`, `evidence.occupational_context`, `evidence.provenance_references`; plus
LLM `semantic.occupational_claims` over generated text. Status aggregation: any FAIL -> FAIL, else
any REVISE -> REVISE, else PASS (`:694-706`).
Label: **NOT IMPLEMENTED** for profile/evidence acceptance; **CONFIRMED** for the checks that exist.
Consequence: there is no `evidence.activity_*` or `profile.*` check family, so no PASS/REVISE/FAIL
result is ever produced for a skill-evidence claim. REVISE and FAIL are correctly non-passing where
they do occur.

**F-12 - `evidence.occupational_context` / `evidence.provenance_references`**
Behavior: validate that retrieved KB context exists and that provenance IDs cited in generated text
exist in the KB (`:645-682`). Both are KB-side checks.
Label: **CONFIRMED** (scope), **CONFLICT** (name suggests user-evidence verification that does not exist).
Consequence: a reader could misread these checks as evidence grounding; they validate occupational
knowledge provenance, not candidate evidence.

### 4.5 Evaluation pipeline asymmetry

**F-13 - `baseline_inference.py:300-339`**
Behavior: the B2 baseline validates that every cited evidence span is a **subset of the supplied CV
evidence spans**, that `matched_evidenced` requires such a span, and that `matched_claimed_only`
cannot cite a span. `baseline_inference.py:311-326`, `:335-339`.
Label: **CONFLICT** (asymmetry with production).
Consequence: the evaluation harness holds itself to stricter evidence semantics than the product it
evaluates. If the treatment arm (B3/F) is credited through `run_from_bundle`, comparisons of
"unsupported-claim rate" measure different things in B2 and F. This directly threatens the H2/metric
validity in `docs/evaluation/evaluation.md`.

### 4.6 Technology data and retrieval

**F-14 - `retrieval_service.get_occupational_context()`, `backend/app/services/retrieval_service.py:135-195`**
Behavior: returns `technologies[occupation_id]` as `TechnologyOut` for display/context (`:151-152`
explicitly notes they are "NOT canonical skill requirements"). No career-level rollup, no dedup, no
catalog mapping.
Label: **CONFIRMED**.
Consequence: the only technology data path in the system is contextual; there is no code that could
compute a per-career unique-technology set today.

**F-15 - `technologies` table, `artifacts/backups/career_intelligence_schema.sql:301-314`**
Behavior: PK `technology_id`; FK `occupation_id -> occupations`; columns include `frequency_pct`,
`source`, `source_period`, `geography`, `evidence_note`; **no `provenance_id`**, **no career FK**,
**no canonical-name or alias table**.
Label: **CONFIRMED** (shape), **NOT IMPLEMENTED** (catalog/alias).
Consequence: see section 5.6 for the concrete identity hazards.

**F-16 - `backend/app/evaluation/runner.py:47-50` (`TECHNOLOGY_NOTE`)**
Behavior: every evaluation artifact records "the 120 Lightcast TECHNOLOGY records remain in the
OKB; their contribution to the career-recommendation percentage is unresolved and no weight or
scoring formula is applied here."
Label: **CONFIRMED** (accurate today), **CONFLICT** (it will become false the moment technology
scoring is implemented, and it is embedded in stored artifacts).
Consequence: implementing technology scoring requires updating the runner note and versioning the
artifacts; old artifacts must not be reinterpreted as technology-aware.

**F-17 - OKB snapshot fingerprint, `runner.py:211-224` + `PROJECT_STATE.md:1340-1341`**
Behavior: the fingerprint covers careers, skills, and career-skill relations only.
Label: **NOT IMPLEMENTED** for technologies.
Consequence: technology-aware scoring with an unchanged fingerprint violates the reproducibility
claim (two runs with identical snapshot IDs could use different technology inputs).

### 4.7 Tests that encode the current (contested) behavior

**F-18 - `backend/tests/test_profile_agent_smoke.py:100-108`, `:189`**
Behavior: asserts `evidence_status == 'linked'` for a skill with a `self-report` evidence row and
comments it as expected. Also writes real users with no opt-in guard (`:67`, `:159`).
Label: **CONFLICT**.
Consequence: fixing E-01 requires intentionally changing this assertion. Per `AGENTS.md` section 7,
this is legitimate *only* because the expected behavior itself changed by researcher decision - it
must not be done to make a test pass.

**F-19 - `backend/tests/test_career_fit_service_unit.py`**
Behavior: pure-unit coverage of the calculator: determinism, bounds, linked>claim-only>missing,
CORE>SUPPORTING, claim-only never zero. No technology cases (impossible today).
Label: **CONFIRMED**.
Consequence: a safe regression suite already exists to protect the calculator while technology
scoring is designed.

**F-20 - `backend/tests/test_verification_agent_unit.py:250-320`**
Behavior: asserts deterministic outputs PASS without an LLM call, that semantic review receives
redacted text, and that a tampered recommendation score yields FAIL.
Label: **CONFIRMED**.
Consequence: the "detect but do not rewrite" property is tested; no test asserts anything about
evidence acceptance, because no such check exists.

---

## 5. Technology scoring decision comparison

### 5.1 What the data actually contains (read-only inspection, working-tree workbook)

| Property | Value |
|---|---|
| `TECHNOLOGY` rows | 120 |
| Distinct `technology_id` | 120 (`T001`-`T120`) |
| Distinct `technology_name` | 63 |
| Names with >1 ID | 30 (e.g. `Python` -> `T001,T035,T050,T068,T084,T095,T102`; `Amazon Web Services AWS` -> 7 IDs; `SQL` -> 5; `Git` -> 4) |
| Careers with technology rows | all 10 |
| Occupations per career | 2-5 |
| Rows / unique names per career | C01 25/25, C02 24/24, **C03 49/31**, C04 19/19, C05 11/11, C06 19/19, **C07 44/38**, C08 14/14, C09 10/10, C10 17/17 |
| Duplicate source of C03/C07 inflation | 18 and 6 technology names respectively repeat across two occupations of the same career |
| Provenance column | none (`source='Lightcast'`, `source_period`, `geography`) |
| `frequency_pct` | occupation-market frequency (e.g. Python 29 % in one occupation), workbook note: "Employer-posting evidence; not a universal mandatory requirement." |
| Canonical catalog / alias table | **absent** (also recorded as a T4 blocker in `master_checklist_pra_ablation.md:39`) |

### 5.2 The current formula (competency-only), symbolically

For career `c` with required skills `R(c)`, and user skills `U`:

```
w_i              = base_i * conf_i                     base_i = 1.0 if CORE else 0.5
                                                       conf_i in {1.0, 0.85, 0.7}
contribution_i   = 0                                    if no user match
                 = w_i                                  if evidence_status = 'linked'
                 = 0.5 * w_i                            if evidence_status = 'none'
contribution_i   = min(contribution_i * 1.1, w_i)       if proficiency present
fit(c)           = sum_i contribution_i / sum_i w_i     in [0, 1]
```

Properties that any technology extension must not break: determinism, [0,1] bound, monotonicity
(more evidence never lowers a skill's contribution), and the rule that an unverified claim is
neither missing nor equal to verified.

### 5.3 Where a technology term could be integrated (three seams)

| Seam | Description | Advantage | Risk |
|---|---|---|---|
| S1 - inside `compute_career_fit()` | extend the signature with technology requirements and claims | keeps one calculator, one denominator, one ranking path | modifies the frozen single source of truth; every caller and every independent-verification test changes; `AGENTS.md` requires approval |
| S2 - new wrapping function (e.g. `compute_combined_fit()` in a new module) | calls `compute_career_fit()` for the competency part | calculator untouched; competency score still authoritative | two score concepts exist; risk of a second "score of record" and of divergent rounding/reporting; could be read as a competing implementation |
| S3 - agent-level combination | compute competency fit exactly as today, attach a separately reported technology coverage | zero impact on the existing score | does not satisfy "contribute to the career-fit percentage" unless the researcher defines the combination elsewhere |

`T-01` **UNRESOLVED** - choosing the seam is a design decision with architectural consequences and
must precede any code change.

### 5.4 Aggregation options (comparison only; none selected)

Let `R(c)` = required competency skills of career `c`; `T(c)` = the *deduplicated* set of technology
entities associated with `c`; `v_t = 1` if the user's CV provides support for technology `t`, else
`0`; `n_tech = |T(c)|`; `w_i` as in 5.2; `w_T` a technology weight.

**Option A - competency-only (status quo)**

```
fit_A(c) = sum_{i in R(c)} contribution_i / sum_{i in R(c)} w_i
```

* Denominator: sum of competency weights. Technology contributes nothing.
* Contradiction: instruction section 1.A says technology *is intended* to contribute.
* Technology-rich careers: no systematic effect. Percentage remains interpretable as "share of
  required competency weight evidenced".
* Required decision: none (but conflicts with the instruction).

**Option B - combined, technologies as an additional weighted requirement block**

```
fit_B(c) = ( sum_{i in R(c)} contribution_i  +  w_T * sum_{t in T(c)} v_t )
           / ( sum_{i in R(c)} w_i           +  w_T * n_tech )
```

* Denominator: competency weight plus `w_T * n_tech`.
* A unique technology match contributes exactly `w_T / denominator` (binary, dedup required).
* Technology-rich careers: **systematically different**, because `n_tech` ranges from 10 (C09) to 31
  (C03 after dedup). A career with 31 technologies is diluted 3x more than one with 10, so
  identical users score differently for reasons unrelated to their fit. Ranking across careers
  becomes sensitive to catalog breadth, not to candidate quality.
* Interpretability: poor unless `n_tech` is explained; "percentage of what?" no longer has one answer.
* Required decisions: `w_T`; dedup unit; whether `T(c)` is "all catalog technologies" or a curated
  subset; whether technologies already reflected in competencies cause double counting.

**Option B' - combined, convex mix of two normalized coverages**

```
fit_B'(c) = (1 - beta) * fit_A(c)  +  beta * tech_coverage(c)
tech_coverage(c) = sum_{t in T(c)} v_t / n_tech        (defined only if n_tech > 0)
```

* Denominator: two independent denominators - competency weight sum, and `n_tech`.
* A unique technology match contributes `beta / n_tech` to the final score (binary, dedup required).
* Technology-rich careers: still affected through `n_tech`, but the effect is bounded by `beta`
  instead of restructuring the whole denominator; ranking shifts are controllable and testable.
* Interpretability: good - the score is explicitly "`1-beta` of competency fit plus `beta` of
  technology coverage"; both parts can be reported.
* Required decisions: `beta` (0..1), dedup unit, `n_tech > 0` policy, and whether the *ranking* uses
  `fit_B'` or `fit_A` (option C below).

**Option C - separately reported technology coverage (no change to the fit percentage)**

```
fit_report(c) = { fit_A(c), tech_coverage(c), n_tech, matched_technology_ids, matching_rule }
```

* Denominator: competency weight sum for the fit; `n_tech` for coverage.
* Unique technology match contributes `1/n_tech` to the *reported* metric, nothing to `fit_A`.
* Technology-rich careers: coverage is comparable only if `n_tech` is reported alongside it.
* Interpretability: highest; ranking behavior is unchanged and fully explainable.
* Required decision: whether this satisfies the instruction's "contribute to the career-fit
  percentage" or is only a diagnostic.

**Option D - Option A or B' plus a technology-driven tie-break**

* Same denominators as A/B'; technology only reorders careers whose fit is equal (ties are common:
  `career_recommendation_agent.py:197` sorts by `(-fit_score, career_id)`, and all-zero profiles tie).
* Advantage: removes the arbitrary `career_id` tie-break, adds a defensible secondary signal.
* Limitation: still not a "contribution to the percentage"; useful as a complement, not a substitute.

`T-02` **UNRESOLVED** - which option applies. `T-03` **UNRESOLVED** - `w_T` or `beta`.
`T-04` **UNRESOLVED** - whether "unique technology entity" is a name-level or catalog-level concept.
`T-05` **CONFIRMED** - every option above is compatible with the mandated constraints (binary
1/0 per unique technology, no frequency, no proficiency, all mention records preserved), provided
dedup happens *before* the sum.

### 5.5 Mandatory constraints checklist for any future implementation

| Constraint (instruction section 1.A) | Enforceable as | Currently satisfied? |
|---|---|---|
| Binary value 1/0 per technology | `v_t in {0,1}` computed from evidence support, never from counts | N/A - not implemented |
| Repeated mentions never increase contribution | dedup on the chosen entity key before summing | N/A |
| Proficiency never increases contribution | technology participation must not read `proficiency` | N/A |
| All mention/evidence records preserved | persist every mention row; dedup only in the scoring projection | N/A - no mention table |
| No competency evidence / gap creation from technology | scoring reads technology projection only; no writes to `user_skills` | N/A |
| Must not be invented | schema/denominator/weight come from an explicit researcher decision | **UNRESOLVED** |

### 5.6 Identity hazards that make "unique technology" undecidable today

1. **ID is per occupation, not per technology.** `Python` has 7 IDs. Deduping by `technology_id`
   would treat one technology as seven and violate the instruction.
2. **Name is not canonical either.** The catalog has no alias mechanism; `Amazon Web Services AWS`
   and `AWS` would be distinct strings, and no normalization table exists to decide that.
3. **Career-level duplication is real.** C03 lists 49 rows for 31 names; C07 lists 44 for 38.
   Without dedup, those careers lose roughly 37 % and 14 % of their technology coverage purely to
   occupation-row duplication.
4. **No career FK.** Technology -> career requires `CAREER_OCCUPATION` traversal (2-5 occupations
   per career); a career's technology set is therefore a projection, not a stored entity.
5. **No provenance.** `TECHNOLOGY` has no `provenance_id`, so a technology cannot be cited with the
   traceability the OKB requires elsewhere.
6. **`frequency_pct` is a trap.** It is a market statistic; using it as support or as weight would
   violate "frequency must not increase the score" and misstate evidence.

`T-06` **UNRESOLVED** - the canonical technology entity must be defined by the researcher (a new
global catalog + alias list is the only option compatible with `design-freeze.md:169-192`), or
technology scoring must be deferred.

---

## 6. Documentation conflict register

Classification key: **AD** = previously approved research decision; **UR** = unresolved research
decision; **DI** = documentation inconsistency; **ID** = implementation defect.

| # | Document (line) | Statement | Conflicts with | Class | Label | Proposed action (not implemented) |
|---|---|---|---|---|---|---|
| DOC-01 | `docs/design-freeze.md:81-83` | "A technology signal must not itself affect career-fit or skill-gap." | `instruction.md` section 1.A ("Technology is intended to contribute to the career-fit percentage") | AD vs newest instruction | **CONFLICT** | Record the instruction as superseding this clause, or record the reversal explicitly. Do not decide silently (DR-01). |
| DOC-02 | `docs/design-freeze.md:169-171` | "Technology recognition does not itself produce ... career-fit contribution" | same | AD vs newest instruction | **CONFLICT** | same as DOC-01 |
| DOC-03 | `docs/design-freeze.md:453` | "Technology mentions cannot themselves establish competency evidence or alter fit/gap" | same | AD vs newest instruction | **CONFLICT** | Split the clause: keep "cannot establish competency evidence", revise "alter fit/gap". |
| DOC-04 | `docs/design-freeze.md:142-150` | Only PASS activity relationships create activity-derived evidence; self-report / non-activity evidence not auto-accepted | implemented `add_skill_evidence` behavior; `test_profile_agent_smoke.py:106` | AD vs implementation | **CONFLICT** | Implement the acceptance gate; keep the decision text unchanged. |
| DOC-05 | `docs/design-freeze.md:199-205` | No non-activity evidence-processing pipeline authorized unless explicitly approved | current code *is* a non-activity evidence pipeline (it accepts any evidence row) | AD vs implementation | **CONFLICT** | Treat as ID (E-01); requires a decision on whether to disable, gate, or authorize. |
| DOC-06 | `docs/evaluation/evaluation.md:142` (RISK-07) | "Self-report equals project/work evidence ... The definition is frozen, so no behaviour change is proposed." | `design-freeze.md:142-150`, `instruction.md` 1.B | DI | **CONFLICT** | Update RISK-07 after the evidence decision: the risk is *documented*, not resolved. |
| DOC-07 | `docs/evaluation/evaluation.md:142` | Cites residual decision `OP-15` | `docs/evaluation/DECISIONS.md` defines OP-01..OP-19 except OP-15 | DI | **CONFLICT** | Define or remove the reference. |
| DOC-08 | `docs/PROJECT_STATE.md:1335-1341` | Technology contribution is an "unresolved research decision"; no weight/formula applied | `design-freeze.md` non-scoring clauses (which state a resolved prohibition, not an open question) | DI | **CONFLICT** | These are different statuses; state one. |
| DOC-09 | `docs/PROJECT_STATE.md:1340-1341` | Fingerprint covers careers, skills, career-skill relations only | technology-aware scoring would make this an incomplete provenance record | ID | **NOT IMPLEMENTED** | Extend the fingerprint if and only if technology becomes a scoring input. |
| DOC-10 | `docs/PROJECT_STATE.md` (no Stage 3.2.8/3.3.1 section) | Documented state predates uncommitted code | working tree (`profile_agent.run_from_bundle`, `baseline_inference.py`, `runner.py`, migrations) | DI | **CONFLICT** | Add a Stage 3.2.8 record before relying on PROJECT_STATE as the state of record. |
| DOC-11 | `docs/MASTER_SPEC.md:256-290` | Skill gap has `partial`, `uncertain`, `priority`, `required_level`, `user_level` | `AGENTS.md` 5 / 6.1 (exactly four categories, no priority, no proficiency-gap) | AD (superseded) | **CONFLICT** (superseded) | Leave as historical; ensure no component implements it. No change needed beyond a "superseded" marker. |
| DOC-12 | `docs/MASTER_SPEC.md:304` | Roadmap "must be based on ... Priority" | `AGENTS.md` 5 | AD (superseded) | **CONFLICT** (superseded) | same as DOC-11 |
| DOC-13 | `docs/master_checklist_pra_ablation.md:39` | "no global technology catalog or alias mechanism (T5 blocker)" | `design-freeze.md:185-192` (approved alias contract) | DI (approved-but-absent) | **NOT IMPLEMENTED** | Keep; still accurate. |
| DOC-14 | `docs/master_checklist_pra_ablation.md:24` | T5 is "not implemented" | `PROJECT_STATE.md` records Stage 3.x workflow work | DI | **CONFLICT** | Reconcile stage numbering before Stage 3.4. |
| DOC-15 | `docs/design/T3_DATA_MODEL_AND_PIPELINE_CONTRACT.md` (deleted in worktree; at HEAD) | Legacy `linked` treated as unverified; no automatic grandfathering | working code sets `linked` on insert | AD vs implementation | **CONFLICT** | Restore or supersede the contract explicitly before changing the schema. |
| DOC-16 | `docs/audits/T4_OKB_READINESS_AUDIT.md` (deleted in worktree; at HEAD) | F-01/F-02: no canonical technology catalog/aliases; 120 rows / 63 names | unchanged today | DI | **CONFIRMED** (still accurate) | Keep available as audit history; do not rewrite. |
| DOC-17 | `docs/audits/STAGE_3_3_E2E_AUDIT.md:13,44,63-65` | Issues 1-3 open: evidence auto-linked, no CV-span check, technology conflict | unchanged in the working tree | ID | **CONFIRMED** (still open) | Reference this report as the reconciliation; do not close the issues. |
| DOC-18 | `backend/app/agents/profile_agent.py:1-21` | Agent "never upgrade[s] a bare skill claim to a verified skill" | F-01/F-05 behavior | DI | **CONFLICT** | Either enforce it (preferred) or correct the docstring. |

---

## 7. Researcher decisions still required

Each item states the question, the options, the consequence of each, and what happens if it stays
undecided. Nothing here is decided by this report.

| # | Decision | Options | Consequence | If left undecided (safe default) |
|---|---|---|---|---|
| DR-01 | Does the Stage 3.3.1 instruction supersede the design-freeze "technology must not affect fit" clauses? | (a) yes, supersede; (b) no, keep non-scoring and treat the instruction as research intent only | (a) requires DR-02..DR-06 before any scoring change; (b) requires correcting the instruction record | Keep non-scoring. No code change. Record the conflict as open. |
| DR-02 | Which aggregation option: A (competency-only), B (combined additive), B' (convex mix), C (separate report), D (tie-break only)? | see 5.4 | determines denominator, interpretability, cross-career comparability, and which files change | Keep A (status quo). Technology remains reported nowhere. |
| DR-03 | If B or B': what are `w_T` / `beta`? | any explicit value or "configurable, reported per run" | any number is a research parameter that must be justified, not defaulted | Do not choose. No scoring change. |
| DR-04 | Definition of "unique technology entity" | (a) global catalog ID + alias list (freeze-compatible); (b) exact normalized name; (c) raw `technology_id` (violates uniqueness intent) | (a) needs a catalog artifact and validation; (b) needs alias handling but no catalog; (c) double counts C03/C07 | No dedup rule exists; technology scoring is not executable. |
| DR-05 | Is `T(c)` "all technology rows projected to the career" or a curated subset? | all rows / curated / frequency-filtered | filtered sets reintroduce `frequency_pct` into a scoring input, which the instruction forbids as a score driver | Use all rows (no filtering), and only if DR-04 resolves. |
| DR-06 | Does a technology match require evidence in the CV (evidence span), or is a bare mention sufficient? | evidence-backed only / mention sufficient | "evidence-backed only" needs the same span machinery as skills; "mention sufficient" weakens the binary rule's meaning | Evidence-backed only. A bare mention is 0. |
| DR-07 | Do non-activity artifact types (education, certificate, project record) ever become `accepted` evidence? | (a) no - activity PASS only (current freeze); (b) yes, with a defined check; (c) yes, for a named subset | (a) is the only option authorized today; (b)/(c) expand the evidence boundary past `design-freeze.md:142-150` | Keep (a): every non-PASS row stays `unverified` -> `matched_claimed_only`. |
| DR-08 | For improved evidence provenance, is storing CV spans (offsets/quote + mention link) approved? | yes/no | yes requires a schema change (new columns/table) and privacy review of retained CV text | Do not retain CV text; keep `description` free text. |
| DR-09 | How is the evidence state surfaced: new `evidence_status` values, new evidence-row column, or a separate acceptance table? | enum extension / row-level state / side table | affects migration, consumers, and whether multiple evidence rows per skill can be individually accepted | Keep the current two-state model; no acceptance semantics anywhere. |
| DR-10 | If activity candidates are implemented: who computes the four checks (deterministic only, LLM-assisted, or hybrid), and what is the max revision count? | deterministic / hybrid with deterministic gate | an LLM-only gate would let an LLM certify its own output, which contradicts "deterministic validation preferred" (`AGENTS.md` 6.2) | Deterministic checks; no LLM decision on acceptance. |
| DR-11 | Is the technology catalog built as new OKB content (catalog + alias sheet) with a new snapshot ID? | yes/no | yes changes the frozen OKB (needs explicit approval and a rebuild); no means technology scoring is impossible | Do not change the OKB. |

`D-01` **UNRESOLVED** - DR-01 through DR-06 are blocking for Stage 3.4. DR-07 through DR-11 can be
sequenced in Stage 4 if Stage 3.4 is explicitly scoped to evidence integrity only.

---

## 8. Proposed implementation changes (NOT implemented)

Ordered so each step is independently reviewable. Nothing in this section has been applied.

### 8.1 Priority 1 - evidence integrity (blocks Stage 3.4)

| # | Change | File(s) | Why | Approval needed? |
|---|---|---|---|---|
| P-01 | Add an explicit acceptance gate: a function that takes a candidate evidence record and returns `accepted` / `pending` / `rejected` with a reason; only `accepted` may set full-evidence status. | new `backend/app/services/evidence_acceptance_service.py` (proposal) | makes admission a decision instead of an `UPDATE` side effect (E-01, F-01, F-05) | No architectural change, but DR-07/DR-09 must be settled first |
| P-02 | Stop deriving evidence status from row existence. Add an evidence-level state (`unverified`/`accepted`/`pending`/`rejected`) and derive `user_skills.evidence_status` (`none`/`linked`) from "has at least one accepted row". | `user_repository.add_skill_evidence`, `create_user_skill`, retrieval queries | resolves E-04, E-05, L-02/L-03; keeps the four gap categories untouched | **Yes** - schema change (`AGENTS.md` 8) |
| P-03 | Add a CHECK constraint for `evidence_status` and for the new evidence state. | new migration under `backend/scripts/migrations/` | prevents silent typos and undocumented states (F-07) | **Yes** - migration |
| P-04 | Persist the CV source span and `mention_id` for each evidence row; validate that the span is a substring of the submitted CV text before persisting. | `profile_agent.py`, `user_skill_evidence` schema | resolves E-02, L-01; reuses the check that already exists in `baseline_inference.py:311-316` | **Yes** - schema + privacy review (DR-08) |
| P-05 | Make `run_from_bundle` produce a meaningful evidence type (or an explicit `cv_span` type) instead of `"other"`, and pass spans through the same gate as production. | `profile_agent.py:98-117` | closes E-03 and the B3/F asymmetry | No schema change if P-02/P-04 approved |
| P-06 | Add a Verification Agent check family for evidence: candidate has a resolvable source, acceptance outcome recorded, and status agrees with the acceptance result. Report PASS/REVISE/FAIL; never rewrite. | `verification_agent.py`, `schemas/verification.py` | resolves E-10; makes the approved PASS/REVISE/FAIL consequences observable (M-02) | No |
| P-07 | Update `test_profile_agent_smoke.py` expectations and remove the unguarded DB write (or guard it). | `backend/tests/test_profile_agent_smoke.py` | E-12 and Stage 3.3 Issue 5 | No (test change justified by decision) |

### 8.2 Priority 2 - technology contribution (blocked on DR-01..DR-06)

| # | Change | File(s) | Why | Approval needed? |
|---|---|---|---|---|
| P-08 | Build a canonical technology catalog + explicit alias list from the 63 distinct names, with collision validation (one name -> one catalog ID). | new OKB sheet + importer + validation script | DR-04/DR-11; required for any dedup rule | **Yes** - frozen OKB content |
| P-09 | Add `TechnologyClaim` (sanitized surface term, source reference, nullable catalog ID, match status) and keep it separate from `user_skills`. | new table + repository | E-09; freeze requires separation | **Yes** - schema |
| P-10 | Add a per-career technology projection with explicit dedup, and expose it read-only (no scoring). | `retrieval_service`, schema | lets the researcher inspect `n_tech` and duplicate effects before choosing a formula (T-06) | No |
| P-11 | Implement the chosen aggregation (A/B/B'/C/D) in **exactly one** place. If it is not Option A, prefer S2 (wrapper calling `compute_career_fit`) over editing the frozen calculator. | `career_fit_service.py` or a new wrapper module | preserves "single source of truth" and avoids a competing implementation (F-08) | **Yes** - architecture |
| P-12 | Extend the OKB snapshot fingerprint to include technologies when they become a scoring input; version the runner note `TECHNOLOGY_NOTE`. | `runner.py:47-50`, `:211-224` | E-14, F-16, F-17 | No |
| P-13 | Add technology reporting to the recommendation/gap artifacts (matched technology IDs, `n_tech`, coverage) without altering the fit number under Options C/D. | schemas + agents | interpretability requirement in 5.4 | No |

### 8.3 Priority 3 - activity pipeline (Stage 4 scope unless re-scoped)

| # | Change | Why |
|---|---|---|
| P-14 | Implement `Activity` and `ActivitySkillCandidate` extraction from Experience/Projects (deterministic candidate generation, canonical skill IDs only). | E-13; approved conceptual contract, nothing implemented |
| P-15 | Implement the four-check verification rubric with the aggregation rule "all four PASS -> PASS; FAIL beats REVISE", bounded revision, and re-verification. | M-02; `design-freeze.md:238-262` |
| P-16 | Create `CompetencyEvidence` only for PASS, with duplicate-credit protection on (`activity_id`, `skill_id`). | `design-freeze.md:117-155` |

### 8.4 Explicit non-changes

* Do **not** modify `compute_career_fit()`'s arithmetic in this stage. `AGENTS.md` 4/6.1.
* Do **not** add, remove, or rename the four skill-gap categories.
* Do **not** add priority scores/tiers or required-proficiency gaps.
* Do **not** change the 10 career IDs, the SKILL set, or `CAREER_SKILL` relations.
* Do **not** use `frequency_pct`, mention counts, or proficiency in any technology term.
* Do **not** auto-convert `unmatched_user_claims` into `missing`.

---

## 9. Proposed unit and integration test cases

None of these were written or executed. "Pure" = no DB, no LLM, no network. "DB-guarded" = must
require the isolated test database and explicit opt-in, consistent with the Stage 3.3 audit's
finding on unsafe smoke writes.

### 9.1 Evidence acceptance

| # | Test | Kind | Given | Then |
|---|---|---|---|---|
| TC-01 | `test_self_report_evidence_is_not_accepted` | Pure + mocked repo | profile payload with one skill and a `self-report` evidence row | acceptance service returns `pending`/`rejected` (per DR-07), persisted status is not full evidence, gap category is `matched_claimed_only` |
| TC-02 | `test_arbitrary_llm_evidence_description_is_not_accepted` | Pure | evidence description absent from the CV text | rejected; no `linked` promotion |
| TC-03 | `test_evidence_span_must_be_substring_of_cv` | Pure | span not present in CV (hallucinated sentence) | rejected with reason; original evidence row retained (no silent deletion) |
| TC-04 | `test_pass_creates_accepted_evidence_and_matched_evidenced` | Pure | activity candidate with all four checks PASS | evidence row `accepted`; category `matched_evidenced` |
| TC-05 | `test_revise_grants_no_credit_and_stays_pending` | Pure | one check REVISE | no full-evidence credit; state `pending`; category `matched_claimed_only` |
| TC-06 | `test_fail_dominates_revise` | Pure | one FAIL and one REVISE | overall FAIL; no credit |
| TC-07 | `test_multiple_evidence_rows_same_skill_are_independently_judged` | Pure | 1 accepted + 1 rejected row | skill is full evidence once (no double credit); rejected row still retrievable |
| TC-08 | `test_evidence_state_vocabulary_is_enforced` | DB-guarded | insert an unknown state | constraint violation (after P-03) |
| TC-09 | `test_run_from_bundle_does_not_auto_promote_spans` | Pure (fake repo) | frozen bundle with spans | spans persisted as unverified; status not `linked` before acceptance |
| TC-10 | `test_evidence_attachment_does_not_fabricate_user_skill` | Pure (fake repo) | evidence for a claim that is not in `skills[]` | no new `user_skills` row; drop is reported, not silent |

### 9.2 Downstream integrity

| # | Test | Kind | Given | Then |
|---|---|---|---|---|
| TC-11 | `test_rejected_evidence_never_increases_fit` | Pure | same profile, evidence rejected vs absent | identical `fit_score` |
| TC-12 | `test_claimed_only_category_preserved_for_unverified_evidence` | Pure | matched skill, unverified evidence | category exactly `matched_claimed_only` |
| TC-13 | `test_unmatched_claims_never_become_missing` | Pure | `skill_id=None` claims | all appear in `unmatched_user_claims`; none in `missing` |
| TC-14 | `test_four_categories_are_exhaustive_and_disjoint` | Pure | mixed profile | every requirement in exactly one of the three requirement categories; all unmapped claims in category four |
| TC-15 | `test_verification_reports_evidence_findings_without_rewriting` | Pure (mocked LLM off) | profile with a rejected-but-linked inconsistency | check reports FAIL/REVISE; `skill_gap`/`recommendations` objects unchanged (identity/equality) |

### 9.3 Technology (only after DR-02/DR-04; these tests must not presuppose a formula)

| # | Test | Kind | Given | Then |
|---|---|---|---|---|
| TC-16 | `test_technology_dedup_by_catalog_entity` | Pure | career C03 with 49 rows / 31 unique names | projected set has 31 entities; matching one entity adds at most one unit |
| TC-17 | `test_repeated_technology_mentions_do_not_increase_contribution` | Pure | claim mentioning Python 5 times | same score as one mention |
| TC-18 | `test_technology_proficiency_is_ignored` | Pure | technology claim with "expert" | identical to no proficiency |
| TC-19 | `test_technology_never_creates_skill_match` | Pure | profile with technologies only | skill categories all unchanged vs empty profile |
| TC-20 | `test_technology_aggregation_respects_selected_option` | Pure | reference vectors for the chosen option (A/B/B'/C) | exact expected score/coverage; fails loudly if a different formula is used |
| TC-21 | `test_competency_score_unchanged_by_technology_reporting` | Pure | Option C or D | `fit_A` bit-identical to the pre-change calculator |
| TC-22 | `test_snapshot_fingerprint_includes_technology_when_scored` | Pure | changed `TECHNOLOGY` rows | fingerprint changes (after P-12) |
| TC-23 | `test_evaluation_artifact_reports_no_technology_weight_when_unscored` | Pure | existing runner config | `TECHNOLOGY_NOTE` still asserted until scoring is versioned |

### 9.4 Integration

| # | Test | Kind | Given | Then |
|---|---|---|---|---|
| TC-24 | `test_end_to_end_evidence_rejection_does_not_overstate_fit` | DB-guarded, mocked LLM | CV with self-reported only | recommendation for that career shows the skill as claimed-only, not evidenced |
| TC-25 | `test_b2_and_f_apply_the_same_evidence_standard` | Pure (both pipelines, shared bundle) | one frozen bundle | an unsupported claim is classified the same way by B2 validation and by the production gate |

`TC-01` is the highest-value test in this list: it is the literal regression test for the defect the
stage instruction was written to resolve, and it needs no database.

---

## 10. Readiness implications for Stage 3.4

### 10.1 Gate status

| Gate | Status | Basis |
|---|---|---|
| Deterministic scoring is single-source and pure | **PASS** | F-08, F-09, F-10, F-19 |
| Four frozen skill-gap categories preserved exactly | **PASS** | F-10, TC-14 proposal |
| Verification reports without rewriting | **PASS** | F-11, F-20 |
| Evidence acceptance implemented as decided | **FAIL** | E-01, E-02, E-03, M-01, M-03 |
| Claim / verified / rejected / unresolved distinguishable | **FAIL** | E-04, E-05, M-04 |
| Activity-derived candidate pipeline | **FAIL (absent)** | E-13, P-14..P-16 |
| Technology contribution specified and implemented | **FAIL (conflicting + absent)** | E-06..E-09, T-01..T-06 |
| Documentation consistent with code | **FAIL** | DOC-01..DOC-18 |
| Evaluated with an isolated DB and green regression suite | **NOT VERIFIED** | No DB access, no tests run; Stage 3.3 audit records 2 failing tests |
| Reproducibility covers all scoring inputs | **FAIL if technology is scored** | E-14, F-17 |

**Conclusion: NOT READY for Stage 3.4.** The blockers are decisions and one small, well-scoped
implementation slice - not missing architecture.

### 10.2 What could NOT be verified in this stage

* Runtime behavior of any code path (no execution).
* Actual database contents, including whether `TECHNOLOGY` and `OCCUPATION` in the live DB match
  either workbook version (`NOT VERIFIED`; the workbook itself differs from HEAD uncommitted).
* Whether the deployed `career_intelligence` database has the same `technologies` rows as the
  inspected workbook.
* Test suite status (no test run; the last recorded offline suite result is
  `431 passed, 21 skipped, 2 failed` per `STAGE_3_3_E2E_AUDIT.md:11`, not reproduced here).
* LLM extraction fidelity (no live call; prompt-only reading).

### 10.3 Minimum viable sequence to unblock Stage 3.4

1. Researcher resolves **DR-01** (does the instruction supersede the freeze?) and **DR-02/DR-03**
   (aggregation and weight) or explicitly defers technology scoring out of Stage 3.4.
2. Researcher resolves **DR-07** and **DR-09** (which evidence origins may be accepted; how the
   state is stored).
3. Implement P-01..P-06 plus TC-01..TC-15, with the calculator untouched.
4. If technology is in scope: DR-04/DR-05/DR-06, then P-08..P-12 and TC-16..TC-23.
5. Update the documentation conflicts (DOC-01..DOC-18) **after** the decisions, so the documents
   record decisions rather than this report's guesses.
6. Run the isolated, opt-in DB-backed integration check and the offline regression suite; report
   actual results.

### 10.4 What must not happen next

* No default formula, weight, or denominator may be introduced by an implementer.
* No evidence may be promoted on the strength of a self-report or an unverified LLM sentence,
  including on the B3/F evaluation path.
* No change to `compute_career_fit()`, the four categories, the 10 careers, or the OKB without
  explicit approval.

---

## Appendix A - Read-only verification log

Commands executed (read-only; no DB, no LLM, no tests):

| Command | Purpose | Result |
|---|---|---|
| `git status --porcelain=v1` | establish working-tree basis | 23 modified, 15 deleted, 19 untracked paths |
| `git log --oneline -5` | pin HEAD | HEAD `49afc0c` |
| `git diff --stat -- backend/app data/ docs/` | scope of uncommitted change | 31 files, +534 / -5051 |
| `git diff -- backend/app/agents/profile_agent.py backend/app/repositories/evidence_repository.py` | confirm `run_from_bundle` is new | confirmed; `run_from_bundle` added in the working tree |
| `git diff -- backend/app/agents/verification_agent.py` | confirm no evidence-acceptance check was added | confirmed; changes are semantic-retry only |
| `git show HEAD:docs/design/T3_DATA_MODEL_AND_PIPELINE_CONTRACT.md` | read deleted contract | read-only |
| `git show HEAD:docs/audits/T4_OKB_READINESS_AUDIT.md` | read deleted technology findings | read-only |
| `python -c "openpyxl.load_workbook(..., read_only=True, data_only=True)"` | count TECHNOLOGY / CAREER / CAREER_OCCUPATION / SKILL rows and name-ID multiplicity | results in 5.1 |
| `Get-FileHash ... -Algorithm SHA256` | pin inspected OKB artifact | hashes in 0.3 |
| `git show HEAD:data/...xlsx` (binary-safe via `cmd /c`) + openpyxl | compare HEAD vs worktree sheets | `TECHNOLOGY` identical; OCCUPATION/COMPETENCY_UNIT/STATUS_AUDIT/TASK differ |

Explicitly **not** executed: `pytest`, `stage3_smoke.py`, `import_kb.py`, `okb_migrations.py`, any
DB connection, any LLM call, any formal experiment.

## Appendix B - Technology sheet summary (supporting data for section 5)

| Career | Rows | Unique names | Notes |
|---|---|---|---|
| C01 | 25 | 25 | 2 occupations |
| C02 | 24 | 24 | 2 occupations |
| C03 | 49 | 31 | 3 occupations; 18 names duplicated across occupations |
| C04 | 19 | 19 | 2 occupations |
| C05 | 11 | 11 | 5 occupations |
| C06 | 19 | 19 | 2 occupations |
| C07 | 44 | 38 | 3 occupations; 6 names duplicated |
| C08 | 14 | 14 | 2 occupations |
| C09 | 10 | 10 | 3 occupations |
| C10 | 17 | 17 | 3 occupations |

Worst-case `n_tech` ratio (dedup applied): C03 (31) / C09 (10) = 3.1x. Under Option B this alone
produces a systematic cross-career score difference for identical candidates.

## Appendix C - Symbols

| Symbol | Meaning |
|---|---|
| `R(c)` | required competency skills of career `c` (from `career_skills`) |
| `T(c)` | deduplicated technology entities associated with career `c` |
| `w_i` | competency weight = base(evidence_class) x confidence_multiplier |
| `v_t` | binary technology support in {0,1} |
| `n_tech` | size of `T(c)` |
| `w_T` | technology weight (unresolved) |
| `beta` | technology share of a convex mix (unresolved) |
| `fit_A` | current competency-only career fit |

---

**End of report. No implementation, test, database, or OKB change was performed. Awaiting explicit
researcher approval before any proposed change.**
