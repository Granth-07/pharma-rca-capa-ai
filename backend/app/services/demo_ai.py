"""Conservative, explicitly labeled offline helpers; no invented incident facts."""
import re


def extract(passages, existing=None):
    existing = existing or {}
    text = '\n'.join(p.get('text_content', '') for p in passages)
    fields = {key: None for key in ['deviation_ref','title','event_timestamp','reporting_area','product_name',
              'manufacturing_step','equipment_id','expected_condition','observed_condition','problem_statement',
              'impact_scope','immediate_containment']}
    citations = {}
    patterns = {
        'deviation_ref': r'\bDEV-[A-Z0-9-]+\b',
        'equipment_id': r'\b(?:Reactor|Fluid Bed Dryer|Filter Dryer|Centrifuge|Vacuum oven|Balance|Transfer pump|Mill|Cold store|Dryer|Filter|Mixer|Crystallizer)\s+[A-Z]{1,3}-\d+\b',
        'product_name': r'Product:\s*([^\n.;]+)',
        'reporting_area': r'Reporting area:\s*([^\n.;]+)',
    }
    for key, pattern in patterns.items():
        for passage in passages:
            match = re.search(pattern, passage.get('text_content',''), re.I)
            if match:
                fields[key] = match.group(1) if match.lastindex else match.group(0)
                citations[key] = passage['id']
                break
    batches = list(dict.fromkeys(re.findall(r'\b(?:BAT-\d{4}-[A-Z0-9-]+|LOT-\d+|SYN-[A-Z0-9-]+)\b', text, re.I)))
    fields['batch_numbers'] = batches
    if batches:
        citations['batch_numbers'] = next(p['id'] for p in passages if batches[0] in p.get('text_content',''))
    for field, pattern in [('observed_condition',r'spiked|rose|escalated|observed|failed|drop|fell|exceeded|leak|failure'),
                           ('expected_condition',r'expected|required|limit|range|maximum'),
                           ('immediate_containment',r'containment|halted|stopped|isolated|quarantin|bypass')]:
        for passage in passages:
            if re.search(pattern, passage.get('text_content',''), re.I):
                fields[field] = passage['text_content']
                citations[field] = passage['id']
                break
    if not fields['observed_condition'] and passages:
        fields['observed_condition'] = passages[0]['text_content']
        citations['observed_condition'] = passages[0]['id']
    fields['problem_statement'] = fields['observed_condition']
    if fields['problem_statement']:
        citations['problem_statement'] = citations['observed_condition']
    fields['title'] = 'Offline draft — reviewer investigation required'
    if passages:
        citations['title'] = passages[0]['id']
    fields['deviation_ref'] = fields['deviation_ref'] or existing.get('deviation_ref')
    old_ids = set(re.findall(r'[A-Z]{1,3}-\d+', existing.get('equipment_id') or '', re.I))
    new_ids = set(re.findall(r'[A-Z]{1,3}-\d+', fields['equipment_id'] or '', re.I))
    different = bool(old_ids and new_ids and not old_ids.intersection(new_ids))
    return {**fields, 'field_citations':citations,
            'missing_information':['Offline mode extracts limited explicit facts only. Review source records and establish the causal evidence.'],
            'conflicting_values':[], 'suggested_severity':None, 'is_different_incident':different,
            'conflict_reason':f"Source equipment {fields['equipment_id']} differs from active equipment {existing.get('equipment_id')}." if different else None}


def rca(intake, evidence):
    usable = [e for e in evidence if e.get('qualification_status') != 'EXCLUDED']
    observation = usable[0] if usable else None
    statement = observation.get('text_content','') if observation else 'No evidence supplied.'
    first = {'method':'FIVE_WHYS','category':'STEP_1','statement':'Q: What observation requires investigation?\nA: '+statement,
             'status':'OPEN','is_primary_cause':False,'rationale':'Offline observation summary, not an established root cause.',
             'open_checks':['Determine why this occurred using qualified records.'],'order_index':1,
             'linked_evidence':[{'passage_id':observation.get('passage_id') or observation['id'],'link_type':'SUPPORTS'}] if observation else []}
    return {'problem_statement':intake.get('problem_statement') or 'Investigation pending.', 'five_whys':[first],
            'fishbone':[{'method':'FISHBONE','category':category,'statement':f'{category} contribution is not established.',
                         'status':'OPEN','is_primary_cause':False,'open_checks':['Request and review relevant records.'],
                         'order_index':i,'linked_evidence':[]} for i, category in enumerate(['PEOPLE','METHODS','MACHINES','MATERIALS','MEASUREMENT','ENVIRONMENT'])],
            'missing_records':['Records establishing the causal mechanism.'], 'next_verification_step':'Investigator must assess evidence; offline mode does not infer a root cause.'}


def capa(intake, causes, inconclusive=False):
    cause = next((c for c in causes if c.get('is_primary_cause')), causes[0] if causes else None)
    kinds = ['CONTAINMENT'] if inconclusive or not cause else ['CONTAINMENT','CORRECTIVE','PREVENTIVE']
    return {'mode':'INCONCLUSIVE_CONTAINMENT' if inconclusive or not cause else 'CONFIRMED_CAUSE_CAPA',
            'reviewed_cause':cause.get('statement') if cause else None,
            'actions':[{'action_type':kind,'title':f'{kind.title()} review for {intake.get("equipment_id") or "investigated equipment"}',
                        'description':f'Reviewer must define the {kind.lower()} task from the reviewed evidence.',
                        'rationale':cause.get('statement') if cause else 'Cause remains unknown; contain risk and obtain evidence.',
                        'owner_role':'Quality Assurance','owner_name':None,'due_date':None,'priority':'MEDIUM',
                        'verification_metric':'Reviewer-defined acceptance check','verification_target':'Define a measurable target before approval',
                        'effectiveness_window_days':30,'hypothesis_id':cause.get('id') if cause else None} for kind in kinds]}
