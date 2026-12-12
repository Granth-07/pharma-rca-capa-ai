"""Regression checks for review gates discovered during the Buildathon review."""
import uuid

import pytest


async def new_case(client):
    response = await client.post('/api/v1/cases', json={
        'reference': f'REVIEW-{uuid.uuid4().hex[:12]}', 'title': 'Synthetic review case'})
    assert response.status_code == 201
    return f"/api/v1/cases/{response.json()['id']}"


async def new_hypothesis(client, base):
    response = await client.post(f'{base}/hypotheses', json={
        'method': 'FISHBONE', 'category': 'MACHINES', 'statement': 'Synthetic valve fault'})
    assert response.status_code == 201
    return response.json()['id']


@pytest.mark.parametrize('field,value', [
    ('confirmed_by', 'forged'), ('case_id', 'other-case'), ('id', 'replacement'),
    ('field_citations', {}), ('batch_numbers', 'not-a-list'), ('batch_numbers', None),
])
async def test_patch_rejects_internal_fields_and_invalid_types(client, field, value):
    base = await new_case(client)
    response = await client.post(f'{base}/apply-patch', json={
        'patch_fields': {'title': 'Must not persist', field: value}})
    assert response.status_code == 422
    case = (await client.get(base)).json()
    assert case['title'] == 'Synthetic review case'
    assert case['intake']['confirmed_by'] is None


async def test_patch_preserves_supported_corrections(client):
    base = await new_case(client)
    response = await client.post(f'{base}/apply-patch', json={
        'patch_fields': {'batch_numbers': ['SYNTHETIC-42'], 'impact_scope': '150 kg'}})
    assert response.status_code == 200
    assert response.json()['batch_numbers'] == ['SYNTHETIC-42']
    assert 'impact_scope' in response.json()['reviewer_overrides']


@pytest.mark.parametrize('bulk', [False, True])
async def test_generic_rca_edit_cannot_confirm_without_evidence(client, bulk):
    base = await new_case(client)
    hypothesis = await new_hypothesis(client, base)
    body = {'status': 'CONFIRMED', 'is_primary_cause': True}
    path = f'{base}/hypotheses/{hypothesis}'
    if bulk:
        body = {'hypotheses': [{'id': hypothesis, **body}], 'primary_cause_id': hypothesis}
        path = f'{base}/rca'
    response = await client.patch(path, json=body)
    assert response.status_code == 422
    saved = (await client.get(f'{base}/hypotheses')).json()[0]
    assert saved['status'] == 'OPEN'
    assert not saved['is_primary_cause']


async def reviewed_case(client):
    base = await new_case(client)
    await client.post(f'{base}/sources', data={
        'filename': 'synthetic.txt', 'paste_content': 'Synthetic valve binding observed.'})
    evidence = (await client.get(f'{base}/evidence')).json()[0]
    await client.patch(f"{base}/evidence/{evidence['id']}", json={'qualification_status': 'QUALIFIED'})
    hypothesis = await new_hypothesis(client, base)
    await client.post(f'{base}/hypotheses/{hypothesis}/evidence', json={
        'passage_id': evidence['passage_id'], 'link_type': 'SUPPORTS'})
    confirmed = await client.post(f'{base}/hypotheses/{hypothesis}/confirm', json={
        'is_primary_cause': True, 'rationale': 'Synthetic observation supports this cause.'})
    assert confirmed.status_code == 200
    return base, hypothesis, evidence


@pytest.mark.parametrize('target', ['COMPLETED', 'VERIFIED'])
async def test_capa_cannot_skip_approval(client, target):
    base, hypothesis, _ = await reviewed_case(client)
    action = (await client.post(f'{base}/capa', json={
        'hypothesis_id': hypothesis, 'action_type': 'CORRECTIVE',
        'title': 'Synthetic repair', 'description': 'Repair and verify'})).json()
    response = await client.patch(f"{base}/capa/{action['id']}", json={
        'status': target, 'effectiveness_outcome': 'PASS',
        'implementation_evidence': 'Synthetic work order'})
    assert response.status_code == 422


async def test_withdrawn_evidence_blocks_approval_and_cannot_clear_flag(client):
    base, hypothesis, evidence = await reviewed_case(client)
    await client.patch(f"{base}/evidence/{evidence['id']}", json={
        'qualification_status': 'EXCLUDED', 'exclusion_reason': 'Synthetic calibration invalid'})
    clear = await client.patch(f'{base}/hypotheses/{hypothesis}', json={'needs_re_review': False})
    assert clear.status_code == 422
    approve = await client.post(f'{base}/transitions', json={
        'transition': 'APPROVE_CAPA', 'rationale': 'No CAPA required'})
    assert approve.status_code == 422


async def test_untrusted_origin_has_no_cors_access(client):
    response = await client.options('/api/v1/cases', headers={
        'Origin': 'https://untrusted.example', 'Access-Control-Request-Method': 'POST'})
    assert 'access-control-allow-origin' not in response.headers
    allowed = await client.options('/api/v1/cases', headers={
        'Origin': 'http://127.0.0.1:5173', 'Access-Control-Request-Method': 'POST'})
    assert allowed.headers['access-control-allow-origin'] == 'http://127.0.0.1:5173'


@pytest.mark.parametrize('proposed_status', ['CONFIRMED', 'SUPPORTED'])
async def test_ai_cannot_confirm_or_invent_supporting_links(client, monkeypatch, proposed_status):
    from backend.app.routes import ai_runs
    base = await new_case(client)
    await client.post(f'{base}/sources', data={
        'filename': 'synthetic.txt', 'paste_content': 'Unrelated synthetic observation.'})
    monkeypatch.setattr(ai_runs, 'run_rca_generation', lambda *args: {
        'is_mock': True, 'rca_proposal': {'five_whys': [{
            'method': 'FIVE_WHYS', 'category': 'STEP_1', 'statement': 'Unverified claim',
            'status': proposed_status, 'linked_evidence': [{'passage_id': 'invented', 'link_type': 'SUPPORTS'}]
        }], 'fishbone': []}})
    response = await client.post(f'{base}/ai-runs', json={'stage': 'RCA'})
    assert response.status_code == 201
    saved = (await client.get(f'{base}/hypotheses')).json()[0]
    assert saved['status'] == 'OPEN'
    assert saved['evidence_links'] == []
    assert not saved['is_primary_cause']


async def test_stale_rca_blocks_closure_and_generation(client):
    base, _, evidence = await reviewed_case(client)
    response = await client.post(f'{base}/transitions', json={
        'transition': 'APPROVE_CAPA', 'rationale': 'Synthetic no-action review'})
    assert response.status_code == 200
    await client.patch(f"{base}/evidence/{evidence['id']}", json={'qualification_status': 'PENDING'})
    response = await client.post(f'{base}/transitions', json={
        'transition': 'CLOSE_CASE', 'rationale': 'Must be blocked'})
    assert response.status_code == 422
    generation = await client.post(f'{base}/ai-runs', json={'stage': 'CAPA'})
    assert generation.status_code == 422
