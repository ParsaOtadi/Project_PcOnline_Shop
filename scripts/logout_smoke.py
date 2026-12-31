"""Verify logout confirmation against rendered Django templates in Chrome."""
import os
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django
django.setup()
from django.template.loader import render_to_string
from playwright.sync_api import sync_playwright, expect

context = {'user': SimpleNamespace(is_authenticated=True, get_full_name='TEST_USER_NAME', phone='TEST_PHONE'), 'csrf_token': 'test-csrf-token'}
header = render_to_string('includes/header.html', context)
modal = render_to_string('includes/logout_dialog.html', context)
assert 'TEST_USER_NAME' not in header and 'TEST_PHONE' not in header

with sync_playwright() as playwright:
    browser = playwright.chromium.launch(channel='chrome', headless=True)
    page = browser.new_page(viewport={'width': 1280, 'height': 850})
    errors, requests = [], []
    page.on('pageerror', lambda error: errors.append(str(error)))
    def respond(route):
        if route.request.method == 'POST':
            requests.append(route.request)
            route.fulfill(content_type='application/json', body='{"redirect":"/"}')
        else:
            route.fulfill(content_type='text/html', body='<html></html>')
    page.route('http://pc-shop.test/**', respond)
    page.goto('http://pc-shop.test/')
    page.set_content(f'<html dir="rtl" data-theme="dark"><body>{header}{modal}</body></html>')
    page.add_style_tag(path=str(ROOT / 'static/dist/app.css'))
    page.add_script_tag(path=str(ROOT / 'static/dist/lucide.js'))
    page.add_script_tag(path=str(ROOT / 'static/js/app.js'))
    page.add_script_tag(path=str(ROOT / 'static/js/logout.js'))
    trigger = page.locator('nav [data-logout-form] button')
    dialog = page.locator('[data-logout-dialog]')
    expect(trigger).to_have_text('')
    expect(trigger.locator('svg')).to_have_count(1)
    expect(trigger).to_have_accessible_name('خروج از حساب کاربری')
    for theme in ('dark', 'light'):
        page.evaluate('theme => document.documentElement.dataset.theme = theme', theme)
        for width in (1280, 360, 320):
            page.set_viewport_size({'width': width, 'height': 850})
            if width < 1024:
                page.locator('[data-menu-toggle]').click()
                page.locator('[data-mobile-menu] [data-logout-form] button').click()
            else:
                trigger.click()
            expect(dialog).to_be_visible()
            expect(dialog.locator('[autofocus]')).to_be_focused()
            box = dialog.bounding_box()
            assert box['x'] >= 0 and box['x'] + box['width'] <= width, box
            dialog.locator('[autofocus]').click()
            expect(dialog).not_to_be_visible()
            if width >= 1024:
                expect(trigger).to_be_focused()
    page.set_viewport_size({'width': 1280, 'height': 850})
    trigger.press('Enter')
    expect(dialog).to_be_visible()
    page.keyboard.press('Escape')
    expect(dialog).not_to_be_visible()
    assert not requests
    page.evaluate('''() => {
      const link = document.createElement('a'); link.href = '/account/logout/';
      link.textContent = 'Other logout'; link.id = 'other-logout'; document.body.append(link);
    }''')
    page.locator('#other-logout').click()
    expect(dialog).to_be_visible()
    dialog.locator('[data-logout-cancel]').first.click()
    # Submitting a second form also uses the shared confirmation dialog.
    page.evaluate('''() => {
      const form = document.querySelector('[data-logout-form]').cloneNode(true);
      form.removeAttribute('data-logout-form'); form.id = 'second-logout'; document.body.append(form);
      form.requestSubmit();
    }''')
    expect(dialog).to_be_visible()
    assert not requests
    dialog.locator('[data-logout-confirm]').click()
    expect(page.locator('[data-logout-dialog]')).to_have_count(0)
    expect(page).to_have_url('http://pc-shop.test/')
    assert len(requests) == 1
    assert requests[0].method == 'POST'
    assert 'name="csrfmiddlewaretoken"' in requests[0].post_data
    assert 'test-csrf-token' in requests[0].post_data
    assert requests[0].headers['x-logout-ajax'] == '1'
    assert not errors, errors
    browser.close()
    print('Logout checks passed: icon only, themes, mobile, cancel, Escape, keyboard, links, forms and confirmed CSRF POST.')
