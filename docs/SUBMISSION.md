# Buildathon submission

**Track:** 05 — Open Track  
**Project:** Pharma RCA & CAPA  
**One sentence:** An evidence-linked investigation workbench that turns pharmaceutical deviation records into reviewable intake, root-cause hypotheses and bounded CAPA workflows.

## Problem and user

Quality investigators need to reconcile observations, qualify evidence, investigate causes and document corrective/preventive actions. A plausible AI explanation is not enough: the reviewer needs the source, unanswered questions and a workflow that cannot silently approve itself.

## What works

The prototype accepts searchable PDFs, text and email, drafts an editable intake, links fields to source passages, preserves reviewer corrections, and presents 5 Whys and a six-category fishbone. Qualified evidence and a reviewer rationale are required to confirm a cause. CAPA approval requires assigned owners and dates; completion requires implementation evidence; failed effectiveness blocks closure. The audit history records decisions and failed AI runs.

## Meaningful AI

LangGraph coordinates structured Groq generation for intake, natural-language corrections, RCA and CAPA. Server-side validation constrains these proposals. The model does not approve a cause, assign a real owner, certify compliance or close a case. Provider/schema failure is explicit and auditable, not silently replaced by a scripted success.

## Evaluation to cite honestly

See `evaluation/README.md` and the saved JSON results. Three sets cover 30 distinct synthetic cases. The first run on the final ten yielded 5/10 complete intake cases, 14/15 successful stage calls and 98/109 checks passed. The earlier confirmation set passed 100/100 on rerun. The checklist covers selected fields and workflow safeguards. It cannot establish causal accuracy.

No manual-investigation timing study, actual revenue benefit or manufacturer deployment has been demonstrated. No claim of GMP validation or electronic-signature compliance is made.

## Project resources

- [Architecture](architecture.md)
- [Live AI evaluation and failure analysis](evaluation/README.md)
- [Synthetic test inputs](../backend/evaluation/)
- [Workflow screenshots and verification](verification/)

## Boundaries

This is a single-user, loopback-bound prototype using synthetic records. Authentication, role separation, tamper-resistant external audit storage and validated electronic signatures are future deployment work. Do not expose it to the internet or upload real pharmaceutical records in its current configuration.
