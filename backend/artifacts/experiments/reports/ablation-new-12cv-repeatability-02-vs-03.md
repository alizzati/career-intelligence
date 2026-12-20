# Ablation Repeatability Comparison — Run 02 vs Run 03

- Dataset: `ablation-new-12cv-v1-20261218`
- Compared runs: `ablation-new-12cv-20261218-02` vs `ablation-new-12cv-20261218-03`
- Protocol: `ablation14-independent-inputs/1.0`
- Configurations: `B0`, `B2`, `B3`, `F`
- Scope: 12 original CVs, Profile (27) through Profile (38)
- Run 03 output: `backend/artifacts/experiments/candidate_batches/ablation-new-12cv-20261218-03/`
- Comparison baseline: `backend/artifacts/experiments/candidate_batches/ablation-new-12cv-20261218-02/`

Run 03 used the same experimental setup, dataset, prompts, model, scoring, snapshot, and isolated test database as run 02. No application, prompt, scoring, Knowledge Base, or methodology changes were made. Runs 01 and 02 were not modified. The run 03 artifacts contain 48 configuration run records, 12 per-case manifests, 12 frozen inputs, and the final summary artifacts.

---

## 1. Experiment provenance comparison

### 1.1 Core provenance

| Provenance field | Run 02 | Run 03 | Match |
|---|---|---|---|
| Run ID | `ablation-new-12cv-20261218-02` | `ablation-new-12cv-20261218-03` | Expected difference only |
| Generated at (UTC) | `2026-12-18T03:30:59.264516Z` | `2026-12-18T04:25:01.143098Z` | Expected difference only |
| Dataset version | `ablation-new-12cv-v1-20261218` | `ablation-new-12cv-v1-20261218` | Yes |
| Protocol ID | `ablation14-independent-inputs/1.0` | `ablation14-independent-inputs/1.0` | Yes |
| Configurations | `B0`, `B2`, `B3`, `F` | `B0`, `B2`, `B3`, `F` | Yes |
| Model | `gemini-3.5-flash-lite` | `gemini-3.5-flash-lite` | Yes |
| Manifest fingerprint (`manifest_sha256`) | `019422db4d5830f6308d17d2669dd78bb7a75f5b3632abc19ee0f241965d91b4` | `019422db4d5830f6308d17d2669dd78bb7a75f5b3632abc19ee0f241965d91b4` | Yes |
| Ground-truth workbook SHA-256 | `67c60fcabdccf0a32fe7d83d1b4f64698a04734374163fe50a3d5595eec65dd7` | `67c60fcabdccf0a32fe7d83d1b4f64698a04734374163fe50a3d5595eec65dd7` | Yes |
| Extractor prompt SHA-256 | `3b6efa8c0d71e200711b631ffda0ee4693ecdf8adf8bb54ec43db35ad6c0eedf` | `3b6efa8c0d71e200711b631ffda0ee4693ecdf8adf8bb54ec43db35ad6c0eedf` | Yes |
| OKB snapshot ID | `okb-394ceb4c48467937` | `okb-394ceb4c48467937` | Yes |
| OKB snapshot fingerprint | `394ceb4c484679373b2705040a3fe5a70bdbda606ea15071a80c6195abbd60f5` | `394ceb4c484679373b2705040a3fe5a70bdbda606ea15071a80c6195abbd60f5` | Yes |
| Database identity | `localhost:5433`, `career_intelligence_e2e_test` | `localhost:5433`, `career_intelligence_e2e_test` | Yes |
| Cleanup result | 12 success, 0 failed | 12 success, 0 failed | Yes |

### 1.2 Execution and input-protocol provenance

- The same 12 CVs, workbook, candidate crosswalk, subset manifest, labels, and canonical career IDs were used in both runs.
- Run 03 used the same live batch-runner flags and configuration as run 02, changing only the run ID and output directory.
- Snapshot readiness was checked before execution: `compute_okb_snapshot()` returned `okb-394ceb4c48467937` with fingerprint `394ceb4c484679373b2705040a3fe5a70bdbda606ea15071a80c6195abbd60f5`, and the active database was `career_intelligence_e2e_test`.
- Dry-run completed with exit code `0`, planned 48 runs, recorded `llm_calls: 0` and `database_operations: 0`, and did not create the run output directory.
- Independent-input protocol was preserved: records carry `metadata.independent_input_provenance: true`, `deprecated_bundle_fallback: false`, and no run 02 profiles, bundles, cached LLM outputs, recommendations, or skill-gap outputs were reused.
- Both runs contain 12 frozen input artifacts and 12 per-case manifests. Run 03 contains all 48 configuration run records: 4 configurations × 12 CVs.
- The OKB snapshot artifact is byte-for-byte identical between runs: SHA-256 `789be724172ab659be33eb3278f112448271c437ecfa42a933658f5b6a654e03` for both snapshot files.
- The isolated database `career_intelligence_main` was not used.

### 1.3 Artifact integrity

