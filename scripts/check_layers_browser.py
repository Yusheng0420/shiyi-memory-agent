import subprocess
import tempfile
import time
import sys
from pathlib import Path
from urllib.request import urlopen
from playwright.sync_api import sync_playwright

with tempfile.TemporaryDirectory() as tmp:
    app = subprocess.Popen([str(Path('.venv/Scripts/python.exe').resolve()),'-m','shiyi.webapp','--db',tmp+'/web.sqlite3','--port','18739'],stderr=subprocess.DEVNULL)
    try:
        for _ in range(30):
            try:
                with urlopen('http://127.0.0.1:18739/',timeout=1):
                    break
            except OSError:
                time.sleep(.25)
        with sync_playwright() as p:
            browser=p.chromium.launch(channel='chrome',headless=True)
            page=browser.new_page(viewport={'width':1360,'height':820})
            page.goto('http://127.0.0.1:18739',wait_until='networkidle')
            def send(line):
                n=page.locator('.evidence').count()
                page.fill('#message',line)
                page.press('#message','Enter')
                page.locator('.evidence').nth(n).wait_for(timeout=30000)
                print(page.locator('.reply').last.inner_text())
                return page.locator('.reply').last.inner_text()
            assert "单人" not in send("下周一我没事，你说我干点什么活动呢")
            send("我想出门活动")
            page.reload(wait_until="networkidle")
            if page.locator(".evidence").count()==0:
                page.get_by_text("下周一我没事",exact=False).first.click()
                page.locator(".evidence").last.wait_for()
            send("最好两个人")
            page.locator(".evidence").last.click()
            page.get_by_text("工作记忆",exact=False).last.wait_for(timeout=5000)
            assert "短期记忆" in page.locator("body").inner_text()
            assert "两个人" in page.locator("body").inner_text()
            print("Context panel OK")
            browser.close()
    finally:
        app.terminate()
        app.wait()
