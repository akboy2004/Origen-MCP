"""Check static search metadata, internal links and the terminal reference in Chromium."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
from struct import unpack
import sys
from threading import Thread
from urllib.parse import urljoin, urlsplit
import xml.etree.ElementTree as ET

from playwright.sync_api import sync_playwright, expect

BASE = Path(__file__).resolve().parents[1]
DOCS = BASE / 'docs'
PUBLIC = 'https://origen-mcp.onrender.com/'
PAGES = {PUBLIC, PUBLIC + 'connect.html', PUBLIC + 'mcp-commands.html'}

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

def check_icons(page, public):
    links = page.locator('head link[rel=icon],head link[rel=apple-touch-icon],head link[rel=manifest]')
    rows = links.evaluate_all("els=>els.map(x=>[x.rel,x.getAttribute('href'),x.sizes.value])")
    icons = [tuple(row) for row in rows]
    assert ('icon', 'favicon-96x96.png', '96x96') in icons
    assert ('icon', 'assets/brand.svg', 'any') in icons
    assert ('icon', 'favicon.ico', '16x16 32x32 48x48') in icons
    assert ('apple-touch-icon', 'apple-touch-icon.png', '180x180') in icons
    assert ('manifest', 'site.webmanifest', '') in icons
    manifest = json.loads((DOCS / 'site.webmanifest').read_text())
    assert {i['sizes'] for i in manifest['icons']} == {'192x192', '512x512'}
    for _, href, size in icons + [('mobile', i['src'], i['sizes']) for i in manifest['icons']]:
        path = DOCS / urlsplit(urljoin(public, href)).path.lstrip('/')
        assert path.is_file(), path
        if path.suffix == '.png':
            png = path.read_bytes()
            assert png.startswith(b'\x89PNG') and '%dx%d' % unpack('>II', png[16:24]) == size
    ico = (DOCS / 'favicon.ico').read_bytes()
    assert unpack('<HHH', ico[:6]) == (0, 1, 3)
    assert {(ico[i], ico[i+1]) for i in (6, 22, 38)} == {(16, 16), (32, 32), (48, 48)}

def metadata(browser, url):
    sitemap = ET.parse(DOCS / 'sitemap.xml')
    assert {entry.text for entry in sitemap.iterfind('.//{*}loc')} == PAGES
    robots = (DOCS / 'robots.txt').read_text()
    assert 'Sitemap: ' + PUBLIC + 'sitemap.xml' in robots and 'Disallow:' not in robots
    page = browser.new_page(java_script_enabled=False)
    titles, descriptions, images = set(), set(), set()
    links, targets = [], {}
    for public in sorted(PAGES):
        assert page.goto(url + public[len(PUBLIC):]).status == 200
        assert page.locator('html').get_attribute('lang') == 'en'
        assert page.locator('h1').count() == 1
        check_icons(page, public)
        title = page.title()
        meta = page.locator('meta[content]').evaluate_all(
            "tags=>Object.fromEntries(tags.map(t=>[t.name||t.getAttribute('property'),t.content]))")
        assert public == page.locator('link[rel=canonical]').get_attribute('href') == meta['og:url']
        assert 'index' in meta['robots'].split(',') and 'follow' in meta['robots'].split(',')
        assert title == meta['og:title'] == meta['twitter:title']
        desc = meta['description']
        assert desc == meta['og:description'] == meta['twitter:description']
        assert meta['twitter:card'] == 'summary_large_image'
        image = meta['og:image']
        assert image.startswith(PUBLIC) and image == meta['twitter:image']
        assert meta['og:image:alt'] and meta['og:image:alt'] == meta['twitter:image:alt']
        png = (DOCS / image[len(PUBLIC):]).read_bytes()
        assert png.startswith(b'\x89PNG') and unpack('>II', png[16:24]) == (1200, 630)
        schema = json.loads(page.locator('script[type="application/ld+json"]').text_content())
        assert schema['@context'] == 'https://schema.org'
        nodes = {item['@type']: item for item in schema['@graph']}
        info = nodes['WebPage' if public == PUBLIC else 'TechArticle']
        assert (info['url'], info['name'], info['description'], info['image']) == (public, title, desc, image)
        if public == PUBLIC:
            assert nodes['WebSite']['publisher']['@id'] == nodes['Organization']['@id']
            assert nodes['Organization']['logo'] == PUBLIC + 'assets/icon-512.png'
            assert nodes['SoftwareApplication']['downloadUrl'] == PUBLIC + 'download/Origen_MCP_V64.zip'
        else:
            assert nodes['BreadcrumbList']['itemListElement'][-1]['item'] == public
        if public.endswith('mcp-commands.html'):
            expect(page.locator('.fields')).to_be_hidden()
            expect(page.locator('#generated')).to_be_visible()
        titles.add(title)
        descriptions.add(desc)
        images.add(image)
        targets[urlsplit(public).path] = page.locator('[id]').evaluate_all('els=>els.map(x=>x.id)')
        for href in page.locator('a[href]').evaluate_all("els=>els.map(x=>x.getAttribute('href'))"):
            links.append(urljoin(public, href))
    assert len(titles) == len(descriptions) == len(images) == len(PAGES)
    for link in re.findall(r'\]\(([^)]+)\)', (BASE / 'README.md').read_text()):
        if link.startswith(PUBLIC):
            links.append(link)
        elif not urlsplit(link).scheme:
            assert (BASE / urlsplit(link).path).exists(), link
    for link in links:
        if not link.startswith(PUBLIC):
            continue
        item = urlsplit(link)
        assert item.path == '/' or (DOCS / item.path.lstrip('/')).is_file(), link
        if item.fragment:
            assert item.fragment in targets[item.path], link
    page.close()
    print('Static titles, favicons, canonicals, social cards, JSON-LD, sitemap, README and internal links passed.')

def terminal(browser, url):
    page = browser.new_page(permissions=['clipboard-read', 'clipboard-write'], reduced_motion='reduce')
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('response', lambda r: errors.append(r.url) if r.status >= 400 else None)
    page.on('request', lambda r: errors.append(r.url) if not r.url.startswith(url) else None)
    assert page.goto(url + 'mcp-commands.html').status == 200
    page.evaluate('document.fonts.ready')
    for theme in ('dark', 'light'):
        expect(page.locator('html')).to_have_attribute('data-theme', theme)
        for width in (320, 390, 650, 768, 1024, 1440):
            page.set_viewport_size({'width':width, 'height':840})
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), width
            if len(sys.argv)>1 and width in (390, 1440):
                dest = Path(sys.argv[1])
                dest.mkdir(exist_ok=True, parents=True)
                page.screenshot(path=dest / f'commands-{theme}-{width}.png')
        page.locator('button.theme').click()
    server, port = page.locator('#server-name'), page.locator('#server-port')
    for name, number in [('bad name', '3456'), ('constructor', '3456'), ('design', '0'),
                         ('design', '65536'), ('design', '1a')]:
        server.fill(name)
        port.fill(number)
        expect(page.locator('.issue')).to_be_visible()
        expect(page.locator('.builder button')).to_be_hidden()
    server.fill('studio_2')
    port.fill('4567')
    command = '/mcp add studio_2 --url http://127.0.0.1:4567/mcp'
    expect(page.locator('#generated')).to_have_text(command)
    page.locator('.builder button').click()
    expect(page.locator('#feedback')).to_have_text('Copied to clipboard')
    assert page.evaluate('navigator.clipboard.readText()') == command
    assert not errors, errors
    page.close()
    print('Command builder, input validation, clipboard and both themes passed at six widths.')

with ThreadingHTTPServer(('127.0.0.1', 0), partial(Quiet, directory=str(DOCS))) as server, sync_playwright() as pw:
    Thread(target=server.serve_forever, daemon=True).start()
    root = f'http://127.0.0.1:{server.server_port}/'
    browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM', '/usr/bin/chromium'))
    metadata(browser, root)
    terminal(browser, root)
    browser.close()
    server.shutdown()
