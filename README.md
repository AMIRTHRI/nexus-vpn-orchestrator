# NEXUS VPN ORCHESTRATOR

**Safety-first VPN/proxy host diagnostics and capability-aware deployment planning.**

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/Platform-Linux-555?logo=linux)
![CI](https://github.com/AMIRTHRI/nexus-vpn-orchestrator/actions/workflows/tests.yml/badge.svg)
![Status](https://img.shields.io/badge/Status-v0.2.0%20Early%20Development-orange)

**PROGRAMMER : AMIR TAHERI**  
GitHub: [@AMIRTHRI](https://github.com/AMIRTHRI)

---

## فارسی

NEXUS یک ابزار پایتون برای تحلیل قابلیت‌های واقعی ماشین، محدودیت‌های شبکه و ارزیابی گزینه‌های VPN/Proxy است. قبل از پیشنهاد نصب، سیستم‌عامل، معماری، کرنل، منابع، محیط کانتینری، TUN، قابلیت‌های Linux و وضعیت پورت‌های محلی را بررسی می‌کند.

### قابلیت‌های نسخه 0.2.0
- رابط تعاملی ترمینال با بنر رنگی و امضای اختصاصی
- تشخیص سیستم‌عامل، نسخه، معماری، کرنل، init و نشانه‌های container
- بررسی CPU، RAM، فضای دیسک و Docker
- بررسی `/dev/net/tun` و قابلیت‌هایی مانند `CAP_NET_ADMIN`
- مشاهده جدول socketهای محلی TCP/UDP
- ماتریس محافظه‌کارانه سازگاری پروتکل‌ها
- انتخاب پنل و نمایش برنامه نصب به شکل Dry-run
- خروجی JSON با مجوز فایل محدود (در سیستم‌های پشتیبانی‌شده)
- تست‌های واحد و GitHub Actions برای Python 3.10 تا 3.13

### اجرا
نیازمندی: Python 3.10 یا جدیدتر، Linux برای گزارش کامل میزبان.

```bash
git clone https://github.com/AMIRTHRI/nexus-vpn-orchestrator.git
cd nexus-vpn-orchestrator
python3 nexus.py
```

گزارش فقط‌خواندنی:
```bash
python3 nexus.py --report
```

ماتریس پروتکل با فرض محیط InstaBox:
```bash
python3 nexus.py --matrix --platform instabox
```

برنامه نصب نمایشی برای 3X-UI:
```bash
python3 nexus.py --dry-run --panel 3x-ui --platform instabox
```

ذخیره گزارش:
```bash
python3 nexus.py --json nexus-report.json
```

اجرای تست‌ها:
```bash
python3 -m unittest discover -s tests -v
```

### نکته حیاتی درباره InstaBox
Public Ports در InstaBox برای انتشار سرویس وب با HTTPS معرفی شده‌اند؛ این قابلیت به‌تنهایی اثبات‌کننده انتقال خام UDP یا دسترسی مستقیم WireGuard، Hysteria2 یا TUIC نیست. NEXUS این پروتکل‌ها را تا زمان اثبات مسیر ورودی و handshake واقعی، تأییدشده اعلام نمی‌کند.

شرایط پلن و استفاده را پیش از اجرا از [Terms رسمی InstaBox](https://instabox.sh/terms) بررسی کن. این ابزار برای استفاده مجاز شخصی طراحی شده و برای دور زدن محدودیت‌های سرویس‌دهنده نیست.

## English

NEXUS inspects the actual host environment before recommending a VPN/proxy deployment path. It detects OS and architecture details, container hints, resources, TUN availability, effective Linux capabilities, local socket tables and available firewall tooling.

### Features in v0.2.0
- Interactive terminal UI with branded banner
- OS, kernel, architecture, init and container detection
- CPU, RAM, disk and Docker inspection
- TUN device and Linux capability checks
- Local TCP/UDP socket-table inspection
- Conservative protocol compatibility matrix
- Panel selection and deployment dry-run
- JSON report output with restrictive file permissions where supported
- Unit tests and GitHub Actions across Python 3.10–3.13

### Important network semantics
A local TCP listener or UDP socket does not prove public reachability. A UDP bind test is not an external UDP probe. A functioning VPN is verified only after a real client handshake and traffic test. HTTPS web-port publishing must not be mistaken for generic raw UDP forwarding.

## Supported panel candidates

| Panel | Engine / role | NEXUS treatment |
|---|---|---|
| 3X-UI | Xray panel | Candidate; check host, transport and upstream requirements |
| Hiddify Manager | Multi-protocol manager | Candidate for supported dedicated Ubuntu hosts |
| Marzban | Xray management | Candidate after current release review |
| Remnawave | Panel + Xray node | Requires separate node and Docker |
| S-UI | sing-box panel | Candidate after exact version and host validation |

See [research decision notes](docs/RESEARCH-DECISION.md) and [InstaBox compatibility notes](docs/INSTABox-NOTES.md).

## Safety boundary — read carefully

**v0.2.0 is a diagnostic and planning release, not a one-click installer.** It does not:
- install packages or execute remote shell scripts;
- change firewall, routing, sysctl, DNS or service settings;
- create VPN keys, users or subscriptions;
- claim that a public TCP/UDP port is reachable based on local inspection.

This is intentional. Automated privileged installation will be added only with pinned upstream releases, artifact verification, a fully rendered change plan, explicit confirmation, backups, rollback and post-install client validation.

## Project structure

```text
.
├── nexus.py
├── tests/
│   └── test_nexus.py
├── docs/
│   ├── INSTABox-NOTES.md
│   └── RESEARCH-DECISION.md
├── .github/workflows/tests.yml
├── SECURITY.md
├── pyproject.toml
└── CHANGELOG.md
```

## License

No license has been selected yet. Until a license is added, standard copyright applies and reuse is not automatically granted.
