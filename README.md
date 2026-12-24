# Mini-TCP over UDP

فاز دوم پروژه درس شبکه‌های کامپیوتری، دانشگاه اصفهان (استاد: دکتر احمدرضا منتظرالقائم، پاییز ۱۴۰۵)

انتقال مطمئن فایل روی UDP با شبیه‌ساز کانال ناپایدار، Stop-and-Wait، Go-Back-N، مدیریت اتصال و کنترل ازدحام TCP Reno.

## پیش‌نیازها

- Python 3.8 یا بالاتر
- کتابخانه matplotlib برای نمودارها: `pip install matplotlib`

## روش اجرا

هر دو برنامه را داخل پوشه پروژه و در دو ترمینال جدا اجرا کنید (روی `127.0.0.1:9000`).

```bash
python create_sample.py   # ساخت sample.bin با حجم 512000 بایت (یک بار)
python receiver.py        # ترمینال ۱
python sender.py          # ترمینال ۲
```

فایل دریافتی با نام `recv_<filename>` ذخیره می‌شود.

### دستورهای Sender

| دستور | کار |
|---|---|
| `send <file> <mode> <loss> <corrupt> <delay_ms> <reorder>` | ارسال فایل |
| `compare_cc <file> <loss> <delay_ms>` | مقایسه Reno و Tahoe و ساخت `tahoe_vs_reno.png` |
| `plot` | ذخیره نمودار آخرین انتقال `gbn` یا `sr` در `cwnd_plot.png` |
| `exit` | خروج |

مقدار `mode` یکی از `raw`، `stop_and_wait` (یا `wait_and_stop`)، `gbn` و `sr` است. احتمال‌ها بین ۰ و ۱ و تأخیر نامنفی و بر حسب میلی‌ثانیه است.

## ساختار Header

طول Header برابر ۱۷ بایت است (`!IIBIHH`، ترتیب بایت شبکه).

| فیلد | اندازه (بایت) | کاربرد |
|---|---|---|
| `seq_num` | 4 | شماره ترتیب (قطعه اول برابر ISN+1) |
| `ack_num` | 4 | در حالت GBN و Stop-and-Wait شماره بعدی مورد انتظار؛ در SR شماره همان قطعه |
| `flags` | 1 | نوع بسته |
| `window` | 4 | مقدار rwnd |
| `payload_len` | 2 | طول داده |
| `checksum` | 2 | Internet Checksum روی Header و داده |

پرچم‌ها: `SYN=0x01`، `ACK=0x02`، `FIN=0x04`، `DATA=0x08`، `ZWP=0x10`، `META=0x20`، `END=0x40`

مقدار MSS برابر ۱۰۰۰ بایت است. پیام `META` مشخصات انتقال (حالت، نام فایل، تعداد قطعه‌ها و تأخیر) را می‌فرستد و پاسخ `END` اندازه و SHA-256 فایل ذخیره‌شده را برمی‌گرداند.

## عملکرد پروتکل

- **اتصال:** Handshake سه‌مرحله‌ای با حداکثر ۵ تلاش، و پایان با FIN و TIME_WAIT به مدت ۲×RTO.
- **RTO:** مقدار اولیه ۵۰۰ میلی‌ثانیه، با α=0.125 و β=0.25.
- **Go-Back-N:** ACK تجمعی، یک زمان‌سنج برای پایه پنجره و Fast Retransmit پس از ۳ ACK تکراری.
- **Reno:** مقدار اولیه cwnd برابر ۱ MSS و ssthresh برابر ۱۶ MSS، شامل Slow Start، Congestion Avoidance و Fast Recovery.

## ساختار فایل‌ها

| فایل | وظیفه |
|---|---|
| `sender.py` / `receiver.py` | برنامه‌های اصلی |
| `packet.py` | ساخت و خواندن بسته و Checksum |
| `channel.py` | شبیه‌ساز Loss، Corruption، Delay و Reordering |
| `stop_and_wait.py`، `GBN.py`، `selective_repeat.py` | الگوریتم‌های ارسال |
| `tcp_reno.py`، `rto.py` | کنترل ازدحام (Reno و Tahoe) و محاسبه RTO |
| `control.py`، `teardown.py` | پیام‌های META/END و بستن اتصال |
| `flow_control.py` | بافر گیرنده |
| `send_file.py` | قطعه‌بندی فایل |
| `cwnd_plot.py` | رسم نمودارها |

## قابلیت‌های امتیازی

- **B1، کنترل جریان و Zero Window Probe:** گیرنده را با بافر محدود (۴۰۰۰ بایت) اجرا کنید:
  ```bash
  python receiver.py flow
  ```
  سپس در Sender: `send sample.bin gbn 0 0 10 0`
- **B2، Selective Repeat:** `send sample.bin sr 0.05 0 20 0`
- **B3، مقایسه Tahoe و Reno:** `compare_cc sample.bin 0.03 20`

## سهم اعضا

| نام | شماره دانشجویی | سهم |
|---|---|---|
| [عضو ۱] | [ ] | [ ] |
| [عضو ۲] | [ ] | [ ] |
| [عضو ۳] | [ ] | [ ] |

## تزریق خطای مشخص (برای تست‌های T7 و T8)

متغیر محیطی `MINITCP_DROP` اولین ارسال قطعه‌های داده‌شده را حذف می‌کند:

```powershell
$env:MINITCP_DROP="100,512"; python sender.py   # PowerShell
```

```bash
MINITCP_DROP=100,512 python sender.py           # Linux / macOS
```

سپس: `send sample.bin gbn 0 0 15 0` و بعد `plot`.
