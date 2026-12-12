import pytest
from backend.tests.test_review_guards import new_case, reviewed_case


async def test_closed_case_is_read_only_and_reopening_requires_rationale(client):
    base, _, _ = await reviewed_case(client)
    await client.post(f'{base}/transitions', json={'transition': 'APPROVE_CAPA', 'rationale': 'Synthetic no-action review'})
    await client.post(f'{base}/transitions', json={'transition': 'CLOSE_CASE', 'rationale': 'Synthetic closure'})
    blocked = await client.patch(f'{base}/intake', json={'title': 'Tampered'})
    assert blocked.status_code == 409
    assert (await client.get(base)).json()['status'] == 'CLOSED'
    assert (await client.post(f'{base}/transitions', json={'transition': 'REOPEN_INTAKE'})).status_code == 409
    reopened = await client.post(f'{base}/transitions', json={'transition': 'REOPEN_INTAKE', 'rationale': 'New synthetic record requires review'})
    assert reopened.status_code == 200


async def test_stale_if_match_rejected_without_lost_update(client):
    base = await new_case(client)
    revision = (await client.get(base)).json()['current_revision']
    first = await client.patch(f'{base}/intake', headers={'If-Match': str(revision)}, json={'title': 'First revision'})
    assert first.status_code == 200
    second = await client.patch(f'{base}/intake', headers={'If-Match': str(revision)}, json={'title': 'Stale revision'})
    assert second.status_code == 409
    assert (await client.get(base)).json()['title'] == 'First revision'


async def test_intake_edit_invalidates_review_and_capa(client):
    base, hypothesis, _ = await reviewed_case(client)
    edited = await client.patch(f'{base}/intake', json={'problem_statement': 'New synthetic observation'})
    assert edited.status_code == 200
    case = (await client.get(base)).json()
    assert case['status'] == 'DRAFT'
    assert next(h for h in case['hypotheses'] if h['id'] == hypothesis)['needs_re_review']
    assert any(e['event_type'] == 'REVIEW_INVALIDATED' for e in case['audit_events'])


@pytest.mark.parametrize('stage,function', [('INTAKE','run_intake_extraction'), ('PATCH','run_followup_patch'), ('RCA','run_rca_generation'), ('CAPA','run_capa_generation')])
async def test_provider_failure_is_audited_without_mock_substitution(client, monkeypatch, stage, function):
    from backend.app.routes import ai_runs
    base = await new_case(client)
    before = (await client.get(base)).json()['intake']
    monkeypatch.setattr(ai_runs, function, lambda *args: {'error': 'AI_RATE_LIMITED', 'is_mock': False})
    response = await client.post(f'{base}/ai-runs', json={'stage': stage, 'follow_up_prompt': 'Change title'})
    assert response.status_code == 503
    after = (await client.get(base)).json()
    assert after['intake'] == before
    assert any(e['event_type'] == 'AI_RUN_FAILED' for e in after['audit_events'])
    runs = (await client.get(f'{base}/ai-runs')).json()
    assert runs[0]['status'] == 'FAILED'
    assert runs[0]['error_message'] == 'AI_RATE_LIMITED'


async def test_different_incident_proposal_does_not_overwrite_case(client, monkeypatch):
    from backend.app.routes import ai_runs
    base = await new_case(client)
    monkeypatch.setattr(ai_runs, 'run_intake_extraction', lambda *args: {
        'is_mock': False, 'error': None, 'extracted_draft': {'title':'Another incident', 'equipment_id':'OTHER-999', 'is_different_incident':True, 'conflict_reason':'Different incident'}})
    result = await client.post(f'{base}/ai-runs', json={'stage':'INTAKE'})
    assert result.status_code == 201
    assert result.json()['structured_output']['is_different_incident']
    case = (await client.get(base)).json()
    assert case['title'] == 'Synthetic review case'
    assert case['intake']['equipment_id'] is None


async def test_ai_idempotency_replays_once_and_rejects_different_prompt(client):
    base = await new_case(client)
    headers = {'Idempotency-Key': 'synthetic-request-001'}
    payload = {'stage':'PATCH', 'follow_up_prompt':'Change batch to BAT-2026-A11'}
    first = await client.post(f'{base}/ai-runs', headers=headers, json=payload)
    repeated = await client.post(f'{base}/ai-runs', headers=headers, json=payload)
    assert first.status_code == repeated.status_code == 201
    assert first.json()['id'] == repeated.json()['id']
    changed = await client.post(f'{base}/ai-runs', headers=headers, json={**payload, 'follow_up_prompt':'Change batch to BAT-2026-A12'})
    assert changed.status_code == 409
    assert len((await client.get(f'{base}/ai-runs')).json()) == 1
