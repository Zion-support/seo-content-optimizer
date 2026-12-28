"""Exercise the standalone catalog app with a network-isolated browser fixture."""
import json
import os
from pathlib import Path
from urllib.parse import urlsplit
import unittest

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
PUBLIC = 'https://ziontechgroup.com'
APP = '/seo-content-optimizer/'
LOCALES = {'en': 'en', 'pt': 'pt-BR', 'es': 'es', 'fr': 'fr', 'de': 'de'}
ROUTES = {code: APP + ('' if code == 'en' else code + '/') for code in LOCALES}
DIRECTORIES = {code: '/zion-app-network/directory-' + code + '.html' for code in LOCALES}
DISCOVERY = {code: '/' + code + '/discovery/' for code in LOCALES}
PAGES = {url: ROOT / ('' if code == 'en' else code) / 'index.html'
         for code, url in ROUTES.items()}
ASSETS = {APP + 'assets/' + name: (ROOT / 'assets' / name, mime)
          for name, mime in (('optimizer.js', 'text/javascript'), ('optimizer.css', 'text/css'))}


def files_only(route):
    request = route.request
    url = urlsplit(request.url)
    if request.method == 'GET' and url.scheme == 'https' and url.netloc == urlsplit(PUBLIC).netloc:
        if url.path in PAGES:
            route.fulfill(path=PAGES[url.path], content_type='text/html; charset=utf-8')
            return
        if url.path in ASSETS:
            path, mime = ASSETS[url.path]
            route.fulfill(path=path, content_type=mime + '; charset=utf-8')
            return
        if url.path in DISCOVERY.values():
            assert not url.query and request.post_data is None
            code = next(code for code, path in DISCOVERY.items() if path == url.path)
            route.fulfill(status=200, body=f'<!doctype html><html lang="{LOCALES[code]}"><h1 id="dq">Free Discovery fixture</h1></html>', content_type='text/html; charset=utf-8')
            return
        if url.path in DIRECTORIES.values():
            route.fulfill(status=200, body='Directory destination fixture', content_type='text/plain')
            return
    route.abort()


def tab_to(page, target):
    for _ in range(12):
        page.keyboard.press('Tab')
        if target.evaluate('(a) => a === document.activeElement'):
            return
    raise AssertionError('Native Tab could not reach the expected element')


class OptimizerBrowserTests(unittest.TestCase):
    def test_keyboard_language_links_and_local_scoring(self):
        with sync_playwright() as suite:
            browser = suite.chromium.launch(executable_path=os.environ.get('CHROMIUM_EXECUTABLE'))
            try:
                codes = list(LOCALES)
                for width, height in ((390, 640), (1366, 768)):
                    for ordinal, source in enumerate(codes):
                        target = codes[(ordinal + 1) % len(codes)]
                        with self.subTest(width=width, source=source, target=target):
                            self.check_edition(browser, width, height, source, target)
            finally:
                browser.close()

    def check_edition(self, browser, width, height, source, target):
        context = browser.new_context(viewport={'width': width, 'height': height})
        try:
            context.route('**/*', files_only)
            page = context.new_page()
            requests, errors = [], []
            page.on('request', lambda req: requests.append((req.method, req.url)))
            page.on('pageerror', lambda error: errors.append(str(error)))
            self.assertEqual(page.goto(PUBLIC + ROUTES[source]).status, 200)
            expect(page.locator('html')).to_have_attribute('lang', LOCALES[source])
            self.assertEqual(page.locator('form').count(), 0)
            expect(page.locator('nav [aria-current=page]')).to_have_attribute('lang', LOCALES[source])
            target_link = page.locator(f'nav a[hreflang="{LOCALES[target]}"]')
            tab_to(page, target_link)
            page.keyboard.press('Enter')
            expect(page).to_have_url(PUBLIC + ROUTES[target])
            expect(page.locator('html')).to_have_attribute('lang', LOCALES[target])
            expect(page.locator('link[rel=canonical]')).to_have_attribute('href', PUBLIC + ROUTES[target])
            expect(page.locator('nav [aria-current=page]')).to_have_attribute('lang', LOCALES[target])
            self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
            expect(page.locator('label[for=k]')).to_be_visible()
            expect(page.locator('label[for=t]')).to_be_visible()
            status = page.get_by_role('status')
            expect(status).to_have_text('')
            keyword, content = page.locator('#k'), page.locator('#t')
            expect(keyword).to_have_value('')
            expect(content).to_have_value('')
            page.wait_for_load_state('load')
            before_scoring = list(requests)
            tab_to(page, keyword)
            page.keyboard.type('cat')
            page.keyboard.press('Tab')
            expect(content).to_be_focused()
            page.keyboard.type('CAT catch httpish')
            page.keyboard.press('Tab')
            button = page.get_by_role('button')
            expect(button).to_be_focused()
            page.keyboard.press('Enter')
            copy = json.loads(page.locator('#seo-copy').text_content())
            expect(status).to_contain_text(copy['words'] + ': 3')
            expect(status).to_contain_text(copy['hits'] + ': 2 (66.7%)')
            expect(status).to_contain_text(copy['score'] + ': 60/100')
            self.assertEqual(requests, before_scoring, 'local scoring must issue no requests')
            self.assertTrue(all(method == 'GET' and url.startswith(PUBLIC + APP)
                                for method, url in before_scoring), before_scoring)
            self.assertEqual(context.cookies(), [])
            self.assertEqual(context.storage_state()['origins'], [])
            directory = PUBLIC + DIRECTORIES[target]
            back = page.locator(f'footer a[href="{directory}"]')
            expect(back).to_have_attribute('hreflang', LOCALES[target])
            page.keyboard.press('Tab')
            expect(back).to_be_focused()
            page.keyboard.press('Enter')
            expect(page).to_have_url(directory)
            # Fresh entry keeps the existing navigation and scoring tests intact.
            self.assertEqual(page.goto(PUBLIC + ROUTES[target]).status, 200)
            expect(page.locator('#k')).to_have_value('')
            expect(page.locator('#t')).to_have_value('')
            expect(page.get_by_role('status')).to_have_text('')
            discovery = PUBLIC + DISCOVERY[target] + '#dq'
            link = page.locator('#free-discovery')
            expect(link).to_have_attribute('lang', LOCALES[target])
            expect(link).to_have_attribute('hreflang', LOCALES[target])
            expect(link).to_have_attribute('href', discovery)
            self.assertEqual(page.locator('footer a').evaluate_all('(as) => as.map(a => a.href)'), [
                directory, 'https://github.com/Zion-support/seo-content-optimizer',
                PUBLIC + '/ai-social-manager/', discovery,
            ])
            self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
            tab_to(page, link)
            before_discovery = len(requests)
            page.keyboard.press('Enter')
            expect(page).to_have_url(discovery)
            expect(page.locator('html')).to_have_attribute('lang', LOCALES[target])
            expect(page.locator('#dq')).to_be_visible()
            self.assertEqual(requests[before_discovery:], [('GET', PUBLIC + DISCOVERY[target])])
            page.go_back()
            expect(page).to_have_url(PUBLIC + ROUTES[target])
            expect(page.locator('#k')).to_have_value('')
            expect(page.locator('#t')).to_have_value('')
            expect(page.get_by_role('status')).to_have_text('')
            self.assertEqual(context.cookies(), [])
            self.assertEqual(context.storage_state()['origins'], [])
            self.assertEqual(errors, [])
            print(f'{LOCALES[target]} {width}px: native free Discovery GET-only keyboard roundtrip, blank source controls and score')
        finally:
            context.close()


if __name__ == '__main__':
    unittest.main(verbosity=2)
