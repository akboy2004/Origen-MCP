"""Offline smoke check for the script-free application viewer."""
import shutil
from reviewed_view import _page
from playwright.sync_api import sync_playwright

def run():
    with sync_playwright() as p:
        b=p.chromium.launch(executable_path=shutil.which('chromium'))
        try:
            page=b.new_page(offline=True)
            requests=[]
            page.on('request',lambda req: requests.append(req.url))
            page.set_content(_page('<details><summary>Toggle</summary><h1>Approved preview</h1></details><script>window.x=1</script>'
                                   '<img src="https://example.invalid/image"><p onclick="bad()">Safe</p>'))
            frame=page.frames[1]
            frame.locator('summary').click(timeout=5000)
            assert frame.locator('h1').is_visible()
            assert frame.locator('h1').inner_text(timeout=5000)=='Approved preview'
            assert frame.locator('script, img, [onclick]').count()==0
            assert page.locator('iframe').get_attribute('sandbox')==''
            assert not requests
            print('PASS offline Chromium',b.version)
        finally:
            b.close()

if __name__=='__main__':run()
