# Forensic Performance Regression Analysis — Career Intelligence

- **Date:** 2026-12-15
- **Type:** Investigation only. No application code was modified for this analysis.
- **Constraints honoured:** no prompt/model/parameter/verification changes; verification never bypassed or weakened; `career_intelligence_main` was only read (row counts compared, no writes); live CV measurements ran **only** against the isolated `career_intelligence_e2e_test` DB in subprocesses that first verified `current_database()`, with a fresh synthetic user per run and verified cleanup (e2e counts returned exactly to baseline: 10 users / 119 user_skills). Experiment isolation safeguards untouched. Existing logs/artifacts only read.

---

## Executive summary

**Is a real performance regression confirmed?** Partially. Two distinct things happened and must not be conflated:

1. **Verification *success rate* collapse is real and documented in history** — full analysis logs go from 34 PASS / 6 REVISE (rev avg 0.0, before 2026-11-15) to 4 PASS / 63 REVISE / 11 FAIL (from 2026-11-15). Almost all of the REVISEs are **technical provider failures**, not genuine unsupported claims (zero genuine unsupported-claim findings exist in any of the 158 logs).
2. **End-to-end latency regression vs the reported "~25 s" is plausible but not cleanly measurable from history** (no historical durations exist in logs; the ~25 s figure is a recollection, not artifact-verified). Current live measurement: one complete PASS run took **50.8 s with 15 sequential LLM calls**, and 7 of 8 attempts today failed fast with provider `ServerError` at the first LLM call. The workflow's all-sequential, many-call structure (10 per-career reasoning calls + per-evidence calls + a 363 k-char semantic-verification prompt) has no latency headroom: any provider slowdown, quota throttle, or verification-driven revision multiplies directly into wall-clock time.

**What to fix first:** (P0) provider-error resilience for the profile-extraction call (currently a single attempt — one 503 kills the whole run) and the unfixable-by-revision `single_credit` failure that burns two full downstream re-runs before `REVISION_LIMIT_REACHED`; (P1) shrink the semantic-verification prompt and reduce sequential LLM calls. Details and ranking in §6–7. **No fixes are implemented pending approval.**

---

## 1. Previous baseline identification (Phase 1)

### 1.1 Git history is only 11 commits and starts *after* most logs

| Commit | Date | Relevance |
|---|---|---|
| `d37adfe` Initial commit | 2026-11-28 | First snapshot in repo. Contains `PROTECTED_DATABASE` DB guard from the start. |
| `0e6a003`, `4c64088` ablation | 2026-11-30 / 12-02 | Workflow B0/B2/B3 experiment paths; `llm_client.py` +7 lines (`assert_llm_allowed()`); new `deterministic_profile_agent.py`, `llm_observation.py`. |
| `05b854d`, `8a29102`, `cae302f`, `81acdaf`, `e81927b` | 2026-12-02…04 | Evaluation framework only. |
| `63c2b77` fix(evaluation) | 2026-12-05 | Workflow `_deterministic_snapshot` dict handling (12 lines); experiment protocol wording. |
| `2baff30` new | 2026-12-06 | `batch_runner.py` only. |
| `8cd5a73` final | 2026-12-11 | Tests only. |

Analysis logs run **2026-10-29 → 2026-12-14** — i.e. the first month of logs predates the first commit. Stage-3 experiment summaries reference git commit `49afc0c…` (dirty tree) which is **not** in this history. **Limitation (explicit): the working-tree code that generated Oct/Nov logs is not recoverable from git.** The most defensible "known-good baseline" is therefore a composite, and each element is labelled below as *git-verified*, *log-documented*, or *recollection*.

### 1.2 File-level comparison: initial commit (git-verified)

`git diff d37adfe..HEAD` over the runtime path (`app/agents`, `app/workflows`, `app/core`, `app/services`, `app/repositories`) touches **only**:

