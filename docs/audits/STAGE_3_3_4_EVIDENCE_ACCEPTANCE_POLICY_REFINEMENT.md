# Stage 3.3.4 — Evidence Acceptance Policy Refinement

**Status (Stage 3.3.4, historical):** READ-ONLY POLICY PROPOSAL COMPLETE. In Stage 3.3.4, no source, test, schema, migration, database, OKB, or other existing document was changed.
**Date:** 2026-11-14
**Role:** research-policy refinement (read-only), amended by a documentation-only decision freeze
**Instruction:** `instruction.md` — Stage 3.3.4; `instruction.md` — Stage 3.3.5
**Immediate predecessor:** `docs/audits/STAGE_3_3_2_RESEARCH_DECISION_FREEZE.md` (Stage 3.3.3 report is absent; see §0.7)

**Stage 3.3.5 update (2026-11-14):** POLICY DECISION STATUS — **CLOSED** (`D-01`–`D-17` approved; see §11). IMPLEMENTATION READINESS — **CONDITIONAL** (`B3`, `B4`, cross-path integration, and implementation-level decisions remain open). The original Stage 3.3.4 findings, analysis, and limitations are preserved.

---

## 0. Scope, Method, and Evidence Basis

### 0.1 What this report is

This report refines the five unresolved or under-specified parts of **Blocker B2** from
`STAGE_3_3_2_RESEARCH_DECISION_FREEZE.md` §14.2:

1. semantic PASS authority and decision mechanism;
2. accepted evidence without an explicit skill claim;
3. the operational boundary between self-report and activity-based evidence;
4. when certification evidence is sufficient;
5. evidence deduplication and duplicate-credit prevention.

It converts the approved decisions and the inspected implementation into a policy proposal that the
researcher can approve, amend, or reject. It does **not** implement anything and does **not** decide any
research question on the researcher's behalf.

**Stage 3.3.5 note:** the researcher has since approved `D-01`–`D-17`, with the amendments recorded in
§11. This section remains the historical statement of scope, not a claim that the policy was still open
after Stage 3.3.5.

### 0.2 What this report does not do

| Prohibited action | Status in this stage |
|---|---|
| Modify source, tests, schemas, migrations, database, OKB workbook, or existing documentation | **Not done** |
| Implement an acceptance gate, verifier check, migration, or UI | **Not done** |
| Execute a database read/write, import, rebuild, or synchronization | **Not done** |
| Make a live LLM call or run a formal experiment | **Not done** |
| Change the four skill-gap categories or any approved research decision | **Not done** |
| Invent acceptance thresholds, confidence scores, revision limits, or retention periods | **Not done** |
| Treat Stage 3.3.2 or 3.3.3 recommendations as approved decisions | **Not done** |

### 0.3 Method

* Static reading of the working tree (`backend/app`, tests, SQL backup, configuration).
* Read-only inspection of the workbook with `openpyxl` (`read_only=True`, `data_only=True`).
* No application code path was executed. Every "current behavior" statement is a **source-code reading**,
  not an observed runtime result.
* No database was opened. Database contents are **NOT VERIFIED**.
* No test was executed in this stage. Test status is **NOT VERIFIED**.

### 0.4 Finding labels

| Label | Meaning in this report |
|---|---|
| **CONFIRMED** | Directly supported by an approved decision or by inspected source. |
| **APPROVED** | Explicitly approved by the researcher and binding. |
| **PROPOSED** | A policy recommendation awaiting approval. Not binding. |
| **UNRESOLVED** | Requires researcher judgment; alternatives and trade-offs are given. |
| **CONFLICT** | Existing code or documentation disagrees with an approved decision. |
| **NOT IMPLEMENTED** | Required behavior is absent from the inspected implementation. |
| **NOT VERIFIED** | Cannot be established by read-only inspection. |

### 0.5 Term disambiguation: Blocker B2 versus experiment configuration B2

This report uses **B2** to mean the Stage 3.3.2 §14.2 blocker:

> Approval of the acceptance criteria per source and the PASS authority
> (`UR-02`, `UR-07`, `REC-01`, `REC-02`).

It does **not** mean the evaluation configuration `B2` (LLM + complete OKB relationship sets, no
deterministic gate). The experiment configuration is absent from this report except where the evaluation
harness is cited for comparison. The frozen experiment set `B0/B2/B3/F` is unchanged.

### 0.6 Working-tree basis

| Item | Value |
|---|---|
| Branch HEAD | `49afc0c` |
| Working tree | **dirty** with uncommitted work from earlier stages; all preserved untouched |
| OKB workbook inspected | `data/occupational_knowledge_base_verified_v1_0.xlsx` (working-tree copy) |
| Workbook sheets | 18 sheets, including `SKILL`, `TECHNOLOGY`, `CAREER_SKILL` |
| `SKILL` content | 87 canonical skills; names are capability labels, not tool names |
| `TECHNOLOGY` content | 120 records, 63 distinct technology names |
| Database parity with workbook | **NOT VERIFIED** — no database was opened |
| Actual LLM extraction behavior on real CVs | **NOT VERIFIED** — no live call was made |
| Current test status | **NOT VERIFIED** — no test was executed |

### 0.7 Missing Stage 3.3.3 report — explicit limitation

No file matching Stage 3.3.3 exists in the working tree, in Git history, in the stash, or under a
variant filename. This report therefore **does not claim to inherit any Stage 3.3.3 conclusion**. It
treats the Stage 3.3.2 B2 blocker definition and the current Stage 3.3.4 instruction as the baseline.

If a Stage 3.3.3 report exists outside this working tree, its findings must be merged before the
researcher approves this proposal. This is a **traceability limitation**, not a reason to invent the
missing content.

---

## 1. Executive Summary

### 1.1 Verdict

> **STAGE 3.3.4 VERDICT (HISTORICAL): POLICY PROPOSAL READY FOR RESEARCHER REVIEW — B2 WAS NOT CLOSED.**

**Stage 3.3.5 update:** the researcher has now approved `D-01`–`D-17`. The **policy decision status is
CLOSED**; the **implementation readiness status remains CONDITIONAL** because `B3`, `B4`, cross-path
integration, and implementation-level choices are still open. See §11 for the binding decision register.

The five areas can be specified as a coherent policy without changing any approved decision. However,
the policy cannot be implemented as a purely deterministic mechanism with the current OKB. The
Occupational Knowledge Base contains abstract capability names but **no skill definitions, no skill
aliases, no certification catalog, and no course catalog**. Therefore:

* structural evidence checks can be deterministic;
* semantic relevance, inference validity, and certification scope **cannot** be deterministically
  proven from the current OKB;
* an LLM judgment cannot be treated as automatically correct;
* the researcher must choose how semantic judgments acquire authority.

### 1.2 The five main findings

1. **Semantic PASS cannot rest on a single LLM proposal.** The approved four-dimension rubric requires
   source traceability, semantic relevance, inference validity, and evidence sufficiency
   (`design-freeze.md:238-262`). Only the first is fully deterministic today. A mandatory structural
   gate plus an independent semantic adjudication mechanism is required; otherwise an LLM
   hallucination can become `matched_evidenced`, contradicting `RD-03`.

2. **Accepted evidence without an explicit claim is already an approved rule but is structurally
   impossible in the current code.** `design-freeze.md:278-281` permits it, yet evidence can only be
   attached to an existing `user_skills` row by surface-text matching
   (`profile_agent.py:173-181`). A CV activity that demonstrates a canonical skill but omits the Skills
   section is silently dropped.

3. **Self-report is a property of the claim's content, not of the CV's author or section.** A
   candidate-authored activity sentence is not automatically self-report; a "Familiar with X" line under
   Experience is self-report. The policy needs content-based classification, not reliance on the LLM's
   `evidence_type` label.

4. **Certification sufficiency is the hardest unresolved area.** The current extraction schema has no
   certification scope field (`profile_agent.py:55-56`), the OKB has no certification catalog, and the
   approved evidence-sufficiency dimension expects a concrete action/output. A certificate title alone
   is a credential, not demonstrated application. The researcher must decide whether explicit
   credential scope can itself satisfy sufficiency, or whether corroborating application is required.

5. **Deduplication must be split into two problems.** Evidence-record identity and unique-skill scoring
   are different. The current tuple dedup
   (`user_skill_id`, normalized `evidence_type`, normalized `description`, exact `url`;
   `user_repository.py:245-247`) suppresses exact repeats only. It does not implement the approved
   `(activity_id, canonical skill_id)` rule (`design-freeze.md:149-155`), cannot recognize paraphrases,
   and ignores source identity. A hybrid source-identity policy is proposed, but it depends on the B3/B4
   storage and span decisions.

**Stage 3.3.5 update:** these five findings describe the code as inspected in Stage 3.3.4 and remain
valid. The researcher's decisions in §11 close the policy questions but do not change the code findings.
In particular, `D-13`/`D-14` replace the proposed hybrid deduplication with a simplified
CV-plus-canonical-skill contribution rule, and `D-08` defines certification sufficiency by certificate
title or description rather than the tiered application rule proposed in §6.7.

### 1.3 Binding, proposed, and unresolved

| Class | Count | Meaning |
|---|---|---|
| Previously approved and binding | 13 | Cannot be reopened here; see §2.1 and §9.1 |
| Proposed policies in this report | 12 | Recommendations awaiting approval; see §9.2 |
| Researcher decisions approved in Stage 3.3.5 | 17 | `D-01`–`D-17`; binding for implementation planning; see §11 |
| Deferred implementation details | 9 | B3/B4 or later engineering choices; see §9.4 |

At the end of Stage 3.3.4 these 17 decisions were unresolved. Stage 3.3.5 records the researcher's
approval of all 17, with the amendments identified in §11.4. Approval of the policy does not make the
mechanism implementation-ready; see §11.6.

### 1.4 Minimum approval set to unblock an implementation stage

At minimum, the researcher must decide:

* `D-01` — semantic PASS authority;
* `D-02`/`D-03` — semantic adjudication mechanism;
* `D-04` — representation of evidence-derived skills;
* `D-08` — certification sufficiency basis;
* `D-13`/`D-14` — deduplication identity;
* `D-16` — evidence revision routing.

`B1` (the value of `wT`), `B3` (storage design / formula-freeze supersession), and `B4` (span retention)
remain separate blockers. This report does not resolve them.

---

## 2. Binding Baseline and Current Implementation

### 2.1 Previously approved and binding decisions

The following are not open for re-decision in Stage 3.3.4. They are restated only to anchor the policy.

| ID | Binding decision | Source |
|---|---|---|
| `B-01` | Evidence may come from work experience, projects, education, certifications, and other relevant sources, each with its own acceptance criteria. | `RD-01`, Stage 3.3.2 §1.2 |
| `B-02` | Evidence **candidates** are not accepted evidence. PASS may become accepted; REVISE is not accepted; FAIL must not contribute to `matched_evidenced`. | `RD-02` |
| `B-03` | A self-reported skill or an arbitrary LLM-generated evidence description must never automatically become accepted evidence. | `RD-03` |
| `B-04` | Exactly four skill-gap categories are preserved: `matched_evidenced`, `matched_claimed_only`, `missing`, `unmatched_user_claims`. No priority, tier, or proficiency gap. | `AGENTS.md` §§5, 6.1; `design-freeze.md:273-277` |
| `B-05` | Accepted evidence may support `matched_evidenced` even without an explicit Skills-section claim. | `design-freeze.md:278-281` |
| `B-06` | Each Activity → Skill candidate is checked for traceability, semantic relevance, inference validity, and evidence sufficiency. Overall PASS requires all four PASS; FAIL takes precedence over REVISE; REVISE applies only when no dimension is FAIL and at least one is REVISE. | `design-freeze.md:238-256` |
| `B-07` | The verifier reports findings and never silently rewrites evidence. Revision is capped, responsible-component-only, and re-verified. Exhausted or unowned REVISE ends non-passing and grants no evidence credit. | `AGENTS.md` §6.2; `design-freeze.md:257-262` |
| `B-08` | At most one accepted Activity–Skill credit exists for the same stable `activity_id` and canonical `skill_id`. A repeated extraction resolves to the same activity identity; a distinct activity may independently evidence the same skill; do not merge distinct activities solely because their wording is similar; reuse of the same source excerpt across different activity records must not create additional credit. | `design-freeze.md:149-155` |
| `B-09` | Technology claims and competency claims are separate. A technology mention alone is not competency evidence and must not affect the four categories. Technology-to-competency mapping is optional and provenance-backed. | `design-freeze.md:54-57, 113-120, 169-184`; `RD-05`/`RD-06` |
| `B-10` | `compute_career_fit()` is the sole source of career-fit calculations. Do not create a competing implementation. | `AGENTS.md` §4; `design-freeze.md:269-272` |
| `B-11` | No numeric acceptance threshold, confidence score, priority score, or new revision cap may be invented. | Stage 3.3.4 instruction §1; `AGENTS.md` §6.1 |
| `B-12` | CV source spans are stored only temporarily during verification; afterwards minimal traceability references are retained. Exact fields, retention, and deletion remain `B4`. | `RD-09` (principle) |
| `B-13` | The original T1 boundary authorized only activity-derived evidence. Stage 3.3.2 §1.3 treats `RD-01` as the separate approval required to lift that boundary. If the researcher does not regard `RD-01` as binding, only activity-derived evidence may be accepted and Sections 6–7 are out of scope. | `design-freeze.md:142-150`; Stage 3.3.2 §1.3 |