| Artifact | Run 02 SHA-256 | Run 03 SHA-256 |
|---|---|---|
| `summary.json` | `9eb96628339bba98daf0b7b0df97be5890f7e375e4a7e7195771bd323927c772` | `7f36fc764d4ee1d771df58b72cbdb765bf783fa9727a6fb00d7977a0fa437f32` |
| `summary.md` | `4c074b8ac96aebb791ca0a3a2f6a530cdd8f874ff25b4c9636b378b4821450db` | `10f7678d51b5be8d5dedb07142f0ba81a482ef720c04ea173582556399785c06` |
| `cases.csv` | `8aa460c389909e642eac065d47cb222fa9020e9d5a592d74c87a0dd72b21a223` | `5e8b94278da2d513d6040315c8e9dc12aa9accaed86bf360ce5a938f45a8903b` |
| `checkpoint.json` | `cef5b7de607d72bc219a11617466a03a46cd783d02489d41533045c4d8ebd5c6` | `777b33463a312d24b9958baf009a901e82211c386dd0ff5144590a6d261a5b67` |
| OKB snapshot artifact | `789be724172ab659be33eb3278f112448271c437ecfa42a933658f5b6a654e03` | `789be724172ab659be33eb3278f112448271c437ecfa42a933658f5b6a654e03` |

Run 02 remains unchanged. Run 01 also remains unchanged (`summary.json` SHA-256 `1a66d99a2e8f5b5fb434451db269dc649f2ee7ff4501f11b853620dbb224a7ed`).

---

## 2. Execution summary

| Run | Configuration | Planned | Completed | Failed | Valid predictions | Invalid or incomplete | Prediction coverage | Execution success rate |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Run 02 | B0 | 12 | 12 | 0 | 12 | 0 | 1.0000 | 1.0000 |
| Run 02 | B2 | 12 | 8 | 4 | 8 | 0 | 0.6667 | 0.6667 |
| Run 02 | B3 | 12 | 12 | 0 | 12 | 0 | 1.0000 | 1.0000 |
| Run 02 | F | 12 | 12 | 0 | 12 | 0 | 1.0000 | 1.0000 |
| Run 02 | **Total** | **48** | **44** | **4** | **44** | **0** | **0.9167** | **0.9167** |
| Run 03 | B0 | 12 | 7 | 5 | 7 | 0 | 0.5833 | 0.5833 |
| Run 03 | B2 | 12 | 5 | 7 | 5 | 0 | 0.4167 | 0.4167 |
| Run 03 | B3 | 12 | 12 | 0 | 12 | 0 | 1.0000 | 1.0000 |
| Run 03 | F | 12 | 8 | 4 | 8 | 0 | 0.6667 | 0.6667 |
| Run 03 | **Total** | **48** | **32** | **16** | **32** | **0** | **0.6667** | **0.6667** |

- Run 02 valid CV sets: B0 all 12; B2 Profiles 29, 32, 33, 34, 35, 36, 37, 38; B3 all 12; F all 12.
- Run 03 valid CV sets: B0 Profiles 27, 28, 29, 30, 31, 33, 34; B2 Profiles 29, 31, 32, 33, 34; B3 all 12; F Profiles 27, 28, 29, 30, 31, 32, 33, 34.
- Run 03 had 0 invalid or incomplete predictions; all 16 non-successful configuration runs were recorded as failures rather than scored as predictions.
- Run 03 verification: 48 configuration run records (32 `success`, 16 failed), 12 case manifests, 12 frozen inputs, `summary.json`, `summary.md`, `cases.csv`, `checkpoint.json`, and the snapshot artifact are present and consistent with the final summary.

---

## 3. Per-CV ranking comparison

All rankings below are from `normalized_evaluation_output.recommendation.ranking`; failed runs have no ranking or metrics. `N/A` indicates that the configuration run failed and therefore was not assigned a prediction score. Annotator 1 and annotator 2 career metrics were identical in both runs, so rankings are shown once.

### 3.1 B0

| Candidate | CV ID | Run 02 Top-1 | Run 02 Top-3 | Run 03 Top-1 | Run 03 Top-3 | Ranking difference |
|---|---|---|---|---|---|---|
| Profile (27) | `cv-39251c71a3971d9e` | C03 | C03, C01, C02 | C03 | C03, C01, C02 | 3 positions changed |
| Profile (28) | `cv-6e1ac3991eff71e1` | C03 | C03, C02, C01 | C03 | C03, C02, C01 | 4 positions changed |
| Profile (29) | `cv-fd91bdcc211eea18` | C04 | C04, C03, C05 | C04 | C04, C05, C03 | 6 positions changed; Top-3 order changed |
| Profile (30) | `cv-780199cf5bef2a9f` | C03 | C03, C01, C02 | C03 | C03, C01, C02 | 3 positions changed |
| Profile (31) | `cv-007e5a1b69d16859` | C04 | C04, C05, C06 | C04 | C04, C06, C07 | 6 positions changed; Top-3 set changed |
| Profile (32) | `cv-c895d33ee50fe0ba` | C03 | C03, C01, C02 | N/A | N/A | success → validation failure |
| Profile (33) | `cv-c53b55ff390226d0` | C07 | C07, C06, C05 | C07 | C07, C06, C05 | 4 positions changed |
| Profile (34) | `cv-a15d1ba417b18702` | C07 | C07, C06, C03 | C07 | C07, C06, C05 | 3 positions changed; Top-3 set changed |
| Profile (35) | `cv-9d8f0c529af61854` | C03 | C03, C01, C02 | N/A | N/A | success → model API failure |
| Profile (36) | `cv-683a250a567b068f` | C03 | C03, C07, C01 | N/A | N/A | success → model API failure |
| Profile (37) | `cv-7439890b57124b55` | C03 | C03, C01, C06 | N/A | N/A | success → model API failure |
| Profile (38) | `cv-7bfa8d75ccd6228c` | C01 | C01, C03, C02 | N/A | N/A | success → model API failure |

