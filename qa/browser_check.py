import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.request

from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
env = dict(os.environ, LEGACY_HOST="127.0.0.1", INVENTORY_HOST="127.0.0.1")
origin = "http://127.0.0.1:8080"
children = [subprocess.Popen([sys.executable, name], cwd=root, env=env, stderr=subprocess.DEVNULL)
            for name in ("legacy.py", "inventory.py", "gateway.py")]
try:
    for _ in range(30):
        try:
            with urllib.request.urlopen(origin + "/api/users", timeout=2) as response:
                if response.status == 200:
                    break
        except OSError:
            time.sleep(0.1)
    else:
        raise RuntimeError("Gateway and legacy service did not become ready")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        errors, console_errors, requests = [], [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
        page.on("request", lambda request: requests.append(request.url))
        page.goto(origin)
        for width, height, columns in ((1920, 1080, 3), (390, 844, 1)):
            page.set_viewport_size({"width": width, "height": height})
            page.get_by_role("button", name="Run all requests").click()
            page.wait_for_function('''() => [...document.querySelectorAll(".result")].every(
                e => e.textContent.includes("HTTP 200") && e.textContent.endsWith(" ms"))''')
            assert page.locator(".legacy").count() == 2 and page.locator(".modern").count() == 1
            assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
            assert len(page.locator(".routes").evaluate("(e) => getComputedStyle(e).gridTemplateColumns").split()) == columns
            print(f"PASS: {width}×{height}, correct service badges, latency and no horizontal overflow")
        assert not console_errors, console_errors
        children[0].terminate()
        children[0].wait(timeout=5)
        page.get_by_role("button", name="Run all requests").click()
        page.wait_for_function('''() => [...document.querySelectorAll(".failed")].filter(
            e => e.textContent.includes("HTTP 502")).length === 2''')
        assert "HTTP 200" in page.locator(".modern").inner_text()
        assert all(url.startswith(origin + "/") for url in requests), requests
        assert not errors, errors
        print("PASS: same origin for every request and no unhandled exceptions, including during outage")
finally:
    for child in children:
        child.terminate()
        child.wait(timeout=5)
