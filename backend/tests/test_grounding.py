from types import SimpleNamespace
import pytest
from pydantic import ValidationError
from backend.app.services import ai_graph, ai_provider


def test_schema_object_is_not_accepted_as_intake_data():
    with pytest.raises(ValidationError):
        ai_graph.ExtractedIntakeDraft.model_validate({'properties': {'product_name': {'default': 'invented'}}, 'type': 'object'})


def test_hallucinated_names_with_valid_source_id_are_withheld(monkeypatch):
    monkeypatch.setattr(ai_graph.settings, 'GROQ_API_KEY', 'test-only-not-a-credential')
    draft = ai_graph.ExtractedIntakeDraft(product_name='Invented Product', reporting_area='Invented Room',
        immediate_containment='Batch held and equipment inspected', field_citations={
            'product_name':'p1','reporting_area':'p1','immediate_containment':'p1'}).model_dump()
    monkeypatch.setattr(ai_graph, 'generate_json', lambda *args, **kwargs: draft)
    text = 'Synthetic batch held. No product or area was recorded.'
    result = ai_graph.run_intake_extraction([{'id':'p1','text_content':text}])
    assert result['extracted_draft']['product_name'] is None
    assert result['extracted_draft']['reporting_area'] is None
    assert result['extracted_draft']['immediate_containment'] == text


def test_inconclusive_capa_withholds_permanent_fixes(monkeypatch):
    monkeypatch.setattr(ai_graph.settings, 'GROQ_API_KEY', 'test-only-not-a-credential')
    action = dict(title='Synthetic task', description='Synthetic verification', rationale='Cause unknown', owner_name='Invented owner', due_date='2040-01-01')
    output = ai_graph.CapaProposal(actions=[ai_graph.CapaActionDraft(action_type=kind, **action) for kind in ['CONTAINMENT','CORRECTIVE']]).model_dump()
    monkeypatch.setattr(ai_graph, 'generate_json', lambda *args, **kwargs: output)
    result = ai_graph.run_capa_generation({}, [], True)['capa_proposal']
    assert [a['action_type'] for a in result['actions']] == ['CONTAINMENT']
    assert result['validation_warnings']
    assert result['actions'][0]['owner_name'] is None


def test_provider_schema_mismatch_is_not_an_empty_success(monkeypatch):
    calls = []
    def create(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(choices=[SimpleNamespace(finish_reason='stop', message=SimpleNamespace(content='{}'))])
    monkeypatch.setattr(ai_provider, 'Groq', lambda **kwargs: SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)), close=lambda: None))
    monkeypatch.setattr(ai_provider.time, 'sleep', lambda seconds: None)
    with pytest.raises(ai_provider.AiGenerationError):
        ai_provider.generate_json(ai_graph.ExtractedIntakeDraft, 'Extract', {})
    assert len(calls) <= 2
