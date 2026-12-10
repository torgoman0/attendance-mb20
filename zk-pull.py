# -*- coding: utf-8 -*-
"""
سحب البصمات من جهاز ZKTeco MB20 على الشبكة وتحويلها لملف يستورده برنامج الحضور.

التشغيل: افتح الملف ده، عدّل الأربعة سطور اللي تحت، احفظ، وبعدين دوس دبل كليك
على RUN-pull.bat (أو اكتب: python zk-pull.py).

المتطلبات على الكمبيوتر: Python 3، وبعد تثبيته مرة واحدة اكتب في cmd:
    pip install pyzk
"""

# ======================= الإعدادات: عدّل هنا فقط =======================
DEVICE_IP   = "192.168.1.100"   # IP الجهاز زي ما هو ظاهر في شاشة الجهاز
DEVICE_PORT = 4370              # البورت الافتراضي (نادراً بيتغير)
COMM_KEY    = 0                 # مفتاح الاتصال Comm Key (لو مش مفعّل سيبه 0)
OUT_DIR     = "."               # مكان ملفات النتيجة (نقطة = نفس مجلد البرنامج)
# ======================================================================

import argparse
import csv
import datetime
import os
import socket
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def say(msg=""):
    print(msg, flush=True)


def fail(msg, code=2):
    say("")
    say("!! " + msg)
    sys.exit(code)


def parse_date(s):
    return datetime.datetime.strptime(s, "%Y-%m-%d").date()


def write_outputs(users, punches, out_dir):
    """يكتب ملف البصمات بصيغة البرنامج يقراها، وملف أسماء للمراجعة."""
    os.makedirs(out_dir, exist_ok=True)
    names = {}
    for u in users:
        for key in (str(getattr(u, "user_id", "") or ""), str(getattr(u, "uid", "") or "")):
            if key:
                names.setdefault(key, (getattr(u, "name", "") or "").strip())

    punches = sorted(punches, key=lambda p: p.timestamp)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M")
    att_path = os.path.join(out_dir, "punches-%s.csv" % stamp)
    usr_path = os.path.join(out_dir, "zk-users-%s.csv" % stamp)

    seen = set()
    written = 0
    with open(att_path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["User ID", "Name", "Date", "Time", "Status"])
        for p in punches:
            uid = str(getattr(p, "user_id", "") or "").strip()
            if not uid:
                continue
            ts = p.timestamp
            key = (uid, ts)
            if key in seen:
                continue
            seen.add(key)
            w.writerow([uid, names.get(uid, ""), ts.strftime("%Y-%m-%d"),
                        ts.strftime("%H:%M:%S"), ""])
            written += 1

    with open(usr_path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["رقم الجهاز", "الاسم", "البصمات"])
        counts = {}
        for p in punches:
            uid = str(getattr(p, "user_id", "") or "").strip()
            counts[uid] = counts.get(uid, 0) + 1
        for u in users:
            uid = str(getattr(u, "user_id", "") or "").strip()
            w.writerow([uid, (getattr(u, "name", "") or "").strip(), counts.get(uid, 0)])

    return att_path, usr_path, written


def demo_data():
    """بيانات توضيحية: تستخدم لتجربة البرنامج من غير جهاز."""
    class U:
        def __init__(self, uid, name):
            self.uid, self.user_id, self.name = uid, str(uid), name

    class P:
        def __init__(self, uid, ts):
            self.user_id, self.timestamp = str(uid), ts

    users = [U(1, "موظف 1"), U(2, "موظف 2"), U(3, "موظف 3")]
    base = datetime.datetime.now().replace(hour=9, minute=0, second=0, microsecond=0)
    punches = []
    for i, uid in enumerate([1, 2, 3]):
        for day in range(3):
            d = base - datetime.timedelta(days=day)
            punches.append(P(uid, d + datetime.timedelta(minutes=2 * i)))
            punches.append(P(uid, d + datetime.timedelta(hours=8, minutes=10 - i)))
    return users, punches


