import sys
import tempfile
import time
import subprocess
from pathlib import Path
from urllib.request import urlopen
from playwright.sync_api import sync_playwright


root=Path(__file__).resolve().parents[1]
from shiyi import config
with tempfile.TemporaryDirectory() as tmp:
    runtime=config.RUNTIME
    llama=None if "--reuse-model" in sys.argv else subprocess.Popen([str(config.llama_exe()),*config.llama_args()],cwd=runtime,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    server=subprocess.Popen([str(root/'.venv/Scripts/python.exe'),'-m','shiyi.webapp','--db',tmp+'/web.sqlite3','--port','18739'],stdout=subprocess.DEVNULL)
    try:
        for _ in range(12):
            try:
                with urlopen(config.LLM_URL+'/health',timeout=1):break
            except OSError:time.sleep(.3)
        with sync_playwright() as p:
            b=p.chromium.launch(channel='chrome',headless=True)
            pg=b.new_page(viewport={'width':1440,'height':900})
            pg.set_default_timeout(45000)
            pg.on('pageerror',lambda e:print('error',e))
            pg.goto('http://127.0.0.1:18739',wait_until='networkidle')
            print(pg.locator('body').inner_text())
            pg.set_viewport_size({'width':390,'height':844})
            pg.set_viewport_size({'width':1440,'height':900})
            def click(s):pg.locator(s).first.click()
            def send(line):
                n=pg.locator('.evidence').count()
                pg.fill('#message',line)
                pg.press('#message','Enter')
                pg.locator('.evidence').nth(n).wait_for()
            send('我喜欢打羽毛球。')
            assert '羽毛球' in pg.locator('#inspect').inner_text()
            click('[data-do=new]')
            pg.wait_for_selector('#welcome')
            send('周末有什么适合我的活动？')
            click('.evidence')
            print(pg.locator('#stream').inner_text(),pg.locator('#inspect').inner_text())
            assert '运动' in pg.locator('#inspect').inner_text()
            send("那换成室内，只有30分钟，怎么安排？")
            assert "参考前 1 轮" in pg.locator("#inspect").inner_text()
            print(pg.locator(".reply").last.inner_text(),pg.locator("#inspect").inner_text())
            assert "运动" in pg.locator("#inspect").inner_text()
            pg.screenshot(path="docs/context.png")
            click('[data-do=memory]')
            click('.mem')
            pg.fill('#value','网球')
            click('#actions .primary')
            pg.get_by_text('网球',exact=True).wait_for()
            pg.set_viewport_size({'width':390,'height':844})
            click('main [data-do=right]')
            click('.mem')
            click('[data-do=forget]')
            click('#actions .primary')
            pg.get_by_text('还没有活跃记忆').wait_for()
            pg.keyboard.press('Escape')
            click('main [data-do=left]')
            click('[data-do=load][title],#history .row:last-child [data-do=load]')
            pg.wait_for_selector('#welcome',state='hidden')
            pg.wait_for_timeout(400)
            pg.keyboard.press('Escape')
            pg.set_viewport_size({'width':1280,'height':800})
            pg.fill('#search','羽毛球')
            assert pg.locator('#history .row').count()==1
            click('[data-do=delete]')
            click('#actions .primary')
            pg.wait_for_selector('#welcome')
            pg.fill('#search','')
            assert pg.locator('#history .row').count()==1
            click('[data-do=example]')
            assert pg.input_value('#message')
            click('#auto')
            send('我喜欢打篮球。')
            pg.get_by_text('还没有活跃记忆').wait_for()
            click('[data-do=add]')
            pg.fill('#key','测试')
            pg.fill('#value','<svg onload=alert(1)>')
            click('#actions .primary')
            pg.get_by_text('<svg onload=alert(1)>',exact=True).wait_for()
            assert pg.locator('.mem b svg').count()==0
            print('UI PASS')
            b.close()
    finally:
        server.terminate();server.wait()
        if llama is not None:
            llama.terminate();llama.wait()
