# Second-pass artifacts (preserved audit trail)

These files are an unmodified copy of the artifacts produced by the second controlled-inference pass. It reused the 5 first-pass successes, reran the 4 order-check rejections, and recovered 13 of the previous provider failures. Final status was 18/22 successful CVs; the 4 remaining CVs failed with Gemini `ServerError` code `503` / `UNAVAILABLE` during profile extraction. Those 4 were retried again with unchanged settings. Final metrics are in the parent directory.