- `backend/app/workflows/career_workflow.py` (+264/−99 over the whole range): adds B3 deterministic-only construction guards, B0/B2 independent-input extraction, `input_extraction` provenance metadata, dict-shaped gap/roadmap snapshot handling. The **normal API path (configuration F, the default, `career_workflow.py:232`)** gains only metadata (a prompt-hash computation) and a `forbid_llm` context that is a no-op for F.
- `backend/app/agents/llm_client.py` (+7/−1): adds `assert_llm_allowed()` call. Generation config unchanged.
- New files `deterministic_profile_agent.py`, `llm_observation.py` (experiment paths).

**Unchanged since the initial commit (git-verified):** `verification_agent.py` (all rules/thresholds), every agent prompt, `career_recommendation_agent.py`, `skill_gap_agent.py`, `learning_roadmap_agent.py`, `profile_agent.py` *in git*, `core/config.py` (`max_revisions=2` default), retrieval services/repositories, `career_fit_service`, `requirements.txt`. The December DB-guard fix (previous task) changed only `db.py` policy + tests + `.env.example`; it cannot affect LLM latency or verification logic, and before that fix DB-backed API requests failed fast at precheck (503) rather than running the workflow at all.

### 1.3 Model and generation parameters

- Model in **every log** (158 logs, 2026-10-29…12-14): `gemini-3.5-flash-lite`, except one ERROR log on 2026-11-15 (`gemini-3.8-flash`). So logs do **not** support a model-switch explanation for the Nov-15 collapse. Code default if `CAREER_LLM_MODEL` unset is `gemini-3.8-flash` (`llm_client.py:56`); active `.env` value is not in git and its change history is unknowable — **limitation**.
- Generation parameters: **none set** beyond `response_mime_type` and `max_output_tokens` (`llm_client.py:100-104`) — no temperature/top_p/seed anywhere. Unchanged in git.
- Prompt hashes (from logs, verified against current code): `career_reasoning`, `skill_gap_narrative`, `roadmap_summary`, `verification_semantic` are **byte-identical Oct→Dec and match current code**. `profile_extraction` changed **once**: `d6fe58ba…` (Oct 29–Nov 13) → `19fd2beb…` (Nov 15 → present; current code hashes to `19fd2beb…`). The pre-change prompt text is **not in git** (change happened in the uncommitted tree between Nov 13–15).
- SDK versions flip across adjacent logs (2.29.0 / 2.31.0 / 2.34.0) → multiple venvs/environments were used; `requirements.txt` itself never changed in git.

### 1.4 Historical documented performance (not recollection)

- Stage-3 experiment records (2026-11-10, e2e DB, F configuration, frozen-bundle + snapshot path — **not** the API path): F durations **18.8 s, 8.9 s, 9.2 s**, all ending `REVISE` with 0 revisions. B3 (deterministic-only) took 15.7–26.4 s on the same runs.
- Analysis logs contain **no duration, token, or LLM-call-count fields** — only completion timestamps, node/agent attempts, revision counts. Historical API latency is therefore **NOT MEASURED** in artifacts; inter-log gaps include human think time and prove nothing.
- The user's "~25 s CV processing" is consistent with the stage-3 F range plus API extraction overhead, but is **recollection, not artifact-verified**.

---

## 2. Verification failure analysis (Phase 2)

### What is verified (`verification_agent.py:833 run()`)

Deterministic recomputation (recommendations vs `compute_career_fit()`, skill-gap exact-equality vs Step 9 `classify_skill_gap()`, roadmap coverage/metadata exactness, evidence provenance/single-credit/candidate-terminal checks) **plus** one LLM semantic-grounding review over all free-text outputs (`_semantic_review`, `verification_agent.py:626`). Status: any deterministic FAIL → `FAIL`; any REVISE or incomplete required semantic review → `REVISE`; else `PASS`. Rules/thresholds unchanged in git (§1.2); log schema evolution (older logs store raw exception-class failure types, newer logs store `semantic_review_status/failure_type`) proves the Oct/Nov logs were generated by uncommitted variants — another reason git cannot reconstruct that period exactly.

