# Verification Agent fault-injection evaluation

- **analysis_id:** `20261206T193205Z_verifier-fault-injection`
- **generated_at_utc:** `2026-12-06T19:32:05.586841Z`
- **git_commit:** `2baff3071d9f5410d597bef2c558f3eab386b8a1`
- **git_dirty:** `True`
- **git_dirty_file_count:** 14

## Design

- **n scenarios:** 5
- **n faults:** 8
- **n fault runs (scenarios x faults):** 40
- **n clean controls:** 5
- **n expected injections:** 45
- **ID convention:** `scenario|check_name`
- **target career:** `C001`
- **seed:** 20261207 (fixed; no randomness is used)

### Scenarios

- `c001_eff_s002_missing`
- `c001_eff_s002_claimed`
- `c001_eff_s002_missing_unmatched1`
- `c001_eff_s002_claimed_unmatched1`
- `c001_eff_s002_missing_unmatched2`

### Fault catalogue

| fault_id | description |
|---|---|
| `score_tampering` | Change one recommendation's fit_score across the rank boundary without reordering the list. |
| `rank_swap` | Swap the top two recommendations without changing their scores. |
| `unknown_skill_id` | Append a non-canonical skill_id to a recommendation skill category. |
| `roadmap_emptied` | Remove every roadmap item while Step 9 still reports gaps. |
| `roadmap_non_gap_item` | Add a roadmap item for a skill that Step 9 did not classify as a gap. |
| `narrative_category_mismatch` | Place a Step 9 gap skill in the Step 10 narrative `strengths` category. |
| `evidenced_without_accepted_evidence` | Remove accepted-evidence provenance from a matched_evidenced skill in the Step 9 output. |
| `linked_without_evidence` | Mark a non-required effective skill 'linked' while it has no accepted evidence. |

## Semantic review

- **status:** not evaluated (requires live LLM, needs my approval)
- **reason:** All fixtures use deterministic fallback text, so the semantic reviewer is not required. No live LLM call was made.

## Clean controls

- **n:** 5
- **PASS count:** 5
- **flagged checks:** 0
- **clean-control false-positive rate:** 0.0000

| scenario | status | audited checks | flagged checks |
|---|---|---|---|
| `c001_eff_s002_missing` | PASS | 23 | 0 |
| `c001_eff_s002_claimed` | PASS | 23 | 0 |
| `c001_eff_s002_missing_unmatched1` | PASS | 23 | 0 |
| `c001_eff_s002_claimed_unmatched1` | PASS | 23 | 0 |
| `c001_eff_s002_missing_unmatched2` | PASS | 23 | 0 |

## Overall detection

| metric | value |
|---|---|
| n fault runs | 40 |
| n expected injections | 45 |
| detected | 45 |
| undetected | 0 |
| detection recall | 1.0000 |
| recall Wilson 95% CI | 1.0000 [0.9213, 1.0000] (n=45, k=45) |
| detection precision | 1.0000 |
| clean-control false-positive rate | 0.0000 |
| collateral flags | 0 |
| tp / fp / fn | 45 / 0 / 0 |

## Per-fault results

| fault_id | runs | injections | detected | recall | recall Wilson 95% CI | precision | collateral | undetected |
|---|---|---|---|---|---|---|---|---|
| `score_tampering` | 5 | 10 | 10 | 1.0000 | 1.0000 [0.7225, 1.0000] (n=10, k=10) | 1.0000 | 0 | 0 |
| `rank_swap` | 5 | 5 | 5 | 1.0000 | 1.0000 [0.5655, 1.0000] (n=5, k=5) | 1.0000 | 0 | 0 |
| `unknown_skill_id` | 5 | 5 | 5 | 1.0000 | 1.0000 [0.5655, 1.0000] (n=5, k=5) | 1.0000 | 0 | 0 |
| `roadmap_emptied` | 5 | 5 | 5 | 1.0000 | 1.0000 [0.5655, 1.0000] (n=5, k=5) | 1.0000 | 0 | 0 |
| `roadmap_non_gap_item` | 5 | 10 | 10 | 1.0000 | 1.0000 [0.7225, 1.0000] (n=10, k=10) | 1.0000 | 0 | 0 |
| `narrative_category_mismatch` | 5 | 5 | 5 | 1.0000 | 1.0000 [0.5655, 1.0000] (n=5, k=5) | 1.0000 | 0 | 0 |
| `evidenced_without_accepted_evidence` | 5 | 10 | 10 | 1.0000 | 1.0000 [0.7225, 1.0000] (n=10, k=10) | 1.0000 | 0 | 0 |
| `linked_without_evidence` | 5 | 5 | 5 | 1.0000 | 1.0000 [0.5655, 1.0000] (n=5, k=5) | 1.0000 | 0 | 0 |

## Undetected faults

- None.

## Collateral flags

- None.

## Limitations

- Detection is measured with the real deterministic verifier, which recomputes the same outputs with the same functions; high recall for tampering is expected by construction, not evidence of genuine semantic capability.
- The scenarios are synthetic offline unit fixtures over two careers; they are not a sample of production candidate profiles.
- Evidence faults are injected at the effective-evidence boundary because the verifier's evidence checks operate on that view.
- Semantic occupational-claim review was not evaluated: not evaluated (requires live LLM, needs my approval).
- A false positive is counted only from unmutated clean controls; extra flags on a mutated run are reported separately as collateral.

## Input provenance (SHA-256)

| input | sha256 |
|---|---|
| `backend/app/agents/verification_agent.py` | `6a232c3c8032f8a9aa68c2960a5260b28b3d00a0a82d7bca25ba0d03b2d25f5f` |
| `backend/app/evaluation/metrics.py` | `c93093b4e4c29f609a2a4b28305ca0457bcf4490fc338dc65b8b99f7b2d506ee` |
| `backend/app/evaluation/schemas.py` | `17d5dc5839833082acbc6653beaf90b8994de8f5c8a025eccd7f68e2285a36de` |
| `backend/app/schemas/career_fit.py` | `f9abc3b23f879bd384be6972c9312a98310948d37e2e331b1d369229e23e546e` |
| `backend/app/schemas/learning_roadmap.py` | `ae484307db64c16c2ca8d560acee77911c579b6192024e00b6612612fe40530b` |
| `backend/app/schemas/skill_gap.py` | `ab5b2d47a145d69678a48b361a72bf155b7f2bdd073e20095120968deea6fa32` |
| `backend/app/schemas/skill_gap_agent.py` | `b75e32ec75eb593018dd2779782c0915de1a4bf7788c2b62d73e98cd61ac3667` |
| `backend/app/schemas/user.py` | `25fdcf866d3a23b97473619a2bedaa4ecc343897747df6886e8c63678b5250b6` |
| `backend/app/schemas/verification.py` | `d4f6debf077172f14fbb004335c34af0ada356d81bcd8de5ad6dab67b0c6f551` |
| `backend/app/services/career_fit_service.py` | `03bfaff2c07fde5d78fb857ddae6da852f1f27ef29911712c940cd66985ad2c8` |
| `backend/app/services/skill_gap_service.py` | `fca829e15da557a6e19c948d7323288118c71842cbd0ef3e390aaebd03768563` |
| `backend/scripts/eval_verifier_fault_injection.py` | `c867693bfae59bde0ba106fb2559f249ce722cd48a19fbba51fc94d09b78732a` |
| `backend/tests/test_verification_agent_unit.py` | `7ab1e5f59ebe339c692e0f63f54775e60662feae87f7956882bb2c035f162e53` |
