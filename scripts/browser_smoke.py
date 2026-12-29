"""Exercise the local development UI using Playwright and installed Chrome."""

import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def browser_smoke(origin):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome', headless=True)
        page = browser.new_page(viewport={'width': 1440, 'height': 900})
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.goto(origin)
        card = page.locator('.category-card').first
        for theme in ('dark', 'light'):
            page.evaluate('(theme) => document.documentElement.dataset.theme = theme', theme)
            card.hover()
            page.wait_for_timeout(400)
            icon = card.locator('.category-icon')
            stroke = icon.locator('svg').evaluate('(el) => getComputedStyle(el).stroke')
            background = icon.evaluate('(el) => getComputedStyle(el).backgroundColor')
            assert stroke == 'rgb(9, 14, 24)' and background == 'rgb(50, 229, 212)', (stroke, background)
            print(f'Hover contrast in {theme}: {stroke} on {background}')

        page.locator('a[href="/ads/"]').last.click()
        expect(page).to_have_url(origin + '/ads/')
        expect(page.locator('.ad-card')).to_have_count(12)
        expect(page.locator('.listing-controls details[open]')).to_have_count(0)
        page.locator('.listing-controls summary').nth(0).click()
        page.locator('#id_category').select_option('gpu')
        page.locator('.listing-controls summary').nth(2).click()
        page.locator('#id_sort').select_option('cheap')
        page.locator('button[type="submit"]').filter(has_text='اعمال فیلترها').click()
        expect(page.locator('.ad-card')).to_have_count(2)
        assert page.locator('.ad-card a').first.get_attribute('href') == '/ads/12/'
        page.locator('.ad-card a').first.click()
        expect(page).to_have_url(origin + '/ads/12/')

        thumbnails = page.locator('[data-gallery-thumb]')
        expect(thumbnails).to_have_count(2)
        main_image = page.locator('[data-gallery-main]')
        first = main_image.get_attribute('src')
        thumbnails.nth(1).click()
        assert main_image.get_attribute('src') != first
        expect(thumbnails.nth(1)).to_have_attribute('aria-pressed', 'true')
        page.wait_for_function('document.querySelector("[data-gallery-main]").naturalWidth > 0')
        page.locator('[data-gallery-open]').first.click()
        expect(page.locator('[data-gallery-dialog]')).to_be_visible()
        page.locator('[data-gallery-dialog] [data-gallery-next]').click()
        expect(thumbnails.first).to_have_attribute('aria-pressed', 'true')
        page.keyboard.press('Escape')
        expect(page.locator('[data-gallery-dialog]')).not_to_be_visible()

        page.locator('form[action$="/favorite/"] button').click()
        expect(page.locator('input[name="action"]')).to_have_value('remove')
        page.goto(origin + '/favorites/')
        expect(page.locator('.ad-card')).to_have_count(1)
        page.locator('form[action$="/favorite/"] button').click()
        expect(page.locator('.ad-card')).to_have_count(0)
        page.set_viewport_size({'width': 360, 'height': 800})
        for path in ('/', '/ads/', '/ads/1/', '/favorites/'):
            page.goto(origin + path)
            dimensions = page.evaluate('({width: document.documentElement.clientWidth, scroll: document.documentElement.scrollWidth})')
            assert dimensions['scroll'] <= dimensions['width'] + 1, (path, dimensions)
            print(f'Mobile layout {path}: {dimensions}')
        assert not errors, errors
        browser.close()
        print('Browser smoke tests passed.')


if __name__ == '__main__':
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0))
        port = listener.getsockname()[1]
    origin = f'http://127.0.0.1:{port}'
    root = Path(__file__).resolve().parents[1]
    server = subprocess.Popen([sys.executable, 'manage.py', 'runserver', f'127.0.0.1:{port}', '--noreload'],
                              cwd=root, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(40):
            try:
                urllib.request.urlopen(origin, timeout=1).close()
                break
            except OSError:
                if server.poll() is not None:
                    raise RuntimeError('Development server could not start.')
                time.sleep(0.25)
        else:
            raise RuntimeError('Development server did not respond.')
        browser_smoke(origin)
    finally:
        server.terminate()
        server.wait(timeout=10)
