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
            import json,sqlite3
            data=json.loads(Path("bench/layers_new.json").read_text("utf8"))
            with sqlite3.connect(tmp+"/web.sqlite3") as db:
                for cid,case in enumerate(data.values(),1):
                    for i,row in enumerate(case["turns"]):
                        db.execute("INSERT INTO web_turns VALUES(?,?,?,?,?)",(cid,row["question"],row["answer"],
                            json.dumps(row["trace"],ensure_ascii=False),int(time.time())-cid*60+i))
            db.close()
            page.reload(wait_until="networkidle")
            page.locator('[data-do=load][data-n="1"]').click()
            page.locator('.evidence').nth(7).click()
            page.get_by_text("工作记忆",exact=False).last.wait_for(timeout=5000)
            page.wait_for_timeout(450)
            page.screenshot(path="docs/demo.png")
            browser.close()
    finally:
        app.terminate()
        app.wait()
