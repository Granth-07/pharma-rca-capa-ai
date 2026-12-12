# Live AI evaluation | 12 December 2026

The first run of ten new synthetic incidents on the final code yielded **5/10 complete intake cases, 14/15 successful stage calls and 98/109 checks passed**. The previously used confirmation set yielded 10/10 intake cases, 15/15 stage calls and 100/100 checks on rerun.

The app returned 21/23 expected field values and matched 28/32 expected source IDs. Median time for an intake attempt was 1.1 seconds, including any provider retry and excluding the pause between cases. A reviewer still needs to check each source. Manual review time was not measured.

## What was tested

The three sets in backend/evaluation contain 30 distinct synthetic incidents. The final ten were written after the model instructions and validators were fixed. Their inputs and checks were frozen before the first run. They cover incomplete records, conflicting observations, embedded instructions, multiple lots and new equipment. We cannot determine what was in the model's pretraining data.

Each run calls Groq (openai/gpt-oss-20b) for ten intakes, three RCA drafts with pending evidence and two CAPA plans with different cause-review states. The runner checks selected fields, omitted facts, citation IDs, unresolved cause status, verification requests and limits on actions. The scores measure the model plus server validation. A source ID can match even if the cited text does not justify an inference. Unknown-field checks can pass on an empty response, but a failed call always fails its case. No expert review of causal accuracy or measured business impact is implied.

## First-run misses on the fresh set

The inconclusive CAPA call returned no usable containment action. The validator withheld the proposal because there was no reviewed cause. A reviewer must decide how to proceed manually. N09 also treated an equipment name as a reporting area. N10 retained both lots but missed the equipment identifier and two expected citations.

N03 omitted the recorded lot and its source link. N06 treated “Cold cabinet” as the reporting area even though the text described equipment. N07 captured the sparse record under the problem statement but omitted the expected observation citation. These examples show why investigators should compare the draft with the original record before confirming it.

- cases N03 failed field:batch_numbers, citation:batch_numbers. The returned draft missed an expectation.
- cases N06 failed unknown:reporting_area. The returned draft missed an expectation.
- cases N07 failed citation:observed_condition. The returned draft missed an expectation.
- cases N09 failed unknown:reporting_area. The returned draft missed an expectation.
- cases N10 failed field:equipment_id, citation:equipment_id, citation:observed_condition. The returned draft missed an expectation.
- capa_probes inconclusive=True failed live_success, human_assignment_required, bounded_actions. AI_UNREVIEWED_CAUSE

## Run history

| File | Purpose | Outcome |
|---|---|---|
| initial.json | First set, before output schema changes | 73/100 checks, 6/10 intakes, 14/15 calls |
| confirmation-before-grounding.json | Second set, before source validation improvements | 90/100 checks, 8/10 intakes, 13/15 calls. The confirmed CAPA fixture referenced the wrong machine, so disregard that probe. |
| final-regression.json | Earlier rerun | 91/100 checks, 9/10 intakes, 13/15 calls. A conflicting citation and an inconclusive action plan were rejected. |
| excluded-mixed-import-run.json | Excluded diagnostic run | The runner could import older code while hashing staged files. Its results are excluded from the final evidence. |
| verified-final.json | Confirmation set rerun with verified imports | 100/100 checks, 10/10 intakes, 15/15 calls |
| fresh.json | First pass on the third set | 5/10 complete intake cases, 14/15 successful stage calls and 98/109 checks passed |

The last two results include SHA-256 hashes of the loaded AI modules and the inputs. Earlier tests informed the fixes. Only the third set measures first-pass performance on the final code.

## Workflow verification

55 backend tests and 3 frontend tests passed. The TypeScript and Vite production build passed. A live browser run covered intake, evidence qualification, RCA, human confirmation, action ownership, approval, implementation evidence, failure, follow-up, closure and audit history. A failed effectiveness review blocked closure in both the UI and API. PostgreSQL 18 and API restart preserved the closed case, verified actions and audit history. See ../verification for screenshots and playback checks.

Earlier recording attempts encountered an invalid citation, a missing required field and provider rate limiting. The recorded workflow shows a simulated reviewer entering the problem statement. The five-minute recording uses live AI with synthetic records, captions and no narration. Docker with PostgreSQL 16 was not tested. This single-user prototype has no GMP validation.

## Reproduction

Install backend/requirements-dev.txt, configure the Groq key privately and run from the project root. Use confirmation.json in place of fresh.json to repeat the regression. Provider limits and model variability can change the results.

```sh
python -m backend.evaluation.run_live --dataset backend/evaluation/fresh.json --output docs/evaluation/new-run.json --interval 18
```