### 3.2 B2

| Candidate | CV ID | Run 02 Top-1 | Run 02 Top-3 | Run 03 Top-1 | Run 03 Top-3 | Ranking difference |
|---|---|---|---|---|---|---|
| Profile (27) | `cv-39251c71a3971d9e` | N/A | N/A | N/A | N/A | validation failure in both; error text differs |
| Profile (28) | `cv-6e1ac3991eff71e1` | N/A | N/A | N/A | N/A | validation failure in both |
| Profile (29) | `cv-fd91bdcc211eea18` | C04 | C04, C06, C05 | C04 | C04, C06, C05 | 2 positions changed |
| Profile (30) | `cv-780199cf5bef2a9f` | N/A | N/A | N/A | N/A | validation failure in both |
| Profile (31) | `cv-007e5a1b69d16859` | N/A | N/A | C05 | C05, C04, C06 | validation failure → success (new prediction) |
| Profile (32) | `cv-c895d33ee50fe0ba` | C03 | C03, C01, C02 | C03 | C03, C01, C02 | 4 positions changed |
| Profile (33) | `cv-c53b55ff390226d0` | C07 | C07, C06, C03 | C07 | C07, C06, C05 | 3 positions changed; Top-3 set changed |
| Profile (34) | `cv-a15d1ba417b18702` | C03 | C03, C01, C02 | C03 | C03, C01, C02 | 2 positions changed |
| Profile (35) | `cv-9d8f0c529af61854` | C03 | C03, C01, C02 | N/A | N/A | success → model API failure |
| Profile (36) | `cv-683a250a567b068f` | C03 | C03, C01, C02 | N/A | N/A | success → model API failure |
| Profile (37) | `cv-7439890b57124b55` | C01 | C01, C03, C02 | N/A | N/A | success → model API failure |
| Profile (38) | `cv-7bfa8d75ccd6228c` | C03 | C03, C01, C02 | N/A | N/A | success → model API failure |

### 3.3 B3

| Candidate | CV ID | Run 02 Top-1 | Run 02 Top-3 | Run 03 Top-1 | Run 03 Top-3 | Ranking difference |
|---|---|---|---|---|---|---|
| Profile (27) | `cv-39251c71a3971d9e` | C01 | C01, C02, C03 | C01 | C01, C02, C03 | None; full ranking and Top-3 identical |
| Profile (28) | `cv-6e1ac3991eff71e1` | C01 | C01, C02, C03 | C01 | C01, C02, C03 | None; full ranking and Top-3 identical |
| Profile (29) | `cv-fd91bdcc211eea18` | C04 | C04, C06, C07 | C04 | C04, C06, C07 | None; full ranking and Top-3 identical |
| Profile (30) | `cv-780199cf5bef2a9f` | C01 | C01, C03, C05 | C01 | C01, C03, C05 | None; full ranking and Top-3 identical |
| Profile (31) | `cv-007e5a1b69d16859` | C01 | C01, C03, C02 | C01 | C01, C03, C02 | None; full ranking and Top-3 identical |
| Profile (32) | `cv-c895d33ee50fe0ba` | C01 | C01, C03, C02 | C01 | C01, C03, C02 | None; full ranking and Top-3 identical |
| Profile (33) | `cv-c53b55ff390226d0` | C04 | C04, C06, C07 | C04 | C04, C06, C07 | None; full ranking and Top-3 identical |
| Profile (34) | `cv-a15d1ba417b18702` | C01 | C01, C03, C02 | C01 | C01, C03, C02 | None; full ranking and Top-3 identical |
| Profile (35) | `cv-9d8f0c529af61854` | C01 | C01, C02, C03 | C01 | C01, C02, C03 | None; full ranking and Top-3 identical |
| Profile (36) | `cv-683a250a567b068f` | C02 | C02, C07, C01 | C02 | C02, C07, C01 | None; full ranking and Top-3 identical |
| Profile (37) | `cv-7439890b57124b55` | C09 | C09, C06, C07 | C09 | C09, C06, C07 | None; full ranking and Top-3 identical |
| Profile (38) | `cv-7bfa8d75ccd6228c` | C07 | C07, C02, C01 | C07 | C07, C02, C01 | None; full ranking and Top-3 identical |

### 3.4 F

