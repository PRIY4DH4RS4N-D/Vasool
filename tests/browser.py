"""Run from the repository root using python -m unittest discover -s tests -p browser.py."""

import tempfile
import unittest
from threading import Thread
from pathlib import Path
from werkzeug.serving import make_server
from playwright.sync_api import sync_playwright
from app import create_app


class Browser(unittest.TestCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as directory, sync_playwright() as pw:
            server = make_server(
                "127.0.0.1",
                0,
                create_app({"DATABASE": str(Path(directory) / "web.sqlite")}),
            )
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                browser = pw.chromium.launch()
                for width in (1366, 390):
                    page = browser.new_page(viewport={"width": width, "height": 880})
                    page.set_default_timeout(4000)
                    url = f"http://127.0.0.1:{server.server_port}"
                    page.goto(url)
                    page.get_by_text("projected shortfall").wait_for()
                    self.assertTrue(
                        page.evaluate(
                            "document.documentElement.scrollWidth<=innerWidth"
                        )
                    )
                    page.locator("#impact").filter(has_text="Minimum").wait_for()
                    page.wait_for_timeout(650)
                    page.screenshot(path=f"instance/overview-{width}.png")
                    self.assertEqual(
                        page.locator(".arc").get_attribute("stroke-dasharray"),
                        "75.47 100",
                    )
                    page.locator("#coveragePlan input").first.check()
                    self.assertIn(
                        "7,000", page.locator("#coveragePlan output").inner_text()
                    )
                    page.locator("#coveragePlan button").click()
                    page.locator("#impact").filter(
                        has_text="7,000 below buffer"
                    ).wait_for()
                    page.goto(url)
                    page.locator("#impact").filter(has_text="Minimum").wait_for()
                    page.get_by_text("Money movement", exact=True).click()
                    page.get_by_text("Select a ribbon", exact=False).wait_for()
                    page.get_by_text("Priority radar", exact=True).click()
                    page.locator(".profile").first.click()
                    page.locator("dialog").wait_for()
                    page.keyboard.press("Escape")
                    page.goto(url + "/twin")
                    page.locator("#impact").filter(has_text="Minimum").wait_for()
                    page.wait_for_timeout(650)
                    page.screenshot(path=f"instance/twin-{width}.png")
                    page.locator("#explain").click()
                    page.get_by_text("Forecast drivers").wait_for()
                    page.keyboard.press("Escape")
                    page.get_by_text("Saved scenarios in this tab", exact=True).click()
                    page.locator("#scenarioName").fill("Stress")
                    page.locator("#saveCase").click()
                    page.locator("#loadCase").click()
                    page.locator('[name="expense"]').fill("5000")
                    page.get_by_text("Compare paths").click()
                    # The chart also lists this expense in a collapsed details panel.
                    row = page.locator("#comparison tbody tr").filter(
                        has_text="Scenario expense"
                    )
                    row.wait_for(state="visible")
                    self.assertEqual(row.locator("td").last.inner_text(), "−₹5,000")
                    page.goto(url)
                    for buyer in ["Sri Murugan", "Kavya"]:
                        page.locator(".chase li").filter(has_text=buyer).get_by_role(
                            "link"
                        ).click()
                        page.locator("#language").select_option("ta")
                        page.locator("#approve").check()
                        self.assertTrue(page.locator("#copy").is_enabled())
                        page.get_by_text("Record simulated payment").click()
                    page.get_by_text("Cash stays at or above zero").wait_for()
                    page.goto(url + "/account")
                    form = page.locator("form").last
                    form.locator("[name=email]").fill(f"user{width}@example.test")
                    form.locator("[name=password]").fill("example-test-password")
                    form.locator("button").click()
                    page.locator("[name=name]").fill("Example business")
                    page.get_by_text("Create workspace").click()
                    page.get_by_text("Example business · Owner").wait_for()
                    page.close()
                browser.close()
            finally:
                server.shutdown()
                server.server_close()
                worker.join()
