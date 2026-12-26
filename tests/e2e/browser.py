"""Drive the deployed dashboard in a real browser and upload the sample CSV."""

import os

from playwright.sync_api import expect, sync_playwright

url = os.environ["APP_URL"]
sample = os.environ["SAMPLE_CSV"]
shots = os.environ.get("SCREENSHOT_DIR")

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1440, "height": 1000})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url)
    page.get_by_text("CSV Upload (Offline)").click(timeout=60_000)
    page.locator('input[type="file"]').set_input_files(sample)

    metrics = page.get_by_test_id("stMetric")
    for index, (label, value) in enumerate(
        [("Assignments", "7"), ("Unique Roles", "4"), ("Principals", "7"), ("Resources", "5")]
    ):
        expect(metrics.nth(index)).to_contain_text(label, timeout=60_000)
        expect(metrics.nth(index).get_by_test_id("stMetricValue")).to_have_text(value)
    expect(page.get_by_test_id("stPlotlyChart")).to_have_count(2)
    expect(page.get_by_test_id("stDataFrame")).to_be_visible()
    expect(page.get_by_test_id("stException")).to_have_count(0)

    if shots:
        page.wait_for_timeout(2000)  # let the chart animations finish
        page.screenshot(path=f"{shots}/dashboard-preview.png")
        page.get_by_text("Detailed Audit Logs").scroll_into_view_if_needed()
        page.get_by_role("button", name="Clear Cache / Reset").scroll_into_view_if_needed()
        page.wait_for_timeout(1000)
        page.screenshot(path=f"{shots}/audit-logs-preview.png")

    assert not errors, errors
    browser.close()

print("browser: sample CSV uploaded; metrics, charts and table rendered")
