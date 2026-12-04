# NEXUS VPN ORCHESTRATOR

**A safety-first personal VPN/proxy host manager with capability-aware deployment, service lifecycle, device profiles, backup/restore and connectivity verification.**

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/Platform-Linux-555?logo=linux)
![Engine](https://img.shields.io/badge/Engine-Xray--core-247BA0)
![Transport](https://img.shields.io/badge/Transport-VLESS%20%2B%20WebSocket%20%2B%20HTTPS-success)
![CI](https://github.com/AMIRTHRI/nexus-vpn-orchestrator/actions/workflows/tests.yml/badge.svg)

**PROGRAMMER : AMIR TAHERI**  
GitHub: [@AMIRTHRI](https://github.com/AMIRTHRI)

---

## فارسی

NEXUS یک ابزار مدیریت VPN شخصی است که ابتدا محیط سرور را بررسی می‌کند، سپس در صورت سازگاری، سرویس Xray را با پروتکل VLESS و انتقال WebSocket نصب و مدیریت می‌کند. برای InstaBox مسیر HTTPS/WebSocket را در نظر گرفته؛ چون Public Port آن سرویس وب را منتشر می‌کند و WebSocket را عبور می‌دهد، اما پشتیبانی عمومی UDP در مستندات آن تضمین نشده است.

### قابلیت‌های نسخه 1.0.0

- رابط تعاملی ترمینال با بنر اختصاصی و نام توسعه‌دهنده
- تشخیص سیستم‌عامل، کرنل، معماری، Container، CPU، RAM و Disk
- بررسی TUN، قابلیت‌های Linux و وضعیت سوکت‌های TCP/UDP محلی
- ماتریس سازگاری پروتکل‌ها با تصمیم محافظه‌کارانه درباره UDP
- دریافت آخرین نسخه Stable از Xray از GitHub رسمی و بررسی SHA256 فایل انتشار
- نصب سرویس systemd با کاربر غیرممتاز و تنظیمات سخت‌سازی‌شده
- نصب VLESS + WebSocket روی پورت محلی و تولید لینک شخصی برای گوشی
- ساخت QR در صورت نصب بودن qrencode یا بسته اختیاری qrcode
- افزودن و لغو پروفایل دستگاه‌های شخصی
- مشاهده وضعیت سرویس و تست WebSocket محلی/عمومی
- تست واقعی کلاینت Xray از طریق مسیر عمومی و بررسی عبور ترافیک
- پشتیبان‌گیری، بازگردانی با بررسی SHA256، به‌روزرسانی و حذف کنترل‌شده
- تأیید دستی صریح قبل از عملیات تغییردهنده
- تست‌های خودکار و CI برای Python 3.10 تا 3.13

## نصب و اجرا

نیازمندی: Linux، Python 3.10 یا جدیدتر. نصب سرویس نیازمند Root و systemd است.

    git clone https://github.com/AMIRTHRI/nexus-vpn-orchestrator.git
    cd nexus-vpn-orchestrator
    python3 nexus.py

بررسی وضعیت ماشین:

    sudo python3 nexus.py report

ماتریس مخصوص InstaBox:

    sudo python3 nexus.py matrix --platform instabox

نمایش نقشه نصب بدون هیچ تغییری:

    sudo python3 nexus.py dry-run --platform instabox --publish --port 18080

### نصب روی همان ماشین InstaBox

ابتدا داخل همان ماشین InstaBox، مخزن را دریافت کن و مطمئن شو ابزار رسمی انتشار پورت instabox-port در دسترس است. سپس:

    sudo python3 nexus.py install --platform instabox --publish --port 18080 --label amir-phone

برنامه قبل از تغییر سیستم، طرح نصب را نمایش می‌دهد و برای ادامه عبارت دقیق زیر را می‌خواهد:

    INSTALL NEXUS PERSONAL VPN

این عملیات:
1. نسخه Stable رسمی Xray را از GitHub دریافت می‌کند.
2. فایل .dgst رسمی را می‌خواند و SHA256 آرشیو را بررسی می‌کند.
3. فایل‌ها و تنظیمات را در /data/nexus ذخیره می‌کند.
4. یک کاربر سیستمی غیرممتاز و سرویس systemd می‌سازد.
5. VLESS/WebSocket را روی پورت محلی انتخاب‌شده اجرا می‌کند.
6. با دستور رسمی instabox-port publish پورت HTTP/WebSocket عمومی ایجاد می‌کند.
7. لینک VLESS و QR اختیاری دستگاه را می‌سازد.

اگر پورت را قبلاً منتشر کرده‌ای، به‌جای --publish از hostname همان آدرس HTTPS استفاده کن:

    sudo python3 nexus.py install --platform instabox --host 18080-YOURMACHINE.instabox.tech --port 18080 --label amir-phone

پسوند دامنه و hostname را از خروجی واقعی InstaBox کپی کن؛ نمونه بالا فقط قالب را نشان می‌دهد.

## مدیریت سرویس و دستگاه‌ها

    sudo python3 nexus.py status
    sudo python3 nexus.py logs --lines 100
    sudo python3 nexus.py verify
    sudo python3 nexus.py verify --full
    sudo python3 nexus.py list-clients
    sudo python3 nexus.py add-client --label amir-tablet
    sudo python3 nexus.py remove-client --label amir-tablet
    sudo python3 nexus.py backup
    sudo python3 nexus.py update
    sudo python3 nexus.py tune --platform instabox

پروفایل هر دستگاه در مسیر زیر با دسترسی محدود ذخیره می‌شود:

    /data/nexus/clients/

### انتقال کانفیگ به گوشی

از ترمینال کامپیوتر خودت که با CLI رسمی InstaBox وارد حساب شده‌ای، فایل را از ماشین دریافت کن. به‌جای MACHINE نام ماشین خودت را قرار بده:

    instabox cp MACHINE:/data/nexus/clients/amir-phone.png .
    instabox cp MACHINE:/data/nexus/clients/amir-phone.txt .

فایل PNG را باز کن و QR را در برنامه کلاینت اندروید اسکن کن؛ یا فایل TXT را باز کن و لینک VLESS را در کلاینتی که از VLESS + WebSocket + TLS پشتیبانی می‌کند وارد کن. اگر QR تولید نشده، نسخه TXT همچنان در دسترس است.

لینک VLESS را فقط در برنامه کلاینت دستگاه شخصی خودت وارد کن. UUID هر دستگاه نقش اعتبارنامه آن را دارد؛ آن را در issue عمومی، گروه یا مخزن منتشر نکن.

### TCP tuning (optional)

NEXUS می‌تواند پشتیبانی کرنل از BBR را بررسی کند. روی یک Linux VPS معمولی که مدیریت تنظیمات کرنل آن در اختیار توست، پروفایل اختیاری BBR + fq پس از تأیید صریح اعمال می‌شود و مقدارهای قبلی برای بازگردانی ذخیره می‌شوند:

    sudo python3 nexus.py tune --platform linux
    sudo python3 nexus.py tune --apply --platform linux
    sudo python3 nexus.py tune --revert --platform linux

**روی InstaBox این پروفایل را اعمال نکن.** فقط دستور بررسی را با --platform instabox اجرا کن. BBR یک انتخاب برای کنترل ازدحام TCP است، نه تضمین افزایش سرعت؛ محدودیت پهنای‌باند، خروجی شبکه یا زمان اجرای پلن را دور نمی‌زند. قبل و بعد از هر تغییر، latency و throughput را اندازه بگیر.

### بازیابی و حذف

برای بازگردانی، مسیر یک پوشه پشتیبان را از خروجی دستور backup بردار:

    sudo python3 nexus.py restore --backup /data/nexus/backups/backup-YYYYMMDDTHHMMSSZ-XXXXXX

حذف سرویس و نگهداری پیکربندی/پشتیبان:

    sudo python3 nexus.py uninstall

حذف کامل داده‌ها پس از ساخت یک نسخه پشتیبان خارج از پوشه اصلی:

    sudo python3 nexus.py uninstall --purge-data

حذف کامل پورت منتشرشده از داشبورد یا CLI مدیریتی InstaBox انجام می‌شود. دستور زیر فقط راهنمای حذف را نمایش می‌دهد؛ ابزار داخل ماشین به‌تنهایی مجوز حذف پورت از حساب را تضمین نمی‌کند:

    sudo python3 nexus.py uninstall --unpublish

### QR اختیاری

بدون وابستگی اضافه، NEXUS لینک متنی را تولید می‌کند. برای تولید QR می‌توانی یکی از این دو را نصب کنی:

    sudo apt-get update && sudo apt-get install -y qrencode

یا:

    python3 -m pip install 'qrcode[pil]'

---

## English

NEXUS inspects the actual host before recommending a VPN/proxy deployment path. It detects OS and architecture details, container hints, resources, TUN availability, effective Linux capabilities, local socket tables and available firewall tooling.

### Features in v1.0.0

- Interactive terminal UI with branded banner
- OS, kernel, architecture, init and container detection
- CPU, RAM, disk, Docker and TUN inspection
- Conservative protocol compatibility matrix
- Latest stable Xray release discovery from the official GitHub API
- Official SHA256 digest verification before binary installation
- Hardened systemd unit running under a dedicated unprivileged account
- VLESS/WebSocket service and per-device URI generation
- Optional QR output
- Device add/revoke operations
- Local/public WebSocket checks and full Xray client traffic test
- Backup, integrity-checked restore, update and uninstall
- Explicit confirmation before host mutations
- Unit tests and GitHub Actions for Python 3.10–3.13

## InstaBox-specific behavior

- Public ports are HTTP(S) endpoints for services inside the machine.
- WebSocket upgrades are supported by the InstaBox port proxy.
- The public endpoint is reachable by anyone with its URL; NEXUS therefore relies on VLESS UUID authentication. The URI itself is a secret.
- Web ports use local ports 1024–65535.
- Raw TCP is a separate preview feature; it is not UDP forwarding and does not make WireGuard available.
- The machine must be running. Paid plans can configure idle auto-suspend; see current plan limits.
- NEXUS does not attempt to bypass platform restrictions or maintain a machine with artificial activity.

## Important usage and security restrictions

**Personal use only.** Current InstaBox Terms allow VPN/proxy traffic for the customer's own traffic on paid plans, subject to the agreement. The free plan does not allow a VPN/proxy relay carrying general Internet traffic. Open proxies, public VPN exits and forwarding third-party traffic are prohibited. Use profiles only on devices you own and for your own traffic. Verify your current plan and the latest Terms before installation.

## Honest verification model

1. **Service active** — systemd is running the process.
2. **Local WebSocket** — the local listener returns HTTP 101.
3. **Public WebSocket** — the HTTPS endpoint returns HTTP 101.
4. **Full client traffic** — a temporary Xray client completes VLESS over the public endpoint and sends an HTTPS request.
5. **Phone test** — still needs to be tested from the actual Android device.

A local UDP bind or an active process is never reported as public WireGuard connectivity.

## Data and secrets

- Server state and configuration: /data/nexus/conf
- Xray binary: /data/nexus/bin/xray
- Backups: /data/nexus/backups
- Per-device connection profiles: /data/nexus/clients
- The URI/UUID is sensitive. Profile files are created with mode 0600.
- NEXUS does not create an admin web panel or expose an unauthenticated SOCKS/HTTP proxy.

## Project structure

    .
    ├── nexus.py
    ├── tests/
    │   ├── test_nexus.py\n│   └── test_adapters.py
    ├── docs/
    │   ├── ARCHITECTURE.md
    │   ├── INSTABox-NOTES.md
    │   ├── RESEARCH-DECISION.md
    │   └── DEPLOYMENT-INSTABOX.md
    ├── .github/workflows/tests.yml
    ├── SECURITY.md
    ├── pyproject.toml
    └── CHANGELOG.md

## Upstream references

- [InstaBox Public and Private Ports](https://instabox.sh/docs/access/ports)
- [InstaBox Terms](https://instabox.sh/terms)
- [InstaBox machine storage](https://instabox.sh/docs/machines/storage)
- [Xray-core releases](https://github.com/XTLS/Xray-core/releases)
- [Xray official install and digest verification](https://xtls.github.io/en/document/install)
- [Xray VLESS inbound](https://xtls.github.io/en/config/inbounds/vless.html)
- [Xray WebSocket transport](https://xtls.github.io/en/config/transports/websocket.html)

## License

No license has been selected. Until a license is added, standard copyright applies and reuse is not automatically granted.