def pull_from_device(ip, port, key, since):
    try:
        from zk import ZK
    except ImportError:
        fail("مكتبة pyzk مش متثبتة. افتح cmd واكتب: pip install pyzk")

    say("بجرّب أوصل للجهاز على %s:%s ..." % (ip, port))
    zk = ZK(ip, port=port, timeout=15, password=key, force_udp=False, ommit_ping=True)

    try:
        conn = zk.connect()
    except Exception as e:
        text = str(e)
        low = text.lower()
        if "unauthenticated" in low or "unauthorized" in low:
            fail("الجهاز رفض الاتصال: مفتاح الاتصال (Comm Key) غلط.\n"
                 "شوف Comm Key في شاشة الجهاز: Comm » Ethernet » Comm Key، وحط نفس الرقم في COMM_KEY فوق.")
        if ("refused" in low or "broken pipe" in low or "timed out" in low or "timeout" in low
                or isinstance(e, (socket.timeout, TimeoutError, ConnectionRefusedError, ConnectionResetError))):
            fail("مفيش جهاز بيرد على %s:%s.\n"
                 "   - اتأكد إن IP الجهاز هو نفسه اللي في DEVICE_IP (من شاشة الجهاز: Comm » Ethernet » IP Address)\n"
                 "   - اتأكد إن كابل الشبكة راكب وإن الكمبيوتر والجهاز على نفس الشبكة\n"
                 "   - جرّب: ping %s من cmd" % (ip, port, ip))
        fail("مش قادر أتصل بالجهاز. رسالة الخطأ:\n   %s\n"
             "لو الرسالة مش مفهومة، ابعت الصورة دي للمبرمج مع موديل الجهاز." % text)

    say("اتصلت بالجهاز. بقرأ الأسماء ...")
    try:
        users = conn.get_users()
    except Exception as e:
        try:
            conn.disconnect()
        except Exception:
            pass
        fail("الجهاز رفض قراءة قائمة المستخدمين. رسالة الخطأ:\n   %s" % e)

    say("عدد المستخدمين على الجهاز: %d" % len(users))
    say("بقرأ البصمات ... (لو العدد كبير ممكن تاخد دقيقة أو دقيقتين)")
    try:
        punches = conn.get_attendance()
    except Exception as e:
        try:
            conn.disconnect()
        except Exception:
            pass
        fail("الجهاز رفض قراءة البصمات. رسالة الخطأ:\n   %s" % e)

    try:
        conn.disconnect()
    except Exception:
        pass

    if since:
        before = len(punches)
        punches = [p for p in punches if p.timestamp.date() >= since]
        say("اتصفّت البصمات من %s: %d من %d" % (since, len(punches), before))

    return users, punches


def main():
    ap = argparse.ArgumentParser(description="سحب بصمات جهاز ZKTeco MB20 إلى ملف CSV")
    ap.add_argument("--ip", default=DEVICE_IP)
    ap.add_argument("--port", type=int, default=DEVICE_PORT)
    ap.add_argument("--key", type=int, default=COMM_KEY)
    ap.add_argument("--out", default=OUT_DIR)
    ap.add_argument("--since", default=None, help="من تاريخ كذا (YYYY-MM-DD)")
    ap.add_argument("--demo", action="store_true", help="بيانات توضيحية بدون جهاز")
    args = ap.parse_args()

    say("=" * 62)
    say(" سحب بصمات جهاز البصمة")
    say("=" * 62)

    if args.demo:
        users, punches = demo_data()
        say("وضع التجربة: بيانات توضيحية بدون جهاز.")
    else:
        since = None
        if args.since:
            try:
                since = parse_date(args.since)
            except ValueError:
                fail("التاريخ لازم يكون بالشكل 2026-11-01")
        users, punches = pull_from_device(args.ip, args.port, args.key, since)

    if not punches:
        fail("الجهاز مش فيه بصمات في الفترة دي. جرّب من غير --since.", 3)

    att_path, usr_path, written = write_outputs(users, punches, args.out)
    first, last = min(p.timestamp for p in punches), max(p.timestamp for p in punches)

    say("")
    say("تم السحب:")
    say("   البصمات: %d (من %s إلى %s)" % (written, first.strftime("%d/%m/%Y"), last.strftime("%d/%m/%Y")))
    say("   المستخدمين: %d" % len(users))
    say("")
    say("الملف اللي تستورده في البرنامج:")
    say("   " + os.path.abspath(att_path))
    say("ملف أسماء للمراجعة:")
    say("   " + os.path.abspath(usr_path))
    say("")
    say("افتح attendance-mb20.html » استيراد البصمات » اختيار ملف، واختار ملف punches.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
