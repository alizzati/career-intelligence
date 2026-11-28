I am ready to prepare the formal ablation experiment using the **12 CVs recorded in the frozen subset manifest**:

`career-intelligence/experiments/ABLATION_CV_SUBSET_12.md`

IMPORTANT: This frozen subset manifest is the authoritative source for selecting the experiment CVs. Do NOT select CVs by scanning `data/cv_test/`, randomly sampling files, or using another dataset list.

The actual CV files are expected to be located in the repository's designated CV test directory. Resolve their paths using the filenames and references recorded in the frozen manifest.

The experiment uses four configurations:

- B0: LLM-only
- B2: Occupational Knowledge Base + LLM matching/scoring
- B3: Occupational Knowledge Base + deterministic matching/scoring
- F: Full Hybrid Multi-Agent System, including Verification Agent and revision mechanism

Expected experiment size: 12 manifest-defined CVs × 4 configurations = 48 planned runs.

## Task: Inspect the implementation and perform a safe dry-run

First inspect the existing evaluation implementation. Do not assume the runner, manifest integration, or CLI options are already configured correctly.

### 1. Inspect the frozen subset manifest and evaluation implementation

Read and inspect:

- `experiments/ABLATION_CV_SUBSET_12.md` — authoritative frozen CV subset.
- `backend/app/evaluation/batch_runner.py`
- `backend/app/evaluation/runner.py`
- Existing experiment configuration, subset manifest handling, and related files.
- Relevant CLI entry points and focused offline tests.

Extract the exact 12 CV identifiers and filenames from the frozen manifest.

Do not modify the manifest or any frozen experiment settings.

### 2. Validate the manifest-to-file mapping

For every CV recorded in `ABLATION_CV_SUBSET_12.md`:

- Resolve its actual file path using the existing repository conventions.
- Verify that exactly one corresponding file exists.
- Check that the file is readable and uses a supported format.
- Verify any recorded filename, CV ID, category, and SHA-256 hash, if available.
- Report missing files, ambiguous matches, duplicate assignments, hash mismatches, and unsupported formats.
- Confirm that no unlisted CV is included in the experiment.

The manifest defines the expected 12 CVs. Do not replace missing or invalid entries with other files.

Do not assume `data/cv_test/` contains exactly the selected subset. Additional files in that directory must be excluded unless explicitly listed in the frozen manifest.

Do not rename, move, edit, or regenerate CV files.

### 3. Verify the four experiment configurations

Confirm that:

- Exactly the same 12 manifest-defined CVs are assigned to B0, B2, B3, and F.
- Each configuration has exactly 12 planned runs.
- The total is exactly 48 planned runs.
- CV selection is deterministic and comes from the frozen manifest, not a new random sampling operation.
- Ground-truth career labels remain evaluator-only and are never passed to models or agents.
- All configurations use the intended frozen experiment inputs.
- B2, B3, and F use the same applicable frozen Occupational Knowledge Base snapshot.
- B0 does not use Occupational Knowledge Base data.
- B0 and B2 do not produce roadmap or verification results if those components are excluded from their experimental definitions.
- Unsupported or unavailable outputs are represented as NOT_APPLICABLE rather than fabricated predictions or misleading zero scores.

Do not change the existing definitions of B0, B2, B3, or F.

### 4. Inspect output and evaluation artifact readiness

Check whether the existing runner can produce the required experiment artifacts without modifying its implementation.

At minimum, inspect support for recording:

- Per-CV results for all configurations.
- Complete career rankings and available Career Fit scores.
- Skill-gap classifications and available evidence.
- Learning roadmap outputs where applicable.
- Deterministic verification results and Semantic Review results where applicable.
- Agent revision counts and semantic retry counts.
- Execution status, duration, LLM calls, and token usage where available.
- Model and prompt identifiers.
- Experiment manifest and reproducibility metadata.

Do not invent unavailable metrics or derive scores from unsupported fields. Report missing artifact capabilities separately from experiment execution readiness.

### 5. Perform a safe dry-run

Discover the actual CLI syntax from the repository. Do not invent commands or arguments.

If the existing runner supports dry-run:

- Run the actual dry-run using the frozen manifest as its CV source.
- Confirm the dry-run plans exactly 48 runs.
- Confirm all 12 manifest entries resolve correctly.
- Confirm no unlisted CV is included.
- Confirm no live LLM provider is called.
- Confirm no database connection or query is performed.
- Confirm no real analysis is executed and no experiment result artifacts are persisted.

If the current dry-run cannot consume or validate the frozen manifest safely, STOP and report the implementation gap. Do not silently fall back to scanning `data/cv_test/` or another source.

### 6. Report

Provide a concise but evidence-based report containing:

1. Exact path of the frozen subset manifest used.
2. The 12 CV IDs and filenames extracted from it.
3. Manifest-to-file resolution results, including hash verification if available.
4. Any missing, duplicate, ambiguous, unsupported, or unlisted files.
5. Exact dry-run command executed.
6. Planned runs per configuration and total planned runs.
7. Confirmation of ground-truth isolation.
8. Confirmation of the frozen OKB snapshot used by applicable configurations.
9. Output artifact capabilities and any missing evaluation metrics or fields.
10. Any blockers before formal experiment execution.

Clearly distinguish verified observations from assumptions or implementation limitations.

## Strict safety constraints

- Do NOT run the formal experiment.
- Do NOT call live LLM providers.
- Do NOT access any database, especially `career_intelligence_main`.
- Do NOT run migrations, database cleanup, or DB-backed tests.
- Do NOT run `test_profile_agent_smoke.py` or the full test suite.
- Do NOT modify source files, CV files, ground-truth files, frozen subset manifest, or frozen experiment settings.
- Do NOT generate a new subset or substitute any CV.
- Do NOT silently change experiment definitions or scoring formulas.
- Preserve all existing user changes.

Stop after the dry-run and provide the report. Do not proceed to live execution or request live-LLM approval yet.