### Failure classification from 158 logs (full logs only; 40 ERROR logs listed separately)

| # | Category | Nov full (n=101) | Dec full (n=10) | Genuine or technical? |
|---|---|---|---|---|
| 1 | Unsupported claims (semantic) | **0 findings in all logs** | 0 | — (never observed) |
| 2 | Semantic review technical failure → REVISE (`semantic.occupational_claims`) | 70 REVISE; failure types: provider_unavailable 40, ServerError 25, quota 4 | 4 REVISE, all `UNAVAILABLE/provider_unavailable` | **Technical** (provider), ~99% of Nov REVISEs |
| 3 | Skill normalization/mapping inconsistencies | 0 deterministic recommendation/skill-gap FAILs observed | 0 | — |
| 4 | Missing/incomplete fields | 0 | 0 | — |
| 5 | Schema/structured-output failures | 0 recorded as such (invalid semantic responses are folded into technical REVISE) | 0 | — |
| 6 | LLM parse/format failures | Roadmap summary guard rejects LLM output in **161/161** full logs (fallback used) — pre-existing | 10/10 | Technical (guard), wasted call |
| 7 | DB retrieval failures in verification | 0 | 0 | — |
| 8 | Timeout/API errors | 40 ERROR logs, all at `profile_analysis`: ServerError 26, ConnectError 10, quota 3, ReadError 1 | 2 ERROR logs same pattern | **Technical** (provider) |
| 9 | Threshold/rule mismatch | None found; rules unchanged in git | — | — |
| 10 | Evidence invariant violation: `user_evidence.single_credit` FAIL (duplicate accepted credit per CV+skill, `verification_agent.py:475`) | 7 | 4 | **Genuine invariant violation in persisted evidence** |
| 11 | Unresolved evidence candidates REVISE (`user_evidence.candidate_decisions`) | 3 | 0 | Genuine process state |

Timeline milestones: first REVISE 2026-11-09; profile-prompt hash change 2026-11-15; first `single_credit` FAIL 2026-11-17. Before Nov 15: 34 PASS / 6 REVISE, revision avg 0.0, evidence-per-run median 3. From Nov 15: 4 PASS / 63 REVISE / 11 FAIL, revision avg 0.4, evidence median 6.

### Failure mechanisms (why failures cost time)