### 2.2 Current implementation facts

| # | Current behavior | Source | Consequence for this policy |
|---|---|---|---|
| `I-01` | The extraction schema is a flat `evidence[]` array. Each item has a surface `claimed_skill` string, `evidence_type`, free-text `description`, and optional `url`. It has no canonical skill ID, no source-row reference, and no span offsets. | `profile_agent.py:44-57` | The evidence object cannot carry canonical skill identity independently of a claim. |
| `I-02` | `run_from_bundle()` turns every frozen span into `evidence_type="other"` and sets `candidate_skill_id=None`. | `profile_agent.py:98-118` | The evaluation path has uniform, uninformative typing and no canonical normalization for evidence. |
| `I-03` | Evidence is attached only when its `claimed_skill` matches a persisted `user_skills` row after case/whitespace normalization. If no row exists, the evidence is silently skipped. | `profile_agent.py:149-181` | Evidence without an explicit claim is lost. This directly conflicts with `B-05`. |
| `I-04` | `add_skill_evidence()` de-duplicates on `(user_skill_id, normalized evidence_type, normalized description, exact url)`. It ignores `source_table`, `source_id`, span, and canonical skill. | `user_repository.py:245-247` | Exact repeats are suppressed; paraphrases, cross-claim duplicates, and same-source duplicates are not. |
| `I-05` | Every successful evidence insert unconditionally sets `user_skills.evidence_status='linked'`. | `user_repository.py:250-268` | Acceptance is a side effect of insertion, not a decision. |
| `I-06` | `user_skill_evidence` has no acceptance status, reason, rule version, span fields, or verification outcome. `source_table` and `source_id` exist but are never populated on the extraction path. | `artifacts/backups/career_intelligence_schema.sql:485-494`; `profile_agent.py:182-187` | There is no place to record the policy outcome or provenance. |
| `I-07` | `user_skills` uniqueness is `(user_id, claimed_skill)` on the raw surface string. | `user_repository.py:211-233` | Casing or whitespace variants create duplicate claim rows; canonical skill identity is not the merge key. |
| `I-08` | `compute_career_fit()` gives full weight to `linked`, `claim_only_multiplier` (currently 0.5) to any other status, and zero to no match. It matches by canonical `skill_id`. | `career_fit_service.py:141-210`, especially `:178-183`; `backend/config/scoring_weights.yaml:19-51` | No formula change is required; the gate only has to make `linked` trustworthy. |
| `I-09` | `classify_skill_gap()` maps fit status 1:1 to the four categories and builds `unmatched_user_claims` from `skill_id IS NULL`. | `skill_gap_service.py:55-59, 100-157` | The category layer is correct; it is only as good as its input. |
| `I-10` | For every non-missing required skill, the gap engine looks up a matching `UserSkillOut` to populate `matched_user_claim`. | `skill_gap_service.py:113-118` | An evidence-only skill with no `user_skills` row would break this assumption unless the representation or gap logic is extended. |
| `I-11` | The career recommendation agent builds `UserSkillInput` only from `full_profile.skills`. | `career_recommendation_agent.py:132-135` | Evidence-derived skills must reach this list (or an equivalent effective-skill view) or they are invisible to fit. |
| `I-12` | The Verification Agent never reads `user_skill_evidence` or the five source tables. Its `evidence.*` checks are OKB provenance checks. | `verification_agent.py:630-688` | No user-evidence verification exists today. The check name is misleading. |
| `I-13` | Semantic review already treats an unavailable or invalid LLM result as `REVISE`, not PASS. | `verification_agent.py:470-478, 596-605` | This is a usable precedent for the proposed semantic gate. |
| `I-14` | Revision routing recognizes only `recommendation.*`, `skill_gap.*`, and `roadmap.*`. There is no evidence target. | `career_workflow.py:345-376` | Any new `evidence.*` REVISE would terminate as `VERIFICATION_FAILED`, not be corrected. |
| `I-15` | The existing revision cap is configurable, default 2, minimum 0. | `core/config.py:47, 62`; `career_workflow.py:405-410` | This is current behavior, not a proposed cap. No new cap is invented. |
| `I-16` | The `B2` evaluation baseline validates spans structurally only and explicitly labels this "structural source trace only, not semantic proof". | `baseline_inference.py:103-119, 291-339` | The baseline is not a semantic verifier and must not be cited as one. |

### 2.3 Current OKB constraints that shape the policy

Read-only workbook inspection establishes:

| Constraint | Measurement | Consequence |
|---|---|---|
| Skills are abstract capability names | 87 rows such as `Programming` (`S065`), `Database Design` (`S034`), `Framework/Library Utilization` (`S040`), `Web Performance Optimization` (`S087`) | A CV span such as "Developed a REST API" may not contain the canonical name. Lexical matching alone would under-credit valid evidence. |
| No skill definitions or aliases | `SKILL` columns are `skill_id, canonical_name, skill_group_id, status` | The system cannot deterministically decide semantic entailment from the KB. |
| Technology names are separate | `Node.js` (`T020`, `T037`) and `PostgreSQL` (`T021`, `T042`) appear in `TECHNOLOGY`, not in `SKILL` | They can support the technology track, not become canonical competency skills. |
| Duplicate technology names across records | Same name appears under different `technology_id` values | `technology_id` is not canonical identity; a canonical catalog/alias layer is required (`RD-06`). |
| No certification catalog or scope mapping | No certification sheet or scope field in the OKB | Certification scope cannot be verified deterministically without a new approved artifact or CV scope text. |
| No course catalog | No education-course mapping in the OKB | A degree title alone cannot establish specific skills; only described coursework/thesis can. |

### 2.4 The central structural gap

The blocker is not merely "which rule should the verifier apply." The current evidence object lacks:

1. canonical skill identity independent of a user claim;
2. stable source-row identity;
3. span identity;
4. an acceptance state distinct from insertion;
5. a semantic adjudication record.

A policy can be written today, but it cannot be implemented without extending the evidence contract. That
extension is a **B3/B4 storage decision**, not a Stage 3.3.4 decision.

---

## 3. Semantic PASS Authority and Decision Mechanism (Section 2.1)

### 3.1 The problem

The approved rubric requires four independent dimensions. With the current OKB:

* source traceability is deterministic;
* semantic relevance is not;
* inference validity is not;
* evidence sufficiency is only partly deterministic.

If the system treats an LLM's "this activity demonstrates skill X" as PASS, then an LLM hallucination
becomes `matched_evidenced`. That contradicts `RD-03` and the intent of `B-03`. If the system refuses all
semantic judgments, almost no activity evidence can pass because canonical skill names are abstract. The
policy must therefore separate **proposal**, **structural validation**, **semantic adjudication**, and
**acceptance**.

### 3.2 Responsibility split

| Actor | May do | Must not do | Output |
|---|---|---|---|
| **LLM candidate producer** (Profile Agent extraction / activity-candidate generation) | Propose a canonical `skill_id` from the supplied catalog; cite a source record and exact span; propose an evidence type; propose technology mentions; give a short rationale | Set acceptance status; set `evidence_status='linked'`; assign fit or gap; invent a skill ID or source text; infer from general knowledge; create a claim not present in the CV | Candidate proposal only |
| **Deterministic acceptance gate** | Verify ownership, source existence, span extractive presence, canonical ID, allowed type, self-report classification, duplicate identity, certification name/issuer presence, date consistency, URL format, technology alias | Accept on semantic assertion alone; silently upgrade REVISE; rewrite the source; invent thresholds | Acceptance state + reason + provenance |
| **Verification Agent** | Independently recompute structural conditions; check the semantic adjudication record; check traceability, dedupe, category integrity, and technology separation; report PASS/REVISE/FAIL | Trust the gate's record without recomputation; silently rewrite any candidate; treat an unavailable semantic check as PASS | Findings only |
| **Orchestrator** | Route a REVISE to the responsible component; re-run verification; enforce the existing cap | Create a second revision budget; route to an unrelated component; hide a terminal failure | Status + revision target |
| **Deterministic fit/gap** | Consume accepted effective skills; compute fit and the four categories | Perform evidence interpretation; add evidence-based multipliers or priorities | Unchanged fit/gap result |

### 3.3 Which conditions can be validated deterministically

| Check | Deterministic today? | Basis / limitation |
|---|---|---|
| Candidate belongs to the user | **Yes** | `user_id` on every source row; existing repository ownership checks. |
| Source row exists | **Yes** | `source_table` + `source_id` can be resolved; currently unpopulated. |
| Span is extractively present in the source text | **Yes**, with normalization | Exact/normalized substring check; requires the temporary span store (`B4`). |
| Canonical `skill_id` exists in the OKB | **Yes** | `rs.get_all_skills()` / skill catalog. |
| `evidence_type` is on the allowed list | **Yes** | Existing enum. |
| Evidence is self-report rather than activity | **Partly** | Content-based rules can detect assertions of possession; the LLM's label alone is not authoritative. |
| One accepted credit per activity + skill | **Yes**, once activity identity exists | Depends on `B3`/`B4`. |
| Certification name/issuer present | **Yes** | Schema-level presence. |
| Certification scope covers the skill | **No** | No certification catalog; title interpretation needs external knowledge or an approved mapping. |
| Credential URL format | **Yes** | Format check only; no external fetch. |
| Date consistency (issue before expiry, not future) | **Yes** | Deterministic comparison; this is not an expiry policy. |
| Semantic relevance of the activity to the skill | **No** | No skill definitions/aliases in the OKB. |
| Inference validity ("does the skill follow?") | **No** | Requires judgment; tool mention alone is insufficient. |
| Evidence sufficiency ("concrete action/output?") | **Partly** | Presence of an action/output can be detected structurally; whether it is sufficient is semantic. |
| Technology alias match | **Yes**, once a catalog exists | Catalog is not implemented (`RD-07`). |
| Technology applied vs merely listed | **Partly** | "using X" plus an action is stronger than a bare list; final judgment remains semantic. |
| Practical proficiency | **No** | Not in scope; the KB has no proficiency levels, and no policy authorizes a new one. |
| Credential authenticity / external validity | **No** | Out of approved research scope unless explicitly authorized. |

### 3.4 Proposed semantic decision mechanism

The following is a **PROPOSED** architecture. It is designed so that no single LLM output can create
accepted evidence.

#### Stage 1 — Proposal

The producer emits a structured candidate with:

* canonical `skill_id` (from the closed supplied catalog);
* source record reference (`source_table` + `source_id`, or the approved activity identity);
* exact source span;
* proposed evidence type;
* optional technology mentions;
* a rationale that cites the span, not general knowledge.

The proposal has no acceptance authority.

#### Stage 2 — Deterministic structural gate

The gate runs all deterministic checks in §3.3. Outcomes:

* any structural check is contradicted or impossible → `FAIL`;
* a correctable omission exists (e.g., no issuer, source reference absent but recoverable) → `REVISE`;
* all structural checks pass → **structurally eligible**, not yet accepted.

#### Stage 3 — Semantic adjudication

The approved rubric requires semantic relevance and inference validity. The proposed mechanism is
**two-tier**:

* **Tier 1 — deterministic lexical/alias support.** If the span contains the canonical skill name or an
  approved alias in an action context, the semantic relevance check can pass without an LLM judgment.
  The OKB currently has no skill aliases, so this tier would require a new approved artifact.
* **Tier 2 — independent adjudication.** If Tier 1 does not apply, a mechanism distinct from the
  candidate producer must adjudicate. Options are a second LLM pass with a different role/prompt, a
  human reviewer, or an approved skill-definition/alias catalog. The adjudicator must cite the exact
  span and canonical ID. Disagreement or unresolved ambiguity → `REVISE`.

The researcher must choose the Tier 2 mechanism (`D-02`, `D-03`). No numeric confidence score is
proposed. The adjudication record must be stored with the evidence so the decision is auditable.

#### Stage 4 — Acceptance

Only after structural and semantic PASS may the gate create accepted evidence. `evidence_status` is
derived from the accepted set; it is never written directly by the producer. The Verification Agent then
independently re-checks the acceptance.

### 3.5 How PASS, REVISE, and FAIL are determined

No new rule is needed. The approved rubric supplies the decision:

| Dimension | PASS | REVISE | FAIL |
|---|---|---|---|
| Traceability | Cited activity resolves to the sanitized source record | Missing reference that can be supplied | Record absent or contradictory |
| Semantic relevance | Described action/output supports the canonical skill meaning | Meaning is plausible but ambiguous | Unrelated activity |
| Inference validity | Skill follows from the action/output without relying on title, tool mention, or general assumption | The text could support it with clarification | A leap unsupported by the text |
| Evidence sufficiency | Attributable concrete action or output | Clarification could make it concrete | Bare assertion/tool list, absent, or irrecoverably insufficient |

Aggregation is also approved:

* all four PASS → **PASS**;
* any FAIL → **FAIL** (FAIL takes precedence);
* no FAIL and at least one REVISE → **REVISE**;
* REVISE is never treated as a pass;
* an unavailable semantic check is REVISE, not PASS (consistent with `verification_agent.py:470-478`).

