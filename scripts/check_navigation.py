"""Read-only browser tests on a populated historical replay."""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright
p=argparse.ArgumentParser()
p.add_argument('--chromium')
p.add_argument('--base',default='http://127.0.0.1:8501')
p.add_argument('--out',type=Path,required=True)
a=p.parse_args()
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=a.chromium,args=['--no-sandbox'])
    for width in [1440,390]:
        page=browser.new_page(viewport={'width':width,'height':960})
        page.set_default_timeout(4000)
        errors=[]
        page.on('pageerror',lambda error:errors.append(str(error)))
        for path in ['/','/queue','/vehicles','/vehicles/8','/customers','/customers/1','/new/safety','/new/trade','/new/service','/effectiveness','/pipeline','/requests/2']:
            assert page.goto(a.base+path).ok
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(path,width)
            if path=='/' and width==390:page.screenshot(path=str(a.out/'mobile.png'),full_page=True)
        page.goto(a.base+'/')
        page.fill('input[name=q]','#8')
        page.click('.lookup button')
        page.click('text=Screen this vehicle')
        assert page.input_value('#vehicle_id')=='8'
        page.click('.create button')
        page.click('#choices a[href="/new/trade"]')
        assert page.url.endswith('/new/trade')
        if width==390:page.click('#menu')
        page.click('nav a[href="/customers"]')
        page.fill('#people','zzzznotfound')
        assert page.locator('tbody tr:visible').count()==0
        page.click('.brand')
        page.click('.legend a[href$="DEFERRED"]')
        assert page.url.endswith('state=DEFERRED')
        assert not errors,errors
        print('PASS',width,'12 pages, lookup, safety preselection, trade-in, customer filtering and queue navigation')
    browser.close()
