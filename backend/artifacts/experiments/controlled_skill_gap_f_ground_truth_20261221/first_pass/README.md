# First-pass artifacts (preserved audit trail)

These files are an unmodified copy of the artifacts produced by the first controlled-inference pass on 2026-12-21. That pass had only 5/22 successful CVs: 13 CVs failed after Gemini `ServerError` retries, and 4 CVs were incorrectly rejected by an over-strict required-skill **order** check even though their exact canonical skill-ID sets matched the frozen OKB snapshot.

No source output was rewritten. The four order-check failures were rerun with the corrected set-equality check; provider failures were retried with `--retry-failed`. Final metrics are in the parent directory. This directory exists only to preserve the full audit trail.
