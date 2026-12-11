Act as a research auditor. I need ONE fully traceable, real execution case demonstrating the verification-driven revision mechanism in my Hybrid Verified Multi-Agent System.

## Objective
Identify the strongest actual case from the F configuration in experiment:

`ablation-final-12cv-20261206-03`

The case must come from an actual CV execution and its recorded artifacts. Do not create hypothetical examples or infer missing events.

## Required investigation
1. Inspect all 12 candidate run directories and identify cases where the first verification result was FAIL.
2. Select one case with the most complete evidence of:
   - Initial generated output
   - Verification findings and reasons
   - Selected revision target
   - First revision input and output
   - Second revision input and output, if executed
   - Subsequent verification results
   - Final status
3. Trace the actual execution through the JSON artifacts and relevant source code.
4. Identify exactly which workflow node was executed during each revision and which downstream nodes were re-executed.
5. Compare the relevant fields before and after each revision. Show concrete changes, not merely status labels.
6. Determine whether the verifier's findings were resolved, partially resolved, or remained unresolved.
7. Explain why the workflow stopped: PASS, revision limit reached, or another termination condition.

## Required output

Produce a case study with these sections:

1. **Case Identification** — candidate ID, configuration, run ID, and artifact paths.
2. **Initial Output** — relevant actual output before verification.
3. **Verification Findings** — exact recorded findings and their evidence.
4. **Revision Routing** — selected revision target and actual workflow path.
5. **Revision 1** — before/after comparison and verification result.
6. **Revision 2** — before/after comparison and verification result, if applicable.
7. **Final Outcome** — final PASS/FAIL status and unresolved issues.
8. **Execution Trace** — chronological table of actual nodes, transitions, and revision counts.
9. **Thesis-Ready Explanation** — formal Indonesian academic prose describing this real case.
10. **Diagram** — a Mermaid sequence diagram or flowchart showing the actual path for this specific case.

## Strict evidence rules
- Cite exact artifact filenames and JSON fields for every factual claim.
- Distinguish recorded facts from interpretations.
- Do not fabricate a successful revision. The final result may remain FAIL.
- Do not confuse fault-injection tests with actual CV executions.
- Do not use aggregate experiment statistics as a substitute for case-level evidence.
- If before/after outputs or revision events are not recorded, explicitly report the missing evidence.
- Do not rerun experiments, call LLM APIs, modify source code, modify datasets, or modify existing artifacts.
- Read-only investigation only.

At the end, state whether the selected case is sufficiently evidenced to be included in Chapter 4 as an actual implementation example.