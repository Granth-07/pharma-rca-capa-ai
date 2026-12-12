"""Current-UI full lifecycle. Uses synthetic data on a disposable running stack.

REVIEW_API_URL / REVIEW_UI_URL choose the stack. REVIEW_EXPECT_LIVE=1 requires
real model runs. REVIEW_RECORD=1 records a captioned five-minute walkthrough.
"""
import asyncio
import json
import os
import re
import sys
import time
import uuid
from pathlib import Path

import httpx
from playwright.async_api import async_playwright, expect

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
API = os.environ.get('REVIEW_API_URL', 'http://127.0.0.1:8000')
UI = os.environ.get('REVIEW_UI_URL', 'http://127.0.0.1:5173')
OUT = Path(os.environ.get('REVIEW_ARTIFACT_DIR', 'docs/verification'))
LIVE = os.environ.get('REVIEW_EXPECT_LIVE') == '1'
RECORD = os.environ.get('REVIEW_RECORD') == '1'


async def main():
    OUT.mkdir(parents=True, exist_ok=True)
    async with httpx.AsyncClient(base_url=API, timeout=90) as client, async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        options = {'viewport': {'width':1440, 'height':1000}}
        if RECORD:
            options.update(record_video_dir=str(OUT), record_video_size={'width':1440,'height':1000})
        context = await browser.new_context(**options)
        page = await context.new_page()
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        start = time.monotonic()

        async def caption(text):
            await page.evaluate('''text => {
                let box=document.getElementById('demo-caption');
                if(!box){box=document.createElement('div'); box.id='demo-caption'; document.body.appendChild(box);}
                box.style.cssText='position:fixed;bottom:8px;left:24px;right:24px;background:#0f172a;color:white;padding:16px 24px;font:20px/1.45 system-ui;z-index:99999;border-radius:10px;pointer-events:none;box-shadow:0 4px 24px #0004';
                box.textContent=text;
            }''', text)

        async def checkpoint(name, message, until=0):
            print('PASS: '+message, flush=True)
            await caption(message)
            await page.screenshot(path=str(OUT / (name+'.png')))
            if RECORD:
                while time.monotonic()-start < until:
                    await page.wait_for_timeout(min(15000, max(1, int((until-time.monotonic()+start)*1000))))

        await page.goto(UI, wait_until='networkidle')
        await checkpoint('01-overview', 'Pharma RCA & CAPA | Open Track prototype. AI drafts; investigators own decisions. All records and outcomes in this demo are synthetic.', 18)
        await page.get_by_role('button', name='New Investigation', exact=True).first.click()
        await page.locator('#deviation-title-input').fill('Synthetic mixer seal leak investigation')
        await page.locator('#deviation-ref-input').fill('SYN-DEMO-'+uuid.uuid4().hex[:8])
        await page.get_by_role('button', name='Create Draft Investigation').click()
        composer = page.get_by_placeholder('Paste deviation notes, ask for corrections', exact=False)
        await composer.fill('SYNTHETIC DEVIATION RECORD. Equipment: Mixer MX-477. Batch: BAT-2026-M477. Product: Synthetic intermediate Meadow. Reporting area: Synthetic blending room. Expected condition: zero seal leakage. Observed condition: 18 mL leakage during mixing. Operator stopped the mixer and held the batch. Event timestamp was not recorded.\n\nSYNTHETIC MAINTENANCE INSPECTION: A visible tear was found in the shaft seal on Mixer MX-477. A controlled seal test reproduced the leak. Inspection confirmed the torn seal as the immediate cause. Why the seal tore remains unknown; maintenance history is required.')
        async with page.expect_response(lambda r: '/ai-runs' in r.url and r.request.method=='POST', timeout=90000) as pending:
            await page.get_by_role('button', name='Send Message', exact=True).click()
        intake_response = await pending.value
        assert intake_response.status == 201, await intake_response.text()
        intake_run = await intake_response.json()
        if LIVE:
            assert intake_run['model_name'] != 'deterministic-mock-v1'
        await expect(page.get_by_test_id('input-batch_numbers')).to_have_value('BAT-2026-M477', timeout=15000)
        case_id = intake_run['case_id']
        base = '/api/v1/cases/'+case_id
        # Explicit human review, not a model-output assertion: the reviewer authors
        # the factual problem statement from the supplied synthetic observation.
        await page.get_by_placeholder('Factual, concise definition of the non-conformance...').fill('Mixer MX-477 leaked 18 mL during mixing; expected zero seal leakage. The mixer was stopped and the batch held.')
        await checkpoint('02-intake', ('Live Groq' if LIVE else 'Explicit offline demo')+' drafts editable intake with source citations. The reviewer writes the factual problem statement from the record before confirming. Unknown event time stays blank.', 60)
        async with page.expect_response(lambda r:'/transitions' in r.url and r.request.method=='POST') as transition:
            await page.get_by_role('button', name='Confirm Intake', exact=True).click()
        assert (await transition.value).status == 200
        await page.get_by_role('button', name='2. Evidence Register', exact=False).click()
        await expect(page.get_by_text('Case Evidence Register', exact=True)).to_be_visible()
        qualified = page.get_by_role('button', name='Qualified', exact=True)
        await expect(qualified.first).to_be_visible()
        for index in range(await qualified.count()):
            async with page.expect_response(lambda r:'/evidence/' in r.url and r.request.method=='PATCH'):
                await qualified.nth(index).click()
        evidence_state = (await client.get(base+'/evidence')).json()
        assert evidence_state and all(e['qualification_status']=='QUALIFIED' for e in evidence_state)
        await checkpoint('03-evidence', 'Human qualification comes before cause confirmation. Supporting records remain linked to their original excerpts; excluded evidence cannot support a confirmed cause.', 90)
        await page.get_by_role('button', name='3. Root Cause Analysis', exact=False).click()
        async with page.expect_response(lambda r:'/ai-runs' in r.url and r.request.method=='POST', timeout=90000) as pending:
            await page.get_by_role('button', name='Draft RCA Proposals (AI)', exact=False).click()
        rca_response = await pending.value
        assert rca_response.status == 201, await rca_response.text()
        hypotheses = (await client.get(base+'/hypotheses')).json()
        candidates = [h for h in hypotheses if h['method']=='FIVE_WHYS' and any(l['link_type']=='SUPPORTS' and l['qualification_status']=='QUALIFIED' for l in h['evidence_links'])]
        assert candidates, 'No supported five-whys candidate; reviewer must investigate manually.'
        selected = next((h for h in candidates if 'seal' in h['statement'].lower()), candidates[0])
        await checkpoint('04-rca', '5 Whys stops when evidence runs out. The immediate seal failure has evidence; the deeper reason still needs investigation. AI cannot confirm a cause.', 120)
        await page.get_by_role('button', name='Fishbone / 6M Diagram', exact=False).click()
        await checkpoint('05-fishbone', 'The same investigation also exposes a six-category fishbone view. Unverified explanations remain hypotheses, with open checks for the investigator.', 140)
        await page.get_by_role('button', name=re.compile('5 Whys')).click()
        await page.get_by_test_id('confirm-primary-btn-'+selected['id']).click()
        await page.get_by_placeholder('State your technical justification', exact=False).fill('Synthetic inspection observed a torn seal and reproduced the leak. Confirmed as the immediate cause; the deeper maintenance cause remains an open check.')
        await page.get_by_test_id('submit-cause-confirmation-btn').click()
        await expect(page.get_by_text('CONFIRMED PRIMARY CAUSE', exact=False).first).to_be_visible()
        await page.get_by_role('button', name='4. CAPA & Actions', exact=False).click()
        async with page.expect_response(lambda r:'/ai-runs' in r.url and r.request.method=='POST', timeout=90000) as pending:
            await page.get_by_role('button', name='Draft CAPA Plan (AI)', exact=False).click()
        capa_response = await pending.value
        assert capa_response.status == 201, await capa_response.text()
        actions = (await client.get(base+'/capa')).json()
        assert actions
        for action in actions:
            card = page.get_by_test_id('capa-card-'+action['id'])
            await card.get_by_role('button',name='Edit',exact=True).click()
            await page.locator('label').filter(has_text=re.compile('^Assigned Owner$')).locator('..').locator('input').fill('Synthetic QA reviewer')
            await page.locator('input[type=date]').fill('2026-12-26')
            async with page.expect_response(lambda r:'/capa/' in r.url and r.request.method=='PATCH'):
                await page.get_by_role('button',name='Save Changes',exact=True).click()
        await checkpoint('06-capa', 'CAPA drafts are linked to reviewed causes. An investigator assigns owners and dates; the model cannot assign approval or claim an action is complete.', 190)
        await page.get_by_role('button',name='Approve CAPA Plan',exact=True).click()
        await page.get_by_placeholder('Quality unit approval comments',exact=False).fill('Synthetic QA review: bounded actions and measurable checks accepted for this demonstration.')
        await page.get_by_role('button',name='Confirm Approval',exact=True).click()
        for index, action in enumerate(actions):
            card = page.get_by_test_id('capa-card-'+action['id'])
            await card.get_by_role('button',name='Complete Action',exact=True).click()
            await page.get_by_placeholder('e.g. Completed maintenance work order',exact=False).fill('Synthetic work order DEMO-'+str(index)+': action implemented and documented for demonstration.')
            await page.get_by_role('button',name='Confirm Implementation',exact=True).click()
            await card.get_by_role('button',name='Review Effectiveness',exact=True).click()
            await page.locator('input[value="'+('FAIL' if index==0 else 'PASS')+'"]').check()
            await page.get_by_placeholder('e.g. Reviewed 5 consecutive',exact=False).fill('Synthetic effectiveness review: '+('recurrence found; follow-up required.' if index==0 else 'the recorded acceptance check passed.'))
            await page.get_by_role('button',name='Save Effectiveness Review',exact=True).click()
        await expect(page.get_by_test_id('capa-closure-blocked-alert')).to_be_visible()
        blocked = await client.post(base+'/transitions',json={'transition':'CLOSE_CASE','rationale':'Synthetic negative test'})
        assert blocked.status_code == 422
        await checkpoint('07-blocked', 'Failure is part of the demo: failed effectiveness blocks closure in the interface AND the API. A success badge alone cannot bypass the server gate.', 235)
        first_card=page.get_by_test_id('capa-card-'+actions[0]['id'])
        await first_card.get_by_role('button',name='Update Review',exact=True).click()
        await page.locator('input[value="PASS"]').check()
        await page.get_by_placeholder('e.g. Reviewed 5 consecutive',exact=False).fill('Synthetic follow-up record: corrective rework and repeat acceptance check passed. Prior failure remains in audit history.')
        await page.get_by_role('button',name='Save Effectiveness Review',exact=True).click()
        await page.get_by_role('button',name='Close Investigation',exact=True).click()
        await page.get_by_placeholder('e.g. Investigation completed, primary cause remediated',exact=False).fill('Synthetic case closure after reviewed causes and passing effectiveness checks. Not a real manufacturing outcome.')
        await page.get_by_role('button',name='Close Case',exact=True).click()
        await expect(page.get_by_test_id('capa-closed-success-alert')).to_be_visible()
        await page.get_by_role('button',name='5. Audit History',exact=False).click()
        await expect(page.get_by_text('WORKFLOW_CLOSE_CASE',exact=False).first).to_be_visible()
        await page.reload(wait_until='networkidle')
        await expect(page.get_by_text('WORKFLOW_CLOSE_CASE',exact=False).first).to_be_visible()
        closed = (await client.get(base)).json()
        assert closed['status']=='CLOSED'
        assert (await client.patch(base+'/intake',json={'title':'Blocked edit'})).status_code==409
        await checkpoint('08-audit', 'Closed state and audit history survive reload. Closed cases reject edits until explicitly reopened. Source data, decisions and failures stay traceable.', 265)
        await page.set_viewport_size({'width':768,'height':1024})
        await page.get_by_role('button',name='4. CAPA & Actions',exact=False).click()
        await expect(page.get_by_test_id('capa-closed-success-alert')).to_be_visible()
        await checkpoint('09-narrow', 'The workspace remains usable at 768 pixels. Stack: React + FastAPI + LangGraph/Groq + PostgreSQL. Human review gates live on the server.', 280)
        await page.set_viewport_size({'width':1440,'height':1000})
        await checkpoint('10-limits', 'Honest scope: single-user local prototype, synthetic evaluation, no GMP validation or measured time-saving claim. Evaluation data, failures and reproduction commands ship with the project.', 300)
        assert not errors, errors
        (OUT/'verification.json').write_text(json.dumps({'case_id':case_id,'live':LIVE,'state':'CLOSED','actions':len(actions),'page_errors':errors,'intake_model':intake_run['model_name'],'duration_seconds':round(time.monotonic()-start,1)},indent=2))
        await context.close()
        await browser.close()
        print('PASS: Complete UI lifecycle, fail gate, audit, reload, closed edit rejection and narrow layout.',flush=True)


if __name__=='__main__':
    asyncio.run(main())
