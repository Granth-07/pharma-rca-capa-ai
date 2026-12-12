import asyncio
import os
import sys
import time
from playwright.async_api import async_playwright

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

FIXTURES_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "fixtures", "synthetic"))

async def run_browser_verification():
    print("Starting Phase 2 Playwright End-to-End Verification...")
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context()
        page = await context.new_page()

        page.on("console", lambda m: print(f"[Browser {m.type}]: {m.text}"))
        page.on("pageerror", lambda e: print(f"[Browser Error]: {e}"))

        # Step 1: Open cases page
        print("Navigating to http://127.0.0.1:5173/ ...")
        await page.goto("http://127.0.0.1:5173/", wait_until="networkidle")
        await page.locator("text=DEV-2026-001").wait_for(state="visible", timeout=10000)
        print("[PASS] Cases register rendered.")

        # Step 2: Create a fresh investigation case
        test_case_ref = f"DEV-2026-P2-{int(time.time()) % 1000:03d}"
        print(f"Creating fresh case {test_case_ref}...")
        await page.locator("button:has-text('New Investigation')").first.click()
        await page.fill("input[placeholder*='Exothermic Temperature Excursion']", "Synthesis Temperature Excursion Investigation")
        await page.fill("input[placeholder*='DEV-2026-002']", test_case_ref)
        await page.locator("button:has-text('Create Draft Investigation')").click()

        # Wait for workspace to open
        await page.wait_for_selector("text=Structured Deviation Intake Draft", timeout=10000)
        print(f"[PASS] Created and opened workspace for {test_case_ref}.")

        # Step 3: Ingest text note via Paste tab
        print("Ingesting synthetic shift note via Paste tab...")
        await page.locator("button:has-text('Paste Direct Text')").click()
        await page.wait_for_timeout(300)
        await page.fill("textarea[placeholder*='Paste shift handover notes']", 
            "SHIFT LOG ENTRY: Temperature exotherm observed on Reactor R-102 batch BAT-2026-X88 reaching 42.5C. Cooling valve CV-102 failed to modulate beyond 20% travel. Manual chilled bypass engaged."
        )
        await page.locator("button:has-text('Ingest Pasted Note')").click()
        await page.wait_for_selector("text=Pasted note ingested successfully", timeout=10000)
        print("[PASS] Pasted shift note ingested.")

        # Step 4: Extract and Prefill via LangGraph
        print("Triggering LangGraph Extract & Prefill Draft...")
        await page.locator("button:has-text('Extract & Prefill Draft')").click()
        await page.wait_for_selector("text=Draft extracted via LangGraph", timeout=20000)
        
        # Verify fields prefilled
        obs_val = await page.input_value("textarea[placeholder*='Actual non-conformance observed']")
        assert len(obs_val) > 10, f"Expected non-empty observed condition, got: {obs_val}"
        print(f"[PASS] LangGraph extracted structured draft fields. Observed: {obs_val[:60]}...")

        # Step 5: Test Citation Linking
        citation_buttons = page.locator("button:has-text('Source Citation')")
        count = await citation_buttons.count()
        assert count > 0, "Expected at least one Source Citation pill badge"
        await citation_buttons.first.click()
        print(f"[PASS] Clicked citation badge ({count} citations active).")

        # Step 6: Test Follow-up Natural Language Patch
        print("Testing Follow-up Natural Language Patch Assist...")
        patch_input = page.locator("input[placeholder*='Update batch to']")
        await patch_input.fill("Change batch to BAT-2026-X89 and step to Step 5 - Secondary Isolation")
        await page.locator("button:has-text('Generate Patch')").click()
        await page.wait_for_selector("text=Proposed Correction:", timeout=10000)
        print("[PASS] Generated patch proposal.")

        # Apply Patch
        await page.locator("button:has-text('Apply Patch to Draft')").click()
        await page.wait_for_selector("text=Reviewer correction patch committed", timeout=10000)
        
        # Verify batch input is updated
        batch_val = await page.input_value("input[placeholder*='BAT-2026']")
        assert "BAT-2026-X89" in batch_val, f"Expected BAT-2026-X89, got: {batch_val}"
        print("[PASS] Follow-up patch applied and committed to draft.")

        # Step 7: Manual Reviewer Edit
        print("Saving distinctive manual reviewer edit...")
        custom_bay = "SYNTHETIC-OVERRIDE-BAY-99"
        bay_input = page.locator("input[placeholder*='API Synthesis Bay']")
        await bay_input.fill(custom_bay)
        await page.locator("button:has-text('Save Edits')").click()
        await page.wait_for_selector("text=Saved", timeout=8000)
        print("[PASS] Reviewer manual edit saved.")

        # Step 8: Verify persistence across Browser Page Refresh
        print("Reloading page to verify persistence across refresh...")
        await page.reload(wait_until="networkidle")
        try:
            await page.wait_for_selector("text=Structured Deviation Intake Draft", timeout=4000)
        except Exception:
            row = page.locator(f"tr:has-text('{test_case_ref}')")
            open_btn = row.locator("button:has-text('Open Workspace')")
            await open_btn.click()
            await page.wait_for_selector("text=Structured Deviation Intake Draft", timeout=10000)
        
        reloaded_bay = await page.input_value("input[placeholder*='API Synthesis Bay']")
        assert reloaded_bay == custom_bay, f"Expected {custom_bay}, got {reloaded_bay}"
        reloaded_batch = await page.input_value("input[placeholder*='BAT-2026']")
        assert "BAT-2026-X89" in reloaded_batch, f"Expected BAT-2026-X89, got {reloaded_batch}"
        print("[PASS] All reviewer edits and patches persisted across page reload.")

        # Step 9: Re-extraction Preserves Reviewer Overrides
        print("Re-running AI extraction to verify reviewer overrides are preserved...")
        await page.locator("button:has-text('Extract & Prefill Draft')").click()
        await page.wait_for_selector("text=Draft extracted via LangGraph", timeout=20000)
        post_reextract_bay = await page.input_value("input[placeholder*='API Synthesis Bay']")
        assert post_reextract_bay == custom_bay, f"Reviewer override clobbered: {post_reextract_bay}"
        print("[PASS] Reviewer override preserved intact across re-extraction.")

        # Step 10: Ingest Different-Incident Document & Verify Safeguard
        print("Ingesting different-incident PDF...")
        await page.locator("button:has-text('Upload File (PDF / .eml / .txt)')").click()
        diff_pdf_path = os.path.join(FIXTURES_DIR, "different_incident_dryer.pdf")
        
        file_input = page.locator("input[type='file']")
        await file_input.set_input_files(diff_pdf_path)
        await page.wait_for_selector("text=Successfully ingested", timeout=10000)

        # Trigger extraction with conflicting document
        await page.locator("button:has-text('Extract & Prefill Draft')").click()
        await page.wait_for_selector("text=Different-Incident Safeguard Warning", timeout=20000)
        assert await page.locator("text=Different-Incident Safeguard Warning").is_visible()
        print("[PASS] Different-Incident safeguard triggered and visible in UI.")

        # Dismiss conflict
        await page.locator("button:has-text('Dismiss Conflict Warning')").click()
        await page.wait_for_timeout(500)
        assert not await page.locator("text=Different-Incident Safeguard Warning").is_visible()
        print("[PASS] Conflict warning dismissal functional.")

        await browser.close()
        print("\n=======================================================")
        print("ALL PHASE 2 PLAYWRIGHT END-TO-END CHECKS PASSED!")
        print("=======================================================")

if __name__ == "__main__":
    asyncio.run(run_browser_verification())