| Candidate | CV ID | Run 02 Top-1 | Run 02 Top-3 | Run 03 Top-1 | Run 03 Top-3 | Ranking difference |
|---|---|---|---|---|---|---|
| Profile (27) | `cv-39251c71a3971d9e` | C01 | C01, C02, C03 | C01 | C01, C02, C03 | None; full ranking identical |
| Profile (28) | `cv-6e1ac3991eff71e1` | C01 | C01, C02, C03 | C01 | C01, C02, C03 | None; full ranking identical |
| Profile (29) | `cv-fd91bdcc211eea18` | C04 | C04, C06, C07 | C04 | C04, C06, C07 | None; full ranking identical |
| Profile (30) | `cv-780199cf5bef2a9f` | C03 | C03, C01, C02 | C01 | C01, C03, C05 | 4 positions changed; Top-1 and Top-3 changed |
| Profile (31) | `cv-007e5a1b69d16859` | C01 | C01, C03, C02 | C01 | C01, C03, C02 | None; full ranking identical |
| Profile (32) | `cv-c895d33ee50fe0ba` | C01 | C01, C03, C02 | C01 | C01, C03, C02 | None; full ranking identical |
| Profile (33) | `cv-c53b55ff390226d0` | C04 | C04, C06, C07 | C04 | C04, C06, C07 | None; full ranking identical |
| Profile (34) | `cv-a15d1ba417b18702` | C01 | C01, C02, C03 | C01 | C01, C02, C03 | None; full ranking identical |
| Profile (35) | `cv-9d8f0c529af61854` | C01 | C01, C02, C03 | N/A | N/A | success → runtime failure |
| Profile (36) | `cv-683a250a567b068f` | C02 | C02, C07, C01 | N/A | N/A | success → runtime failure |
| Profile (37) | `cv-7439890b57124b55` | C06 | C06, C07, C09 | N/A | N/A | success → runtime failure |
| Profile (38) | `cv-7bfa8d75ccd6228c` | C07 | C07, C02, C01 | N/A | N/A | success → runtime failure |

---

## 4. Aggregate metric comparison

### 4.1 Aggregate metrics over each run's valid predictions

Annotator 1 and annotator 2 produced identical aggregate values for all configurations and metrics. `n` is the number of valid predictions contributing to the metric.

| Run | Config | n | Top-1 accuracy | Hit@1 | Hit@3 | MRR | nDCG@3 |
|---|---|---:|---:|---:|---:|---:|---:|
| Run 02 | B0 | 12 | 0.3333 | 0.3333 | 0.4167 | 0.4788 | 0.3859 |
| Run 02 | B2 | 8 | 0.2500 | 0.2500 | 0.2500 | 0.3663 | 0.2500 |
| Run 02 | B3 | 12 | 0.0833 | 0.0833 | 0.3333 | 0.2933 | 0.2192 |
| Run 02 | F | 12 | 0.0833 | 0.0833 | 0.3333 | 0.3051 | 0.2302 |
| Run 03 | B0 | 7 | 0.5714 | 0.5714 | 0.5714 | 0.6361 | 0.5714 |
| Run 03 | B2 | 5 | 0.4000 | 0.4000 | 0.6000 | 0.5667 | 0.5262 |
| Run 03 | B3 | 12 | 0.0833 | 0.0833 | 0.3333 | 0.2933 | 0.2192 |
| Run 03 | F | 8 | 0.1250 | 0.1250 | 0.2500 | 0.2939 | 0.1875 |

The aggregate values for B0, B2, and F are computed over different valid CV subsets in runs 02 and 03 because run 03 had additional provider and validation failures. They are therefore not a like-for-like comparison; the paired subset below is the appropriate comparison.

### 4.2 Paired comparison on CVs valid in both runs, by configuration

| Config | Paired CV subset | n | Run | Top-1 accuracy | Hit@1 | Hit@3 | MRR | nDCG@3 |
|---|---|---|---:|---|---:|---:|---:|---:|---:|
| B0 | Profiles 27, 28, 29, 30, 31, 33, 34 | 7 | Run 02 | 0.5714 | 0.5714 | 0.5714 | 0.6408 | 0.5714 |
| B0 | same subset | 7 | Run 03 | 0.5714 | 0.5714 | 0.5714 | 0.6361 | 0.5714 |
| B2 | Profiles 29, 32, 33, 34 | 4 | Run 02 | 0.5000 | 0.5000 | 0.5000 | 0.5774 | 0.5000 |
| B2 | same subset | 4 | Run 03 | 0.5000 | 0.5000 | 0.5000 | 0.5833 | 0.5000 |
| B3 | All 12 profiles | 12 | Run 02 | 0.0833 | 0.0833 | 0.3333 | 0.2933 | 0.2192 |
| B3 | same subset | 12 | Run 03 | 0.0833 | 0.0833 | 0.3333 | 0.2933 | 0.2192 |
| F | Profiles 27–34 | 8 | Run 02 | 0.1250 | 0.1250 | 0.2500 | 0.2939 | 0.1875 |
| F | same subset | 8 | Run 03 | 0.1250 | 0.1250 | 0.2500 | 0.2939 | 0.1875 |

