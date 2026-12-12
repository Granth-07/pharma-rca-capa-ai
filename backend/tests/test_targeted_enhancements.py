import asyncio
import os
import sys
import time
from playwright.async_api import async_playwright

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

async def run_targeted_enhancements_verification():
    print("Starting Targeted Enhancements Verification...")
    os.makedirs("docs", exist_ok=True)

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(viewport={"width": 1440, "height": 900})
        page = await context.new_page()

        page.on("console", lambda m: print(f"[Browser {m.type}]: {m.text}"))
        page.on("pageerror", lambda e: print(f"[Browser Error]: {e}"))

        # Step 1: Open existing case DEV-2026-001
        print("1. Navigating to http://127.0.0.1:5173/ ...")
        await page.goto("http://127.0.0.1:5173/", wait_until="networkidle")
        await page.locator("text=DEV-2026-001").first.wait_for(state="visible", timeout=10000)

        print("2. Opening existing case DEV-2026-001...")
        await page.locator("text=DEV-2026-001").first.click()
        await page.wait_for_selector("text=Structured Deviation Intake Draft", timeout=10000)
        assert await page.locator("text=DEV-2026-001").first.is_visible()
        print("[PASS] Opened existing case DEV-2026-001.")

        # Step 2: Test New Investigation from inside an open case
        print("3. Testing 'New Investigation' button from inside open case...")
        header_new_btn = page.locator("[data-testid='header-new-case-btn']")
        await header_new_btn.wait_for(state="visible", timeout=5000)
        await header_new_btn.click()

        # Verify creation modal appears over the case
        modal_title = page.locator("text=Initialize New Deviation Investigation")
        await modal_title.wait_for(state="visible", timeout=5000)
        print("[PASS] Creation modal opened from inside an active case.")

        # Step 3: Test Cancel leaves current case open
        print("4. Testing Cancel leaves current case open...")
        cancel_btn = page.locator("button:has-text('Cancel')").first
        await cancel_btn.click()
        await page.wait_for_timeout(300)
        assert not await modal_title.is_visible()
        # Verify DEV-2026-001 is still open
        assert await page.locator("text=DEV-2026-001").first.is_visible()
        print("[PASS] Cancel closed modal and preserved active case DEV-2026-001.")

        # Step 4: Test Keyboard Escape closes modal
        print("5. Testing keyboard Escape closes creation modal...")
        await header_new_btn.click()
        await modal_title.wait_for(state="visible", timeout=5000)
        await page.keyboard.press("Escape")
        await page.wait_for_timeout(300)
        assert not await modal_title.is_visible()
        print("[PASS] Escape key closes creation modal.")

        # Step 5: Create a fresh synthetic case
        test_ref = f"DEV-2026-COPILOT-{int(time.time()) % 1000:03d}"
        print(f"6. Creating fresh synthetic case {test_ref}...")
        await header_new_btn.click()
        await modal_title.wait_for(state="visible", timeout=5000)

        title_input = page.locator("#deviation-title-input")
        await title_input.fill("Catalytic Coupling Exotherm on Reactor R-103")
        ref_input = page.locator("#deviation-ref-input")
        await ref_input.fill(test_ref)

        create_submit_btn = page.locator("button:has-text('Create Draft Investigation')")
        await create_submit_btn.click()

        # Step 6: Verify new case opens immediately on Deviation Intake
        await page.locator(f"text={test_ref}").first.wait_for(state="visible", timeout=10000)
        await page.wait_for_selector("text=Structured Deviation Intake Draft", timeout=10000)
        print(f"[PASS] Successfully created and navigated to fresh case {test_ref} on Intake.")

        # Screenshot 1: Fresh Intake workspace before copilot ingestion
        screenshot_before = "docs/intake_before_ingestion.png"
        await page.screenshot(path=screenshot_before, full_page=True)
        print(f"[PASS] Saved screenshot: {screenshot_before}")

        # Step 7: Verify Copilot Conversation Panel is visible on the right
        print("7. Verifying Copilot conversation panel and opening greeting...")
        copilot_panel = page.locator("[data-testid='copilot-panel']")
        await copilot_panel.wait_for(state="visible", timeout=5000)
        await page.locator("text=Hello Quality Investigator. I am your API Deviation Copilot").wait_for(state="visible", timeout=5000)
        print("[PASS] AI Quality Copilot greeting verified.")

        # Step 8: Paste deviation in Copilot composer and send report
        print("8. Pasting deviation report into Copilot composer...")
        report_text = (
            "SHIFT LOG ENTRY: At 14:15 UTC, cooling valve CV-103 seized at 15% open position during active addition of coupling reagent. "
            "Reactor R-103 temperature jumped from 34.8C to 42.5C for batch BAT-2026-C99. Manual bypass opened at 14:22 UTC to arrest exotherm."
        )
        composer_textarea = page.locator("textarea[placeholder*='Paste deviation notes']")
        await composer_textarea.fill(report_text)

        send_btn = page.locator("button[aria-label='Send Message']")
        await send_btn.click()

        # Step 9: Verify message appears in conversation, extraction runs, and form populates
        print("9. Verifying extraction progress and form prefill...")
        await page.locator("text=At 14:15 UTC, cooling valve CV-103 seized").wait_for(state="visible", timeout=10000)
        await page.locator("text=successfully analyzed").wait_for(state="visible", timeout=20000)

        # Verify left form fields were populated in place
        await page.wait_for_function("() => document.getElementById('batch_numbers') && document.getElementById('batch_numbers').value.includes('BAT-2026')")
        batch_val = await page.locator("#batch_numbers").input_value()
        print(f"[PASS] Left form prefilled with extracted deviation fields (batch: {batch_val}).")

        # Step 10: Verify citation badges and citation inspection card
        print("10. Testing Citation Badge interactive inspection...")
        citation_badge = page.locator("[data-testid*='citation-pill-']").first
        await citation_badge.wait_for(state="visible", timeout=10000)
        await citation_badge.click()

        # Check citation inspection card in Copilot conversation
        await page.locator("text=Grounded Source Passage").first.wait_for(state="visible", timeout=5000)
        print("[PASS] Source citation badge opened passage locator in Copilot panel.")

        # Step 11: Submit follow-up natural language correction in composer
        print("11. Submitting follow-up correction in Copilot composer...")
        correction_text = "Change batch to BAT-2026-C100 and reduce affected quantity to 120 kg"
        await composer_textarea.fill(correction_text)
        await send_btn.click()

        # Step 12: Verify proposed patch diff card in conversation
        print("12. Verifying proposed patch diff preview...")
        await page.locator("text=Proposed Deviation Corrections").wait_for(state="visible", timeout=15000)
        await page.locator("text=BAT-2026-C100").first.wait_for(state="visible", timeout=5000)
        print("[PASS] Proposed patch diff rendered with proposed value BAT-2026-C100.")

        # Step 13: Apply proposed patch
        print("13. Applying proposed correction to deviation draft...")
        apply_btn = page.locator("button:has-text('Apply Changes')").last
        await apply_btn.click()
        await page.locator("text=Applied correction to draft").wait_for(state="visible", timeout=10000)

        # Verify left form batch input now reflects BAT-2026-C100
        await page.wait_for_function("() => document.getElementById('batch_numbers') && document.getElementById('batch_numbers').value.includes('BAT-2026-C100')")
        print("[PASS] Form updated in place with corrected batch BAT-2026-C100.")

        # Step 14: Save Draft and Reload page to verify persistence
        print("14. Saving draft and testing reload persistence...")
        save_btn = page.locator("button:has-text('Save Draft')")
        await save_btn.click()
        await page.wait_for_selector("text=Saved", timeout=5000)

        await page.reload(wait_until="networkidle")
        await page.wait_for_selector("text=Structured Deviation Intake Draft", timeout=10000)
        await page.wait_for_function("() => document.getElementById('batch_numbers') && document.getElementById('batch_numbers').value.includes('BAT-2026-C100')")
        assert "BAT-2026-C100" in await page.locator("#batch_numbers").input_value()
        print("[PASS] Corrected value BAT-2026-C100 persisted and survived full page reload.")

        # Screenshot 2: Intake workspace after copilot ingestion and correction
        screenshot_after = "docs/intake_after_copilot.png"
        await page.screenshot(path=screenshot_after, full_page=True)
        print(f"[PASS] Saved screenshot: {screenshot_after}")

        # Step 15: Responsive layout check at 768px viewport
        print("15. Checking responsive layout at 768px viewport...")
        await page.set_viewport_size({"width": 768, "height": 1024})
        await page.wait_for_timeout(500)

        # Verify form and copilot are visible and stacked cleanly without overflow
        assert await page.locator("text=Structured Deviation Intake Draft").is_visible()
        assert await copilot_panel.is_visible()

        screenshot_responsive = "docs/intake_768px_responsive.png"
        await page.screenshot(path=screenshot_responsive, full_page=True)
        print(f"[PASS] Saved 768px responsive screenshot: {screenshot_responsive}")

        await browser.close()
        print("\nALL TARGETED ENHANCEMENT CHECKS PASSED SUCCESSFULLY!")

if __name__ == "__main__":
    asyncio.run(run_targeted_enhancements_verification())
