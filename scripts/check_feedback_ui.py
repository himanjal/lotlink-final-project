"""Exercise the feedback form on a disposable, post-acceptance dataset only."""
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
    page=browser.new_page(viewport={'width':1300,'height':980})
    page.goto(a.base+'/effectiveness')
    assert '3.00 / 5' in page.inner_text('body')
    page.select_option('#source','Includes ML')
    page.click('text=Apply filters')
    page.wait_for_selector('text=4.00 / 5')
    assert page.locator('#register tbody tr').count()==1
    page.click('text=Reset')
    page.click('text=#3')
    page.fill('#actor','Demo reviewer')
    for k,v in [('decision','4'),('score','5'),('fit','YES'),('influence','YES')]:
        page.select_option('#'+k,v)
    page.fill('#notes','Simulated review. The additional campaign context helped prioritize the inspection.')
    page.locator('.card').filter(has_text='Decision feedback').last.screenshot(path=str(a.out/'feedback_form.png'))
    page.click('text=Save assessment')
    page.wait_for_selector('text=Outcome pending')
    page.fill('#actor','Demo follow-up reviewer')
    page.select_option('#outcome','UNSUPPORTED')
    page.fill('#basis','Fictional exercise. A subsequent review found a missed service step.')
    page.click('text=Record follow-up')
    page.wait_for_selector('text=Follow-up · UNSUPPORTED')
    page.click('text=View decision effectiveness')
    page.wait_for_selector('text=3.67 / 5')
    assert '50% · 1/2' in page.inner_text('body')
    page.reload()
    page.wait_for_selector('text=3.67 / 5')
    browser.close()
print('PASS Chromium • model-exposure filter, reset, request, form submission, pending outcome, negative follow-up, recomputed mean and persistence after reload. Disposable continuation after main snapshot.')