### 4.3 Strict all-configuration paired subset

Only Profiles 29 (`cv-fd91bdcc211eea18`), 33 (`cv-c53b55ff390226d0`), and 34 (`cv-a15d1ba417b18702`) were valid in both runs across all four configurations (n = 3).

| Config | Run 02 Top-1 / Hit@1 | Run 03 Top-1 / Hit@1 | Run 02 Hit@3 | Run 03 Hit@3 | Run 02 MRR | Run 03 MRR | Run 02 nDCG@3 | Run 03 nDCG@3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| B0 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| B2 | 0.6667 | 0.6667 | 0.6667 | 0.6667 | 0.7222 | 0.7222 | 0.6667 | 0.6667 |
| B3 | 0.3333 | 0.3333 | 0.6667 | 0.6667 | 0.4861 | 0.4861 | 0.5000 | 0.5000 |
| F | 0.3333 | 0.3333 | 0.6667 | 0.6667 | 0.4861 | 0.4861 | 0.5000 | 0.5000 |

### 4.4 Latency and token usage

Latency was recorded as run `duration_ms` and per-LLM-call `duration_ms`. Token usage was **not recorded** in either run (`token_usage` was absent/null), so token usage cannot be compared.

| Config | Run 02 run median (mean) ms | Run 03 run median (mean) ms | Run 02 LLM calls / total call ms | Run 03 LLM calls / total call ms |
|---|---:|---:|---:|---:|
| B0 | 13,799.42 (16,534.14) | 7,605.73 (6,961.91) | 24 / 198,039.57 | 20 / 82,981.76 |
| B2 | 11,769.02 (12,302.09) | 7,903.63 (10,576.13) | 24 / 147,237.62 | 20 / 126,441.63 |
| B3 | 151.46 (176.29) | 173.16 (206.78) | 0 / 0 | 0 / 0 |
| F | 29,970.77 (39,848.48) | 22,265.09 (111,813.54) | 115 / 470,753.18 | 92 / 1,333,449.27 |

Run 03 F mean latency is inflated by Profile 34 (`1,113,662.09 ms` for one completed run). Run 03 B0 and B2 had fewer successful calls and fewer valid runs than run 02, so lower medians are not direct evidence of improved efficiency.

---

## 5. Prediction consistency analysis

### 5.1 Coverage and failure rate

- Run 02: 44/48 valid predictions, prediction coverage `0.9167`, execution success rate `0.9167`, failure rate `4/48 = 0.0833`. All four failures were B2 validation failures.
- Run 03: 32/48 valid predictions, prediction coverage `0.6667`, execution success rate `0.6667`, failure rate `16/48 = 0.3333` (12 provider `ConnectError` failures + 4 validation failures).
- Invalid or incomplete prediction count was `0` in both runs; failed records were not converted into scored predictions.
- Run 03 coverage by configuration: B0 `0.5833`, B2 `0.4167`, B3 `1.0000`, F `0.6667`.

### 5.2 Ranking consistency on common valid CVs

| Config | Common valid n | Top-1 same | Top-3 set same | Exact full ranking same | Observed differences |
|---|---:|---:|---:|---:|---|
| B0 | 7 | 7/7 (100%) | 5/7 (71.4%) | 0/7 (0%) | All 7 common CVs changed 3–6 positions; Top-3 sets differed for Profiles 31 and 34 |
| B2 | 4 | 4/4 (100%) | 3/4 (75.0%) | 0/4 (0%) | All 4 common CVs changed 2–4 positions; Top-3 set differed for Profile 33 |
| B3 | 12 | 12/12 (100%) | 12/12 (100%) | 12/12 (100%) | No changes |
| F | 8 | 7/8 (87.5%) | 7/8 (87.5%) | 7/8 (87.5%) | Profile 30 only: Top-1 `C03` → `C01`, Top-3 `[C03, C01, C02]` → `[C01, C03, C05]`, 4 positions changed |

Important observations:

- **Identical aggregate metrics do not imply identical outputs.** In B3 the rankings genuinely matched 12/12, but in F the paired aggregate metrics were identical across runs 02 and 03 even though Profile 30's ranking changed. The changed ranking was masked by the aggregate metric values.
- **Same provenance does not imply identical LLM output.** B0, B2, and F had identical extraction provenance on common successful CVs, yet produced changed rankings or downstream outputs. This is consistent with model output variability rather than a method/provenance difference.
- **Differences in metrics across aggregate tables are partly coverage effects.** Run 03's higher B0/B2/F headline values are computed on fewer valid CVs and cannot be attributed solely to model behavior. On common subsets, Top-1 and Hit@3 were unchanged for B0, B2, and F; MRR changed slightly for B0 (`0.6408` → `0.6361`) and B2 (`0.5774` → `0.5833`), and was identical for B3 and F.

### 5.3 Downstream structured-output consistency on common valid CVs

