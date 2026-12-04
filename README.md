# NEXUS VPN ORCHESTRATOR

**Safety-first host diagnostics and personal VPN deployment for supported Linux machines.**

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/Platform-Linux-555?logo=linux)
![CI](https://github.com/AMIRTHRI/nexus-vpn-orchestrator/actions/workflows/tests.yml/badge.svg)
![Version](https://img.shields.io/badge/Version-0.4.0-blue)

**PROGRAMMER : AMIR TAHERI**  
GitHub: [@AMIRTHRI](https://github.com/AMIRTHRI)

---

## فارسی

NEXUS یک ابزار برای بررسی قابلیت‌های واقعی ماشین و راه‌اندازی کنترل‌شده سرویس شخصی VPN با Xray است. نسخه InstaBox از VLESS روی WebSocket پشت HTTPS استفاده می‌کند؛ به TUN، WireGuard kernel module یا NET_ADMIN نیاز ندارد.

### نکته مهم درباره ماشین InstaBox تو

تصاویر ارسالی این مشخصات را نشان می‌دهند:
- نام ماشین: `connect`
- وضعیت: Running
- قالب: `minimal`
- منابع نمایش‌داده‌شده: ۲ vCPU، چهار گیگابایت RAM و ۲۰ گیگابایت دیسک
- Network policy: `Open: connects anywhere`

این گزینه Open مربوط به ارتباطات خروجی ماشین است؛ به معنی باز شدن پورت ورودی عمومی نیست. آن را برای دسترسی به GitHub و اینترنت خروجی فعلاً تغییر نده. انتشار پورت ورودی از تب Ports انجام می‌شود.

طبق مستندات جاری InstaBox، قالب minimal بر پایه Debian 13 است و Python 3، git و curl در ابزارهای پایه قرار دارند. خطای `apt install python` طبیعی است؛ بسته‌ای با این نام در Debian جایگزین مستقیم ندارد. NEXUS را با `python3` اجرا کن.

### نصب روی InstaBox

قبل از نصب:
1. از داشبورد روی **Save snapshot** بزن تا امکان بازگشت داشته باشی.
2. مطمئن شو ماشین Running است و از پلن پولی برای VPN شخصی استفاده می‌کنی؛ Terms پلن رایگان را برای relay عمومی اینترنت منع می‌کند.
3. در ترمینال ماشین، دستور زیر را اجرا کن. این دستور فایل نصب‌کننده را از GitHub می‌گیرد و فقط بررسی اولیه انجام می‌دهد:

```bash
mkdir -p /data/nexus-downloads && curl -fsSL https://raw.githubusercontent.com/AMIRTHRI/nexus-vpn-orchestrator/main/nexus_installer.py -o /data/nexus-downloads/nexus_installer.py && python3 /data/nexus-downloads/nexus_installer.py --check
```

برنامه نصب آزمایشی:
```bash
python3 /data/nexus-downloads/nexus_installer.py --dry-run
```

نصب واقعی سرویس:
```bash
python3 /data/nexus-downloads/nexus_installer.py --install
```

اسکریپت قبل از تغییر سیستم عبارت دقیق `INSTALL NEXUS XRAY` را درخواست می‌کند. نصب فقط پس از وارد کردن عبارت انجام می‌شود. Xray از release رسمی دریافت و SHA-256 آن با فایل رسمی `.dgst` تطبیق داده می‌شود. سرویس با کاربر لینوکسی جداگانه و systemd اجرا می‌شود.

### انتشار پورت

بعد از نصب موفق:
1. در داشبورد InstaBox، ماشین `connect` را باز کن.
2. به تب **Ports** برو.
3. پورت TCP شماره **10000** را Public منتشر کن.
4. URL HTTPS ساخته‌شده را کپی کن.

سپس در ترمینال ماشین اجرا کن و آدرس واقعی را جایگزین کن:
```bash
python3 /data/nexus-downloads/nexus_installer.py --client-url https://YOUR-PUBLISHED-HOST
```

فایل لینک VLESS در مسیر زیر ایجاد می‌شود:
```
/data/nexus-xray/client-vless-uri.txt
```
این فایل حاوی credential اتصال است؛ عمومی‌اش نکن و برای دیگران نفرست. آن را در V2RayNG یا کلاینت سازگار وارد کن.

**کدام نوع Port را انتخاب کنم؟** برای این نسخه در Dashboard → Ports پورت داخلی `10000` را به‌صورت **Public HTTPS web port معمولی** منتشر کن. گزینه‌ی Raw TCP Preview یک قابلیت جداست؛ با تنظیم WebSocket فعلی سازگار نیست و برای آن باید adapter و کانفیگ جداگانه ساخته شود. Raw TCP هم UDP نیست.

**تأیید نهایی:** فعال بودن systemd فقط وضعیت محلی سرویس را ثابت می‌کند. تا وقتی کلاینت گوشی handshake موفق و انتقال ترافیک را نشان نداده، اتصال عمومی تأیید نشده است. Public port نیز هرکسی را که URL دارد به وب‌سرویس می‌رساند؛ از آن برای انتشار پنل مدیریتی بدون احراز هویت استفاده نکن.

### مدیریت سرویس

وضعیت:
```bash
systemctl status nexus-xray --no-pager
```

گزارش زنده:
```bash
journalctl -u nexus-xray -f
```

راه‌اندازی مجدد:
```bash
systemctl restart nexus-xray
```

پشتیبان‌گیری دستی:
```bash
python3 /data/nexus-downloads/nexus_installer.py --backup
```

به‌روزرسانی امن Xray با بکاپ، اعتبارسنجی و rollback در صورت خطا:
```bash
python3 /data/nexus-downloads/nexus_installer.py --update
```

حذف سرویس با حفظ credentialها:
```bash
python3 /data/nexus-downloads/nexus_installer.py --uninstall
```

حذف کامل سرویس، config و credentialها:
```bash
python3 /data/nexus-downloads/nexus_installer.py --purge
```
هر دو عملیات حذف عبارت تأیید جداگانه دارند. پس از حذف، پورت منتشرشده را جداگانه از تب Ports لغو انتشار کن.

### SSH چیست و چطور استفاده کنم؟

SSH برای ورود امن از گوشی یا کامپیوتر به ترمینال همین ماشین است؛ مثلاً اجرای دستور، انتقال فایل و مدیریت سرویس. SSH خودش VPN نیست.

در Termux گوشی:
```bash
pkg update -y && pkg install openssh -y
```

سپس دستور SSH را از داشبورد InstaBox کپی و در Termux اجرا کن. در اولین اتصال، اثر انگشت کلید میزبان را بررسی و تأیید کن. توکن SSH مثل رمز عبور است؛ هرکس آن را داشته باشد می‌تواند وارد ماشین شود. توکن دیده‌شده در تصویر را افشا‌شده فرض کن، از بخش Connect → SSH tokens آن را revoke کن و توکن تازه بساز. هیچ‌وقت توکن را در GitHub یا چت منتشر نکن.

### رفع خطای Python

این دستور اشتباه است:
```bash
apt install python
```

این را بررسی کن:
```bash
python3 --version
python3 -m pip --version
```

اگر Python 3 واقعاً نصب نبود:
```bash
apt-get update && apt-get install -y python3 python3-venv python3-pip ca-certificates curl
```

---

## English

NEXUS performs host preflight and installs a personal Xray VLESS-WebSocket service for a supported InstaBox Linux machine. It intentionally avoids kernel VPN modules and TUN mode because those are not necessary for this TCP/WebSocket transport.

### InstaBox-specific deployment

The provided screenshots show a running `minimal` machine named `connect`, 2 vCPU, 4 GiB RAM, a displayed 20 GiB disk, and outbound network policy set to `Open: connects anywhere`. Open is an outbound egress policy; it does not publish inbound ports. Keep it unchanged for the initial GitHub download and proxy egress.

The current InstaBox documentation says Python 3, git and curl are included in the common base tools for Debian templates. Use `python3`; do not try to install a package literally named `python`.

1. Save a machine snapshot.
2. Download the installer and inspect the host:
```bash
mkdir -p /data/nexus-downloads && curl -fsSL https://raw.githubusercontent.com/AMIRTHRI/nexus-vpn-orchestrator/main/nexus_installer.py -o /data/nexus-downloads/nexus_installer.py && python3 /data/nexus-downloads/nexus_installer.py --check
```
3. Review the no-change plan:
```bash
python3 /data/nexus-downloads/nexus_installer.py --dry-run
```
4. Install:
```bash
python3 /data/nexus-downloads/nexus_installer.py --install
```
5. In InstaBox Dashboard → machine → Ports, publish TCP port 10000 as a public HTTPS URL.
6. Generate the client URI using the exact URL:
```bash
python3 /data/nexus-downloads/nexus_installer.py --client-url https://YOUR-PUBLISHED-HOST
```

Client URI is written to `/data/nexus-xray/client-vless-uri.txt` with mode 0600. Import it into an Xray-compatible client. Public connectivity and client handshake are not claimed until independently tested.

For this version, publish local port `10000` as the **standard Public HTTPS web port** in the dashboard. Do not select Raw TCP Preview: it is a separate transport, is not UDP, and is not compatible with this WebSocket backend without another adapter.

### Commands

```bash
systemctl status nexus-xray --no-pager
journalctl -u nexus-xray -f
systemctl restart nexus-xray
python3 /data/nexus-downloads/nexus_installer.py --backup
python3 /data/nexus-downloads/nexus_installer.py --update
python3 /data/nexus-downloads/nexus_installer.py --uninstall
python3 /data/nexus-downloads/nexus_installer.py --purge
```

Uninstall keeps the private config by default. Purge removes the local credentials after a separate confirmation. Unpublish the HTTPS port separately in the dashboard.

### SSH

SSH opens a secure remote shell into your machine. It is useful for running commands, managing systemd and transferring files; it is not the VPN transport itself. On Android Termux, install the client with `pkg install openssh`, then use the one-line command shown in the InstaBox Connect section. An SSH token acts like a password and must be revoked if exposed.

## Other tools

```bash
python3 nexus.py --report
python3 nexus.py --matrix --platform instabox
python3 nexus.py --dry-run --panel 3x-ui --platform instabox
python3 nexus_deploy.py --panel-check 3x-ui --instabox
python3 -m unittest discover -s tests -v
```

## Panel choice notes

- 3X-UI is a multi-protocol Xray panel, but its upstream README explicitly says personal use only and not production.
- Hiddify's official install guide lists Ubuntu versions; the supplied InstaBox machine is using the minimal Debian template.
- WireGuard, Hysteria2 and TUIC require UDP ingress. Do not assume they work through the standard HTTPS public-port feature.
- This InstaBox adapter deploys Xray directly; no public management panel is exposed.

## Safety boundary

The InstaBox installer:
- supports Debian/Ubuntu amd64 with a working systemd and persistent `/data`;
- downloads an official stable Xray release and verifies its `.dgst` SHA-256;
- creates a dedicated unprivileged service user;
- validates the Xray config before enabling the systemd unit;
- requires explicit confirmation before changes;
- does not install kernel modules, modify firewall rules, or change sysctl;
- writes client credentials with restrictive permissions;
- does not claim public reachability based on local service status.

The release is not labelled production-ready until tested on the user's actual machine and Android client.

## Project structure

```text
.
├── nexus.py
├── nexus_deploy.py
├── nexus_installer.py
├── nexus_core.py
├── nexus_adapters/
├── tests/
├── docs/
└── .github/workflows/tests.yml
```

## License

No license has been selected yet. Public visibility does not grant a third party permission to reuse or redistribute the code. Standard copyright applies until a license is added.
