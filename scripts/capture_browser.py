import argparse,json
from pathlib import Path
from playwright.sync_api import sync_playwright

def capture(base,evidence,executable=None,render_response=False):
    r=json.loads((evidence/'acceptance.json').read_text())['results']
    paths={'01_overview':'/','02_vehicle_history':'/vehicles/8','03_service_completed':f'/requests/{r["service_request"]}','04_external_review':f'/requests/{r["post_request"]}','05_trade_completed':f'/requests/{r["trade_request"]}','06_pipeline':'/pipeline','07_review_queue':'/queue','08_original_note':f'/documents/{r["new_document"]}'}
    paths['09_effectiveness']='/effectiveness'
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=executable,args=['--no-sandbox'])
        page=browser.new_page(viewport={'width':1440,'height':1000},device_scale_factor=1)
        for name,path in paths.items():
            if render_response:
                import requests
                res=requests.get(base+path,timeout=30);res.raise_for_status();page.set_content(res.text,wait_until='load')
            else:
                res=page.goto(base+path,wait_until='networkidle');assert res.status==200
            if name=='04_external_review':
                page.locator('.card').filter(has_text='Decision feedback').last.screenshot(path=str(evidence/'focus_feedback.png'))
                # Capture exact displayed campaign row and actual audit card without altering the content.
                row=page.locator('tr').filter(has_text='21V922000')
                if row.count():row.first.screenshot(path=str(evidence/'focus_masked_campaign.png'))
                page.locator('.card').filter(has_text='Audit trail').last.screenshot(path=str(evidence/'focus_safety_audit.png'))
                page.evaluate("document.querySelector('body').style.zoom='0.85'")
            if name=='03_service_completed':
                page.locator('.card').filter(has_text='Historical technician-note suggestions').first.screenshot(path=str(evidence/'focus_service_notes.png'))
                page.locator('.card').filter(has_text='Audit trail').last.screenshot(path=str(evidence/'focus_service_audit.png'))
            if name=='05_trade_completed':
                page.locator('.card').filter(has_text='Request context').first.screenshot(path=str(evidence/'focus_trade_transaction.png'))
                page.locator('.card').filter(has_text='Audit trail').last.screenshot(path=str(evidence/'focus_trade_audit.png'))
            if name=='06_pipeline':
                # Capture compact real view, then open metrics.
                page.screenshot(path=str(evidence/'focus_pipeline_compact.png'),full_page=True)
                ds=page.locator('details');
                if ds.count()>1: ds.nth(1).evaluate('(el)=>el.open=true')
            page.screenshot(path=str(evidence/(name+'.png')),full_page=True)
        browser.close()
    (evidence/'capture_method.txt').write_text('Chromium rendering of actual HTTP response bodies; direct browser navigation was blocked by environment policy. No response content fabricated.\n' if render_response else 'Direct Chromium navigation of running application.\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--url',default='http://127.0.0.1:8501');p.add_argument('--evidence',type=Path,required=True);p.add_argument('--chromium');p.add_argument('--render-response',action='store_true',help='Render the actual served HTML when direct browser navigation is restricted');a=p.parse_args();capture(a.url,a.evidence,a.chromium,a.render_response)