| Config | n | Same skill-gap result | Same roadmap | Same verification payload | Notes |
|---|---:|---:|---:|---:|---|
| B0 | 7 | 7/7 | 7/7 | 7/7 (all N/A) | Career ranking order changed below Top-1 for several CVs, but deterministic skill-gap/roadmap output matched on common CVs |
| B2 | 4 | 3/4 | 4/4 | 4/4 (all N/A) | Profile 29 skill gap changed: run 03 adds `S015: matched_evidenced`; roadmaps still matched |
| B3 | 12 | 12/12 | 12/12 | 12/12 (all N/A) | Deterministic; career ranking, skill gap, and roadmap all matched |
| F | 8 | 0/8 raw equality; 7/8 required-skill status | 7/8 | 6/8 exact payload | Raw skill-gap difference is due to run-local `user_skill_id` values in `unmatched_user_claim_keys`; canonical required-skill status matched 7/8. Profile 30 changed target career `C03` → `C01`. Verification detail is in Section 7. |

The raw normalized evaluation output as a whole differed for every configuration on every common CV because it includes run-local identifiers (such as assigned user/skill IDs or run metadata). The comparisons above therefore use substantive ranking, skill-gap, roadmap, and verification fields rather than whole-object equality.

---

## 6. Profile Agent repeatability

### 6.1 Input extraction provenance consistency

Extraction provenance on CVs that completed successfully in both runs:

| Config | Extraction method | Prompt / source provenance | Common successful CVs with exact provenance match | Notes |
|---|---|---|---:|---|
| B0 | `llm_cv_profile_extraction_b0/1.0` | Prompt `57cef4e5928174c71a77faa8b551b1176c52a79c094839203e16f397a904ba61`; per-CV redacted source hashes | 7/7 | Same model `gemini-3.5-flash-lite`; run 03 had 8 extraction records and 4 `not_started` records for Profiles 35–38 |
| B2 | `llm_cv_profile_extraction_b2/1.0` | Prompt `57cef4e5928174c71a77faa8b551b1176c52a79c094839203e16f397a904ba61`; per-CV redacted source hashes | 4/4 common valid CVs | Run 03 extraction completed for 8 CVs (including validation failures) and was `not_started` for Profiles 35–38 |
| B3 | `deterministic_cv_profile/1.0` | No LLM prompt; deterministic extraction | 12/12 | No LLM usage; identical deterministic behavior |
| F | `profile_agent_run/1.0` | Prompt `19fd2bebd8bac60376a6723a64598c60dae832ccd04da9a7274a670e850459e4`; same model | 8/8 | Run 03 had 8 successful extraction/analysis records and 4 `not_started` records for Profiles 35–38 |

Run 03 extraction provenance summary:

- B0: 8 `llm_cv_profile_extraction_b0/1.0`, 4 `not_started` (Profiles 35–38); all completed records used model `gemini-3.5-flash-lite`.
- B2: 8 `llm_cv_profile_extraction_b2/1.0`, 4 `not_started` (Profiles 35–38); all completed records used model `gemini-3.5-flash-lite`.
- B3: 12 `deterministic_cv_profile/1.0`, `llm_used: false`.
- F: 8 `profile_agent_run/1.0`, 4 `not_started` (Profiles 35–38); all completed records used model `gemini-3.5-flash-lite`.

### 6.2 Profile and downstream repeatability findings

- The extraction **provenance** (method, prompt hash, redacted source hash, model) exactly matched on all CVs successful in both runs: B0 7/7, B2 4/4, B3 12/12, F 8/8.
- That provenance equality does not by itself prove identical extracted profile content. B0 and B2 use LLM extraction, and F uses the LLM Profile Agent; their downstream ranking and structured outputs showed variation despite identical provenance.
- B3 was fully deterministic and repeated all 12 career rankings, skill gaps, and roadmaps exactly.
- B0 ranking order changed on all 7 common valid CVs, while Top-1 stayed the same; B0 skill-gap and roadmap outputs nevertheless matched 7/7 on those CVs.
- B2 Top-1 stayed the same on all 4 common valid CVs; B2 Profile 29's skill-gap status gained `S015: matched_evidenced`, while its roadmap matched.
- F Profile 30 was the only common valid CV with a changed career ranking; its target career changed from `C03` to `C01`, its roadmap changed, and its verification payload changed. The other 7 common F CVs had identical rankings and roadmaps.
- Run 03 B0/B2/F extraction was `not_started` for the four provider-failed CVs (Profiles 35–38); no profile-extraction repeatability conclusion can be drawn for those failed records.
- The B2 Profile 31 result is a coverage change rather than a common-CV repeatability comparison: it was a validation failure in run 02 and a successful prediction in run 03.

---

## 7. Verification Agent repeatability

Only configuration F invokes the Verification Agent. B0, B2, and B3 report verification status `NOT_APPLICABLE` in both runs.

### 7.1 Run-level verification outcomes

