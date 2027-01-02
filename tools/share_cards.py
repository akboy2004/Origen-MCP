"""Render the website's live canvas, fonts and brand as static social previews."""
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
import os
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1] / 'docs'
# Slug, color scheme, category, two title lines, two summary lines
CARDS = [
    ('mcp', 'dark', 'LOCAL MCP GATEWAY', 'One gateway.', 'All your tools',
     'Search across MCP servers and', 'review every call on your PC.'),
    ('setup', 'light', 'SETUP GUIDE', 'Connect your', 'MCP servers',
     'Set up Origen for ChatGPT, Claude', 'and other compatible clients.'),
    ('terminal', 'dark', 'COMMAND REFERENCE', 'MCP terminal', 'commands',
     'Add servers, find tools and manage', 'connections from one prompt.'),
]
STYLE = """
body{overflow:hidden}
header{position:fixed;top:56px;left:62px;border:none;background:transparent}
header .top{height:auto;width:auto}
header .brand{font-size:33px}
header nav,.utilities,.controls,.labels,.actions,.meta,main>:not(.hero),footer{display:none}
.hero.wrap{display:block;width:1200px;height:630px;min-height:0;margin:0}
.copy{position:absolute;top:172px;left:65px;transform:none}
.badge{font-size:16px;letter-spacing:.06em}
.copy h1{font-size:81px;letter-spacing:-.066em;line-height:1.015;margin:27px 0 24px -.05em}
.copy p{font-size:28px;line-height:1.32}
.device{width:640px;position:absolute;top:34px;left:540px;transform:none}
"""

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

def main():
    handler = partial(Quiet, directory=str(ROOT))
    with ThreadingHTTPServer(('127.0.0.1', 0), handler) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM', '/usr/bin/chromium'))
        page = browser.new_page(viewport={'width': 1200, 'height': 630}, reduced_motion='reduce')
        page.goto(f'http://127.0.0.1:{server.server_port}/')
        page.add_style_tag(content=STYLE)
        for slug, scheme, label, title, title2, desc, desc2 in CARDS:
            page.evaluate("""async ([scheme,label,title,title2,desc,desc2]) => {
                document.documentElement.dataset.theme=scheme;
                const copy=document.querySelector('.copy');
                copy.querySelector('.badge').lastChild.textContent=label;
                const dot=document.createElement('span');
                dot.textContent='.';
                copy.querySelector('h1').replaceChildren(title,document.createElement('br'),title2,dot);
                copy.querySelector('p').replaceChildren(desc,document.createElement('br'),desc2);
                await document.fonts.ready;
                window.dispatchEvent(new Event('origen-theme'));
                window.dispatchEvent(new Event('resize'));
                await new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)));
            }""", [scheme, label, title, title2, desc, desc2])
            path = ROOT / 'assets' / f'origen-{slug}.png'
            page.screenshot(path=path)
            print(path.name, path.stat().st_size)
        browser.close()
        server.shutdown()

if __name__ == '__main__':
    main()
