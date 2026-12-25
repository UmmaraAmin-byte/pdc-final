"""Selenium setup, failure screenshots and the HTML report."""
import html
import os
import time
import urllib.request
from pathlib import Path

import pytest
from selenium import webdriver

APP_URL = os.getenv("APP_URL", "http://localhost:5000")
SELENIUM_URL = os.getenv("SELENIUM_URL")  # empty means use a local Chrome
READY_URLS = os.getenv("READY_URLS", f"{APP_URL}/health").split()
REPORT_DIR = Path(os.getenv("REPORT_DIR", "reports/functional"))
results = []


def wait_until_ready(url, timeout=120):
    deadline = time.time() + timeout
    while True:
        try:
            with urllib.request.urlopen(url, timeout=5) as response:
                if response.status == 200:
                    return
        except OSError:
            pass
        if time.time() > deadline:
            pytest.exit(f"{url} was not ready after {timeout}s", returncode=1)
        time.sleep(2)


@pytest.fixture(scope="session")
def driver():
    for url in READY_URLS:
        wait_until_ready(url)
    options = webdriver.ChromeOptions()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--window-size=1280,900")
    if SELENIUM_URL:
        browser = webdriver.Remote(command_executor=SELENIUM_URL, options=options)
    else:
        options.binary_location = os.getenv("CHROME_BINARY", "")
        browser = webdriver.Chrome(options=options)
    yield browser
    browser.quit()


@pytest.fixture
def page(driver):
    driver.get(APP_URL)
    return driver


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item):
    outcome = yield
    report = outcome.get_result()
    if report.when != "call" and not report.failed:
        return
    screenshot = ""
    if report.failed and "page" in item.funcargs:
        screenshot = f"{item.name}.png"
        REPORT_DIR.mkdir(parents=True, exist_ok=True)
        item.funcargs["page"].save_screenshot(str(REPORT_DIR / screenshot))
    results.append((item.name, report.outcome, report.duration, report.longreprtext, screenshot))


def pytest_sessionfinish():
    """Write a script-free report, because Jenkins blocks scripts in reports."""
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    rows = ""
    for name, outcome, duration, error, screenshot in results:
        detail = f"<pre>{html.escape(error[-2000:])}</pre>" if error else ""
        if screenshot:
            detail += f'<a href="{screenshot}"><img src="{screenshot}" alt="Screenshot of the failure"></a>'
        rows += (
            f'<tr><td>{html.escape(name)}</td><td class="{outcome}">{outcome.upper()}</td>'
            f"<td>{duration:.2f}s</td><td>{detail}</td></tr>\n"
        )
    passed = sum(r[1] == "passed" for r in results)
    (REPORT_DIR / "style.css").write_text(
        "body{font-family:sans-serif;margin:24px}table{border-collapse:collapse;width:100%}"
        "th,td{border:1px solid #ccc;padding:8px;text-align:left;vertical-align:top}"
        ".passed{color:#17693f;font-weight:bold}.failed{color:#b3261e;font-weight:bold}"
        "img{max-width:640px}pre{white-space:pre-wrap}\n"
    )
    (REPORT_DIR / "index.html").write_text(
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Functional Test Report</title>'
        '<link rel="stylesheet" href="style.css"></head><body><h1>Functional Test Report</h1>'
        f"<p>{passed} of {len(results)} tests passed.</p>"
        f"<table><tr><th>Test</th><th>Result</th><th>Time</th><th>Details</th></tr>\n{rows}</table></body></html>"
    )
