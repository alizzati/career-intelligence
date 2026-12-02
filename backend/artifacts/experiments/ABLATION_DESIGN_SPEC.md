# Ablation Study Design Specification

**Document:** `ABLATION_DESIGN_SPEC.md`  
**Purpose:** Authoritative reference for the ablation study design of the Hybrid Verified Multi-Agent System for IT Career Recommendation.  
**Status:** Research design specification  
**Scope:** B0, B2, B3, and F configurations.

---

## 1. Purpose of the Ablation Study

The ablation study evaluates the contribution of different approaches and components in the proposed career recommendation system.

The study compares four configurations:

- **B0 — LLM-only:** Career recommendation using LLM without OKB.
- **B2 — LLM + OKB:** Career recommendation using LLM with structured occupational knowledge from OKB.
- **B3 — Deterministic-only:** Career recommendation using deterministic CV processing, skill extraction, normalization, and matching with OKB, without any LLM.
- **F — Full Hybrid Multi-Agent System:** The complete proposed system combining LLM, OKB, deterministic computation, skill-gap analysis, learning roadmap generation, and verification.

The purpose is to evaluate the end-to-end behavior of these approaches, not merely to compare isolated ranking formulas.

Each configuration must process the original CV input through its own designated pipeline. A shared pre-extracted profile must not be used to bypass the extraction differences that are part of the experiment.

## 2. General Experimental Principles

All configurations must follow these principles:

1. Use the same original CV dataset and the same candidate cases wherever possible.
2. Use the same fixed set of 10 IT career categories.
3. Use the same ground-truth labels and evaluation definitions.
4. Process original CV documents independently according to each configuration's extraction method.
5. Do not reuse a shared LLM-extracted profile as the initial input for every configuration.
6. Preserve the same frozen OKB version for configurations that use OKB.
7. Record configuration settings, extraction methods, prompt versions, OKB snapshot identifiers, and execution status.
8. Record failed, incomplete, and successful cases separately. Do not silently exclude failures from reporting.
9. Do not change historical experiment artifacts when implementing a revised design.
10. Any change to the experimental protocol must be recorded as a new experiment version.

The extraction method is intentionally different between configurations. This is part of the end-to-end comparison and must be documented when interpreting results.

## 3. Configuration Definitions

### 3.1 B0 — LLM-only Baseline

**Objective:** Evaluate the capability of an LLM to recommend IT careers and identify skill gaps without structured occupational knowledge from OKB.

**Required pipeline:**

1. Receive the original CV document.
2. Extract relevant profile information and skill mentions using an LLM.
3. Provide the extracted profile information to the LLM.
4. Provide the fixed list of 10 IT career categories.
5. Let the LLM determine the career ranking.
6. Let the LLM determine the skill gaps based on the profile and recommendation results.
7. Return the output without Verification Agent processing.

**Constraints:**

- Must not use OKB as an occupational knowledge source.
- Must not use OKB career-skill relationships.
- Must not use deterministic career-fit scoring to determine the ranking.
- Must not use the Verification Agent.
- Must not perform verification-based iteration or revision.
- Ranking decisions must be made by the LLM.

### 3.2 B2 — LLM + Occupational Knowledge Base

**Objective:** Evaluate whether structured occupational knowledge from OKB improves LLM-based career recommendation and skill-gap analysis.

**Required pipeline:**

1. Receive the original CV document.
2. Extract relevant profile information and skill mentions using an LLM.
3. Retrieve relevant occupational information from OKB.
4. Provide the LLM with relevant OKB information, including skills, tasks, and other applicable occupational information.
5. Do not provide additional core/secondary classification information unless explicitly specified in a separately approved experiment protocol.
6. Let the LLM determine the ranking of the 10 IT career categories.
7. Let the LLM determine the skill gaps using the CV information and OKB context.
8. Return the output without Verification Agent processing.

**Constraints:**

- Must use OKB as contextual occupational knowledge.
- Must not use deterministic career-fit scoring to determine the ranking.
- The LLM must make the final ranking decision.
- Must not use the Verification Agent.
- Must not perform verification-based iteration or revision.
- Must not silently inherit verification or revision behavior from the full system.

### 3.3 B3 — Deterministic-only Baseline

**Objective:** Evaluate an end-to-end deterministic approach using original CV documents and structured occupational knowledge, without any LLM assistance.

**Required pipeline:**

1. Receive the original CV document.
2. Extract document text using non-LLM parsing tools.
3. Identify skill mentions using deterministic methods, such as:
   - Skill dictionaries.
   - Explicit aliases.
   - Pattern matching.
   - Rule-based extraction.
   - Other reproducible non-LLM methods.
4. Normalize identified skill mentions into canonical OKB skill identifiers using deterministic matching only.
5. Retrieve career-skill relationships from the frozen OKB.
6. Calculate career-fit scores using the existing deterministic scoring formula.
7. Rank the 10 IT career categories using the calculated scores.
8. Perform skill-gap analysis using deterministic matching results.
9. Return the output without Verification Agent processing.

**Strict constraints:**

- No LLM may be used anywhere in the B3 pipeline.
- No LLM-based CV extraction.
- No LLM-based skill identification.
- No LLM-assisted skill normalization.
- No LLM-based career ranking.
- No LLM-based skill-gap decisions.
- No indirect LLM calls through shared agents, helper services, APIs, or fallback mechanisms.
- Must not use the Verification Agent.
- Must not perform verification-based iteration or revision.

Non-LLM document parsers, deterministic NLP tools, dictionaries, aliases, and rule-based methods are allowed.

**Important:** B3 must process the original CV itself. It must not consume an LLM-generated FrozenProfileBundle or any other LLM-derived intermediate profile.