| Run | F completed runs | PASS | FAIL | Final unavailable with first-pass FAIL | Runtime failure / unavailable | Revision behavior |
|---|---:|---:|---:|---:|---:|---|
| Run 02 | 12/12 | 10 | 2 (Profiles 30, 34) | 0 | 0 | Both FAIL cases reached revision count 2 |
| Run 03 | 8/12 | 6 (Profiles 27, 28, 29, 31, 32, 33) | 1 (Profile 30) | 1 (Profile 34) | 4 (Profiles 35–38) | PASS cases: revision 0, 47 PASS checks each; Profile 30: revision 2, 46 PASS / 1 FAIL; Profile 34: revision 2, 45 PASS / 1 FAIL / 1 REVISE, final unavailable |

### 7.2 Per-CV verification outcome on common completed F cases

| Candidate | CV ID | Run 02 outcome | Run 03 outcome | Repeatability |
|---|---|---|---|---|
| Profile (27) | `cv-39251c71a3971d9e` | PASS, revision 0, 47 PASS checks | PASS, revision 0, 47 PASS checks | Exact match |
| Profile (28) | `cv-6e1ac3991eff71e1` | PASS, revision 0, 47 PASS checks | PASS, revision 0, 47 PASS checks | Exact match |
| Profile (29) | `cv-fd91bdcc211eea18` | PASS, revision 0, 47 PASS checks | PASS, revision 0, 47 PASS checks | Exact match |
| Profile (30) | `cv-780199cf5bef2a9f` | FAIL, revision 2, 46 PASS / 1 FAIL | FAIL, revision 2, 46 PASS / 1 FAIL | Same status/counts; verification payload differs |
| Profile (31) | `cv-007e5a1b69d16859` | PASS, revision 0, 47 PASS checks | PASS, revision 0, 47 PASS checks | Exact match |
| Profile (32) | `cv-c895d33ee50fe0ba` | PASS, revision 0, 47 PASS checks | PASS, revision 0, 47 PASS checks | Exact match |
| Profile (33) | `cv-c53b55ff390226d0` | PASS, revision 0, 47 PASS checks | PASS, revision 0, 47 PASS checks | Exact match |
| Profile (34) | `cv-a15d1ba417b18702` | FAIL, revision 2, 46 PASS / 1 FAIL | First-pass FAIL; final unavailable, revision 2, 45 PASS / 1 FAIL / 1 REVISE | Outcome changed from final FAIL to final unavailable |

On the 8 F CVs completed in both runs, final verification status was the same for **7/8** cases and the exact verification payload matched for **6/8** cases. Profiles 35–38 were PASS in run 02 but could not be verified in run 03 because those F runs failed at profile analysis with `ConnectError`.

---

## 8. Failure analysis

### 8.1 Run 03 failures

Run 03 recorded 16 configuration failures out of 48 planned runs. Errors were preserved as recorded; validation was not weakened and failures were not converted into fabricated predictions.

| Category | Configuration | Profiles | Count | Stage / error type | Recorded message |
|---|---|---|---:|---|---|
| Provider connection failure | B0 | Profiles 35, 36, 37, 38 | 4 | `profile_bundle_extraction` / `model_api_failure` / `ConnectError` | `Gemini provider request failed; submitted content omitted.` |
| Provider connection failure | B2 | Profiles 35, 36, 37, 38 | 4 | `profile_bundle_extraction` / `model_api_failure` / `ConnectError` | `Gemini provider request failed; submitted content omitted.` |
| Provider connection failure | F | Profiles 35, 36, 37, 38 | 4 | `profile_analysis` / `runtime_failure` / `ConnectError` | `Profile analysis failed; submitted profile details were omitted.` |
| Validation failure | B0 | Profile 32 (`cv-c895d33ee50fe0ba`) | 1 | `baseline_inference` / `validation_failure` / `ValueError` | `B0 candidate skill 'Git' is not supported by an extracted CV mention or explicit CV text` |
| Validation failure | B2 | Profile 27 (`cv-39251c71a3971d9e`) | 1 | `baseline_inference` / `validation_failure` / `ValueError` | `B2 must account for every supplied profile skill mention` |
| Validation failure | B2 | Profile 28 (`cv-6e1ac3991eff71e1`) | 1 | `baseline_inference` / `validation_failure` / `ValueError` | `B2 invalid evidence relationship for skill S065, mention m0005: matched_claimed_only cannot cite a mention with evidence spans` |
| Validation failure | B2 | Profile 30 (`cv-780199cf5bef2a9f`) | 1 | `baseline_inference` / `validation_failure` / `ValueError` | `B2 invalid evidence relationship for skill S065, mention m0002: matched_claimed_only cannot cite a mention with evidence spans` |

Provider-failure details:

- All 12 provider failures occurred on Profiles 35–38 in B0, B2, and F. B3 completed all four of those CVs deterministically with zero LLM calls.
- Each provider-failed record contains a recorded LLM call with `failure_type: ConnectError`, `outcome: failure`, `retry_count: 0`, and a short duration; the failure was recorded directly in the run record and batch continuation followed the existing batch-runner behavior.
- F's provider failures were recorded as runtime failures because profile analysis is the stage that calls the model; B0/B2 failed at profile bundle extraction.

Validation-failure observations:

