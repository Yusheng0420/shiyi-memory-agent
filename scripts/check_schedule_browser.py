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
            send('我明天下午有考试。')
            page.click('[data-do=new]')
            page.wait_for_selector('#welcome')
            a=send('我明天下午打算去攀岩')
            assert '考试' in a and '攀岩' in a and '几点' in a
            assert '有重叠' in send('考试下午两点到四点，攀岩三点到五点。')
            assert '考试' in send('我明天下午有事吗？')
            assert '考试' not in send('我明天上午有事吗？')
            page.screenshot(path=tmp+'/schedule.png')
            browser.close()
    finally:
        app.terminate()
        app.wait()
