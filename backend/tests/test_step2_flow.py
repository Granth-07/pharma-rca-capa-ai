import asyncio
import subprocess
import time
from playwright.async_api import async_playwright

DISTINCTIVE_PROBLEM_STATEMENT = "SYNTHETIC-VERIFY-2026: Pressure relief rupture disc burst at 4.2 bar during filtration of batch BAT-2026-X88."
DISTINCTIVE_PRODUCT_NAME = "Synthetic API Verification Intermediate"


async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context()
        page = await context.new_page()

        page.on("console", lambda m: print(f"[Browser {m.type}]: {m.text}"))
        page.on("pageerror", lambda e: print(f"[Browser Error]: {e}"))

        print("--- Step 2.1: Loading http://127.0.0.1:5173/ ---")
        await page.goto("http://127.0.0.1:5173/", wait_until="networkidle")

        # Verify DEV-2026-001 and DEV-2026-002 are present
        print("Checking DEV-2026-001 visibility...")
        await page.locator("text=DEV-2026-001").wait_for(state="visible", timeout=10000)
        assert await page.locator("text=DEV-2026-001").is_visible()
        print("PASS: DEV-2026-001 is visible!")

        print("Checking DEV-2026-002 visibility...")
        await page.locator("text=DEV-2026-002").wait_for(state="visible", timeout=10000)
        assert await page.locator("text=DEV-2026-002").is_visible()
        print("PASS: DEV-2026-002 is visible!")

        # Step 2.2: Open DEV-2026-002
        print("--- Step 2.2: Opening DEV-2026-002 workspace ---")
        row = page.locator("tr:has-text('DEV-2026-002')")
        open_btn = row.locator("button:has-text('Open Workspace')")
        await open_btn.click()

        # Wait for workspace to open
        await page.locator("text=Active Case:").wait_for(state="visible", timeout=5000)
        print("Workspace opened for DEV-2026-002.")

        # Step 2.3: Save distinctive synthetic intake edit
        print("--- Step 2.3: Saving distinctive synthetic intake edit ---")
        problem_input = page.locator("textarea[placeholder*='Concise, factual definition']")
        await problem_input.fill(DISTINCTIVE_PROBLEM_STATEMENT)

        product_input = page.locator("input[placeholder*='Atorvastatin Intermediate']")
        await product_input.fill(DISTINCTIVE_PRODUCT_NAME)

        save_btn = page.locator("button:has-text('Save Edits')")
        await save_btn.click()

        # Wait for "Saved" confirmation
        await page.locator("text=Saved").wait_for(state="visible", timeout=5000)
        print("PASS: Edits saved successfully!")

        await browser.close()

    # Step 2.4: Restart Compose services with volume intact
    print("--- Step 2.4: Restarting Compose services (preserving pgdata volume) ---")
    res = subprocess.run(["docker", "compose", "restart"], capture_output=True, text=True)
    print("Docker restart output:", res.stdout, res.stderr)
    time.sleep(5)  # allow containers to warm up

    # Step 2.5: Fresh browser load and verify exact edit survives
    print("--- Step 2.5: Verifying exact edit survives in a fresh browser session ---")
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context()
        page = await context.new_page()

        await page.goto("http://127.0.0.1:5173/", wait_until="networkidle")

        # Verify cases list
        await page.locator("text=DEV-2026-002").wait_for(state="visible", timeout=10000)
        print("PASS: DEV-2026-002 is visible after restart!")

        # Open DEV-2026-002
        row = page.locator("tr:has-text('DEV-2026-002')")
        open_btn = row.locator("button:has-text('Open Workspace')")
        await open_btn.click()

        # Check that the distinctive text is present in the form
        problem_input = page.locator("textarea[placeholder*='Concise, factual definition']")
        await problem_input.wait_for(state="visible", timeout=5000)
        val = await problem_input.input_value()
        print(f"Retrieved problem statement after restart:\n'{val}'")
        assert val == DISTINCTIVE_PROBLEM_STATEMENT, f"Mismatch: expected '{DISTINCTIVE_PROBLEM_STATEMENT}', got '{val}'"

        prod_val = await page.locator("input[placeholder*='Atorvastatin Intermediate']").input_value()
        print(f"Retrieved product name after restart: '{prod_val}'")
        assert prod_val == DISTINCTIVE_PRODUCT_NAME, f"Mismatch in product name: '{prod_val}'"

        print("PASS: Exact synthetic intake edit survived container restart!")
        await browser.close()

    print("ALL STEP 2 CHECKS PASSED SUCCESSFULLY!")


if __name__ == "__main__":
    asyncio.run(main())