The existing OKB taxonomy, career-skill relationships, and deterministic scoring formula must remain unchanged unless a separate research decision explicitly approves a change.

Unmatched skill mentions must be recorded and reported. They must not be silently discarded or assigned invented canonical IDs.

### 3.4 F — Full Hybrid Multi-Agent System

**Objective:** Evaluate the complete proposed hybrid multi-agent system.

**Required pipeline:**

1. Receive the original CV document.
2. Process the CV through the full Profile Agent pipeline.
3. Use LLM to extract relevant profile information and skill mentions.
4. Use OKB to ground skill identification and normalization in canonical occupational knowledge.
5. Produce a structured profile representation with supporting evidence.
6. Retrieve relevant career-skill relationships from OKB.
7. Calculate career-fit scores using the deterministic scoring formula.
8. Rank the 10 IT career categories using deterministic career-fit results.
9. Perform skill-gap analysis based on the matching results.
10. Generate a learning roadmap based on the identified skill gaps.
11. Invoke the Verification Agent to examine output consistency, evidence, provenance, and semantic correctness.
12. Support bounded revision when verification identifies issues that are eligible for correction.
13. Return the final verified output and verification record.

**Constraints:**

- Must use LLM as part of the profile-processing pipeline.
- Must use OKB as the occupational knowledge source.
- Must use deterministic career-fit calculation.
- Must include skill-gap analysis and learning roadmap generation.
- Must use the Verification Agent.
- Must support bounded revision according to the configured limit.
- Verification must not silently replace the deterministic scoring formula or invent unsupported evidence.

The exact role of LLM in skill normalization and other Profile Agent operations must be documented from the actual implementation. Do not assume that every normalization operation is performed by LLM.

## 4. Configuration Comparison

| Component | B0 | B2 | B3 | F |
|---|---|---|---|---|
| Original CV input | Required | Required | Required | Required |
| LLM profile/skill extraction | Yes | Yes | No | Yes |
| Non-LLM skill extraction | No | No | Yes | Not the primary extraction method |
| OKB occupational knowledge | No | Yes | Yes | Yes |
| LLM-assisted skill normalization | Not applicable | Implementation-dependent | No | Implementation-dependent |
| Deterministic skill normalization | No | Not the ranking decision mechanism | Yes | Used where specified by the full pipeline |
| LLM career ranking | Yes | Yes | No | No |
| Deterministic career-fit | No | No | Yes | Yes |
| Skill-gap analysis | LLM | LLM | Deterministic | Hybrid pipeline |
| Learning roadmap | Not required | Not required | Not required | Yes |
| Verification Agent | No | No | No | Yes |
| Verification-based revision | No | No | No | Yes |

This table defines the intended configuration differences. Actual implementation compliance must be established through source-code inspection and runtime evidence.

## 5. Intended Ablation Comparisons

### B0 vs B2

**Research question:** Does structured occupational knowledge from OKB improve LLM-based career recommendation compared with an LLM-only approach?

The primary difference is the availability of OKB occupational information.

### B2 vs B3

**Research question:** How does an LLM-based approach using occupational knowledge compare with a deterministic-only end-to-end approach using the same occupational knowledge source?

This comparison concerns the overall pipeline, including extraction, skill identification, normalization, ranking, and skill-gap analysis.

It is not an isolated comparison of ranking algorithms because the configurations intentionally use different processing methods.

### B3 vs F

**Research question:** How does the full hybrid multi-agent approach compare with the deterministic-only approach?

The full system introduces LLM-assisted profile processing and additional downstream capabilities, including learning roadmap generation and verification.

This comparison evaluates the combined contribution of those additions. It must not be interpreted as an isolated measurement of Verification Agent contribution.

An isolated Verification Agent evaluation would require an additional configuration identical to F except that verification is disabled.

## 6. Evaluation and Reporting Requirements

At minimum, the experiment report should include:

### Career recommendation metrics

- Hit@1
- Hit@3
- Mean Reciprocal Rank (MRR)
- Normalized Discounted Cumulative Gain (nDCG)

### Input and normalization diagnostics

- Number of CVs processed.
- Number of successful and failed cases.
- Number of extracted skill mentions.
- Number of normalized canonical skills.
- Skill normalization match rate.
- Number of unmatched skill mentions.
- Number of zero-score cases.
- Number of distinct career-fit scores.
- Number and size of ranking ties.

### Full-system diagnostics

- Skill-gap category counts.
- Learning roadmap generation status.
- Verification invocation status.
- Verification PASS/FAIL status.
- Number of verification checks.
- Number of unsupported claims.
- Revision count.
- Final execution status.

Report both aggregate metrics and per-CV results. Distinguish available-case metrics from paired-cohort metrics and explain the handling of failed or missing cases.

Do not interpret a high ranking metric without examining input quality, normalization coverage, and execution failures.

## 7. Experimental Integrity and Preservation

- Preserve historical experiment runs and their artifacts.
- Do not overwrite previous run identifiers or outputs.
- Use a new experiment identifier for any changed protocol.
- Keep the frozen OKB version unchanged.
- Do not modify the existing deterministic scoring formula without explicit approval.
- Do not invent skills, aliases, career requirements, learning resources, or ground-truth labels.
- Record the exact extraction and normalization methods used by each configuration.
- Ensure that B3 has no direct or indirect LLM dependency.
- Ensure that B0, B2, and B3 do not invoke verification or verification-based revisions.
- Ensure that F follows the full hybrid pipeline.

## 8. Implementation Status

This document specifies the intended research design. It does not certify that the current source code complies with it.

Implementation status must be established through read-only source inspection and, later, appropriately approved testing.

Any discrepancy must be documented before implementation changes are made.

No implementation change, experiment rerun, database operation, or modification of historical artifacts is authorized merely by the existence of this specification.

---

**End of specification.**