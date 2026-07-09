# -*- coding: utf-8 -*-
"""
Discord แจ้งเตือนตามเวลา (time-based notifier)
- อ่านตารางจาก schedule.json
- อ่านการตั้งค่า/หน้าตา จาก config.json
- วนเช็คทุก N วินาที แล้วยิง Discord webhook "ตรงเวลาเป๊ะ" ทุกช่วง (วันละครั้งต่อช่วง)

รูป/GIF: ใส่ลิงก์อะไรก็ได้ใน schedule.json (share page หรือ direct link) -
ตัวสคริปต์จะดาวน์โหลดมาเก็บใน gif_cache/ แล้วแนบไฟล์ส่งตรงไปกับ webhook
(ไม่พึ่งลิงก์ CDN ภายนอกตอนแสดงผล เพราะบาง CDN เช่น Tenor ไม่รองรับ HEAD request
ทำให้ Discord ขึ้น "Image failed to load" ทั้งที่ลิงก์ใช้งานได้จริง)
"""

import hashlib
import json
import mimetypes
import os
import re
import sys
import time
import requests
from datetime import datetime, date
from pathlib import Path

try:
    from zoneinfo import ZoneInfo
    BANGKOK_TZ = ZoneInfo("Asia/Bangkok")
except Exception:
    # เผื่อเครื่อง (เช่น Windows บางเครื่อง) ไม่มี tz database ติดตั้งไว้ -> ใช้ UTC+7 คงที่แทน
    from datetime import timezone, timedelta
    BANGKOK_TZ = timezone(timedelta(hours=7))

# กัน console ภาษาไทย (cp874) พังตอน print อีโมจิ
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

BASE = Path(__file__).resolve().parent
CONFIG_PATH = BASE / "config.json"
SCHEDULE_PATH = BASE / "schedule.json"
GIF_CACHE_DIR = BASE / "gif_cache"
SECRETS_LOCAL_PATH = BASE / "secrets.local.json"

OG_IMAGE_RE = re.compile(r'property="og:image"\s+content="([^"]+)"')
BROWSER_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"

# GitHub Actions cron รันได้ถี่สุดทุก 5 นาที -> จับคู่ event กับ "ช่วง 5 นาที" ปัจจุบัน แทนการเทียบเวลาเป๊ะวินาที
BUCKET_MINUTES = 5


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def apply_local_secrets(cfg):
    """
    โหลด secrets.local.json (ไฟล์ local เท่านั้น ไม่ถูก commit ขึ้น git — ดู .gitignore)
    มาทับค่าใน config.json สำหรับรัน/ทดสอบบนเครื่องตัวเอง โดยไม่ต้องใส่ token ลงใน
    config.json ตัวที่จะ push ขึ้น repo (ซึ่ง GitHub Actions จะอ่านด้วย)
    """
    if not SECRETS_LOCAL_PATH.exists():
        return cfg
    try:
        local = load_json(SECRETS_LOCAL_PATH)
    except Exception:
        return cfg
    for key, val in local.items():
        if key == "line" and isinstance(val, dict):
            cfg.setdefault("line", {}).update(val)
        else:
            cfg[key] = val
    return cfg


def apply_env_overrides(cfg):
    """
    ให้ GitHub Actions (หรือใครก็ตาม) ยัด secret ผ่าน environment variable แทนการเก็บไว้ใน
    config.json ที่ push ขึ้น git — ใช้คู่กับ .github/workflows/notify.yml
    """
    if os.environ.get("DISCORD_WEBHOOK_URL"):
        cfg["webhook_url"] = os.environ["DISCORD_WEBHOOK_URL"]
    if os.environ.get("DISCORD_BOT_TOKEN"):
        cfg["bot_token"] = os.environ["DISCORD_BOT_TOKEN"]
    if os.environ.get("DISCORD_CHANNEL_ID"):
        cfg["channel_id"] = os.environ["DISCORD_CHANNEL_ID"]
    if os.environ.get("LINE_CHANNEL_ACCESS_TOKEN"):
        cfg.setdefault("line", {})["channel_access_token"] = os.environ["LINE_CHANNEL_ACCESS_TOKEN"]
    return cfg


