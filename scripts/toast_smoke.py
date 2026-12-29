"""Check notification layout and lifecycle in real Chrome without a server."""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]

with sync_playwright() as playwright:
    browser = playwright.chromium.launch(channel='chrome', headless=True)
    page = browser.new_page(viewport={'width': 1440, 'height': 900})
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.set_content('<html lang="fa" dir="rtl" data-theme="dark"><body></body></html>')
    page.add_style_tag(path=str(ROOT / 'static/dist/toastify.css'))
    page.add_style_tag(path=str(ROOT / 'static/dist/app.css'))
    page.add_script_tag(path=str(ROOT / 'static/dist/toastify.js'))
    page.add_script_tag(path=str(ROOT / 'static/js/toast.js'))
    for theme in ('dark', 'light'):
        page.evaluate('theme => document.documentElement.dataset.theme = theme', theme)
        page.evaluate('''() => {
          notify('اطلاعات شما با موفقیت ذخیره شد.', 'success', {duration: -1});
          notify('ذخیره اطلاعات انجام نشد. دوباره تلاش کنید.', 'error', {duration: -1});
          notify('لطفاً شماره تماس خود را بررسی کنید.', 'warning', {duration: -1});
          notify('نسخه جدید سایت در دسترس است.', 'info', {duration: -1});
        }''')
        page.wait_for_timeout(450)
        for width in (1440, 360, 320):
            page.set_viewport_size({'width': width, 'height': 900})
            page.wait_for_timeout(500)
            boxes = page.locator('.toastify').evaluate_all('''els => els.map(el => {
              const box = el.getBoundingClientRect();
              return {left: box.left, right: box.right, top: box.top, bottom: box.bottom, direction: getComputedStyle(el).direction};
            })''')
            assert all(box['left'] >= 0 and box['right'] <= width and box['direction'] == 'rtl' for box in boxes), boxes
            ordered = sorted(boxes, key=lambda box: box['top'])
            assert all(a['bottom'] < b['top'] for a, b in zip(ordered, ordered[1:])), boxes
        for close in page.locator('.toast-close').all():
            close.click()
        expect(page.locator('.toastify')).to_have_count(0)

    page.evaluate("window.testToast = notify('<img src=x onerror=alert(1)>', 'success', {duration: 1600})")
    toast = page.locator('.toastify')
    expect(toast.locator('.toast-message')).to_have_text('<img src=x onerror=alert(1)>')
    expect(toast.locator('img')).to_have_count(0)
    page.wait_for_timeout(350)
    toast.hover()
    progress = toast.locator('.toast-progress').evaluate("el => getComputedStyle(el, '::after').transform")
    page.wait_for_timeout(1800)
    expect(toast).to_be_visible()
    assert progress == toast.locator('.toast-progress').evaluate("el => getComputedStyle(el, '::after').transform")
    toast.locator('.toast-close').focus()
    page.mouse.move(0, 0)
    page.wait_for_timeout(1700)
    expect(toast).to_be_visible()
    page.evaluate('document.activeElement.blur()')
    expect(toast).to_have_count(0, timeout=2500)

    page.emulate_media(reduced_motion='reduce')
    page.evaluate("notify('این یک پیام طولانی برای بررسی خوانایی و شکستن متن در صفحه کوچک است. '.repeat(3), 'info', {duration: 500})")
    assert page.locator('.toastify').evaluate('el => getComputedStyle(el).animationName') == 'none'
    expect(page.locator('.toastify')).to_have_count(0, timeout=1500)
    assert not errors, errors
    browser.close()
    print('Toast browser checks passed: themes, mobile layout, stacking, safe text, hover/focus timing, reduced motion.')
