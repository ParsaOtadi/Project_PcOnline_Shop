<div dir="rtl">

# پی‌سی آنلاین | PC Online

پی‌سی آنلاین یک پلتفرم فارسی برای ثبت، جست‌وجو و مشاهده آگهی‌های خرید و فروش قطعات کامپیوتر، لپ‌تاپ و لوازم جانبی است. این پروژه با Django توسعه داده شده و از رابط کاربری راست‌چین، تم روشن و تاریک و ورود با شماره موبایل و رمز یک‌بارمصرف (OTP) پشتیبانی می‌کند.

## امکانات پروژه

- ثبت آگهی همراه با تصاویر، مشخصات فنی، برند، قیمت و موقعیت جغرافیایی
- جست‌وجو، فیلتر و مرتب‌سازی آگهی‌ها بر اساس معیارهای مختلف
- نمایش جزئیات آگهی و گالری تصاویر
- مدیریت آگهی‌های شخصی، ویرایش و حذف آن‌ها
- ذخیره آگهی‌ها در علاقه‌مندی‌ها و گزارش آگهی‌های نامناسب
- ورود و ثبت‌نام با شماره موبایل و کد یک‌بارمصرف
- بررسی و تأیید آگهی‌ها و مدیریت گزارش‌ها از طریق پنل مدیریت Django
- نمایش قیمت به تومان، تاریخ شمسی و رابط کاربری فارسی

## فناوری‌های استفاده‌شده

| بخش | فناوری |
| --- | --- |
| بک‌اند | Python، Django 5.2 |
| پایگاه داده | SQLite |
| فرانت‌اند | Django Templates، Tailwind CSS 4، JavaScript |
| رابط کاربری | Vazirmatn، Lucide، Toastify |
| پردازش تصاویر و تاریخ | Pillow، jdatetime |
| تنظیمات محیطی | django-environ |

## نصب و راه‌اندازی

### پیش‌نیازها

- Python 3.10 یا جدیدتر
- Node.js و npm
- Git (برای دریافت مخزن)

دستورات زیر برای Windows PowerShell نوشته شده‌اند و باید از ریشه پروژه اجرا شوند.

### ۱. دریافت پروژه

</div>

```powershell
git clone https://github.com/ParsaOtadi/Project_PcOnline_Shop.git
cd Project_PcOnline_Shop
```

<div dir="rtl">

### ۲. نصب وابستگی‌های پایتون

</div>

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

<div dir="rtl">

### ۳. نصب و ساخت فایل‌های فرانت‌اند

</div>

```powershell
npm.cmd ci
npm.cmd run build
```

<div dir="rtl">

### ۴. تنظیم متغیرهای محیطی

فایل نمونه `.env.example` را به `.env` کپی کنید و یک کلید امنیتی تصادفی برای Django بسازید.

</div>

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
.venv\Scripts\python.exe -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

<div dir="rtl">

خروجی دستور دوم را به‌عنوان مقدار `SECRET_KEY` در فایل `.env` قرار دهید. برای اجرای محلی، مقدار `DEBUG=True` و تنظیمات پیش‌فرض OTP مناسب هستند. فایل `.env` و پایگاه داده محلی در Git نادیده گرفته می‌شوند.

### ۵. آماده‌سازی پایگاه داده و اجرای پروژه

</div>

```powershell
.venv\Scripts\python.exe manage.py migrate
.venv\Scripts\python.exe scripts\serve.py
```

<div dir="rtl">

این دستور ابتدا آزاد بودن پورت ۸۰۰۰ را بررسی می‌کند. همین ترمینال، سایت و چت زنده را با Daphne اجرا می‌کند و کد ورود محلی را نمایش می‌دهد. لایهٔ پیام‌رسانی در حافظه برای اجرای تک‌پردازشی تنظیم شده است.

