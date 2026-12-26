"""Exercise a temporary server on Windows with Playwright and installed Edge."""
from playwright.sync_api import sync_playwright,expect
import subprocess
from pathlib import Path
import time
from urllib.request import urlopen

url="http://127.0.0.1:8765"
proc=subprocess.Popen([str(Path(".venv/Scripts/python.exe")),"-m","spark_index.app.serve"],stdout=subprocess.PIPE)
try:
    assert proc.stdout.readline().decode().strip()==url
    with sync_playwright() as p:
        browser=p.chromium.launch(channel="msedge",headless=True)
        page=browser.new_page(viewport={"width":1366,"height":850})
        errors=[]
        page.on("pageerror",lambda err: errors.append(str(err)))
        page.goto(url)
        expect(page.locator("article")).to_have_count(6)
        assert "velox" in page.locator("#inventory").inner_text()
        page.screenshot(path=".cache/desktop.png")
        page.locator("article").filter(has_text="Register.cpp").get_by_text("Inspect line").click()
        expect(page.locator("pre")).to_contain_text("registerSum")
        expect(page.locator("#status")).to_contain_text("1 registry")
        page.locator("article").first.get_by_text("Suggest tests").click()
        expect(page.locator("article")).to_have_count(5,timeout=30000)
        page.locator("#examples").get_by_text("decimal-sum").click()
        expect(page.locator("article")).to_have_count(4)
        page.set_viewport_size({"width":390,"height":844})
        page.screenshot(path=".cache/mobile.png")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.select_option("#task","rank")
        page.fill("#q","decimal overflow")
        page.click("#go")
        expect(page.locator("article")).to_have_count(5,timeout=30000)
        page.locator("#examples").get_by_text("SPARK-62664").click()
        expect(page.locator("article")).to_have_count(4)
        page.locator("article").first.get_by_text("Inspect line").click()
        expect(page.locator("pre")).to_have_count(1)
        expect(page.locator("article").last).to_contain_text("c7d46bd9")
        page.get_by_text("Parquet miss",exact=False).click()
        expect(page.locator("#out")).to_contain_text("ParquetIOSuite.scala")
        expect(page.locator("#out")).to_contain_text("Miss:")
        page.get_by_text("Regex hit",exact=False).click()
        expect(page.locator("#out")).to_contain_text("UTF8StringSuite.java")
        assert not errors,errors
        print("PASS: forward 6, reverse registerSum, ranked tests 5, curated 4, ranked source 5, no mobile overflow")
        browser.close()
finally:
    proc.terminate()
    proc.wait()