def log(cfg, msg):
    line = f"[{datetime.now(BANGKOK_TZ):%Y-%m-%d %H:%M:%S}] {msg}"
    try:
        print(line, flush=True)
    except Exception:
        pass
    try:
        log_name = cfg.get("log_file", "notifier.log")
        with open(BASE / log_name, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def hex_to_int(color):
    """'#RRGGBB' -> int สำหรับ Discord embed. คืน None ถ้าเว้นว่าง"""
    if not color:
        return None
    c = str(color).strip().lstrip("#")
    try:
        return int(c, 16)
    except ValueError:
        return None


def resolve_gif(cfg, url):
    """
    รับลิงก์อะไรก็ได้ (share page ของ Tenor/Giphy หรือ direct link) แล้วคืน
    (bytes, filename) ของไฟล์รูปจริง โดยแคชไว้ใน gif_cache/ ตาม hash ของ url
    เดิม (ไม่โหลดซ้ำถ้าเคยโหลดแล้ว). คืน (None, None) ถ้าล้มเหลว
    """
    url = (url or "").strip()
    if not url:
        return None, None

    GIF_CACHE_DIR.mkdir(exist_ok=True)
    key = hashlib.sha1(url.encode("utf-8")).hexdigest()[:20]

    # มีแคชอยู่แล้ว -> ใช้เลย ไม่ต้องยิงเน็ต
    for existing in GIF_CACHE_DIR.glob(f"{key}.*"):
        return existing.read_bytes(), existing.name

    headers = {"User-Agent": BROWSER_UA}
    try:
        resp = requests.get(url, headers=headers, timeout=20)
        resp.raise_for_status()
    except Exception as e:
        log(cfg, f"!! โหลดรูปไม่ได้ {url}: {e}")
        return None, None

    content_type = resp.headers.get("Content-Type", "")

    # ถ้าได้ HTML กลับมา (share page) -> ไปหา og:image แล้วโหลดไฟล์จริงต่อ
    if "html" in content_type:
        m = OG_IMAGE_RE.search(resp.text)
        if not m:
            log(cfg, f"!! เป็นหน้าเว็บแต่หา og:image ไม่เจอ: {url}")
            return None, None
        real_url = m.group(1)
        try:
            resp = requests.get(real_url, headers=headers, timeout=20)
            resp.raise_for_status()
        except Exception as e:
            log(cfg, f"!! โหลดรูปจริงไม่ได้ {real_url}: {e}")
            return None, None
        content_type = resp.headers.get("Content-Type", "")

    ext = mimetypes.guess_extension(content_type.split(";")[0].strip()) or ".gif"
    if ext == ".jpe":
        ext = ".jpg"
    filename = f"{key}{ext}"
    (GIF_CACHE_DIR / filename).write_bytes(resp.content)
    return resp.content, filename


def build_payload(cfg, ev, gif_filename=None):
    title = f"{ev.get('emoji','')} {ev.get('title','')}".strip()

    embed = {
        "title": title,
        "description": ev.get("focus", ""),
    }

    color = hex_to_int(ev.get("color"))
    if color is not None:
        embed["color"] = color

    if cfg.get("show_time_range", True) and ev.get("range"):
        embed["author"] = {"name": f"⏰ {ev['range']}"}

    if gif_filename:
        embed["image"] = {"url": f"attachment://{gif_filename}"}

    footer = cfg.get("footer_text")
    if footer:
        embed["footer"] = {"text": footer}

    embed["timestamp"] = datetime.now().astimezone().isoformat()

    payload = {"embeds": [embed]}

    username = cfg.get("username")
    if username:
        payload["username"] = username
    avatar = cfg.get("avatar_url")
    if avatar:
        payload["avatar_url"] = avatar
    mention = cfg.get("mention")
    if mention:
        payload["content"] = mention

    return payload


def build_line_text(cfg, ev):
    """ประกอบข้อความ plain-text สำหรับ LINE จาก event เดียวกับที่ใช้ยิง Discord"""
    lines = [f"{ev.get('emoji', '')} {ev.get('title', '')}".strip()]
    if cfg.get("show_time_range", True) and ev.get("range"):
        lines.append(f"⏰ {ev['range']}")
    if ev.get("focus"):
        lines.append("")
        lines.append(ev["focus"])
    return "\n".join(lines)


def _line_post(cfg, token, api_url, payload, ev):
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    try:
        resp = requests.post(api_url, headers=headers, json=payload, timeout=20)
        resp.raise_for_status()
        log(cfg, f"OK ส่ง LINE แล้ว [{ev['time']}] {ev.get('title', '')} (HTTP {resp.status_code})")
        return True
    except requests.HTTPError as e:
        body = ""
        try:
            body = e.response.text[:300]
        except Exception:
            pass
        log(cfg, f"!! LINE HTTPError {e.response.status_code} ตอนส่ง [{ev['time']}] {body}")
        return False
    except Exception as e:
        log(cfg, f"!! ส่ง LINE ไม่สำเร็จ [{ev['time']}]: {e}")
        return False


def send_line(cfg, ev):
    """ยิงข้อความไป LINE ผ่าน Messaging API (broadcast หรือ push ตาม config.json -> line.mode)"""
    line_cfg = cfg.get("line") or {}
    if not line_cfg.get("enabled"):
        return False

    token = line_cfg.get("channel_access_token", "").strip()
    if not token:
        log(cfg, "!! line.channel_access_token ยังไม่ได้ตั้งใน config.json — ข้าม LINE")
        return False

    text = build_line_text(cfg, ev)
    mode = line_cfg.get("mode", "broadcast")

    if mode == "push":
        to_list = [t for t in (line_cfg.get("to") or []) if t]
        if not to_list:
            log(cfg, "!! line.mode=push แต่ line.to ว่างเปล่า — ข้าม LINE")
            return False
        ok = True
        for to_id in to_list:
            payload = {"to": to_id, "messages": [{"type": "text", "text": text}]}
            ok = _line_post(cfg, token, "https://api.line.me/v2/bot/message/push", payload, ev) and ok
        return ok

    payload = {"messages": [{"type": "text", "text": text}]}
    return _line_post(cfg, token, "https://api.line.me/v2/bot/message/broadcast", payload, ev)


def add_done_reaction(cfg, message_id):
    """ติ๊กถูก ✅ ให้ข้อความที่เพิ่งส่ง ต้องมี bot_token + channel_id ใน config.json"""
    token = cfg.get("bot_token", "").strip()
    channel_id = cfg.get("channel_id", "").strip()
    if not token or not channel_id:
        return
    emoji = "%E2%9C%85"  # ✅ url-encoded
    api_url = f"https://discord.com/api/v10/channels/{channel_id}/messages/{message_id}/reactions/{emoji}/@me"
    try:
        resp = requests.put(api_url, headers={"Authorization": f"Bot {token}"}, timeout=15)
        resp.raise_for_status()
    except Exception as e:
        log(cfg, f"!! ใส่ ✅ reaction ไม่ได้: {e}")


def send_webhook(cfg, ev):
    url = cfg.get("webhook_url", "").strip()
    if not url or "webhooks/" not in url:
        log(cfg, "!! webhook_url ยังไม่ได้ตั้งใน config.json — ข้าม")
        return False

    gif_bytes, gif_filename = (None, None)
    if ev.get("gif"):
        gif_bytes, gif_filename = resolve_gif(cfg, ev["gif"])

    payload = build_payload(cfg, ev, gif_filename)
    # ?wait=true -> ให้ Discord ตอบข้อมูลข้อความกลับมา (เอา id ไปใส่ reaction ต่อ)
    send_url = url + ("&wait=true" if "?" in url else "?wait=true")

    try:
        if gif_bytes:
            files = {"files[0]": (gif_filename, gif_bytes)}
            resp = requests.post(
                send_url,
                data={"payload_json": json.dumps(payload)},
                files=files,
                timeout=30,
            )
        else:
            resp = requests.post(send_url, json=payload, timeout=20)
        resp.raise_for_status()
        log(cfg, f"OK ส่งแล้ว [{ev['time']}] {ev.get('title','')} (HTTP {resp.status_code})")

        try:
            message_id = resp.json().get("id")
        except Exception:
            message_id = None
        if message_id:
            add_done_reaction(cfg, message_id)

        return True
    except requests.HTTPError as e:
        body = ""
        try:
            body = e.response.text[:300]
        except Exception:
            pass
        log(cfg, f"!! HTTPError {e.response.status_code} ตอนส่ง [{ev['time']}] {body}")
        return False
    except Exception as e:
        log(cfg, f"!! ส่งไม่สำเร็จ [{ev['time']}]: {e}")
        return False


def run_test(cfg, want_time=None):
    """ยิงทดสอบทันที 1 ดอก. ระบุเวลา HH:MM ได้ ไม่งั้นใช้ช่วงแรก"""
    schedule = load_json(SCHEDULE_PATH)
    events = schedule.get("events", [])
    if not events:
        print("ไม่มี event ใน schedule.json")
        return
    ev = None
    if want_time:
        ev = next((e for e in events if e.get("time") == want_time), None)
        if ev is None:
            print(f"ไม่พบ event เวลา {want_time}")
            return
    else:
        ev = events[0]
    print(f"ยิงทดสอบ: [{ev['time']}] {ev.get('title','')}")
    ok_discord = send_webhook(cfg, ev)
    print("Discord: สำเร็จ ✅" if ok_discord else "Discord: ล้มเหลว ❌ (ดู notifier.log)")

    if (cfg.get("line") or {}).get("enabled"):
        ok_line = send_line(cfg, ev)
        print("LINE: สำเร็จ ✅" if ok_line else "LINE: ล้มเหลว ❌ (ดู notifier.log)")


def run_once(cfg):
    """
    ยิง event ที่ตรงกับ "ช่วง 5 นาที" ปัจจุบัน (เวลาไทย) แล้วจบโปรแกรมทันที — ไม่วนลูป
    ออกแบบมาให้ GitHub Actions เรียกทุก 5 นาทีผ่าน cron (ดู .github/workflows/notify.yml)
    เพราะ GitHub Actions รันแบบ stateless ทีละครั้ง ไม่มี process ค้างไว้เช็คแบบเครื่องตัวเอง
    """
    try:
        schedule = load_json(SCHEDULE_PATH)
        events = schedule.get("events", [])
    except Exception as e:
        log(cfg, f"!! อ่าน schedule.json ไม่ได้: {e}")
        return

    now = datetime.now(BANGKOK_TZ)
    now_bucket = (now.hour * 60 + now.minute) // BUCKET_MINUTES

    fired_any = False
    for ev in events:
        try:
            hh, mm = ev.get("time", "").split(":")
            ev_bucket = (int(hh) * 60 + int(mm)) // BUCKET_MINUTES
        except Exception:
            continue
        if ev_bucket == now_bucket:
            fired_any = True
            log(cfg, f"once: ตรงช่วงเวลา [{ev['time']}] -> ยิง {ev.get('title', '')}")
            send_webhook(cfg, ev)
            send_line(cfg, ev)

    if not fired_any:
        log(cfg, f"once: ไม่มี event ตรงช่วงเวลานี้ ({now:%H:%M} เวลาไทย)")


def main():
    try:
        cfg = load_json(CONFIG_PATH)
    except Exception as e:
        print(f"อ่าน config.json ไม่ได้: {e}")
        sys.exit(1)

    cfg = apply_local_secrets(cfg)
    cfg = apply_env_overrides(cfg)

    # โหมดทดสอบ:  py notifier.py test  หรือ  py notifier.py test 20:00
    if len(sys.argv) > 1 and sys.argv[1].lower() == "test":
        want = sys.argv[2] if len(sys.argv) > 2 else None
        run_test(cfg, want)
        return

    # โหมดยิงครั้งเดียว (ใช้กับ GitHub Actions cron):  py notifier.py once
    if len(sys.argv) > 1 and sys.argv[1].lower() == "once":
        run_once(cfg)
        return

    interval = int(cfg.get("check_interval_seconds", 15))
    log(cfg, "===== notifier เริ่มทำงาน =====")

    fired = set()          # เก็บ "HH:MM" ที่ยิงไปแล้วของวันนี้
    current_day = date.today()

    while True:
        try:
            now = datetime.now(BANGKOK_TZ)

            # ขึ้นวันใหม่ -> ล้างของที่ยิงไปแล้ว
            if now.date() != current_day:
                current_day = now.date()
                fired.clear()
                log(cfg, f"--- วันใหม่ {current_day} รีเซ็ตรายการแจ้งเตือน ---")

            # โหลดตารางใหม่ทุกรอบ เผื่อแก้ schedule.json ระหว่างรัน
            try:
                schedule = load_json(SCHEDULE_PATH)
                events = schedule.get("events", [])
            except Exception as e:
                log(cfg, f"!! อ่าน schedule.json ไม่ได้: {e}")
                events = []

            hm = now.strftime("%H:%M")
            for ev in events:
                if ev.get("time") == hm and hm not in fired:
                    fired.add(hm)
                    send_webhook(cfg, ev)
                    send_line(cfg, ev)

        except Exception as e:
            # กันลูปตายทั้งวง
            try:
                log(cfg, f"!! ข้อผิดพลาดในลูป: {e}")
            except Exception:
                pass

        time.sleep(interval)


if __name__ == "__main__":
    main()