No threshold, confidence value, or priority appears anywhere in this determination.

### 3.6 Worked example: "Developed a REST API using Node.js and PostgreSQL."

Assume this exact sentence is the description of one `user_projects` row. The producer proposes several
candidates, each independently checked.

#### Candidate inventory

| Candidate | Canonical ID | Track | Why it is proposed |
|---|---|---|---|
| Node.js | `T020` / `T037` (same canonical name; catalog must resolve to one entity) | Technology | The span names Node.js. |
| PostgreSQL | `T021` / `T042` (same canonical name) | Technology | The span names PostgreSQL. |
| Programming | `S065` | Competency | "Developed a REST API" describes an implementation action. |
| Framework/Library Utilization | `S040` | Competency | Node.js is used as a runtime/framework-like platform. |
| Database Management | `S035` | Competency | PostgreSQL is used in the delivered API. |
| Database Design | `S034` | Competency | Not described; using a database is not designing a schema. |
| Web Performance Optimization | `S087` | Competency | Not described; no performance work. |

#### Validation steps

1. **Ownership**: the project row belongs to the user. PASS.
2. **Source existence**: `source_table='user_projects'`, `source_id` resolves. PASS.
3. **Span extractive presence**: the sentence is present verbatim (after normalization) in the row
   description. PASS.
4. **Canonical IDs**: `T020`/`T037`, `T021`/`T042`, and `S065`/`S040`/`S035`/`S034`/`S087` exist in the
   supplied catalogs. PASS.
5. **Type classification**: the span describes an action ("Developed") and an output ("a REST API"), not
   a bare skill assertion. It is activity-based, not self-report.
6. **Dedupe**: one candidate per canonical skill/technology per source activity. PASS.
7. **Semantic adjudication**:
   * **Node.js technology support**: the span says the API was developed *using* Node.js. This is an
     applied mention, not a bare list. Under the proposed reuse-gate option, technology support PASSes.
     Under the alternative independent technology gate, the researcher must approve the rule (`TS-U1`,
     outside this stage).
   * **PostgreSQL technology support**: same reasoning. PASS under the reuse-gate option.
   * **S065 Programming**: the span describes implementing an API. This is a reasonable inference from
     the action, not from the tool name alone. Under Tier 2 adjudication it can PASS; under a strict
     Tier 1-only policy it would be REVISE because the word "Programming" is absent.
   * **S040 Framework/Library Utilization**: Node.js is a runtime; whether that counts as a
     framework/library is ambiguous. REVISE (clarification could resolve it).
   * **S035 Database Management**: "using PostgreSQL" shows use, not necessarily management
     (administration, tuning, backup). REVISE; if the adjudicator requires management actions, FAIL.
   * **S034 Database Design**: no schema, normalization, or data-model activity is described. FAIL.
   * **S087 Web Performance Optimization**: no performance activity is described. FAIL.
8. **Acceptance**: only candidates with all four PASS become accepted evidence. `S034` and `S087` do not.
   `S040` and `S035` remain pending. `S065`, Node.js, and PostgreSQL may be accepted if their semantic
   dimension passes.
9. **Scoring**:
   * Node.js and PostgreSQL each count once as technology support for their canonical entity, not once per
     `technology_id`.
   * Accepted competency evidence contributes at most one full-weight credit per required skill, even if
     multiple evidence records support it.
   * No technology support becomes competency evidence or enters the four skill-gap categories.
10. **No Skills section**: if the CV never lists `Programming`, the accepted `S065` evidence can still
    support `matched_evidenced` for a career that requires `S065`, because `B-05` permits it. The
    representation that makes this possible is discussed in Section 4.

#### What the example demonstrates

* Node.js and PostgreSQL are **technology supports**, not canonical skills. They become accepted
  technology evidence independently of each other, but they cannot directly become competency evidence.
* Competency candidates are evaluated independently; one activity can support several, but each needs
  its own PASS.
* Tool mention alone is not enough; the action "Developed a REST API" is what supplies the activity
  context. A bare "Skills: Node.js, PostgreSQL" line would not support any competency evidence.
* FAIL and REVISE are distinguishable without a numeric threshold.

### 3.7 What the Verification Agent must independently check

Proposed check families (names are illustrative; implementation must not reuse the existing KB-only
`evidence.*` names without disambiguation):

| Check | What it verifies | Failure consequence |
|---|---|---|
| `evidence.source_trace` | Accepted candidate's source row belongs to the user and the span is extractively present | FAIL if absent/contradictory; REVISE if recoverable |
| `evidence.acceptance_integrity` | Every `linked` skill has at least one accepted evidence; no `linked` skill has only rejected/REVISE rows; accepted rows reference real sources | FAIL |
| `evidence.semantic_decision` | A semantic adjudication record exists, cites the span and canonical ID, and is not the same unvalidated proposal | REVISE if missing/ambiguous |
| `evidence.type_classification` | Self-report vs activity classification matches the content, not merely the LLM label | REVISE/FAIL according to the rubric |
| `evidence.dedupe` | One accepted credit per activity + canonical skill; repeated tech mentions resolve to one entity | FAIL for duplicate credit |
| `evidence.certification_scope` | Name/issuer/scope conditions are met; no external verification claimed | REVISE/FAIL |
| `evidence.span_lifecycle` | Spans are deleted per `B4` after terminal status; minimal references remain | FAIL if retention policy is violated |
| `evidence.technology_separation` | Technology support never creates a competency claim, evidence, or gap category | FAIL |

The Verification Agent must recompute the deterministic conditions from stored references; it must not
trust the gate's own "accepted" flag. It must not silently mutate the candidate, and it must not treat an
unavailable semantic adjudicator as PASS.

### 3.8 Findings ledger — semantic authority

| ID | Statement | Label |
|---|---|---|
| `SA-01` | The four-dimension rubric is approved and requires all four PASS. | **CONFIRMED** |
| `SA-02` | Source traceability can be deterministic; semantic relevance and inference validity cannot be proven from the current OKB. | **CONFIRMED** (source/OKB reading) |
| `SA-03` | The current code has no user-evidence verification. | **NOT IMPLEMENTED** |
| `SA-04` | A single LLM verdict must not constitute PASS. | **PROPOSED** (recommended reading of `RD-03`) |
| `SA-05` | A mandatory deterministic structural gate is required. | **PROPOSED** |
| `SA-06` | Tier 2 semantic adjudication is required for non-anchored candidates. | **UNRESOLVED** |
| `SA-07` | Ambiguous semantic candidates are REVISE, not PASS. | **PROPOSED** (application of approved rubric) |
| `SA-08` | FAIL and REVISE follow the approved aggregation; no new threshold is introduced. | **CONFIRMED** (rubric) |
| `SA-09` | The existing semantic review's "failure → REVISE" behavior is a usable precedent. | **CONFIRMED** |
| `SA-10` | Node.js/PostgreSQL are technology names, not canonical skills. | **CONFIRMED** (workbook) |

---

## 4. Accepted Evidence Without an Explicit Skill Claim (Section 2.2)

### 4.1 Binding rule

`design-freeze.md:278-281` is explicit:

> Evidence-free competency claims can be `matched_claimed_only`; accepted activity-derived competency
> evidence can support `matched_evidenced` even without an explicit Skills-section claim. Technology
> mentions alone support neither.

This is binding. Any policy that requires an explicit Skills-section claim before evidence can be
accepted is a **new restriction** and is not adopted here.

### 4.2 Current limitation

The current pipeline cannot honor this rule:

1. The LLM extraction schema's `evidence[]` item identifies a skill only by surface `claimed_skill`
   (`profile_agent.py:44-57`).
2. `persist_extracted()` builds a map from normalized claimed text to `user_skill_id`
   (`profile_agent.py:149-181`).
3. If evidence's `claimed_skill` has no matching claim, the evidence is skipped
   (`profile_agent.py:173-181`).
4. There is no canonical `skill_id` on the evidence item and no source-row reference.
5. `run_from_bundle()` creates evidence only from the same `skill_mentions` list that creates claims
   (`profile_agent.py:98-118`), so it does not exercise the "evidence without claim" case at all.

**Consequence:** a CV that describes a project but has no Skills section can never reach
`matched_evidenced`, even when the activity clearly demonstrates a canonical skill. This is a direct
conflict with `B-05`, not a design preference.

### 4.3 Implementation-independent policy requirements

These requirements state **what must be true**, not how to store it.

| ID | Requirement |
|---|---|
| `R-01` | Every candidate carries a canonical `skill_id` independent of any `user_skills` claim row. |
| `R-02` | Candidate identity is `(user, canonical skill, source activity)`; surface claim text is not the identity key. |
| `R-03` | An accepted evidence-derived skill participates in the calculation as an **effective skill presence** for that canonical `skill_id`. |
| `R-04` | The system must not fabricate a user claim. If there is no explicit claim and no accepted evidence, the skill is not matched; if it is a career requirement, it is `missing`. |
| `R-05` | Explicit claims and evidence-derived presence merge at the canonical skill level, producing one effective skill entry for fit/gap. |
| `R-06` | Provenance is retained: the effective skill points to the accepted evidence, the source row, and the verification finding. |
| `R-07` | Rejected or REVISE-pending evidence creates no effective skill and no claim. |
| `R-08` | The four categories remain exactly four; evidence-only matching does not add a fifth category or relabel unmatched claims. |

### 4.4 Representation options — not chosen here

The instruction forbids selecting a database or schema design. The policy is storage-agnostic; these
options are recorded for `B3`.

| Option | Description | Advantage | Cost / risk |
|---|---|---|---|
| **A — Read-time derived union** | Compute an accepted-evidence skill set and merge it with `profile.skills` into the `UserSkillInput` list used by fit/gap. No new persistent user-skill row. | Least invasive; preserves claim/evidence distinction; no duplicate `user_skills`. | Every read path must use the union; the gap engine currently assumes a `UserSkillOut` for matched skills (`I-10`); provenance must be carried separately. |
| **B — Separate evidence-derived competency record** | Persist an explicit competency record linked to the accepted evidence and canonical skill; join at read time. | Clean audit trail; no synthetic claim. | New table/join; schema change; `B3` decision. |
| **C — Materialized `user_skills` row with origin** | Create one row per evidence-derived canonical skill, marked as evidence-derived rather than claimed. | Reuses existing read paths and `UserSkillOut`. | Risks blurring claim vs evidence; requires a unique key on `(user_id, skill_id, origin)`; `B3` decision. |

No option is recommended as decided. Option A is the least invasive policy-wise; Option B is the cleanest
audit-wise; Option C is the easiest for existing consumers but the most likely to confuse claims with
evidence.

### 4.5 Effect on career fit and skill-gap

The four-category truth table is unchanged:

| Explicit claim? | Accepted evidence? | Effective skill? | Category when required |
|---|---|---|---|
| Yes | Yes | Yes, linked | `matched_evidenced` |
| Yes | No (none/REVISE/FAIL) | Yes, not linked | `matched_claimed_only` |
| No | Yes | Yes, linked | `matched_evidenced` (binding `B-05`) |
| No | No | No | `missing`, if the skill is a career requirement |
| Yes, unmapped | Any | No canonical identity | `unmatched_user_claims` |
| No | Candidate failed/REVISE | No | No category; skill remains `missing` if required |
| Technology support only | n/a | Not a competency skill | Never enters any of the four categories |

Calculation effects:

* **Career fit:** add the effective skill as `UserSkillInput(skill_id=canonical, evidence_status='linked',
  proficiency=None)`. `compute_career_fit()` is unchanged. No proficiency bonus is invented for
  evidence-derived skills.
* **Skill gap:** the same `compute_career_fit()` result feeds the same four categories. The only schema
  consequence is that `matched_user_claim` may be `None` for an evidence-only skill; the current gap
  engine would need to accept that or receive a `UserSkillOut`-compatible representation (`I-10`).
* **Unmatched user claims:** unchanged. An evidence-derived skill is not a user claim and must not be
  inserted into `unmatched_user_claims`.
* **Multiple claims mapping to one skill:** one effective skill; the claim records remain for audit.
  `_best_user_match()` already prefers `linked` and then input order (`career_fit_service.py:130-138`).

### 4.6 Avoiding duplicate user-skill records

Proposed policy rules (implementation-independent):

1. Use the canonical `skill_id` as the merge key for the effective skill view.
2. Do not create a `user_skills` row from evidence unless Option C is explicitly approved.
3. Do not use `(user_id, claimed_skill)` as the evidence identity; it is a surface-string key and creates
   duplicates on casing/whitespace variants (`I-07`).
4. De-duplicate within the request before fit/gap, so one canonical skill appears once in the effective
   inputs.
5. Preserve original claim rows and original evidence candidates for audit; do not delete them to make
   the effective view unique.
6. If a claim and an evidence-derived skill merge, the effective entry is `linked` only if at least one
   accepted evidence exists; otherwise it is claim-only.
7. If two accepted evidence records support the same skill, the effective entry remains one; the evidence
   records remain two for traceability (see Section 7).

### 4.7 Worked example: no Skills section

CV text:

> Capstone project: built a Flask API with PostgreSQL and deployed it in Docker.

Assumed producer proposals:

| Candidate | Canonical ID | Semantic judgment (illustrative) | Outcome |
|---|---|---|---|
| Programming | `S065` | Building an API is an implementation action. | PASS (Tier 2) or REVISE (strict Tier 1) |
| Framework/Library Utilization | `S040` | Flask is a framework used to build the API. | PASS |
| Database Management | `S035` | PostgreSQL is used in the delivered application; management actions are not described. | REVISE |
| Containerization | `S013` | Docker deployment is described. | PASS |
| UI Implementation | `S085` | No UI is described. | FAIL |

If `S065`, `S040`, and `S013` are accepted, a career requiring them can classify them as
`matched_evidenced` even though the CV has no "Skills: ..." line. `S035` remains claim-free and pending,
so it creates no category. This is exactly what `B-05` requires.

### 4.8 Findings ledger — evidence without a claim

| ID | Statement | Label |
|---|---|---|
| `EC-01` | Accepted evidence may support `matched_evidenced` without an explicit claim. | **CONFIRMED** (`design-freeze.md:278-281`) |
| `EC-02` | Current code drops evidence with no matching claim. | **CONFLICT** with `B-05` |
| `EC-03` | Evidence has no canonical skill ID or source-row identity. | **NOT IMPLEMENTED** |
| `EC-04` | A storage-agnostic effective-skill requirement is specified in `R-01`–`R-08`. | **PROPOSED** |
| `EC-05` | Three representation options exist; none is selected. | **UNRESOLVED** (`D-04`) |
| `EC-06` | The gap engine currently assumes a matching `UserSkillOut`. | **CONFIRMED** (source reading) |
| `EC-07` | The four categories remain unchanged under evidence-only matching. | **CONFIRMED** |
| `EC-08` | Rejected/REVISE evidence with no claim creates no category and no claim. | **PROPOSED** (`D-05`) |

---

## 5. Self-Report Versus Activity-Based Evidence (Section 2.3)

### 5.1 Core principle

**Self-report is a property of what the statement claims, not of who wrote it or which CV section
contains it.**