- B0 had no failures in run 02; Profile 32's `Git` evidence validation failure is new in run 03 and was not forced into a valid prediction.
- B2 Profile 28 and Profile 30 failed in both runs with the same evidence-relationship rule for skill `S065`, though the mention IDs differ per CV and the exact model output varied.
- B2 Profile 27 failed in both runs on its supplied profile mentions, but with different validation messages: run 02 reported mentions being both matched and unmatched; run 03 reported that not every supplied mention was accounted for.
- B2 Profile 31 failed validation in run 02 but succeeded in run 03.

### 8.2 Comparison with run 02 failures

Run 02 had exactly 4 failures, all B2 validation failures:

| Profile | Run 02 error | Run 03 outcome |
|---|---|---|
| Profile (27) | `B2 profile mentions cannot be both matched and unmatched` | Validation failure with different mention-accounting message |
| Profile (28) | `B2 invalid evidence relationship for skill S065, mention m0005` | Same validation rule and evidence-relationship error |
| Profile (30) | `B2 invalid evidence relationship for skill S065, mention m0002` | Same validation rule and evidence-relationship error |
| Profile (31) | `B2 profile mentions cannot be both matched and unmatched` | Success (new valid prediction) |

Run 02 had no provider `ConnectError` failures. Run 03's failure increase is therefore dominated by the 12 provider connection failures on Profiles 35–38, plus one new B0 validation failure and three B2 validation failures. The observed failure pattern is not accompanied by any change in run provenance, model, snapshot, prompt, or scoring setup.

---

## 9. Limitations and conclusions

### 9.1 Limitations

- **Small sample size.** There are only 12 CVs, and errors reduced run 03's valid set. Paired subsets are small: B0 n=7, B2 n=4, B3 n=12, F n=8, and the strict all-configuration paired subset is only n=3. Ratios and rank metrics are sensitive to individual CVs.
- **Non-random coverage loss in run 03.** All 12 provider `ConnectError` failures occurred on Profiles 35–38, reducing coverage more for B0, B2, and F. Aggregate metrics over each run's valid predictions are not directly comparable across runs; the paired analysis is the defensible comparison.
- **LLM nondeterminism cannot be fully separated from other model-side factors.** Provenance confirms identical model, prompts, inputs, snapshot, protocol, and scoring setup, but temperature/top-p/top-k were not fixed in recorded settings (`null` in the records), and no model seed or token log is available. The run-to-run ranking variation in B0/B2/F is consistent with model sampling variability; it should not be labeled an implementation regression without evidence of code or configuration drift.
- **Token usage was not recorded.** Latency is available, but prompt/completion token counts and cost cannot be compared. Latency comparisons are also affected by differing success/failure composition and by the Profile 34 F outlier.
- **Verification detail limits.** Only F uses verification; its PASS/FAIL/unavailable outcomes were recorded, and Profile 34's final status changed even though its first-pass status was FAIL in both runs. The underlying agent-level reasoning text was not independently audited here beyond the recorded verification checks and payloads.
- **Profile extraction content versus provenance.** Exact provenance equality confirms method/prompt/source identity, not byte equality of every LLM-extracted profile; B0/B2/F are LLM-based and showed downstream differences on some common CVs.

### 9.2 Conclusions

1. **Experimental setup preservation succeeded.** Dataset, workbook, manifest, snapshot, model, prompt, protocol, database, and configuration provenance matched run 02, and runs 01/02 remain unchanged. All 48 run 03 configuration records and final summary artifacts are present and consistent.
2. **Run 03 completed with lower coverage than run 02.** Run 03 produced 32 valid predictions out of 48 planned runs (coverage `0.6667`) versus 44/48 (`0.9167`) in run 02. The difference is due to 12 recorded provider `ConnectError` failures on Profiles 35–38 and 4 validation failures, not scoring of failed runs.
3. **B3 was fully repeatable.** B3 produced exactly identical career rankings, skill-gap results, and roadmaps for all 12 CVs across runs, with zero LLM calls.
4. **LLM configurations were partially repeatable.** Top-1 was highly stable (B0 7/7, B2 4/4, F 7/8 on common valid CVs), but full ranking order differed for all common B0 and B2 CVs and for F Profile 30. Identical paired aggregate metrics for F masked a real ranking difference, showing that identical metrics are not proof of identical outputs.
5. **Downstream structured outputs were mostly stable on common CVs.** B0 skill gaps/roadmaps matched 7/7; B2 roadmaps matched 4/4 with one skill-gap difference on Profile 29; B3 matched 12/12; F roadmaps matched 7/8 and final verification status matched 7/8. Verification exact payload matched 6/8 common F CVs.
6. **No implementation regression is established by this comparison.** The observed ranking differences occurred with unchanged provenance and are consistent with LLM variability. The 12 provider `ConnectError` failures and the validation failures were recorded as original run outcomes; they should be treated as run-specific failure/coverage events rather than grounds to rewrite or discard outputs.

---

*Report generated from verified run 02 and run 03 artifacts. Run 03 artifacts were not modified after execution; only this comparison report was added.*