1. **Semantic-unavailable REVISE ends the run without revision** (`career_workflow.py:678`, `_actionable_check` at `:152`): deterministic checks may all PASS, but the result is still `VERIFICATION_FAILED` with 0 revisions. Cost = wasted semantic call (incl. its giant prompt) + a rejected final answer. *Not* a latency multiplier, but a reliability killer.
2. **`single_credit` FAIL triggers futile revisions**: target resolves to `evidence` (`career_workflow.py:625`) → `evidence_gate` reassess → downstream career/skill-gap/roadmap/verification re-run (logs show attempts=3) → duplicate accepted pairs persist (reassessment suppresses duplicates only per-candidate at insert, `evidence_acceptance_service.py:292`; two distinct candidates for same CV+skill can both be accepted) → `REVISION_LIMIT_REACHED` after 2 wasted downstream passes (~26 extra LLM calls). Dec logs: all 4 such runs show exactly attempts=3, rev=2 (one rev=3 via the separate evidence-recheck counter at `career_workflow.py:434`).
3. **Evidence REVISE candidates consume revision budget pre-verification** (`_profile_result_update`, `career_workflow.py:428`): `evidence_revise>0` routes through `evidence_gate` and increments `revision_count` before downstream stages even run.
4. **Revision guard prevents deterministic drift** (`_deterministic_snapshot`, `career_workflow.py:122`): revisions can only rewrite LLM prose — so for deterministic FAILs (#10) revisions are structurally incapable of fixing the failure quickly; they only re-roll LLM prose around an unchanged deterministic core.

---

## 3. Runtime measurements (Phase 3)

### Method

Driver-side instrumentation only (no repo code changed): real `CareerWorkflow` + real `GeminiClient` (`gemini-3.5-flash-lite`, current runtime config) against **e2e DB** (server-verified, §constraints), identical synthetic CV text (1,184 chars) each attempt, fresh synthetic user per attempt, per-call LLM timing/counting via wrapper, SQLAlchemy statement counting via engine event listener, node timestamps via workflow observer, verified cleanup after every attempt. `main` untouched. Token usage: **NOT AVAILABLE** — `GeminiClient.complete_json` discards provider usage metadata (`llm_client.py:97-124`).

Provider probes today (tiny prompts, driver-side): flash-lite trivial call **20.1 s OK**; `gemini-3.8-flash` trivial call **174.3 s OK**; profile-sized call **2.6 s OK**. Latency variance is extreme minute-to-minute.

### Attempts (2026-12-14/15)

8 complete-workflow attempts: **1 completed** (PASS), **7 failed fast** at `profile_analysis` with `ServerError` (1.3–4.2 s each, provider 503-class, single attempt — no retry exists for this call). No warm complete run was obtainable; warm latency therefore **NOT MEASURED** (single complete run below is a cold process).

### Completed run (cold process): total 50.8 s — VERIFIED/PASS, 0 revisions

| Stage | Duration | LLM calls | Notes |
|---|---:|---:|---|
| File extraction (txt stand-in*) | 0.002 s | 0 | *PDF path not timed; extractor is local parsing |
| Profile analysis node | 13.0 s | 2 (extraction 10.6 s + 1 evidence-semantic 1.1 s) | 13 skills persisted; DB writes included |
| Career recommendation node | 23.9 s | 10 reasoning calls (2× ServerError→fallback) | **One sequential LLM call per canonical career** (`career_recommendation_agent.py:137`) |
| Skill-gap node | 8.3 s | 1 narrative call | Deterministic engine itself is part of ~0.5 s remainder |
| Roadmap node | 0.5 s | 1 summary call | Summary guard then validates (historically always rejects → fallback) |
| Verification node | 5.1 s | 1 semantic call | **Prompt = 363,434 chars** (all-10-careers KB contexts + per-skill evidence, `verification_agent.py:698-721`) |
| Decision/final | ~0 s | 0 | |
| **Total** | **50.8 s** | **15 calls, 48.0 s of LLM time (94%)** | DB: 830 statements (769 SELECT, 47 INSERT, 14 UPDATE) but non-LLM time ≈ 2.9 s total |

Verification attempts = 1, revisions = 0, retries = 0, timeouts = 0 (this run). Extrapolation for a `single_credit` run (from log attempts × this run's downstream cost): downstream re-runs add ≈ 2 × (10+1+1+1) LLM calls and roughly double-to-triple total time, ending `REVISION_LIMIT_REACHED` regardless.

---

## 4. Previous vs current comparison (Phase 4)

| Metric | Previous baseline | Current system | Difference |
|---|---|---|---|
| Total processing time (API CV) | ~25 s **recollection only**; stage-3 F (experiment path) 8.9–18.8 s measured 2026-11-10 | 50.8 s (1 completed PASS, cold); 7/8 attempts provider-ERROR | Slower under current provider conditions; clean historical API baseline **NOT MEASURED** |
| Verification success (full logs) | Oct: 7/7 PASS; pre-Nov-15: 34/40 PASS (85%) | Post-Nov-15: 4/78 PASS (5%); Dec: 2/10 PASS (20%) | **Confirmed collapse**, mostly technical |
| Avg verification attempts | 1.0 (rev avg 0.0 pre-Nov-15) | 1.0 clean; 3.0 on `single_credit` FAILs | Revisions only on deterministic evidence FAIL |
| Avg LLM calls | NOT MEASURED (logs have attempts, not calls) | 15 (clean PASS); up to ~41 with 2 revisions | — |
| Avg DB queries | NOT MEASURED | 830 statements (769 SELECT) ≈ ≤3 s | DB exonerated as bottleneck |
| Avg revision count | 0.0 (pre-Nov-15 full logs) | 0.4 post-Nov-15; 0.75 in Dec (n=10) | Increased, driven by #10 mechanism |
| Genuine unsupported-claim findings | 0 in all 158 logs | 0 today | No genuine semantic-claim regression observed |

*Historically documented* vs *measured now* vs *recollection* are labelled per-row above; no estimates are presented as measurements.

---

## 5. Root causes ranked (Phase 5)

### R1 — CONFIRMED. Provider instability on the configured model (503 bursts, quota, extreme latency variance)
- **Files:** all LLM call sites via `llm_client.py:97` (single attempt, SDK-default timeout, no retry except semantic review); evidence assessment `evidence_acceptance_service.py:251` (failure → REVISE, no retry).
- **Previous:** Oct logs mostly succeed first-try; provider errors already present but rarer. **Current:** Nov semantic technical failures 69/101 full runs; 40 profile-stage ERROR logs; today 7/8 attempts 503 at extraction, probes 20 s/174 s for trivial prompts alongside a 2.6 s profile-sized success.
- **Evidence strength:** high (158 logs + live probes). **Impact:** largest on both reliability (ERROR/REVISE endings) and perceived slowness (manual re-runs, fast-fail loops). **Fix impact:** high — resilience (bounded retry w/ backoff for extraction, mirroring the existing semantic transient-retry pattern) converts most ERROR endings into completions; quota/model provisioning is a deployment decision.

### R2 — CONFIRMED. `single_credit` FAIL cannot be repaired by the revision loop → 3× downstream cost, then limit-reached
- **Files:** `verification_agent.py:475-483`; routing `career_workflow.py:606-648, 650-709`; gate `career_workflow.py:459`; acceptance insert `evidence_acceptance_service.py:282-296`.
- **Previous:** first occurrence 2026-11-17. **Current:** 11 FAILs Nov+Dec, all ending `REVISION_LIMIT_REACHED` with attempts=3.
- **Evidence:** Dec per-log detail (attempts=3, rev=2/3, FAIL persists). **Impact:** ~2×–3× time on affected runs + guaranteed failure. **Fix impact:** high for those runs — dedupe accepted credit per (CV, skill) at persistence/effective-view build, or make the evidence revision actually repair duplicates. (Do **not** weaken the check; it caught a real invariant violation.)

### R3 — CONFIRMED (structural, not a git regression). Sequential many-call architecture with a giant semantic prompt
- **Files:** `career_recommendation_agent.py:137` (10 sequential calls), `verification_agent.py:698-721` (363 k-char prompt: full occupational context ×10 careers + evidence for every skill), `evidence_acceptance_service.py:403` (sequential per-candidate), no concurrency/caching in the normal path (OKB snapshot caching exists only in the experiment runner).
- **Evidence:** live run — 15 calls/48.0 s of 50.8 s; DB ≈2.9 s. The ~25 s-era experience is only reachable when the provider answers in ~1 s/call, evidence items are few, and no revision fires. **Fix impact:** highest ceiling (parallel/batched reasoning, scoped semantic context) but requires output-equivalence validation and approval.

### R4 — CONFIRMED association, mechanism HYPOTHESISED. 2026-11-15 profile-extraction prompt change
- **Files:** `profile_agent.py` extraction prompt (hash `d6fe58ba→19fd2beb`; old text not in git).
- **Evidence:** PASS 85%→5% and evidence-per-run median 3→6 step exactly at the change; `single_credit` FAILs begin 2 days later. **Confounds:** different CVs after Nov 15 (char median fell), provider degradation concurrent (first REVISE Nov 9 predates it). **Fix impact:** unknown until A/B'd — recovering the old prompt diff (if any local backup exists) is a prerequisite.

### R5 — CONFIRMED pre-existing waste. Roadmap-summary LLM call rejected 100% of the time
- **Files:** `learning_roadmap_agent.py:126-168` strict guard vs prompt; fallback always used (161/161 full logs). One wasted call per roadmap attempt, ×3 under revisions. Prompt/guard unchanged in git — not a new regression, but free latency if the call is fixed or removed (removal needs approval; fallback is deterministic and already the de-facto output).

### Ruled out
- Git-committed changes to verification rules, prompts (except R4's uncommitted change), model parameters, retrieval, or scoring — unchanged since initial commit.
- The `career_intelligence_main` switch: KB row counts in main vs e2e are **identical** (10 careers, 87 skills, 155 career_skills, 221 tasks, 120 technologies, …); DB time ≈3 s of 51 s.
- The December `db.py` fix: it only lets previously-503-failing requests execute; for the outage window it *adds* perceived work vs fast failure, but it is not a cause of slow/failed verification in runnable requests.

### Hypothesis (unconfirmed)
- Free-tier quota burn: 363 k-char semantic prompts (≈90 k tokens input, ×3 on revisions) plus 15 calls/run plausibly precipitate the 429/503 bursts seen in logs and today. Provider-side quota data is unavailable to confirm.

---

## 6. Prioritized remediation plan (recommendations only — nothing implemented)

| Priority | Action | Addresses | Approval needed |
|---|---|---|---|
| P0 | Bounded retry with backoff + `Retry-After` for profile extraction (reuse semantic transient-retry pattern, `verification_agent.py:730`); surface provider status in ERROR logs. Evaluate quota tier/model provisioning separately — do not silently switch models. | R1 | Yes (behaviour change) |
| P0 | Fix accepted-evidence duplication at the source (unique (cv_id, skill_id) credit at insert/effective-view) so `single_credit` PASSes by construction; keep the verifier check unchanged. | R2 | Yes |
| P1 | Scope the semantic prompt (e.g. target-career context fully; other careers' reasoning with minimal context) and/or chunk+cache KB contexts; measure prompt chars + quota before/after. | R3, quota hypothesis | Yes (verification-input change — strictness must be preserved) |
| P1 | Reduce sequential calls: parallelise per-career reasoning and per-evidence assessment, or single-call multi-career reasoning; validate output equivalence on frozen cases. | R3 | Yes |
| P2 | Resolve roadmap-summary mismatch: fix prompt to satisfy the guard, or drop the LLM call and keep the deterministic fallback openly. | R5 | Yes |
| P2 | Add per-node duration, LLM call counts, and provider token-usage capture to analysis logs (`llm_client.py` currently discards usage) so future regressions are measurable. | All measurement gaps | Yes (observability only) |
| P2 | Recover the Nov-15 prompt diff if any local copy exists; A/B old vs new prompt on evidence counts/`single_credit` rate. | R4 | Investigation only |

**Explicitly not recommended:** loosening any verification check, raising `max_revisions`, or bypassing semantic review to chase PASS rate — the logs show genuine-claim failures are zero; the failures are technical and structural.

---

## 7. Limitations

- Pre-2026-11-28 code (which generated most logs) is not in git; the Nov-15 prompt change and log-schema evolution are observed only via hashes/metadata, old text irrecoverable from the repo.
- No historical durations, token counts, or LLM-call counts exist in logs — latency baseline rests on stage-3 experiment timings (different execution path) + user recollection.
- Current live evidence: 1 completed run + 7 provider-failed attempts + 3 probes during a flapping-provider window; warm-run latency and revision-run latency are extrapolated from the completed run's stage costs, not directly measured.
- Measurements used the isolated e2e DB (KB identical to main, verified) with a synthetic CV; exact API-path PDF extraction and main-DB user profiles may shift stage times modestly, not the LLM-call structure that dominates.
