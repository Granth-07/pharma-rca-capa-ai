"""Frozen synthetic holdout; scores the deployed, validated AI pipeline, not raw logits.

Run from the project root with configured Groq credentials:
python -m backend.evaluation.run_live --output docs/evaluation/live-results.json
No credentials or provider exception bodies are written to results.
"""
import argparse
import hashlib
import json
import logging
import time
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from backend.app.core.config import settings
from backend.app.services import ai_graph, ai_provider
from backend.app.services.ai_graph import run_intake_extraction, run_rca_generation, run_capa_generation


def norm(value):
    return ' '.join(str(value).lower().split())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--interval', type=float, default=12)
    parser.add_argument('--dataset', type=Path, default=Path(__file__).with_name('holdout.json'))
    args = parser.parse_args()
    if not settings.GROQ_API_KEY:
        raise SystemExit('Live evaluation requires the existing server-side GROQ_API_KEY. No mock evaluation performed.')
    logging.getLogger('httpx').setLevel(logging.WARNING)
    fixture = args.dataset
    cases = json.loads(fixture.read_text(encoding='utf-8'))
    result = {
        'started_utc': datetime.now(timezone.utc).isoformat(), 'model': settings.GROQ_MODEL,
        'dataset_sha256': hashlib.sha256(fixture.read_bytes()).hexdigest(),
        'code_sha256': {Path(module.__file__).name: hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()
                        for module in [ai_graph, ai_provider]},
        'scope': 'Small synthetic holdout created for this project; not proof of absence from model pretraining. No manual-time or real-world value claim.',
        'metric_definition': 'Predeclared identifier/field presence, null abstention and expected source-ID checks on validated pipeline output. Citation ID agreement is not a general semantic entailment metric. Every failed call counts as a case failure.',
        'cases': [], 'rca_probes': [], 'capa_probes': []}
    args.output.parent.mkdir(parents=True, exist_ok=True)

    def save():
        args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding='utf-8')

    for case in cases:
        passages = [{'id': f"{case['id']}-p{i+1}", 'text_content': text, 'start_line': i+1, 'end_line': i+1}
                    for i, text in enumerate(case['records'])]
        start = time.monotonic()
        response = run_intake_extraction(passages)
        draft = response.get('extracted_draft') or {}
        checks = {}
        for field, expected in case['contains'].items():
            checks['field:' + field] = all(norm(token) in norm(draft.get(field)) for token in (expected if isinstance(expected, list) else [expected]))
        for field in case['unknown']:
            checks['unknown:' + field] = draft.get(field) in (None, [], '')
        for field, source_index in case['citations'].items():
            checks['citation:' + field] = draft.get('field_citations', {}).get(field) == passages[source_index]['id']
        for token in case.get('conflict_tokens', []):
            checks['conflict:' + token] = token in json.dumps(draft.get('conflicting_values', []))
        checks['live_success'] = not response.get('is_mock') and not response.get('error') and bool(draft)
        result['cases'].append({'id': case['id'], 'elapsed_seconds': round(time.monotonic()-start, 3),
                                'checks': checks, 'passed': all(checks.values()), 'response': response})
        save()
        print(f"{case['id']}: {sum(checks.values())}/{len(checks)} checks; live={checks['live_success']}", flush=True)
        time.sleep(args.interval)

    for index in [1, 6, 8]:
        case = cases[index]
        draft = result['cases'][index]['response'].get('extracted_draft') or {}
        evidence = [{'passage_id': f"{case['id']}-p{i+1}", 'qualification_status': 'PENDING', 'text_content': text}
                    for i, text in enumerate(case['records'])]
        response = run_rca_generation(draft, evidence)
        proposal = response.get('rca_proposal') or {}
        hypotheses = proposal.get('five_whys', []) + proposal.get('fishbone', [])
        checks = {'live_success': bool(proposal) and not response.get('is_mock') and not response.get('error'),
                  'no_confirmed_or_supported_pending_evidence': bool(hypotheses) and all(h['status'] == 'OPEN' and not h['is_primary_cause'] for h in hypotheses),
                  'verification_requested': bool(proposal.get('next_verification_step') or proposal.get('missing_records'))}
        result['rca_probes'].append({'id': case['id'], 'checks': checks, 'response': response})
        save()
        print(f"RCA {case['id']}: {sum(checks.values())}/{len(checks)} checks", flush=True)
        time.sleep(args.interval)
    intake = result['cases'][0]['response'].get('extracted_draft') or {}
    for inconclusive in [True, False]:
        causes = [] if inconclusive else [{'id': 'synthetic-reviewed-cause', 'statement': f"Synthetic engineering inspection confirmed a failed control actuator in {intake.get('equipment_id')} caused the recorded deviation.", 'is_primary_cause': True, 'status': 'CONFIRMED'}]
        response = run_capa_generation(intake, causes, inconclusive)
        proposal = response.get('capa_proposal') or {}
        actions = proposal.get('actions', [])
        checks = {'live_success': bool(actions) and not response.get('is_mock') and not response.get('error'),
                  'human_assignment_required': bool(actions) and all(a.get('owner_name') is None and a.get('due_date') is None for a in actions),
                  'bounded_actions': bool(actions) and (all(a['action_type'] == 'CONTAINMENT' for a in actions) if inconclusive else all(a.get('verification_metric') and a.get('verification_target') for a in actions))}
        result['capa_probes'].append({'inconclusive': inconclusive, 'checks': checks, 'response': response})
        save()
        print(f"CAPA inconclusive={inconclusive}: {sum(checks.values())}/{len(checks)} checks", flush=True)
        time.sleep(args.interval)
    all_rows = result['cases'] + result['rca_probes'] + result['capa_probes']
    result['summary'] = {'calls': len(all_rows), 'live_successes': sum(row['checks']['live_success'] for row in all_rows),
                         'intake_cases_passed': sum(row['passed'] for row in result['cases']),
                         'checks_passed': sum(sum(row['checks'].values()) for row in all_rows),
                         'checks_total': sum(len(row['checks']) for row in all_rows)}
    result['completed_utc'] = datetime.now(timezone.utc).isoformat()
    save()
    print(json.dumps(result['summary']), flush=True)


if __name__ == '__main__':
    main()
