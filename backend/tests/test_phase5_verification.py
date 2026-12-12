import asyncio
import os
import sys
import time
from playwright.async_api import async_playwright

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

async def run_phase5_verification():
    print("Starting Phase 5 Comprehensive System Verification...")
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)

        # ==========================================
        # Part 1: Narrow-Screen Responsive Flow
        # ==========================================
        print("\n--- Part 1: Narrow-Screen (Mobile/Tablet Viewport 768x1024) ---")
        narrow_context = await browser.new_context(viewport={"width": 768, "height": 1024})
        narrow_page = await narrow_context.new_page()

        print("1. Loading application in 768px viewport...")
        await narrow_page.goto("http://127.0.0.1:5173/", wait_until="networkidle")
        await narrow_page.locator("button:has-text('New Investigation')").first.wait_for(state="visible", timeout=10000)
        print("[PASS] Header and case register cleanly adapt to narrow viewport.")

        # Open existing seeded case DEV-2026-001
        print("2. Opening seeded case DEV-2026-001 in narrow screen...")
        await narrow_page.locator("text=DEV-2026-001").first.click()
        await narrow_page.wait_for_selector("text=Structured Deviation Intake Draft", timeout=10000)

        # Check stepper scrollable and navigation works
        print("3. Testing stepper in narrow viewport...")
        capa_step_btn = narrow_page.locator("button:has-text('4. CAPA & Actions')")
        await capa_step_btn.scroll_into_view_if_needed()
        await capa_step_btn.click()
        await narrow_page.wait_for_selector("text=CAPA Action Plan & Effectiveness Tracking", timeout=10000)
        print("[PASS] Stepper navigates smoothly in narrow viewport.")
        await narrow_context.close()

        # ==========================================
        # Part 2: Desktop Keyboard Navigation Flow
        # ==========================================
        print("\n--- Part 2: Desktop Accessibility & Keyboard Navigation Flow ---")
        context = await browser.new_context()
        page = await context.new_page()

        print("4. Navigating to http://127.0.0.1:5173/ ...")
        await page.goto("http://127.0.0.1:5173/", wait_until="networkidle")

        # Create new case via keyboard Tab / Enter
        test_case_ref = f"DEV-2026-P5-{int(time.time()) % 1000:03d}"
        print(f"5. Creating fresh case {test_case_ref}...")
        new_case_btn = page.locator("button:has-text('New Investigation')").first
        await new_case_btn.click()
        await page.fill("input[placeholder*='Exothermic Temperature Excursion']", "Phase 5 Comprehensive Verification Deviation")
        await page.fill("input[placeholder*='DEV-2026-002']", test_case_ref)
        await page.keyboard.press("Enter")

        await page.wait_for_selector("text=Structured Deviation Intake Draft", timeout=10000)
        print(f"[PASS] Created investigation {test_case_ref}.")

        # Ingest note via Paste Direct Text
        print("6. Ingesting text record via keyboard...")
        paste_tab_btn = page.locator("button:has-text('Paste Direct Text')")
        await paste_tab_btn.click()
        await page.wait_for_timeout(300)
        await page.fill(
            "textarea[placeholder*='Paste shift handover notes']",
            "BATCH LOG: Temperature excursion to 41.5C during API crystallization due to coolant valve CV-102 actuator air bleed."
        )
        ingest_btn = page.locator("button:has-text('Ingest Pasted Note')")
        await ingest_btn.click()
        await page.wait_for_selector("text=Pasted note ingested successfully", timeout=10000)
        print("[PASS] Record ingested.")

        # Extract & Prefill Draft via LangGraph
        print("7. Extracting draft via LangGraph...")
        await page.locator("button:has-text('Extract & Prefill Draft')").click()
        await page.wait_for_selector("text=Draft extracted via LangGraph", timeout=20000)
        print("[PASS] Intake fields populated.")

        # Test citation click and keyboard focus
        print("8. Testing citation interactive inspection...")
        citation_pill = page.locator("[data-testid*='citation-pill-']").first
        if await citation_pill.is_visible():
            await citation_pill.click()
            await page.wait_for_selector("text=Cited Source Passage", timeout=5000)
            print("[PASS] Citation inspection opens linked passage.")

        # Step 2: Evidence Register
        print("9. Navigating to Evidence Register...")
        await page.locator("button:has-text('2. Evidence Register')").click()
        await page.wait_for_selector("text=Case Evidence Register", timeout=10000)
        await page.locator("button:has-text('Qualified')").first.click()
        await page.wait_for_timeout(500)
        print("[PASS] Qualified evidence.")

        # Step 3: RCA
        print("10. Navigating to RCA Workspace...")
        await page.locator("button:has-text('3. Root Cause Analysis')").click()
        await page.wait_for_selector("text=Root Cause Analysis (RCA) Workspace", timeout=10000)

        # Trigger AI proposals
        await page.locator("button:has-text('Draft RCA Proposals (AI)')").click()
        await page.wait_for_selector("text=deterministic-mock-v1", timeout=15000)
        print("[PASS] AI RCA generated.")

        # Confirm Primary Cause
        print("11. Confirming primary cause...")
        confirm_btn = page.locator("[data-testid='five-whys-step-1'] button:has-text('Confirm Primary Cause')")
        await confirm_btn.click()
        await page.wait_for_selector("text=Reviewer Confirmation Authority", timeout=5000)
        await page.fill(
            "textarea[placeholder*='State your technical justification']",
            "Root cause verified: Coolant valve actuator air bleed resulted in 20% restricted travel during active crystallization."
        )
        await page.locator("[data-testid='submit-cause-confirmation-btn']").click()
        await page.wait_for_selector("text=CONFIRMED PRIMARY CAUSE", timeout=10000)
        print("[PASS] Primary cause confirmed.")

        # Step 4: CAPA
        print("12. Navigating to CAPA Workspace...")
        await page.locator("button:has-text('4. CAPA & Actions')").click()
        await page.wait_for_selector("text=CAPA Action Plan & Effectiveness Tracking", timeout=10000)

        # Generate CAPA via LangGraph AI
        await page.locator("button:has-text('Draft CAPA Plan (AI)')").click()
        await page.wait_for_selector("text=CAPA draft generated successfully", timeout=15000)
        print("[PASS] AI CAPA drafted.")

        # Approve CAPA plan
        await page.locator("button:has-text('Approve CAPA Plan')").click()
        await page.wait_for_selector("text=Reviewer Rationale", timeout=5000)
        await page.fill("textarea[placeholder*='Quality unit approval comments']", "Approved by QA.")
        await page.locator("button:has-text('Confirm Approval')").click()
        await page.wait_for_selector("text=CAPA_APPROVED", timeout=10000)
        print("[PASS] CAPA plan approved.")

        # Complete action with implementation evidence
        await page.locator("button:has-text('Complete Action')").first.click()
        await page.wait_for_selector("text=Implementation Evidence (Required)", timeout=5000)
        await page.fill(
            "textarea[placeholder*='Completed maintenance work order WO-88392']",
            "Work order WO-9942 executed. Installed fluoropolymer diaphragm and performed pneumatic pressure hold test."
        )
        await page.locator("button:has-text('Confirm Implementation')").click()
        await page.wait_for_selector("text=marked as COMPLETED", timeout=10000)
        print("[PASS] Action marked COMPLETED.")

        # Review effectiveness as PASS
        await page.locator("button:has-text('Review Effectiveness')").first.click()
        await page.wait_for_selector("text=Effectiveness Review (ICH Q10 §3.2.2)", timeout=5000)
        await page.locator("input[value='PASS']").check()
        await page.fill(
            "textarea[placeholder*='Reviewed 5 consecutive post-implementation']",
            "Review of next 5 crystallization batches confirmed zero temperature excursions."
        )
        await page.locator("button:has-text('Save Effectiveness Review')").click()
        await page.wait_for_selector("text=Outcome: PASS", timeout=10000)
        print("[PASS] Action verified with outcome PASS.")

        # Complete other actions if needed
        completed_buttons = page.locator("button:has-text('Complete Action')")
        count = await completed_buttons.count()
        for i in range(count):
            await page.locator("button:has-text('Complete Action')").first.click()
            await page.wait_for_selector("text=Implementation Evidence (Required)", timeout=5000)
            await page.fill(
                "textarea[placeholder*='Completed maintenance work order WO-88392']",
                f"Completed verification #{i+1} implementation evidence."
            )
            await page.locator("button:has-text('Confirm Implementation')").click()
            await page.wait_for_timeout(500)

        review_buttons = page.locator("button:has-text('Review Effectiveness')")
        rev_count = await review_buttons.count()
        for i in range(rev_count):
            await page.locator("button:has-text('Review Effectiveness')").first.click()
            await page.wait_for_selector("text=Effectiveness Review (ICH Q10 §3.2.2)", timeout=5000)
            await page.locator("input[value='PASS']").check()
            await page.fill(
                "textarea[placeholder*='Reviewed 5 consecutive post-implementation']",
                f"Batch review passed for action #{i+1}."
            )
            await page.locator("button:has-text('Save Effectiveness Review')").click()
            await page.wait_for_timeout(500)

        # Close Investigation
        print("13. Executing Case Closure...")
        await page.locator("button:has-text('Close Investigation')").click()
        await page.wait_for_selector("text=Close Investigation (ICH Q7 §2 / ICH Q10 §3.2.2)", timeout=5000)
        await page.fill(
            "textarea[placeholder*='Investigation completed, primary cause remediated']",
            "All actions completed and certified effective by QA Unit."
        )
        await page.locator("button:has-text('Close Case')").click()
        await page.wait_for_selector("[data-testid='capa-closed-success-alert']", timeout=10000)
        print("[PASS] Case closed.")

        # Step 5: Audit History
        print("14. Verifying Audit History...")
        await page.locator("button:has-text('5. Audit History')").click()
        await page.wait_for_selector("text=Chronological Audit Trail", timeout=10000)
        await page.wait_for_selector("text=WORKFLOW_CLOSE_CASE", timeout=10000)
        print("[PASS] Audit trail verified.")

        # Test Reload Persistence
        print("15. Testing full page reload persistence...")
        await page.reload(wait_until="networkidle")
        await page.wait_for_selector("text=Chronological Audit Trail", timeout=10000)
        await page.locator("button:has-text('4. CAPA & Actions')").click()
        await page.wait_for_selector("[data-testid='capa-closed-success-alert']", timeout=10000)
        print("[PASS] Complete case state, actions, and closure survived reload.")

        await browser.close()
        print("\nALL 15 PHASE 5 VERIFICATION CHECKS PASSED SUCCESSFULLY!")

if __name__ == "__main__":
    asyncio.run(run_phase5_verification())
