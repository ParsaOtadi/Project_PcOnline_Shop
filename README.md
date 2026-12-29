# پی‌سی آنلاین

زیرساخت بازار تخصصی قطعات کامپیوتر با Django 5.2، SQLite، Tailwind CSS 4، Toastify، Lucide و فونت محلی وزیرمتن.

## زبان طراحی

برای توسعه رابط کاربری، پالت فعلی سرمه‌ای و فیروزه‌ای (توکن‌های `brand` در `static/css/input.css`)، فونت وزیرمتن، آیکون‌های Lucide و پشتیبانی از تم روشن و تاریک مبنا هستند.

## اجرا در PowerShell

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd ci
npm.cmd run build
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
.venv\Scripts\python.exe -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

اگر فایل `.env` وجود دارد، از همان فایل استفاده کنید. در نصب تازه مقدار `SECRET_KEY` را با کلید تصادفی خروجی دستور بالا جایگزین کنید. سپس دستورات زیر را اجرا کنید.

```powershell
.venv\Scripts\python.exe manage.py migrate
.venv\Scripts\python.exe manage.py loaddata sample_ads
.venv\Scripts\python.exe manage.py createsuperuser
.venv\Scripts\python.exe manage.py runserver
```

صفحه اصلی `http://127.0.0.1:8000/`، ورود `/account/login/` و پنل مدیریت `/admin/` هستند. فرمان اختیاری `loaddata sample_ads` بیست آگهی نمونه برای محیط توسعه وارد می‌کند. OTP در ترمینال اجرای سرور با DEBUG=True نمایش داده می‌شود. در محیط غیرتوسعه باید مسیر `OTP_SENDER` به سرویس ارسال واقعی تغییر کند. برای تغییرات رابط کاربری می‌توان در ترمینال دیگری `npm.cmd run watch` اجرا کرد.

صفحه جست‌وجو و فیلتر آگهی‌ها در `/ads/`، جزئیات هر آگهی در `/ads/<id>/` و علاقه‌مندی‌ها در `/favorites/` قرار دارند. تصاویر و مشخصات فنی هر آگهی در پنل مدیریت قابل افزودن و ویرایش هستند. فیکسچر شامل دو تصویر تکراری آزمایشی برای هر آگهی است که در `media/ads/demo/` ذخیره شده‌اند و منبع و اعتبار آن‌ها در گالری درج می‌شود. تصاویر آپلودی در محیط توسعه از مسیر `/media/` ارائه می‌شوند.

## ساختار

- `config/` تنظیمات محیطی، URL اصلی و نقاط ورودی Django
- `accounts/` مدل کاربر و OTP، اعتبارسنجی، فرم، سرویس ارسال و اعتبارسنجی کد، ویو، مدیریت و تست
- `core/` صفحه عمومی اصلی
- `templates/` قالب پایه، اجزای مشترک و صفحات دو اپلیکیشن
- `static/css/` ورودی Tailwind و سبک‌های مشترک
- `static/js/` تم، شمارش معکوس، آیکون‌ها و اعلان‌ها
- `static/dist/` خروجی محلی ساخت و کتابخانه‌ها و فونت‌های npm
- `scripts/` کپی فایل‌های محلی و تست اعلان

## تست و اعلان

```powershell
.venv\Scripts\python.exe manage.py check
.venv\Scripts\python.exe manage.py test
node --test scripts/toast.test.cjs
```

برای تست مرورگر در محیط توسعه با Chrome نصب‌شده و فیکسچر بارگذاری‌شده می‌توان Playwright را نصب و تست را اجرا کرد.

```powershell
.venv\Scripts\python.exe -m pip install playwright
.venv\Scripts\python.exe scripts/browser_smoke.py
```

پیام‌های Django Messages در قالب پایه به Toastify تبدیل می‌شوند. در جاوااسکریپت می‌توان از `notify('پیام', 'success', { duration: 3000, position: 'right' })` استفاده کرد. انواع `success`، `error`، `warning` و `info` پشتیبانی می‌شوند.

تنظیمات OTP در `.env.example` قرار دارند. SQLite تراکنش‌ها را با `IMMEDIATE` آغاز می‌کند تا بررسی و تغییر وضعیت OTP همزمان انجام نشود. محدودیت IP بر اساس `REMOTE_ADDR` اعمال می‌شود. در صورت استقرار پشت پراکسی باید دریافت IP واقعی با توجه به معماری استقرار پیاده شود. فایل `.env` و پایگاه داده محلی در Git نادیده گرفته می‌شوند.