پس از اجرای سرور، [صفحه اصلی پی‌سی آنلاین](http://127.0.0.1:8000/) را در مرورگر باز کنید.

برای ورود به پنل مدیریت می‌توانید در یک ترمینال جداگانه کاربر مدیر بسازید.

</div>

```powershell
.venv\Scripts\python.exe manage.py createsuperuser
```

<div dir="rtl">

## استفاده از فیکسچر (Fixture)

فیکسچر یک فایل JSON حاوی داده‌های آماده برای پر کردن پایگاه داده Django است. با فیکسچر پروژه می‌توانید بدون ثبت دستی آگهی‌ها، امکانات سایت را با داده‌های نمونه بررسی کنید.

فایل [sample_ads.json](core/fixtures/sample_ads.json) شامل موارد زیر است.

- ۲۰ آگهی نمونه تأییدشده از دسته‌بندی‌های مختلف
- ۴۰ رکورد تصویر (دو تصویر برای هر آگهی)
- ۶۰ مشخصه فنی (سه مشخصه برای هر آگهی)

برای بارگذاری داده‌های نمونه، پس از اجرای `migrate` دستور زیر را اجرا کنید.

</div>

```powershell
.venv\Scripts\python.exe manage.py loaddata sample_ads
```

<div dir="rtl">

در صورت موفقیت، Django پیام `Installed 120 object(s) from 1 fixture(s)` را نمایش می‌دهد. اکنون می‌توانید آگهی‌های نمونه را در [صفحه آگهی‌ها](http://127.0.0.1:8000/ads/) مشاهده کنید.

تصاویر آزمایشی در پوشه `media/ads/demo/` قرار دارند و فیکسچر مسیر آن‌ها را در پایگاه داده ثبت می‌کند. منبع و اعتبار تصاویر در گالری نمایش داده می‌شود.

بارگذاری فیکسچر اختیاری است و یک‌بار برای شروع کافی است. شناسه رکوردهای نمونه ثابت هستند و اجرای دوباره دستور می‌تواند رکوردهای دارای همان شناسه را با مقادیر فیکسچر به‌روزرسانی کند. به همین دلیل بهتر است داده‌های نمونه را در پایگاه داده مخصوص توسعه یا آزمایش بارگذاری کنید.

## صفحات اصلی

| صفحه | مسیر |
| --- | --- |
| صفحه اصلی | `/` |
| جست‌وجو و فهرست آگهی‌ها | `/ads/` |
| جزئیات آگهی | `/ads/<id>/` |
| ثبت آگهی | `/ads/create/` |
| آگهی‌های من | `/my-ads/` |
| علاقه‌مندی‌ها | `/favorites/` |
| ورود و ثبت‌نام | `/account/login/` |
| پنل مدیریت | `/admin/` |

## ورود با رمز یک‌بارمصرف

در محیط توسعه، پس از وارد کردن شماره موبایل در صفحه ورود، کد OTP در ترمینال اجرای سرور Django نمایش داده می‌شود. کد را در فرم ورود وارد کنید و مراحل ورود یا ثبت‌نام را تکمیل کنید.

تنظیمات مدت اعتبار کد، تعداد تلاش‌ها و محدودیت ارسال در `.env.example` قرار دارند. در محیط عملیاتی باید `OTP_SENDER` به سرویس ارسال پیامک واقعی متصل شود.

ثبت درخواست و محدودیت‌های شماره و IP در تراکنشی کوتاه، پیش از ارسال پیامک قطعی می‌شوند؛ خطای ارسال یا timeout این رکورد را حذف نمی‌کند. وضعیت هر درخواست در `OTPRequest.delivery_status` با مقادیر `pending`، `sent`، `failed` و `timed_out` ثبت می‌شود. وضعیت رکوردهای قدیمی `unknown` است. در خطای ارسال، کد مربوط به همان درخواست باطل می‌شود و تلاش مجدد همچنان مشمول محدودیت‌هاست. `sent` به معنی پذیرش توسط سرویس است و تحویل به گوشی را تضمین نمی‌کند. توقف ناگهانی پردازش می‌تواند رکورد را در وضعیت `pending` باقی بگذارد؛ ارسال مجدد خودکار انجام نمی‌شود.

قرارداد فرستنده `sender(phone, code, *, timeout)` است. مقدار `OTP_SMS_TIMEOUT_SECONDS` به‌صورت پیش‌فرض ۵ ثانیه است و فرستندهٔ سفارشی باید آن را به کلاینت شبکهٔ خود منتقل کند. تابع `request_code` باید بیرون از تراکنش فراخوانی شود؛ تراکنش `durable` از اجرای آن داخل تراکنش دیگری جلوگیری می‌کند.

فرستندهٔ اختیاری `accounts.delivery.http_sender` برای درگاهی با قرارداد HTTP مشخص در دسترس است: آدرس HTTPS در `OTP_SMS_URL`، بدنهٔ JSON شامل `phone` و `code` و کلید اختیاری Bearer در `OTP_SMS_API_KEY`. پاسخ موفق HTTP به معنی پذیرش درخواست است. فقط اگر درگاه شما همین قرارداد را پشتیبانی می‌کند، `OTP_SENDER` را روی این تابع تنظیم کنید؛ سایر درگاه‌ها به آداپتور متناسب با مستندات خود نیاز دارند. timeout روی اتصال و عملیات مسدودکنندهٔ شبکه اعمال می‌شود و مهلت قطعی کل اجرای تابع نیست.

SQLite برای عملیات OTP از تراکنش `IMMEDIATE` استفاده می‌کند. محدودیت درخواست بر اساس IP نیز از `REMOTE_ADDR` استفاده می‌کند و در استقرار پشت پراکسی باید دریافت IP واقعی مطابق معماری استقرار تنظیم شود.

## توسعه رابط کاربری

پالت سرمه‌ای و فیروزه‌ای پروژه در توکن‌های `brand` فایل `static/css/input.css` تعریف شده است. برای توسعه صفحات از فونت وزیرمتن، آیکون‌های Lucide و تم روشن و تاریک استفاده می‌شود.

برای بازسازی خودکار CSS هنگام ویرایش فایل‌ها، دستور زیر را در ترمینال دیگری اجرا کنید.

</div>

```powershell
npm.cmd run watch
```

<div dir="rtl">

پیام‌های Django Messages در قالب پایه توسط Toastify نمایش داده می‌شوند. برای نمایش اعلان در جاوااسکریپت نیز می‌توان از تابع `notify` با انواع `success`، `error`، `warning` و `info` استفاده کرد.

</div>

```javascript
notify('پیام', 'success', { duration: 3000, position: 'right' });
```

<div dir="rtl">

## ساختار پروژه

</div>

```text
Project_PcOnline_Shop/
├── accounts/           # Users, authentication, OTP
├── config/             # Django settings and URLs
├── core/               # Advertisements, favorites, reports
│   └── fixtures/       # Sample advertisements
├── media/              # Advertisement images
├── static/             # CSS, JavaScript and built assets
├── templates/          # Page templates and shared components
├── scripts/            # Asset build and UI tests
├── .env.example        # Environment configuration template
├── manage.py           # Django management commands
├── package.json        # Frontend dependencies and scripts
└── requirements.txt   # Python dependencies
```

<div dir="rtl">

## اجرای تست‌ها

برای بررسی تنظیمات Django و اجرای تست‌های بک‌اند و جاوااسکریپت از دستورات زیر استفاده کنید.

</div>

```powershell
.venv\Scripts\python.exe manage.py check
.venv\Scripts\python.exe manage.py test
node --test scripts/toast.test.cjs scripts/otp.test.cjs
```

<div dir="rtl">

برای تست مرورگر، پس از ساخت فایل‌های فرانت‌اند و بارگذاری فیکسچر، با وجود Google Chrome می‌توانید Playwright را نصب و تست مرورگر را اجرا کنید.

</div>

```powershell
.venv\Scripts\python.exe -m pip install playwright
.venv\Scripts\python.exe scripts/browser_smoke.py
```
