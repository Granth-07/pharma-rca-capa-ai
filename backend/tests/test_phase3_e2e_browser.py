import asyncio
import os
import sys
import time
from playwright.async_api import async_playwright

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

async def run_phase3_browser_verification():
    print("Starting Phase 3 Playwright End-to-End Verification...")
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context()
        page = await context.new_page()

        page.on("console", lambda m: print(f"[Browser {m.type}]: {m.text}"))
        page.on("pageerror", lambda e: print(f"[Browser Error]: {e}"))

        # Step 1: Open cases page
        print("1. Navigating to http://127.0.0.1:5173/ ...")
        await page.goto("http://127.0.0.1:5173/", wait_until="networkidle")
        await page.locator("button:has-text('New Investigation')").first.wait_for(state="visible", timeout=10000)
        print("[PASS] Cases register rendered.")

        # Step 2: Create a fresh investigation case
        test_case_ref = f"DEV-2026-P3-{int(time.time()) % 1000:03d}"
        print(f"2. Creating fresh case {test_case_ref}...")
        await page.locator("button:has-text('New Investigation')").first.click()
        await page.fill("input[placeholder*='Exothermic Temperature Excursion']", "Phase 3 Catalytic Coupling Deviation")
        await page.fill("input[placeholder*='DEV-2026-002']", test_case_ref)
        await page.locator("button:has-text('Create Draft Investigation')").click()

        await page.wait_for_selector("text=Structured Deviation Intake Draft", timeout=10000)
        print(f"[PASS] Created case {test_case_ref}.")

        # Step 3: Ingest text records in Intake
        print("3. Ingesting synthetic records via Paste tab...")
        await page.locator("button:has-text('Paste Direct Text')").click()
        await page.wait_for_timeout(300)
        await page.fill(
            "textarea[placeholder*='Paste shift handover notes']",
            "LOG ENTRY: Cooling valve CV-102 seized at 20% travel causing reactor temperature excursion to 42.5C during catalytic coupling."
        )
        await page.locator("button:has-text('Ingest Pasted Note')").click()
        await page.wait_for_selector("text=Pasted note ingested successfully", timeout=10000)

        # Ingest a second record that contradicts
        await page.locator("button:has-text('Paste Direct Text')").click()
        await page.wait_for_timeout(300)
        await page.fill(
            "textarea[placeholder*='Paste shift handover notes']",
            "PRIOR SHIFT LOG: Cooling valve manual stroke test felt smooth with zero mechanical resistance earlier in shift."
        )
        await page.locator("button:has-text('Ingest Pasted Note')").click()
        await page.wait_for_selector("text=Pasted note ingested successfully", timeout=10000)
        print("[PASS] Ingested primary and contradictory records.")

        # Step 4: Extract and Prefill via LangGraph
        print("4. Triggering LangGraph Extract & Prefill Draft...")
        await page.locator("button:has-text('Extract & Prefill Draft')").click()
        await page.wait_for_selector("text=Draft extracted via LangGraph", timeout=20000)
        print("[PASS] Intake fields populated.")

        # Step 5: Advance to Step 2 (Evidence Register)
        print("5. Navigating to Evidence Register...")
        await page.locator("button:has-text('2. Evidence Register')").click()
        await page.wait_for_selector("text=Case Evidence Register", timeout=10000)
        await page.wait_for_selector("text=Passage #", timeout=10000)
        print("[PASS] Evidence register rendered.")

        # Step 6: Qualify one supporting record
        print("6. Qualifying supporting record...")
        # Click first 'Qualified' button
        await page.locator("button:has-text('Qualified')").first.click()
        await page.wait_for_timeout(500)
        print("[PASS] Marked first record as QUALIFIED.")

        # Exclude the second contradictory record with required reason
        print("7. Excluding second record with documented reason...")
        await page.locator("button:has-text('Excluded')").nth(1).click()
        await page.wait_for_selector("text=Document Exclusion Reason", timeout=5000)
        await page.fill("textarea[placeholder*='Transmitter TT-102A was found out of calibration']", "Manual stroke test was conducted at room temperature before thermal expansion binding.")
        await page.locator("button:has-text('Confirm Exclusion')").click()
        await page.wait_for_timeout(500)
        print("[PASS] Second record excluded with documented justification.")

        # Step 7: Advance to Step 3 (RCA Workspace)
        print("8. Navigating to Step 3 (RCA)...")
        await page.locator("button:has-text('3. Root Cause Analysis')").click()
        await page.wait_for_selector("text=Root Cause Analysis (RCA) Workspace", timeout=10000)

        # Trigger AI RCA generation
        print("9. Drafting RCA proposals via LangGraph AI...")
        await page.locator("button:has-text('Draft RCA Proposals (AI)')").click()
        await page.wait_for_selector("text=deterministic-mock-v1", timeout=15000)
        print("[PASS] LangGraph drafted 5 Whys and Fishbone candidates.")

        # Step 8: Test dual methodology rendering
        print("10. Testing Dual Methodology views (5 Whys and Fishbone)...")
        # Check 5 Whys steps
        await page.locator("text=Why #1").wait_for(state="visible", timeout=10000)
        await page.locator("text=Why #5").wait_for(state="visible", timeout=10000)
        await page.locator("text=Support Limit Reached").first.wait_for(state="visible", timeout=10000)
        print("[PASS] 5 Whys chain rendered with open checks on support boundary.")

        # Switch to Fishbone Tab
        await page.locator("button:has-text('Fishbone / 6M Diagram')").click()
        await page.locator("svg").first.wait_for(state="visible", timeout=10000)
        await page.locator("text=2. MACHINES").wait_for(state="visible", timeout=10000)
        print("[PASS] Fishbone visual SVG diagram rendered.")

        # Switch to Accessible List Mode
        await page.locator("button:has-text('Accessible List')").click()
        await page.locator("text=Machines / Equipment").wait_for(state="visible", timeout=10000)
        await page.locator("text=Methods / Procedures").wait_for(state="visible", timeout=10000)
        print("[PASS] Fishbone accessible list view verified.")

        # Step 9: Verify Confirmation Rules & Authority
        print("11. Testing Human Confirmation Rules & Authority...")
        # Switch back to 5 Whys for confirmation test
        await page.locator("button:has-text('5 Whys Method')").click()
        await page.locator("text=Why #1").wait_for(state="visible", timeout=10000)

        # Attempt to confirm Step 5 (which has NO supporting evidence)
        step5_confirm_btn = page.locator("[data-testid='five-whys-step-5'] button:has-text('Confirm Primary Cause')")
        await step5_confirm_btn.click()
        await page.wait_for_selector("text=Reviewer Confirmation Authority", timeout=5000)

        # Submit without qualified evidence
        await page.fill("textarea[placeholder*='State your technical justification']", "Tentative hypothesis without physical proof.")
        await page.locator("[data-testid='submit-cause-confirmation-btn']").click()

        # Verify client/server validation rejects unsupported confirmation
        await page.locator("text=Validation Blocked: Confirmation requires at least one QUALIFIED supporting record").wait_for(state="visible", timeout=10000)
        print("[PASS] Unsupported cause confirmation blocked by validation rule.")

        # Cancel modal
        await page.locator("button:has-text('Cancel')").last.click()
        await page.wait_for_timeout(300)

        # Now confirm Step 1 (which HAS qualified supporting evidence)
        print("12. Confirming supported Step 1 as Primary Cause...")
        step1_confirm_btn = page.locator("[data-testid='five-whys-step-1'] button:has-text('Confirm Primary Cause')")
        await step1_confirm_btn.click()
        await page.wait_for_selector("text=Reviewer Confirmation Authority", timeout=5000)

        await page.fill(
            "textarea[placeholder*='State your technical justification']",
            "DCS historian and valve stem inspection confirm cooling valve CV-102 binding at 20% travel prevented cooling modulation, directly producing the 42.5C exotherm."
        )
        await page.locator("[data-testid='submit-cause-confirmation-btn']").click()
        await page.wait_for_timeout(1000)

        # Verify confirmed primary cause banner
        await page.wait_for_selector("text=CONFIRMED PRIMARY CAUSE", timeout=10000)
        assert await page.locator("text=RCA REVIEWED").first.is_visible()
        print("[PASS] Primary cause successfully confirmed and case transitioned to RCA_REVIEWED.")

        # Step 10: Refresh browser and verify persistence across reload
        print("13. Refreshing browser to verify reload persistence...")
        await page.reload(wait_until="networkidle")
        await page.wait_for_selector("text=CONFIRMED PRIMARY CAUSE", timeout=10000)
        assert await page.locator("text=RCA REVIEWED").first.is_visible()
        assert await page.locator("text=cooling valve CV-102 binding").first.is_visible()
        print("[PASS] Confirmed finding and reviewer rationale survived page reload perfectly.")

        await browser.close()
        print("\nALL 13 PHASE 3 PLAYWRIGHT CHECKS PASSED SUCCESSFULLY!")

if __name__ == "__main__":
    asyncio.run(run_phase3_browser_verification())