A CV is authored by the candidate. That does not make every sentence self-report. A sentence that
describes an action, output, responsibility, or contribution is an **activity description** even though
the candidate wrote it. A sentence that asserts possession of a skill ("Familiar with Python", "Strong
leadership skills") is **self-report** even if it appears under "Experience".

At the same time, activity-based evidence is still **user-supplied and not externally verified**. The
gate checks that the span is extractively grounded in the source record and that the proposed skill
follows from the described action. It does not verify that the candidate actually did it. This limitation
must be disclosed; it is not a reason to call every CV sentence self-report.

### 5.2 Operational taxonomy

| Type | Definition | Examples | Evidence eligibility | Treatment |
|---|---|---|---|---|
| **Explicit skill-list claim** | An assertion that the candidate possesses a skill, usually in a list. | `Skills: Python, SQL, Docker` | Not evidence by itself | Normalize to canonical skills; no accepted evidence → `matched_claimed_only`; unmapped → `unmatched_user_claims`. |
| **General self-assessment** | A broad assertion of familiarity, strength, or interest without an action/output. | `Familiar with cloud platforms`; `Strong programming skills` | Not evidence | Claim if it maps to a canonical skill; otherwise unmatched. Never accepted on its own. |
| **Activity-based description** | A described action, responsibility, or contribution with an object/context. | `Built a REST API using Node.js and PostgreSQL` | Candidate | Four-dimension check; may PASS. |
| **Demonstrated deliverable** | A pointer to an artifact plus a described contribution. | `GitHub: github.com/x; implemented the auth module` | Candidate only if the contribution is described | A bare URL/link is insufficient; no external fetch; described contribution can be an activity candidate. |
| **Educational claim** | A degree, course, thesis, or coursework statement. | `BSc Informatics`; `Thesis: anomaly detection with Scikit-learn` | Degree alone: no; described coursework/thesis: candidate | Degree title alone does not evidence a specific skill; described applied work can. |
| **Certification claim** | A credential title, issuer, dates, URL. | `AWS Certified Solutions Architect` | Candidate under certification rules | Scope coverage must be established; existence alone is not practical proficiency (Section 6). |
| **Technology mention** | A tool/technology name, with or without an action. | `Node.js, PostgreSQL`; `using Docker` | Technology track only | Never creates competency evidence or a gap category; technology support is separate (`B-09`). |
| **Role/employment context** | Employer, title, dates, seniority only. | `Backend Developer, PT X, 2024–2025` | Not evidence by itself | Context; no skill candidate without an activity. |
| **Team/group statement** | A collective outcome with unclear individual contribution. | `Team project: built a payment service` | Candidate with ambiguity | `REVISE` unless the individual contribution is described. |

### 5.3 Classification procedure

Apply these questions in order, using the **content**, not the section heading:

1. Is the statement only a technology/tool name or list? → technology track; no competency evidence.
2. Does it assert possession, familiarity, or level without an action/output? → self-report claim;
   never accepted as evidence by itself.
3. Does it describe an action, output, responsibility, or contribution? → activity candidate; run the
   four checks.
4. Is it a degree or certification? → source-type candidate; apply education/certification rules.
5. Is it a link/artifact with no described contribution? → insufficient reference; `REVISE` or no
   candidate.
6. Is it only an employer, title, or date? → context; no skill candidate.
7. Is the individual contribution unclear? → `REVISE`; do not infer sole credit.
8. Is it a bare list of technologies? → technology track; no competency evidence.

`evidence_type` from the LLM is a **proposal**, not the authority. A line under `experience` labelled
`work_experience` that says "Familiar with Python" is still self-report. A project line labelled `other`
that says "developed and deployed an API" is still an activity description.

### 5.4 Realistic examples

| CV line | Classification | Treatment |
|---|---|---|
| `Skills: Python, SQL, Docker` | Explicit skill-list claim | Three claims; no evidence; normalize each. `matched_claimed_only` if matched and unaccepted; `unmatched_user_claims` if unmapped. |
| `Familiar with cloud platforms and CI/CD` | General self-assessment | Claim only if it maps to a canonical skill; no evidence. |
| `Backend Intern, PT X (2025): implemented REST endpoints in Node.js and wrote SQL queries` | Activity-based description | Candidate for `Programming`, `Framework/Library Utilization`, `Database Management`; each independently checked. |
| `Capstone: built a Flask API with PostgreSQL and deployed via Docker` | Activity-based description | Candidates as in §4.7. |
| `GitHub: github.com/example` | Demonstrated deliverable pointer only | Insufficient alone; no candidate. |
| `GitHub: github.com/example; implemented the authentication module` | Deliverable + described contribution | Activity candidate; source reference is the URL; no external fetch. |
| `BSc Informatics` | Educational claim | No specific skill evidence; context/claim only. |
| `Coursework: Database Systems — designed and normalized a schema in PostgreSQL` | Educational activity description | Candidate for `Database Design`; the action/output is described. |
| `AWS Certified Solutions Architect — Associate` | Certification claim | Scope coverage must be established; see Section 6. |
| `Worked at PT X as a developer` | Role context only | No activity; no candidate. |
| `Team project: built a payment service` | Team statement with unclear contribution | `REVISE`; ask for individual contribution. |
| `Technologies: Python, Java, C++` under a project | Technology list | Technology track; no competency evidence; a bare list is not an activity. |

### 5.5 Boundary cases

* **A candidate writes about their own work.** This is normal; it is not automatically self-report. The
  policy must not require third-party authorship, which would make all CV evidence inadmissible.
* **A candidate writes "I am proficient in X".** This is self-report regardless of section.
* **A project description repeats the tech stack.** Repeating `Node.js` five times does not create five
  technology supports or any competency evidence.
* **A course title without a description.** `Data Structures` alone is ambiguous; `REVISE` unless the
  description names the applied work.
* **A certification title without scope.** The title may be specific enough only if it explicitly names
  the skill; otherwise `REVISE`/insufficient (Section 6).

### 5.6 Findings ledger — self-report boundary

| ID | Statement | Label |
|---|---|---|
| `SR-01` | Self-report is content-based, not author- or section-based. | **PROPOSED** (policy principle) |
| `SR-02` | Explicit skill-list claims and general self-assessments are not evidence by themselves. | **CONFIRMED** (`RD-03`) |
| `SR-03` | Activity descriptions can generate candidates. | **CONFIRMED** (`RD-01`, `design-freeze.md:179-184`) |
| `SR-04` | A link alone is not evidence. | **PROPOSED** |
| `SR-05` | A degree title alone does not evidence a specific skill. | **PROPOSED** (source reading; no course catalog) |
| `SR-06` | Certification existence is not practical proficiency. | **CONFIRMED** (decision intent) |
| `SR-07` | Technology mentions are never competency evidence. | **CONFIRMED** (`B-09`) |
| `SR-08` | The LLM `evidence_type` label is not authoritative over content. | **PROPOSED** (`D-06`) |
| `SR-09` | Team contribution ambiguity is `REVISE`. | **PROPOSED** (approved rubric application) |

---

## 6. Certification Evidence Sufficiency (Section 2.4)

### 6.1 What the CV can and cannot establish

| Property | Establishable from the CV alone? | Notes |
|---|---|---|
| Certification name/title | **Yes** | `user_certifications.name` is required. |
| Issuer | **Yes, if stated** | `issuer` is nullable; absence impairs scope judgment. |
| Issue/expiry dates | **Yes, if stated** | Dates can be checked for internal consistency. |
| Credential URL | **Presence/format only** | Content and authenticity require external access. |
| Certification scope | **Only if the title or CV text states it** | The extraction schema has no scope field (`profile_agent.py:55-56`). |
| Skill coverage | **Only if explicitly named/entailed by scope text** | Otherwise requires external knowledge or an approved catalog. |
| Credential authenticity | **No** | External verification not approved. |
| Assessment/completion | **No** | External. |
| Practical proficiency | **No** | A certificate is not a performance sample. |
| Current validity/expiry policy | **No** | No expiry policy approved. |

### 6.2 Conditions for a certification to support a canonical skill

Proposed conditions (all must hold before acceptance):

| ID | Condition | Failure treatment |
|---|---|---|
| `C-01` | The canonical `skill_id` exists in the OKB. | FAIL |
| `C-02` | The certification record has a name. | FAIL if absent (schema requires it). |
| `C-03` | The issuer is present and identifiable. | REVISE if missing; scope cannot be judged reliably. |
| `C-04` | The certification's scope names or clearly entails the skill. | REVISE if ambiguous; FAIL if unrelated. |
| `C-05` | The scope is specific to the claimed skill; vendor adjacency is not enough. | FAIL/REVISE |
| `C-06` | Multi-topic/general certifications support only explicitly named skills. | Other skills: no candidate or REVISE. |
| `C-07` | No external fetch or credential validation is claimed. | If external verification is needed, it is out of scope. |
| `C-08` | Dates are internally consistent (issue before expiry; not future-dated). | FAIL/REVISE |
| `C-09` | No practical proficiency is inferred. | The output may say "evidenced by credential", not "proficient". |
| `C-10` | The acceptance basis (scope-only vs scope + application) is recorded if the tiered option is chosen. | Missing basis → incomplete record. |

### 6.3 Multi-topic or general certifications

Examples: `IT Fundamentals`, `Google IT Support`, `Python for Everybody`, `Microsoft Office Specialist`.

Policy options:

* **Only named skills**: the certification supports a canonical skill only if the title/scope explicitly
  names it. `IT Fundamentals` supports no specific skill by itself.
* **Context only**: the certification supports a claim but never accepted evidence.
* **REVISE**: ask for a scope statement or module list before judging.

The recommended policy is **only named/clearly entailed skills, ambiguity → REVISE**. This prevents a
general certificate from conferring a broad set of technical skills.

### 6.4 Missing or ambiguous scope

The current certification schema captures only `name`, `issuer`, dates, and `credential_url`. It has no
`scope` or `description` field. Therefore:

* if the scope is not in the title, the system cannot see it;
* interpreting a brand-name title requires external knowledge, which the verifier's semantic prompt
  explicitly forbids ("Do not infer facts from general knowledge", `verification_agent.py:35-39`);
* the safe outcome is `REVISE` (request scope/credential details), not automatic PASS.

This is a concrete reason certification sufficiency cannot be fully implemented without a schema or
catalog decision.

### 6.5 Credential URLs and external verification

* A URL can be checked for presence and basic format. This is deterministic.
* The system must not fetch the URL, verify the credential, or contact the issuer. No approved research
  decision authorizes external network verification; the same privacy/SSRF/reproducibility reasoning was
  applied to portfolio/GitHub links in Stage 3.3.2 §3.7.
* A URL that visibly contradicts the title can be flagged deterministically; otherwise authenticity is
  **NOT VERIFIED**.
* A URL never substitutes for scope or skill coverage.

### 6.6 Expired certifications

No expiry policy is approved. The instruction forbids inventing a retention or validity period.

| Option | Consequence | Status |
|---|---|---|
| Ignore expiry for acceptance | Simplest; expired credentials may still be credited; disclose as a limitation. | **PROPOSED** (no invented rule) |
| Treat past expiry as `REVISE` | Requires a current-date rule and a policy decision; could invalidate otherwise valid historical evidence. | **UNRESOLVED** |
| Treat expiry as context only | Does not affect acceptance; displayed to the user. | **UNRESOLVED** |
| Reject expired certifications | Strongest; invents a validity policy not approved. | **Not recommended without approval** |

Internal date contradictions (issue after expiry, future issue date) can be handled deterministically as
`FAIL`/`REVISE` without adopting an expiry policy.

### 6.7 The sufficiency-basis conflict

This is the central certification problem.

The approved rubric says evidence sufficiency PASSes only when the source describes an **attributable
concrete action or output**, not a bare assertion/tool list (`design-freeze.md:250-256`). A certificate
title is a credential, not an action/output. A literal application of the rubric means a certificate can
**never** PASS sufficiency on its own, even though `RD-01` names certifications as an evidence source.

There are three coherent resolutions:

| Option | Description | Advantage | Risk |
|---|---|---|---|
| **C-A — Credential scope as evidence** | A certification whose title/scope explicitly names or clearly entails the skill satisfies sufficiency. The credential is a third-party attestation of coverage, not proficiency. | Honors `RD-01`; simple; no application required. | Over-credit; a certificate is not a performance sample; scope may be inflated or general. |
| **C-B — Credential + application** | A certificate alone never PASSes; it supports a claim and may corroborate an activity-derived candidate. | Conservative; avoids over-credit; consistent with "not practical proficiency". | Certifications become mostly context; underuses `RD-01`; valid credentials may never reach `matched_evidenced`. |
| **C-C — Tiered basis** | Skill-specific certifications with explicit scope can PASS on scope; general/multi-topic certifications require a corroborating application. Record the basis (`scope` vs `application`). | Best balance; honors `RD-01` while limiting over-credit. | More complex; requires a basis field and a scope-quality judgment; the boundary between "specific" and "general" needs approval. |

**Recommendation (PROPOSED): `C-C`, with `C-03`/`C-04` mandatory and no external fetch.** The researcher
must choose; this report does not convert the recommendation into a decision.

**Stage 3.3.5 update:** this recommendation is **superseded**. `D-08` (see §11.3) adopts a researcher
amendment: a certification may support a skill when its description explicitly states the skill or its
title clearly identifies the skill; no additional practical application is required. `C-03`'s mandatory
issuer condition is superseded by `D-09`.

### 6.8 Findings ledger — certification sufficiency

| ID | Statement | Label |
|---|---|---|
| `CE-01` | A certificate proves possession of a credential, not practical proficiency. | **CONFIRMED** (decision intent) |
| `CE-02` | The current schema has no certification scope field. | **CONFIRMED** (source) |
| `CE-03` | The OKB has no certification catalog or scope mapping. | **CONFIRMED** (workbook) |
| `CE-04` | Scope coverage cannot be deterministic today. | **CONFIRMED** |
| `CE-05` | External credential verification is not authorized. | **PROPOSED** (scope reading) |
| `CE-06` | Expiry policy is unresolved. | **UNRESOLVED** (`D-12`) |
| `CE-07` | The rubric's sufficiency dimension conflicts with scope-only certification acceptance. | **CONFLICT / UNRESOLVED** (`D-08`) |
| `CE-08` | Tiered basis `C-C` is proposed, not approved. | **PROPOSED** |
| `CE-09` | General/multi-topic certifications cannot automatically support all topics. | **PROPOSED** |

---

## 7. Evidence Deduplication and Duplicate-Credit Prevention (Section 2.5)

### 7.1 Current behavior

`user_repository.py:245-247` defines the match as:

```text
user_skill_id = :usid
AND normalized(evidence_type) = normalized(:etype)
AND normalized(description) = normalized(:desc)
AND exact(url) = exact(:url)
```

This is **not literally exact matching**: it normalizes case/whitespace in description and type. It is a
normalized four-tuple. Its limitations:

* it excludes `source_table` and `source_id`;
* it excludes the canonical skill ID (it uses `user_skill_id`, which may not be canonical);
* it excludes span identity;
* it cannot detect paraphrases;
* it permits the same source excerpt to be stored again under a different user-skill row or different
  wording;
* it does not model an activity identity;
* it is coupled to the unconditional `linked` update, so one row is enough for full credit.

### 7.2 Two separate problems

| Problem | Question | Scope |
|---|---|---|
| **Evidence-record deduplication** | Is this the same evidence record/candidate, or a duplicate of an existing one? | Storage, audit, provenance |
| **Unique-skill scoring** | Does this skill get more than one credit in fit/gap? | Calculation, categories |

They must not be conflated. Preventing duplicate records does not by itself define scoring, and unique
scoring does not require deleting all duplicate evidence records (they may be legitimate corroboration).

### 7.3 Policy alternatives

| Policy | Mechanism | Advantages | Disadvantages |
|---|---|---|---|
| **P1 — Exact tuple** (current, normalized description) | Match on user-skill + type + normalized description + exact URL | Simple; suppresses exact repeats; no new storage | Misses paraphrases; ignores source/span/canonical skill; cross-claim duplicates survive; no activity identity |
| **P2 — Normalized text** | Normalize all text (case, whitespace, punctuation) and compare globally | Catches casing/punctuation variants; simple to reason about | Cannot catch paraphrase; may merge distinct activities that happen to share wording, violating `B-08`; no provenance |
| **P3 — Source-row + span + canonical skill** | Identity is the source activity (or row), the span, and the canonical skill | Aligns with `B-08`; preserves provenance; catches same-excerpt reuse; allows distinct activities | Requires stable activity/span identity (`B3`/`B4`); exact span may miss paraphrase; overlap policy needed |
| **P4 — Hybrid** | Source/activity identity first; normalized span hash within the same source; exact-tuple fallback for legacy rows; separate unique-skill scoring | Robust; handles paraphrase within one source; preserves legacy; separates the two problems | More rules; migration/backfill; span representation required; needs careful tests |

**Recommendation (PROPOSED): P4**, because it is the only option that satisfies `B-08` and remains
backward-compatible. It is not approved.

**Stage 3.3.5 update:** P4 is **superseded for the thesis** by `D-13`/`D-14` (§11.3). The approved
contribution rule uses CV identity plus canonical-skill identity, not activity/span identity. P4's
activity+span machinery is not adopted; evidence records may still be retained for audit, but only one
accepted record per CV and canonical skill contributes.

### 7.4 Required examples

#### Example 1 — same evidence paraphrased twice for the same skill

Source: one `user_experience` row.

* `Built REST API in Node.js`
* `Developed RESTful service using Node.js`

These are two descriptions of the same underlying activity. Under P4, both candidates may exist, but
only **one** accepted credit exists for `(activity identity, canonical skill)`. The second candidate is
linked to the same accepted credit or marked duplicate; it does not create a second credit.

#### Example 2 — one activity supporting two different skills

Source: one project row: `Built a Flask API with PostgreSQL and deployed it in Docker`.

Candidates: `S065 Programming`, `S040 Framework/Library Utilization`, `S013 Containerization`.

These are **different canonical skills**, so each may receive one accepted credit from the same activity.
The evidence span/activity is shared; the skill identity is different. Cross-skill dedup must not
suppress this.

#### Example 3 — the same skill demonstrated in two genuinely different projects

Project A: `Built a Flask API` → `S040`.
Project B: `Built a Django service` → `S040`.

These are distinct activities. `B-08` permits each to independently evidence `S040`. Two evidence records
may exist. For career fit, `compute_career_fit()` still awards **one** full credit for `S040` (one
requirement, one match). The second record is corroboration, not extra score. This distinction is
essential: *more evidence records do not mean more fit points.*

#### Example 4 — repeated technology mentions

CV mentions `Node.js` in the skills list, in two projects, and in a certification title.

Under `RD-06`, technology support is binary and at most once per canonical entity. All mentions resolve
to one canonical `Node.js` entity. Repeated mentions do not increase fit. `T020` and `T037` are the same
name and must resolve to one entity; `technology_id` is not the scoring key.

#### Example 5 — same excerpt reused across activity records

Two different activity records both quote `Developed a REST API using Node.js and PostgreSQL` from the
same source row. `B-08` says reuse of the same underlying source excerpt must not create additional
credit. Under P4, the same source row + overlapping span + canonical skill resolves to one credit. If the
records are genuinely different activities, do not merge them solely because the wording is similar.

#### Example 6 — same skill claimed under two surface strings

Claims: `Postgres` and `PostgreSQL`, both normalized to the same canonical skill. Two claim rows may
exist, but the effective skill view has one entry. Fit/gap must not treat them as two skills. The original
claims remain for audit; `unmatched_user_claims` must not contain a canonicalized claim.

### 7.5 Proposed hybrid requirements

| ID | Requirement |
|---|---|
| `DD-01` | Define a stable activity identity. Prefer an explicit activity record; if none exists, use `(source_table, source_id)` as a proxy and document the limitation. |
| `DD-02` | Define a span identity using normalized text plus offsets/hash. Exact text alone is insufficient for paraphrase; overlapping spans must be handled. |
| `DD-03` | One accepted credit per `(activity identity, canonical skill_id)`. |
| `DD-04` | Distinct canonical skills from the same activity are separate credits; do not suppress them. |
| `DD-05` | Distinct activities may independently evidence the same skill; do not merge solely by wording. |
| `DD-06` | The same underlying source excerpt reused across activity records creates no additional credit. |
| `DD-07` | Repeated technology mentions resolve to one canonical technology entity; no repeated scoring. |
| `DD-08` | Unique-skill scoring is separate: one requirement, one match, one contribution. No evidence-count multiplier. |
| `DD-09` | Legacy rows without source/span identity use the existing tuple fallback and are flagged as legacy; do not infer provenance. |
| `DD-10` | Candidate, REVISE, and FAIL records are retained for audit; dedup is at the accepted-credit level, not by deleting history. |
| `DD-11` | No numeric similarity threshold, priority, or confidence score is introduced. |

**Stage 3.3.5 update:** `D-13`/`D-14` supersede the contribution-identity parts of `DD-01`, `DD-02`, and
`DD-06`. The approved basis is CV identity plus canonical-skill identity; span hashing, overlap detection,
and complex activity-identity resolution are **not adopted** for the thesis. The general principles that
distinct skills from one activity remain separate, and that repeated mentions do not multiply score,
remain consistent with `DD-04`, `DD-07`, `DD-08`, `DD-10`, and `DD-11`.

### 7.6 Interaction with the approved activity-dedup rule

`B-08` already decides the conceptual rule. This report does not change it. The only open questions are
implementation-level:

* what exactly is an activity identity when one experience row contains several projects;
* what counts as the same span (exact, overlap, normalized hash);
* how legacy rows are handled;
* where the accepted-credit record lives (`B3`).

Those are `D-13`/`D-14` and `B3`/`B4`, not a re-decision of `B-08`.

### 7.7 Findings ledger — deduplication

| ID | Statement | Label |
|---|---|---|
| `DD-01` | Current dedup is a normalized four-tuple, not canonical identity. | **CONFIRMED** (source) |
| `DD-02` | It excludes source, span, and canonical skill. | **CONFIRMED** |
| `DD-03` | It cannot detect paraphrases or same-excerpt reuse. | **CONFIRMED** |
| `DD-04` | `B-08` already mandates one credit per activity + skill. | **CONFIRMED** |
| `DD-05` | Evidence-record dedup and unique-skill scoring are distinct. | **CONFIRMED** |
| `DD-06` | Current fit already gives one credit per requirement; duplicate evidence does not add score. | **CONFIRMED** (source reading) |
| `DD-07` | A hybrid policy is proposed. | **PROPOSED** (`D-13`) |
| `DD-08` | Activity/span identity depends on `B3`/`B4`. | **UNRESOLVED** |

---

## 8. Cross-Component Impact

### 8.1 Impact table

| Component | Effect of the proposed policies | Required change | Dependency / status |
|---|---|---|---|
| **Profile Agent** | Must produce candidates with canonical skill ID, source reference, span, and content-based type; must not write `linked`; must not silently drop unclaimed evidence. | Extend extraction/candidate contract; separate technology claims; preserve source provenance. | `B3` for schema; `B2` for rules. **NOT IMPLEMENTED** |
| **Evidence acceptance gate** | New deterministic component; owns structural checks, acceptance state, dedup; never accepts on LLM assertion alone. | New service/repository seam; idempotent; source-type rules. | `B2` approval; `B3` storage. **NOT IMPLEMENTED** |
| **Verification Agent** | New independent `evidence.*` checks; recompute structural conditions; check semantic adjudication record, dedupe, category integrity, technology separation. | Add checks and aggregation; do not mutate outputs. | `B2`; semantic mechanism `D-02`. **NOT IMPLEMENTED** |
| **Revision workflow** | `evidence.*` REVISE must route to the responsible component, then re-verify. Existing cap applies; no new cap. Unowned or exhausted REVISE ends non-passing. | Add evidence target and graph edges; provide a feedback path or explicit terminal behavior. | `B2`/`D-16`; current graph lacks feedback (`I-14`). **NOT IMPLEMENTED** |
| **Skill-gap analysis** | Consume effective skills; preserve four categories; evidence-only skills can be `matched_evidenced`; `matched_user_claim` may be null; no new category. | Extend input view or gap logic; keep `compute_career_fit()` authoritative. | `B3` representation. **NOT IMPLEMENTED** |
| **Career-fit calculation** | Formula unchanged. Only accepted evidence sets `linked`. One effective skill per canonical ID; no evidence-count multiplier. | Feed effective `UserSkillInput`; no formula fork. | `B3`; `B10` binding. **READY in principle** |
| **Technology scoring** | Technology support is separate; binary once per canonical entity; repeated mentions no extra; no competency conversion; `wT` untouched. | Canonical catalog/alias; tech acceptance gate; career-level dedup. | `RD-05`/`RD-06`; `B1`/`B3`; `TS-U1`. **NOT IMPLEMENTED** |
| **Evidence traceability** | Candidate/accepted/rejected records; source row + span; acceptance reason; rule version; verification run; minimal retained references after span deletion. | Schema/retention design; audit log. | `B4` (fields/retention); `B3` (storage). **NOT IMPLEMENTED** |

**Stage 3.3.5 update:** the `B2` policy approval dependency is now satisfied for this impact table.
Every implementation status above remains **NOT IMPLEMENTED**; `B3`/`B4` and cross-path integration are
still open (§11.6).

### 8.2 Dependencies on B3 and B4

| Blocker | What this report depends on | What this report does **not** decide |
|---|---|---|
| **B3 — storage design / formula-freeze supersession** | Whether evidence-derived skills are a derived union, a separate record, or a materialized user-skill row; where acceptance state lives; how legacy rows are treated. | The actual schema, table names, keys, migration, or formula-freeze wording. |
| **B4 — span fields and deletion timing** | Whether span identity can be exact/overlapping; whether semantic adjudication has the span at re-verification; what minimal references survive. | The field list, retention period, deletion trigger, or migration of existing rows. |
| **B1 — `wT` value** | Nothing in this report depends on the number. | The value and its methodological justification. |
| **B5 — technology-off ablation** | Nothing directly; technology evidence acceptance is separate. | The ablation route. |
| **`TS-U1` — technology support gate** | Whether technology support reuses the evidence gate or has its own rules; the Node.js/PostgreSQL example is conditional on this. | Which technology gate is chosen. |

### 8.3 Related unresolved decisions outside B2

These are not part of the five B2 areas but constrain implementation:

* `UR-01`/`B1` — `wT` value.
* `UR-02`/`B3` — candidate-vs-accepted storage.
* `UR-04` — whether "other relevant sources" is a closed enum or an approved allowlist.
* `UR-08` — whether evidence revisions share the existing cap. Stage 3.3.5 `D-16` confirms that the
  existing cap is used and no new budget is introduced; no new cap is authorized.
* `UR-09`/`UR-10`/`B4` — minimal traceability fields and span deletion timing.
* `UR-11` — whether the evaluation corpus may retain bundle spans separately.
* `TS-U1` — technology support validation.
* `UR-18` — technology coverage construct validity.

### 8.4 What must not change

* The four categories.
* The single `compute_career_fit()` calculator.
* The PASS/REVISE/FAIL vocabulary and aggregation.
* The rule that a technology mention alone is not competency evidence.
* The rule that the verifier never silently rewrites outputs.
* The existing revision cap (no new one invented).
* The LLM provider/client (no change requested).

---

## 9. Researcher Decision Matrix

### 9.1 Previously approved and binding decisions

These are restated in §2.1 (`B-01`–`B-13`). They are **not** open for a new decision in Stage 3.3.4.
If the researcher believes any is wrong, that is a separate change request, not a silent amendment here.

### 9.2 Proposed policies in this report

| ID | Proposal | Section |
|---|---|---|
| `P-01` | Mandatory deterministic structural gate; LLM only proposes. | §3.4 |
| `P-02` | Two-tier semantic adjudication; ambiguous → REVISE. | §3.4 |
| `P-03` | No single unvalidated LLM output may create accepted evidence. | §3.4 |
| `P-04` | Evidence-derived skills participate as an effective canonical skill view. | §4.3 |
| `P-05` | No synthetic claim for failed/rejected evidence. | §4.5 |
| `P-06` | Self-report is content-based, not author/section-based. | §5.1 |
| `P-07` | A link alone is insufficient; described contribution is required. | §5.2 |
| `P-08` | Certification issuer is required for scope judgment; missing → REVISE. | §6.2 |
| `P-09` | General/multi-topic certifications support only named/entailed skills. | §6.3 |
| `P-10` | No external credential fetching; URL format only. | §6.5 |
| `P-11` | Evidence-record dedup and unique-skill scoring are separate. | §7.2 |
| `P-12` | Hybrid dedup: activity/source + span + canonical skill, with legacy fallback. | §7.5 |

None of these is approved by being listed. They are recommendations.

**Stage 3.3.5 update:** `P-08` (issuer required) and `P-12` (hybrid dedup) are superseded by `D-09` and
`D-13`/`D-14` respectively. The other proposals are approved only to the extent they are restated in
`D-01`–`D-17`; listing a proposal here does not approve its detailed source-specific criteria (§11.4).

### 9.3 Researcher decisions

> **Stage 3.3.5 note:** this table retains the Stage 3.3.4 recommendation and trade-off columns for
> traceability. The binding approved decision is recorded in the final column and in §11. Where the
> researcher amended or simplified the recommendation, §11.4 is authoritative.

| ID | Research question | Available alternatives | Stage 3.3.4 recommendation | Trade-offs | Stage 3.3.5 status |
|---|---|---|---|---|---|
| `D-01` | May an LLM verdict alone grant PASS once structural checks pass? | (a) No — deterministic structural gate mandatory, LLM proposes only; (b) yes — LLM authoritative after structure; (c) no semantic gate at all | **(a)** | (a) preserves `RD-03` intent but cannot prove semantic truth and may reject valid evidence; (b) simpler but an LLM hallucination becomes `matched_evidenced`; (c) over-credits | APPROVED — as recommended (§11) |
| `D-02` | How is the semantic dimension adjudicated for non-anchored candidates? | (a) deterministic lexical/alias anchor only; (b) independent second LLM; (c) human review; (d) hybrid: anchor auto-pass, otherwise independent adjudication | **(d)** | (a) high precision, low recall; (b) scalable but still probabilistic; (c) strongest but costly; (d) balanced but needs a defined adjudicator | **APPROVED — amended: (d) simplified for the prototype** (§11.4) |
| `D-03` | Which specific Tier 2 adjudicator is authorized? | (a) second LLM with a different role/prompt; (b) human reviewer; (c) approved skill-definition/alias catalog enabling deterministic matching; (d) defer non-anchored candidates to REVISE only | **(c) long-term, (a) for prototype** | Catalog is the most defensible but requires a new research artifact; LLM is immediate but not ground truth; REVISE-only is safe but low-recall | **APPROVED — amended: prototype (a) only** (§11.4) |
| `D-04` | How is an evidence-derived skill represented? | (a) read-time derived union; (b) separate evidence-derived competency record; (c) materialized `user_skills` row with origin | **Policy: effective skill view; storage: B3** | (a) least invasive but every read path must use it; (b) clean audit but new table; (c) easiest consumers but blurs claim/evidence | APPROVED — as recommended (§11) |
| `D-05` | Does failed/REVISE evidence for an unclaimed skill create a claim or category? | (a) no — no claim, no category; skill stays `missing` if required; (b) create a claim; (c) list as unmatched user claim | **(a)** | (a) preserves category meaning; (b) fabricates a claim; (c) misuses the unmatched category | APPROVED — as recommended (§11) |
| `D-06` | Who classifies a statement as self-report vs activity? | (a) LLM `evidence_type` label; (b) deterministic content rules + LLM proposal; (c) human review | **(b)** | (a) cheap but unreliable; (b) auditable but needs rules/lexicon; (c) gold standard but costly | APPROVED — as recommended (§11) |
| `D-07` | Is a deliverable URL alone sufficient evidence? | (a) no — insufficient/REVISE; (b) yes; (c) fetch and inspect the artifact | **(a)** | (a) avoids link-only over-credit; (b) over-credits; (c) external access, privacy, SSRF, reproducibility | APPROVED — as recommended (§11) |
| `D-08` | What is the sufficiency basis for certifications? | (a) scope-only; (b) credential + application; (c) tiered: specific certs scope-only, general certs require application | **(c)** | (a) honors `RD-01` but over-credits; (b) conservative but underuses `RD-01`; (c) balanced but needs a basis field and a specific/general boundary | **APPROVED — researcher amendment** (§11.4) |
| `D-09` | What certification metadata is mandatory? | (a) issuer required, missing → REVISE; (b) title alone sufficient; (c) explicit scope text required; (d) approved catalog required | **(a) + (c) where needed** | (a) avoids guessing but rejects sparse CVs; (b) over-infers from brand; (c) accurate but often unavailable; (d) strong but new artifact | **APPROVED — researcher amendment** (§11.4) |
| `D-10` | How are multi-topic/general certifications treated? | (a) only explicitly named/entailed skills; (b) accept all topics; (c) context only; (d) REVISE | **(a), ambiguity → REVISE** | (a) prevents over-credit; (b) over-credits; (c) under-credits; (d) safe but may stall | APPROVED — as recommended (§11) |
| `D-11` | Is external credential verification in scope? | (a) no — format/presence only; (b) fetch and verify URL; (c) approved third-party registry | **(a)** | (a) privacy/reproducibility; (b) external dependency, SSRF, non-reproducible; (c) needs approval/integration | APPROVED — as recommended (§11) |
| `D-12` | Is certification expiry evaluated? | (a) ignore for acceptance; (b) past expiry → REVISE; (c) context only; (d) reject expired | **(a)**, with internal date consistency checks | (a) no invented policy but expired certs may be credited; (b)/(d) invent validity rules; (c) safe but incomplete | **APPROVED — amended: expiry ignored; internal date checks not part of this approval** (§11.4) |
| `D-13` | Which dedup policy is adopted? | (a) exact tuple; (b) normalized text; (c) source/activity + span + canonical skill; (d) hybrid | **(d)** | (a) current, weak; (b) catches formatting only, over-merges distinct activities; (c) aligns `B-08` but needs stable identity; (d) robust but complex | **APPROVED — researcher simplification** (§11.4) |
| `D-14` | What counts as the same underlying excerpt across activity records? | (a) exact span; (b) overlapping normalized span; (c) same source row + skill; (d) semantic similarity | **(b) + (c)**, no semantic threshold | (a) misses paraphrase; (b) needs offsets/overlap; (c) may merge distinct projects in one row; (d) invents a threshold and risks merging distinct activities | **APPROVED — researcher simplification** (§11.4) |
| `D-15` | Where is duplicate credit prevented? | (a) evidence-record dedup only; (b) scoring dedup only; (c) both, separately | **(c)** | (a) inflated audit trail; (b) duplicate records; (c) clear but two layers to test | **APPROVED — as recommended, simplified** (§11.4) |
| `D-16` | Who owns an `evidence.*` REVISE, and how is it routed? | (a) evidence gate; (b) Profile Agent; (c) both, by defect type; (d) no routing — terminal failure | **(c)**, with existing cap | (a) may lack extraction feedback; (b) may lack acceptance state; (c) precise but graph/agent changes; (d) safe but not corrective | APPROVED — as recommended (§11) |
| `D-17` | How is an evidence-only matched skill represented in the gap output? | (a) `matched_user_claim=None` + evidence provenance; (b) synthetic claim object; (c) new optional evidence reference field | **(a) or (c)**, depending on B3 | (a) minimal but consumers must accept null; (b) misrepresents as a claim; (c) clearest but schema change | **APPROVED — amended: (a) selected; (c) not adopted** (§11.4) |

### 9.4 Implementation details that can be decided later

These do not need a researcher decision now; they follow from the approved policy and `B3`/`B4`:

1. exact table/column names and keys for candidates/accepted evidence;
2. exact span offset/hash fields and retention/deletion mechanics;
3. exact normalization algorithm for span hashing and overlap detection;
4. exact semantic-adjudication prompt/validator, if an LLM is used;
5. exact legacy-row backfill and provenance marking;
6. exact API/UI presentation of evidence-only matches;
7. exact audit/log format and rule-set version string;
8. test fixtures and regression cases;
9. the existing revision cap wiring (default 2; no new cap).

**Stage 3.3.5 amendment:** item 3 (span-hash/overlap normalization for deduplication) is **not adopted**
by `D-13`/`D-14` for contribution identity. Span fields may still exist temporarily for traceability and
verification under `B4`, but they are not the deduplication key. Item 9 remains the existing cap; no new
cap is authorized.

### 9.5 How approval was recorded

For each `D-xx`, the researcher recorded one of: approve as written, amend with a chosen alternative and
conditions, or defer. The Stage 3.3.5 record is in §11:

* all 17 decisions are **APPROVED**;
* nine are recorded with amendments or simplifications (`D-02`, `D-03`, `D-08`, `D-09`, `D-12`,
  `D-13`, `D-14`, `D-15`, `D-17`);
* none is deferred;
* no `D-xx` was treated as approved merely because it was recommended in Stage 3.3.4.

---

## 10. Readiness and Next Steps

### 10.1 B2 policy-decision closure criteria

**Stage 3.3.5 status:** the policy-decision criteria below are satisfied. This does **not** mean the
evidence-acceptance mechanism is implementation-ready; see §11.6.

- [x] `D-01` semantic PASS authority is decided.
- [x] `D-02`/`D-03` semantic adjudication mechanism is decided.
- [x] `D-04` evidence-derived skill policy is decided; storage remains `B3`.
- [x] `D-08` certification sufficiency basis is decided.
- [x] `D-13`/`D-14` deduplication identity is decided; persistence remains `B3`/`B4`.
- [x] `D-16` evidence revision routing is decided, using the existing cap.
- [x] `D-05`, `D-06`, `D-07`, `D-09`, `D-10`, `D-11`, `D-12`, `D-15`, `D-17` are decided.
- [x] No recommendation has been silently treated as approved.

The Stage 3.3.4 text above is retained as the historical closure checklist. Approval is recorded in §11,
not inferred from this checklist.

### 10.2 Suggested implementation order after policy approval (not started)

**Stage 3.3.5 note:** the policy decisions are now approved, but implementation remains conditional on
`B3`/`B4` and the dependencies in §11.6. This order is still a suggestion, not an authorization to start.

1. `B3` storage decision and `B4` span decision.
2. Candidate/evidence contract and source references.
3. Deterministic acceptance gate and acceptance-state derivation.
4. Semantic adjudication mechanism and its audit record.
5. Verification Agent `evidence.*` checks and independence tests.
6. Revision routing and terminal-path tests.
7. Effective-skill view integrated into fit and gap.
8. Dedup/legacy handling.
9. Technology separation and canonical catalog integration.
10. Documentation and test updates after approval.

This order is a suggestion, not an authorization to start.

### 10.3 Limitations

| Limitation | Consequence |
|---|---|
| No Stage 3.3.3 report in the working tree. | This report cannot claim continuity with it; merge before approval if it exists elsewhere. |
| No live LLM call. | Actual extraction behavior and semantic error rates are **NOT VERIFIED**. |
| No database connection. | Runtime data, constraints, and workbook/database parity are **NOT VERIFIED**. |
| No test execution. | Current suite status is **NOT VERIFIED**. |
| No empirical semantic ground truth. | Any LLM-based adjudication remains a judgment, not a proven correctness mechanism. |
| No certification/course catalog. | Certification scope is judged from the certificate title/description (`D-08`/`D-09`); deterministic proof of coverage is unavailable. |
| No activity/span schema. | Traceability, re-verification, and `B4` lifecycle handling remain blocked on `B3`/`B4`; contribution dedup is simplified by `D-13`/`D-14`. |
| No formal validation of the approved policy. | The policy is a researcher-approved design decision, not an experimental result. |

### 10.4 Compliance statement

This stage made **no** source, test, schema, migration, database, OKB, or existing-document change. It
made **no** live LLM call and ran **no** formal experiment. It created exactly one new report:
`docs/audits/STAGE_3_3_4_EVIDENCE_ACCEPTANCE_POLICY_REFINEMENT.md`.

**Stage 3.3.5 amendment:** the paragraph above describes Stage 3.3.4 and remains historically accurate.
Stage 3.3.5 modified **only this report** to record the researcher's decisions. It made no application,
test, schema, migration, database, workbook, or other documentation change, ran no experiment, and made
no live LLM call. See §11.9.

---

## 11. Researcher Decision Freeze — Stage 3.3.5

### 11.1 Purpose, scope, and authority

This section records the researcher's explicit approval of the 17 policy decisions (`D-01`–`D-17`) that
were left open in Stage 3.3.4. It is a **documentation-only decision freeze**. It does not implement the
policy, authorize implementation, or verify runtime behavior.

The decisions below are **binding for subsequent implementation planning** unless the researcher
explicitly changes them. They supersede conflicting recommendations in this report, including the
certification recommendation in §6.7, the hybrid deduplication recommendation in §7.3/§7.5, the
issuer-required proposal in §6.2/§9.2 (`P-08`), and the hybrid dedup proposal in §9.2 (`P-12`).

The original Stage 3.3.4 findings, technical analysis, source references, and traceability limitations
are preserved. In particular, the Stage 3.3.3 report remains unavailable in the working tree; §0.7 is not
reconstructed or replaced. This freeze records a researcher judgment; it does not create empirical
evidence that the approved policy is correct.

Any statement in §0–§10 that a `D-` decision is still open, pending, or must be chosen is historical.
§11 records the approval and is authoritative for the decision status.

### 11.2 Decision status summary

| Item | Count | Status |
|---|---|---|
| `D-01`–`D-17` | 17 | **APPROVED** |
| Approved with an amendment or simplification | 9 (`D-02`, `D-03`, `D-08`, `D-09`, `D-12`, `D-13`, `D-14`, `D-15`, `D-17`) | **APPROVED — amended/simplified** |
| Deferred | 0 | None |
| Policies proposed in Stage 3.3.4 but not explicitly restated in `D-01`–`D-17` | — | Remain **PROPOSED**, not approved |

Two different statuses must not be conflated:

| Dimension | Status | Meaning |
|---|---|---|
| **B2 policy decision status** | **CLOSED** | `D-01`–`D-17` are approved and binding for implementation planning. |
| **Implementation readiness** | **CONDITIONAL** | The evidence-acceptance mechanism is not fully implementation-ready; `B3`, `B4`, cross-path integration, and implementation-level decisions remain open. |

### 11.3 Binding decision register (`D-01`–`D-17`)

Every entry below is **APPROVED**. The rationale is a concise record of the researcher's stated basis.
The implementation dependency identifies what must be settled before code can be written; it does not
authorize that work.

| ID | Approved decision | Rationale | Implementation dependency | Relation to Stage 3.3.4 |
|---|---|---|---|---|
| `D-01` | **Alternative (a).** An LLM verdict alone cannot grant PASS. Mandatory deterministic structural checks must pass before evidence can be accepted. Structural checks include: the source record exists; it belongs to the relevant user; it contains the referenced evidence text; it refers to a valid canonical skill. A structurally invalid candidate cannot become accepted evidence regardless of the LLM verdict. | Enforces the intent of `RD-03`/`B-03`; prevents an LLM hallucination from becoming `matched_evidenced`. | Source-row identity, span reference, and canonical skill ID must exist (`B3`/`B4`); structural gate must be implemented. | Approves recommendation (a); no amendment. |
| `D-02` | **Alternative (d), simplified for the prototype.** Use deterministic anchors for clearly supported cases. Candidates that cannot be confidently resolved through deterministic matching are sent for semantic assessment. Do **not** introduce a complex semantic-similarity algorithm or a new research-grade skill-definition catalog in this thesis implementation. | Balances precision and recall without creating a new research artifact or numeric threshold. | The exact deterministic anchor set and matching rules are **not approved here**; they remain an implementation detail. The adjudication record and storage remain `B3`. | Amends recommendation (d) by explicitly excluding complex similarity logic and a new catalog. |
| `D-03` | **Alternative (a) for the prototype.** Use a separate LLM verification role/prompt to assess semantic relevance when deterministic matching cannot resolve the candidate. The verification prompt must have a distinct responsibility from the extraction prompt. The LLM may assess whether the CV activity supports the claimed skill, but cannot override failed structural checks. Do not describe this assessment as ground truth or independent human validation. | Immediate and auditable separation of proposal from assessment; consistent with the existing semantic-review precedent (`verification_agent.py:470-478`). | Separate prompt/role/validator and its audit record are implementation details; `B3` storage; no change to the existing LLM provider/client. | Approves only the prototype branch of the original recommendation; the long-term catalog option (c) is not adopted. |
| `D-04` | **Policy alternative (a): effective skill view. Storage details are deferred to `B3`.** Skills supported by accepted evidence are treated as part of the user's effective skill profile even when the user did not explicitly list them in a Skills section. Do not force evidence-derived skills to depend on a pre-existing `user_skills` claim row. Exact persistence and query implementation is a `B3` decision. | Honors `B-05` and avoids fabricating a user claim. | `B3` storage/query design; integration into profile, skill-gap, career-fit, and verification paths (`I-10`, `I-11`). | Approves the policy branch as recommended; storage remains open. |
| `D-05` | **Alternative (a).** A failed or pending evidence candidate must not create a user skill claim. If the career requires that skill and no other accepted evidence or valid claim supports it, the skill remains `missing`. Do not classify it as `unmatched_user_claims`. | Preserves the meaning of the four categories and prevents synthetic claims. | The gap engine must not synthesize a claim from candidate evidence; candidate/accepted states depend on `B3`. | Approves recommendation (a); no amendment. |
| `D-06` | **Alternative (b).** Classification must consider the content of the CV statement, supported by deterministic content rules and LLM assessment. Do not rely solely on the LLM extractor's `evidence_type` label. An explicit skill list or general self-assessment is a self-report. A description of an activity, responsibility, project, or deliverable may constitute activity-based evidence. The fact that the CV was written by the candidate does not automatically make every statement self-report. | Improves classification accuracy and fairness; the label is a proposal, not authority. | Content-rule set and semantic prompt are implementation details; the verifier's `type_classification` check needs source-span access (`B4`). | Approves recommendation (b); no amendment. |
| `D-07` | **Alternative (a).** A URL alone is not sufficient evidence. Do not fetch external URLs or inspect external project websites as part of evidence acceptance. The relevant activity and skill evidence must be available in the CV content itself. | Prevents link-only over-credit and avoids external dependency, privacy, and reproducibility problems. | No network fetch; URL presence/format only; the candidate must cite CV text. | Approves recommendation (a); no amendment. |
| `D-08` | **Researcher amendment.** A certification may support a skill when either: (1) its description explicitly states the skill acquired or covered; or (2) its certificate title clearly identifies the skill. Examples: `Introduction to Python` may support Python; `Introduction to Data Visualization` may support Data Visualization. A generic or ambiguous certificate title must not be used to infer unrelated skills. Do **not** require an additional practical project or work-experience description when the certificate title or description clearly identifies the relevant skill. | Honors `RD-01`'s inclusion of certifications as an evidence source without imposing an unnecessary application requirement. | Certification description/scope must be available (schema/extraction, `B3`); certification-scope assessment (D-03 may assist); no certification catalog. | **Supersedes** the §6.7 recommendation of tiered `C-C` and the application requirement. Title/description sufficiency is the approved basis. |
| `D-09` | **Researcher amendment.** The certificate title must be available. The issuer is supporting metadata, not a mandatory acceptance condition. A clear title may be sufficient. A description may be used to resolve or establish the covered skill when the title alone is insufficient. Do **not** require a separate certification catalog. | Avoids rejecting sparse CVs solely for a missing issuer, while retaining a required title and permitting description-based clarification. | Certificate `name` is required; a description/scope field may be needed (`B3`); verifier certification check must not require an issuer; no catalog. | **Supersedes** the §6.2 `C-03` issuer requirement and the §9.2 `P-08` recommendation. |
| `D-10` | **Alternative (a).** Only skills explicitly named or clearly entailed by the certificate title or description may be accepted. Do not infer every possible topic from a broad certification. If the relationship between the certificate and a skill is ambiguous, do not automatically accept that skill. | Prevents broad certifications from conferring unrelated skills. | Certification-scope judgment (D-03 may assist); verifier check. The exact disposition of an ambiguity (no candidate vs REVISE) must remain consistent with the approved PASS/REVISE/FAIL rubric. | Approves recommendation (a); the original "ambiguity → REVISE" note remains consistent with the rubric but the certification-specific disposition is an implementation detail. |
| `D-11` | **Alternative (a).** External credential verification is out of scope. The system evaluates the information available in the CV. It does not contact issuers, fetch credential URLs, or query external registries. Do not claim that the system proves a certificate is authentic. | Privacy, reproducibility, and scope control. | No network access in acceptance; verifier wording must not claim authenticity. | Approves recommendation (a); no amendment. |
| `D-12` | **Alternative (a).** Certification expiry is ignored for evidence acceptance in this research. Do not introduce expiry-based rejection or revision rules. | Avoids inventing a validity period or retention rule not approved by the research. | Certification dates may be stored, but acceptance must not be gated on expiry. | **Amends** the original "(a) with internal date consistency checks": those checks are **not part of this approval**; any internal date handling is a separate implementation detail and must not become an expiry rule. |
| `D-13` | **Researcher simplification.** For one CV and one canonical skill, select at most one accepted evidence record for contribution. If multiple activities in the same CV support the same canonical skill, they must not multiply the accepted evidence contribution or the career-fit score. | Simple, auditable duplicate-credit prevention without activity/span identity machinery. | CV identity plus canonical-skill identity (D-14); accepted-evidence storage (`B3`); scoring dedup (D-15). Evidence records may remain for audit; only one contributes. | **Supersedes** the §7.3 `P4` hybrid and the activity+span contribution identity for this thesis. |
| `D-14` | **Researcher simplification.** Use CV identity and canonical-skill identity as the practical deduplication basis. Do **not** implement semantic similarity, span-overlap algorithms, or complex activity-identity resolution for this thesis. Different skills may each receive evidence from the same activity. | Practical for the thesis; avoids `B4` span-algorithm complexity while preventing duplicate contribution. | Stable CV identity and canonical skill ID (`B3`); no span-overlap algorithm. Multiple evidence records from distinct activities may exist for audit but do not add contribution. | **Supersedes** the §7.5 `DD-01`/`DD-02`/`DD-06` contribution-identity requirements and the §9.2 `P-12` hybrid. |
| `D-15` | **Alternative (c), simplified.** Prevent duplicate credit at both levels: (1) evidence acceptance/record contribution: at most one accepted evidence contribution per CV and canonical skill; (2) scoring: each unique canonical skill contributes at most once. Keep these as distinct responsibilities. Do not multiply career-fit scores because the same skill appears repeatedly. | Prevents duplicate records and duplicate scoring without conflating the two layers. | Acceptance/record layer and scoring layer; `compute_career_fit()` remains the sole calculator; `B3`. | Approves recommendation (c), simplified consistently with `D-13`/`D-14`. |
| `D-16` | **Alternative (c), with the existing revision cap.** Responsibility is divided by defect type: the **Profile Agent** corrects extraction or missing/malformed source information; the **Evidence Gate** handles evidence acceptance problems and requests semantic reassessment when appropriate. Preserve the existing revision cap. Do not introduce a new revision budget or increase the current maximum. | Precise routing to the responsible component; safe termination under the existing cap. | Evidence revision target and routing/feedback in the workflow; re-verification; existing configurable cap (default 2) unchanged. | Approves recommendation (c); confirms the existing cap and resolves the §8.3 `UR-08` assumption in favor of sharing it. |
| `D-17` | **Alternative (a).** An evidence-derived skill may appear in the skill-gap result with `matched_user_claim = None` and accepted evidence provenance/reference. Do not fabricate a user claim merely to represent a skill supported by accepted evidence. Exact database and response-schema changes remain subject to `B3`. | Honest representation of evidence-only matches without inventing a claim. | `B3` schema/response changes; gap service and consumers must accept `None` (`I-10`); API/UI presentation is deferred. | **Amends** the original "a or c" by selecting (a); option (c) is not adopted. |

### 11.4 Researcher amendments and superseded recommendations

The following table makes the deviations explicit. It is authoritative where it differs from the
Stage 3.3.4 recommendation columns in §9.3.

| Decision | Stage 3.3.4 recommendation | Approved Stage 3.3.5 decision | Nature of change |
|---|---|---|---|
| `D-02` | Hybrid (d), with a defined adjudicator | (d), simplified: deterministic anchors plus semantic assessment; no complex similarity algorithm or new catalog | Simplification |
| `D-03` | (c) long-term, (a) for prototype | (a) for the prototype only | Scope restriction |
| `D-08` | Tiered `C-C`: specific certificates scope-only; general certificates require application | Certificate description or clear title may support the skill; no additional application required | **Researcher amendment** |
| `D-09` | Issuer required; explicit scope text where needed | Title required; issuer optional; description may resolve the skill; no catalog | **Researcher amendment** |
| `D-12` | Ignore expiry, with internal date-consistency checks | Expiry ignored; no expiry-based rejection/revision; internal date checks not approved as part of D-12 | Partial approval / simplification |
| `D-13` | Hybrid `P4` with activity/source + span + canonical skill | At most one accepted contribution per CV + canonical skill | **Researcher simplification** |
| `D-14` | Overlapping normalized span plus same source row + skill | CV identity + canonical skill; no semantic similarity, span overlap, or complex activity identity | **Researcher simplification** |
| `D-15` | Both levels, separately | Both levels, simplified to CV + canonical skill at the contribution level | Simplification |
| `D-17` | (a) or (c), depending on `B3` | (a): `matched_user_claim = None` plus evidence provenance | Alternative selected |

#### What is not approved

The freeze must not be read as approving every detailed criterion proposed in Stage 3.3.4. The following
remain **PROPOSED or implementation-level**, not approved policy:

* the exact deterministic anchor set, alias list, and matching rules for `D-02`;
* the exact semantic-adjudication prompt, role, validator, and record format for `D-03`;
* the certification description/scope schema, extraction changes, and the certification-specific
  disposition of ambiguity under `D-10`;
* internal certification date-consistency checks (not part of `D-12`);
* activity identity, span hashing, overlap detection, and legacy backfill (not adopted for contribution
  identity by `D-13`/`D-14`; traceability fields remain `B4`);
* the exact database/API/UI representation and response-schema changes for `D-04` and `D-17` (`B3`);
* the deterministic selection rule for which accepted evidence record contributes when several exist
  under `D-13`; no priority, confidence, or ranking rule is authorized by this freeze;
* the `C-01`–`C-10` certification conditions except where restated by `D-08`–`D-12`;
* the `DD-01`–`DD-11` deduplication requirements except where consistent with `D-13`–`D-15`;
* the `P-01`–`P-12` proposals except as restated in `D-01`–`D-17`;
* any threshold, confidence score, priority score, scoring weight, retention period, or revision cap
  beyond the existing configurable cap.

Where a Stage 3.3.4 proposal is materially restated by a `D-` decision, the `D-` decision controls. That
restatement does not extend approval to any detail the decision did not explicitly include. `P-08` and
`P-12` are superseded rather than approved.

### 11.5 Previously binding decisions preserved

The following remain binding and are not reopened by this freeze:

* The four skill-gap categories remain unchanged: `matched_evidenced`, `matched_claimed_only`, `missing`,
  and `unmatched_user_claims`.
* Candidate evidence and accepted evidence are different states.
* PASS may become accepted evidence only after the mandatory acceptance checks.
* The approved four-dimension rubric (traceability, semantic relevance, inference validity, evidence
  sufficiency) and its PASS/REVISE/FAIL aggregation remain binding.
* REVISE must not contribute to `matched_evidenced` until corrected and rechecked.
* FAIL must never contribute to `matched_evidenced`.
* `B-08`'s prohibition on duplicate credit remains binding. `D-13`/`D-14` implement it at a stricter
  contribution granularity (one per CV + canonical skill); distinct activities may still produce evidence
  records for audit, but only one contributes.
* The verifier reports findings and never silently rewrites outputs. Revision is capped, routed only to
  the responsible component, and re-verified.
* `compute_career_fit()` remains the sole career-fit calculator; `D-15` does not change the formula.
* Self-report alone cannot automatically become accepted evidence.
* Relevant CV sources may include work experience, projects, education, certifications, and other
  relevant sources, subject to their applicable acceptance criteria.
* CV evidence spans are temporarily available during verification and must not be retained indefinitely.
  Exact storage and deletion details remain `B4`.
* Accepted evidence may support a skill even without an explicit Skills-section claim.
* TECHNOLOGY evidence must follow the approved evidence-acceptance principles.
* Existing TECHNOLOGY scoring decisions remain unchanged: unique canonical technologies contribute at
  most once; repeated mentions do not multiply the score; `frequency_pct` is not candidate evidence or a
  candidate scoring weight.
* The four skill-gap categories and the approved career-fit formula concept must not change.

`B1` (the value of `wT`) and `B5` (technology-off ablation) remain unresolved. This freeze does not
resolve them.

### 11.6 B2 closure status and remaining dependencies

**Policy decision status: CLOSED.** The researcher has approved `D-01`–`D-17`; these decisions are
binding for implementation planning.

**Implementation readiness: CONDITIONAL.** The evidence-acceptance mechanism is not fully
implementation-ready. The following dependencies remain:

| Dependency | What remains open | Consequence |
|---|---|---|
| **`B3` — evidence storage design and formula-freeze supersession** | Where candidate/accepted evidence lives; how the effective skill view is persisted or derived; acceptance state; legacy rows; whether any formula-freeze wording must be superseded. | `D-04`, `D-13`–`D-15`, and `D-17` cannot become consistent database/API behavior until `B3` is decided. |
| **`B4` — temporary source-span fields, references, and deletion lifecycle** | Exact span/reference fields, retention, deletion trigger, and what minimal traceability survives. | Structural traceability, re-verification, and the `D-01` span check cannot be implemented safely until `B4` is decided. |
| **Cross-path integration** | Evidence-derived skills must reach the profile, skill-gap, career-fit, and verification paths consistently. | A correct gate with an unconsumed effective skill still fails `B-05` and `D-04`. |
| **Implementation-level decisions** | Schema/API naming, prompt/validator design, audit format, error/terminal behavior, test fixtures, and the exact representation of `D-10` ambiguity. | These follow from the approved policy but are not themselves approved by this freeze. |

`B1` and `B5` remain unresolved and are not claimed as resolved by this stage. Closing the policy
decisions does **not** mean all of B2's implementation details are complete.

### 11.7 Traceability limitations and cautions

* **Stage 3.3.3 report remains unavailable.** The §0.7 limitation is preserved. This freeze does not
  reconstruct or fabricate that report.
* **Approval is not empirical validation.** The researcher's decisions are binding design choices, not
  experimental results. No claim is made that the approved policy improves accuracy, fairness, or
  robustness.
* **No runtime verification.** No application code path, database, LLM, or test was executed for this
  freeze. Statements about current behavior remain source-code readings from Stage 3.3.4.
* **Simplifications reduce granularity.** `D-08`, `D-09`, `D-13`, and `D-14` deliberately simplify the
  proposed policy. Their effect on evaluation and on the thesis's claims must be reported as a design
  choice, not as a validated outcome.
* **`B-08` representation.** `D-13`/`D-14` use a stricter contribution rule (one per CV + canonical skill)
  than activity-level identity. Evidence records from distinct activities may still exist for audit, but
  only one contributes. Implementation must document how this is represented so that `B-08`'s prohibition
  on duplicate credit remains satisfied.
* **Ambiguity disposition.** `D-10` says an ambiguous certificate-to-skill relationship must not be
  automatically accepted; the exact choice between no candidate and REVISE remains an implementation
  detail that must follow the approved rubric.

### 11.8 Effect on the suggested implementation order

The order in §10.2 remains a suggestion, not an authorization. `B3` and `B4` still come first. The
approved simplifications remove the need for span-overlap and complex activity-identity algorithms from
deduplication, but they do **not** remove the need for temporary spans, source references, and an
accepted-evidence record for `D-01` traceability and `B4` lifecycle handling.

### 11.9 Compliance statement

Stage 3.3.5 modified **only** this report. It made no application source, test, test-configuration,
schema, migration, database, Occupational Knowledge Base workbook, or other documentation change. It ran
no experiment, made no live LLM call, and did not start Stage 3.4. No test was executed. The decisions
recorded here are documentation, not implementation.

### 11.10 Approval record

The researcher approved `D-01`–`D-17` on 2026-11-14 through the Stage 3.3.5 instruction. The approvals
and amendments above are the authoritative record. They remain binding for subsequent implementation
planning until the researcher explicitly changes them.

---

## Appendix A. Key Source Reference Index

| Reference | Relevance |
|---|---|
| `AGENTS.md` §§4–6.2 | Architecture, deterministic decisions, frozen categories, verification rules, no invented thresholds |
| `docs/design-freeze.md:54-63` | Technology/competency separation; activity candidate verification |
| `docs/design-freeze.md:113-120` | Technology vs competency; activity dedup |
| `docs/design-freeze.md:142-155` | Activity evidence boundary; approved dedup rule |
| `docs/design-freeze.md:169-184` | Claim/activity processing; only PASS creates evidence |
| `docs/design-freeze.md:238-262` | Four-dimension rubric, aggregation, revision rule |
| `docs/design-freeze.md:273-281` | Four categories; evidence without explicit claim |
| `docs/design-freeze.md:269-272` | `compute_career_fit()` as sole calculator |
| `docs/audits/STAGE_3_3_2_RESEARCH_DECISION_FREEZE.md` §§1.2, 1.3, 3, 4, 12, 14 | RD-01–RD-09; acceptance matrix; unresolved decisions; B2–B5 blockers |
| `docs/audits/STAGE_3_3_1_EVIDENCE_AND_DESIGN_RECONCILIATION.md` §§2–4 | Current evidence lifecycle, conflicts, exact source findings |
| `backend/app/agents/profile_agent.py:44-57` | Extraction schema; no canonical evidence skill ID |
| `backend/app/agents/profile_agent.py:98-118` | Frozen-bundle evidence typing |
| `backend/app/agents/profile_agent.py:149-181` | Claim-based evidence attachment/drop |
| `backend/app/repositories/user_repository.py:211-233` | `user_skills` uniqueness |
| `backend/app/repositories/user_repository.py:245-268` | Dedup tuple; unconditional `linked` |
| `backend/app/services/career_fit_service.py:141-210` | Fit formula; linked vs claim-only |
| `backend/app/services/skill_gap_service.py:55-59, 100-157` | Four-category mapping; unmatched claims |
| `backend/app/agents/verification_agent.py:445-605` | Semantic review; failure → REVISE |
| `backend/app/agents/verification_agent.py:630-712` | Existing KB-only evidence checks; aggregation |
| `backend/app/workflows/career_workflow.py:345-416` | Revision target/decision; no evidence target |
| `backend/app/schemas/user.py:56-78, 113-118` | Evidence/claim schemas |
| `backend/app/schemas/skill_gap.py:24-59` | Matched claim; four-category output |
| `backend/app/evaluation/baseline_inference.py:103-119, 291-339` | B2 structural span trace only |
| `artifacts/backups/career_intelligence_schema.sql:485-494, 521-531` | Evidence/claim tables; no acceptance fields |
| `backend/config/scoring_weights.yaml:19-51` | Existing fit weights; no evidence-count multiplier |

---

**End of report.**
