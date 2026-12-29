"""Chromium rehearsal with separate owner and buyer contexts."""

import os
from pathlib import Path
from playwright.sync_api import sync_playwright

from round2 import DATA

URL = os.getenv("VASOOL_TEST_URL", "http://127.0.0.1:8220")
ARTIFACTS = Path("instance/round2-evidence")
ARTIFACTS.mkdir(exist_ok=True, parents=True)

with sync_playwright() as playwright:
    browser = playwright.chromium.launch()
    for width, height in [(1440, 900), (1366, 768), (820, 1180), (390, 844)]:
        context = browser.new_context(
            viewport={"width": width, "height": height}, reduced_motion="reduce"
        )
        page = context.new_page()
        page.goto(URL)
        page.get_by_role("button", name="Start Judge demo").click()
        page.get_by_role("heading", name="₹52,000 short on 28 Dec").wait_for()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.screenshot(path=ARTIFACTS / f"today-{width}.png")
        if width != 1366:
            context.close()
            continue
        page.get_by_role("link", name="Scan invoice", exact=True).click()
        page.locator("input[type=file]").set_input_files(
            DATA / "Vasool-OCR-KE-1042.pdf"
        )
        page.get_by_role("button", name="Read document").click(timeout=60000)
        assert page.locator("[name=balance]").input_value() == "52000.00"
        assert page.locator("[name=cgst]").input_value() == "4500.00"
        assert page.locator("[name=sgst]").input_value() == "4500.00"
        page.locator("[name=buyer]").select_option("C001")
        page.screenshot(path=ARTIFACTS / "scan-review.png", full_page=True)
        page.get_by_role("button", name="Confirm invoice once").click()
        panel = page.locator(".primary").first
        panel.get_by_text("6 of the last 8", exact=False).first.wait_for()
        panel.screenshot(path=ARTIFACTS / "plan-evidence.png")
        panel.get_by_role("button", name="Approve local reminder").first.click()
        page.get_by_role("button", name="Run due reminders").click()
        href = page.get_by_role("link", name="Open buyer view").get_attribute("href")
        page.screenshot(path=ARTIFACTS / "test-inbox.png")
        separate = browser.new_context(viewport={"width": 390, "height": 844})
        buyer = separate.new_page()
        buyer.goto(URL + href)
        buyer.screenshot(path=ARTIFACTS / "buyer.png", full_page=True)
        buyer.locator("[name=amount]").fill("32000")
        buyer.get_by_role("button", name="Simulate payment").click()
        buyer.get_by_role("heading", name="₹20,000 outstanding").wait_for()
        buyer.screenshot(path=ARTIFACTS / "partial.png", full_page=True)
        page.goto(URL)
        page.get_by_role("heading", name="₹20,000 short on 28 Dec").wait_for()
        buyer.get_by_role("button", name="Simulate payment").click()
        buyer.get_by_text("Paid in the simulator.").wait_for()
        page.reload()
        page.get_by_role("heading", name="₹0 projected close").wait_for()
        page.screenshot(path=ARTIFACTS / "updated-forecast.png", full_page=True)
        separate.close()
        context.close()
    print(
        "Judge browser rehearsal passed at four widths; separate buyer checkout completed."
    )
