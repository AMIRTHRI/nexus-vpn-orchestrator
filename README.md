# NEXUS VPN ORCHESTRATOR

**A capability-aware diagnostic and deployment planner for self-hosted VPN / proxy environments.**

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/Platform-Linux-555?logo=linux)
![Safety](https://img.shields.io/badge/Execution-Preflight%20%2B%20Dry--Run-success)
![Status](https://img.shields.io/badge/Status-Early%20Development-orange)

**PROGRAMMER : AMIR TAHERI**  
GitHub: [@AMIRTHRI](https://github.com/AMIRTHRI)

---

## فارسی

NEXUS یک ابزار پایتون برای بررسی قابلیت‌های واقعی سرور، تحلیل محدودیت‌های شبکه و آماده‌سازی برنامه نصب سرویس‌های VPN/Proxy است. هدف آن جلوگیری از نصب کورکورانه پنل‌ها و جلوگیری از اعلام اتصال موفق بدون شواهد فنی است.

### ویژگی‌های نسخه پایه
- بنر ترمینال رنگی و رابط تعاملی
- شناسایی سیستم‌عامل، معماری، کرنل، systemd و Docker
- بررسی وضعیت `/dev/net/tun` و قابلیت‌های مرتبط
- بررسی listenerهای TCP/UDP و وضعیت فایروال
- گزارش محدودیت‌های محیط و سازگاری گزینه‌ها
- حالت فقط‌خواندنی و Dry-run
- توقف پیش از هر عملیات تغییردهنده و درخواست تأیید دقیق
- بدون ارسال یا ذخیره Secret و کلید خصوصی

### نکته مهم درباره InstaBox
Public Ports در InstaBox طبق مستندات رسمی برای ارائه سرویس وب از طریق HTTPS هستند. مستندات، آن‌ها را معادل پورت خام عمومی TCP/UDP معرفی نمی‌کنند. بنابراین باز شدن یک HTTPS URL اثبات‌کننده دسترسی مستقیم WireGuard، Hysteria2 یا TUIC نیست. قابلیت‌های شبکه باید روی ماشین واقعی بررسی شوند.

شرایط استفاده نیز مهم است: طبق Terms رسمی InstaBox، اجرای VPN/Proxy برای ترافیک شخصی در پلن پولی مجاز ذکر شده؛ پلن رایگان اجرای relay عمومی اینترنت را مجاز نمی‌داند. مسئولیت رعایت شرایط جاری سرویس با دارنده حساب است.

### اجرا
```bash
python3 nexus.py
```

گزارش فقط‌خواندنی:
```bash
python3 nexus.py --report
```

برنامه نصب نمایشی (بدون تغییر سیستم):
```bash
python3 nexus.py --dry-run
```

## English

NEXUS is a Python-based preflight and deployment-planning utility for self-hosted VPN/proxy environments. It inspects the host and its networking capabilities before recommending deployment paths. It deliberately does not equate a running service with a reachable VPN endpoint.

### Current scope
- Interactive terminal UI
- Linux OS, architecture, kernel, init and container detection
- TUN device and capability checks
- Local TCP/UDP listener and firewall inspection
- Constraint-aware protocol notes
- Read-only diagnostics and dry-run planning
- Explicit confirmation boundary before future mutating operations
- No secret collection or private-key logging

### Important: InstaBox
InstaBox public ports are documented as HTTPS URLs for web services, not as generic public TCP/UDP forwarding. An HTTPS URL therefore does not prove that direct WireGuard, Hysteria2, or TUIC traffic can reach the machine. Test the actual network path before enabling or distributing a UDP-based profile.

The current InstaBox Terms distinguish paid and free plans: personal VPN/proxy traffic is permitted on paid plans, while the free plan disallows general-traffic relay. Review the current terms before deployment.

## Safety model
1. Read-only inspection first.
2. Capability findings are labelled **detected**, **not detected**, or **unknown**.
3. No installation or firewall changes in this initial release.
4. Dry-run is informational and has no side effects.
5. A local UDP socket bind is not proof of public UDP reachability.
6. A client handshake is the final proof of a working tunnel.

## Project status
This repository is an early foundation. Automated panel installation, verified release acquisition, backups, rollback and end-to-end client verification are planned but are not implemented yet. Do not use this release as a one-click production installer.

## References
- [InstaBox Docs](https://instabox.sh/docs)
- [InstaBox Public Ports](https://instabox.sh/docs/api/ports.md)
- [InstaBox Terms](https://instabox.sh/terms)
- [Hiddify Manager](https://github.com/hiddify/Hiddify-Manager)
- [3X-UI](https://github.com/MHSanaei/3x-ui)
- [Xray-core](https://github.com/XTLS/Xray-core)
- [sing-box](https://github.com/SagerNet/sing-box)

## License
License selection is pending. No license has been granted yet.
