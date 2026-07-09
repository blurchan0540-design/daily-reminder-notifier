Discord แจ้งเตือนตามเวลา — คู่มือย่อ
=====================================

ไฟล์ในโฟลเดอร์นี้
- notifier.py .................. ตัวหลัก วนเช็คเวลาแล้วยิง Discord webhook (ตรงเวลาเป๊ะ วันละครั้งต่อช่วง)
- schedule.json ............... ตารางเวลา (เวลา/หัวข้อ/สิ่งที่โฟกัส/สี/อีโมจิ) — แก้ที่นี่ ไม่ต้องแตะโค้ด
- config.json ................. ตั้งค่า webhook + หน้าตา (ชื่อผู้ส่ง/รูป/footer/แท็กคน)
- start.bat .................. รันแบบเห็น log (ทดสอบ/รันมือ)
- start_notifier_silent.vbs .. รันเงียบ ไม่มีหน้าต่างเด้ง (ตัวนี้ถูกตั้งให้เปิดเองตอนบูตแล้ว)
- notifier.log ............... บันทึกว่าเคยยิงอะไรไปบ้าง / มี error ไหม

เปิดเองตอนบูต
- มี shortcut อยู่ที่ Startup folder แล้ว ("Discord Notifier.lnk")
- ปิดถาวร: ลบ shortcut นั้นออกจาก  shell:startup

สั่งเอง
- ทดสอบยิง 1 ดอกทันที:   start.bat test          (ช่วงแรก)
                          start.bat test 20:00    (ระบุเวลา)
- รันแบบเห็น log:        start.bat
- รันเงียบ:              ดับเบิลคลิก start_notifier_silent.vbs

หยุด / รีสตาร์ท (หลังแก้ config หรือ schedule)
- หยุด:   Task Manager -> จบ process "pythonw.exe" (ตัวที่รัน notifier.py)
          หรือ PowerShell:  Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" |
                            ? { $_.CommandLine -like '*notifier.py*' } | % { Stop-Process $_.ProcessId }
- แก้ config.json / schedule.json ได้ตลอด:
    * schedule.json  -> โหลดใหม่อัตโนมัติทุกรอบ ไม่ต้องรีสตาร์ท
    * config.json    -> ต้องรีสตาร์ท notifier (หยุดแล้วเปิด VBS ใหม่)

ปรับหน้าตา (ทำได้เลยเพิ่มเติมทีหลัง)
- สีการ์ด:      แก้ "color" ในแต่ละ event ของ schedule.json (เช่น "#E17055")
- อีโมจิ/หัวข้อ: แก้ "emoji" / "title"
- ชื่อ+รูปผู้ส่ง: "username" / "avatar_url" ใน config.json
- แท็กเตือน:    ใส่ "mention" = "@everyone" หรือ "<@ไอดีตัวเอง>" ใน config.json

=====================================
แจ้งเตือนคู่ไป LINE ด้วย (ยิงพร้อม Discord ทุกช่วงเวลา ใช้ schedule.json ตัวเดียวกัน)
=====================================

LINE Notify ปิดตัวไปแล้ว (มี.ค. 2025) ตอนนี้ต้องใช้ LINE Messaging API แทน
ระบบนี้ยิงแบบ "broadcast" คือส่งหาทุกคนที่แอด LINE OA ของเราเป็นเพื่อน
(ไม่ต้องหา userId ให้ยุ่งยาก) เหมาะกับใช้คนเดียว

ขั้นตอนสร้าง (ทำครั้งเดียว ผ่านเว็บ ต้อง login LINE ของตัวเอง)
1. เข้า https://developers.line.biz/console/ -> login ด้วยบัญชี LINE
2. สร้าง Provider (ตั้งชื่ออะไรก็ได้) -> กด "Create a Messaging API channel"
   กรอกชื่อ/หมวดหมู่ตามใจ (จะได้ LINE Official Account มาด้วยอัตโนมัติ)
3. เข้าช่องที่สร้าง -> แท็บ "Messaging API"
   - เลื่อนหา "Channel access token" -> กด Issue เพื่อออก long-lived token -> copy เก็บไว้
   - สแกน QR code ในหน้านั้นด้วยมือถือ เพื่อแอดบอทตัวเองเป็นเพื่อนใน LINE
     (ต้องแอดก่อน ถึงจะได้รับข้อความ broadcast)
4. เปิด config.json -> ใส่ token ที่ copy มาใน "line.channel_access_token"
   แล้วเปลี่ยน "line.enabled" เป็น true
5. รีสตาร์ท notifier (หยุด pythonw.exe แล้วเปิด start_notifier_silent.vbs ใหม่)
   หรือทดสอบยิงทันที:  start.bat test

ค่าที่ตั้งได้ใน config.json -> "line"
- enabled ................. true/false เปิด-ปิดการยิง LINE
- channel_access_token .... token จากขั้นตอนที่ 3
- mode ..................... "broadcast" (ส่งหาทุกคนที่แอดเป็นเพื่อน, ค่าเริ่มต้น)
                              หรือ "push" (ส่งหา userId/groupId เจาะจงใน "to")
- to ....................... ใช้ตอน mode="push" เท่านั้น ใส่เป็น list เช่น ["Uxxxxxxxxxxxx"]

ข้อจำกัด
- LINE Messaging API แผนฟรีมีโควตาข้อความฟรีต่อเดือนจำกัด (ปัจจุบันประมาณ 200 ข้อความ/เดือน)
  ถ้าตาราง schedule.json ยิงถี่ (เช่นวันละ 9 ช่วง = ~270/เดือน) อาจเกินโควตาฟรีในบางเดือน
  ถ้าเกิน LINE จะไม่ส่งข้อความเพิ่มจนกว่าจะขึ้นรอบเดือนใหม่ (เช็คโควตาได้ที่ LINE Official Account Manager)
- ข้อความ LINE เป็น plain text (ไม่มีรูป/สี embed แบบ Discord) เพื่อความเรียบง่ายและลดจุดพัง

=====================================
รันแบบ 24 ชม. ผ่าน GitHub Actions (ไม่ต้องเปิดคอมทิ้งไว้)
=====================================

ปัญหาเดิม: notifier.py แบบ start_notifier_silent.vbs ต้องมี process ค้างอยู่บนคอมเครื่องนี้
ตลอดเวลา ถ้าปิดคอม/พักเครื่อง มันก็หยุดแจ้งเตือนไปด้วย

ทางแก้: ย้ายไปให้ GitHub Actions เป็นคนกดยิงแทนทุก 5 นาที (ฟรี, ทำงานบนคลาวด์ของ GitHub
ไม่ต้องพึ่งคอมเครื่องนี้เลย) โค้ดถูกปรับให้รองรับแล้ว:
- คำสั่งใหม่ "py notifier.py once" -> เช็คครั้งเดียวว่าตอนนี้ตรงกับ event ไหนใน schedule.json
  ไหม (จับคู่แบบ "ช่วง 5 นาที" เผื่อ GitHub cron มาไม่ตรงวินาที) แล้วจบโปรแกรมทันที (ไม่วนลูป)
- ไฟล์ .github/workflows/notify.yml -> สั่ง GitHub รัน "py notifier.py once" ทุก 5 นาทีอัตโนมัติ
- token/webhook จริงไม่ได้เก็บใน config.json ที่ push ขึ้น repo แล้ว (ย้ายไป secrets.local.json
  ซึ่งอยู่ใน .gitignore สำหรับรันบนเครื่องนี้เอง) ฝั่งคลาวด์จะอ่านจาก "GitHub Secrets" แทน
  ผ่าน environment variable (DISCORD_WEBHOOK_URL, DISCORD_BOT_TOKEN, DISCORD_CHANNEL_ID,
  LINE_CHANNEL_ACCESS_TOKEN)

ทำไมต้องเป็น repo แบบ public
- GitHub Actions คิดเวลาเป็นนาที (ปัดขึ้นนาทีถัดไปเสมอ แม้รันจริงแค่ไม่กี่วินาที) เช็คทุก 5
  นาที = ~8,640 นาที/เดือน ซึ่งเกินโควตาฟรีของ private repo (2,000 นาที/เดือน) มาก
  ถ้าใช้ private repo ต่อจะเริ่มมีค่าใช้จ่ายจริง (~$0.008/นาทีส่วนเกิน)
- ส่วน public repo รัน GitHub Actions ได้ฟรีไม่จำกัดเวลา จึงเลือกใช้ public
- token/webhook ปลอดภัยอยู่ดีแม้ repo จะ public เพราะเก็บอยู่ใน "GitHub Secrets" ซึ่งไม่โชว์ใน
  โค้ด/log ที่ใครเห็นได้ สิ่งเดียวที่เป็น public คือ schedule.json (ตารางกิน/กิจวัตรประจำวัน),
  notifier.py, config.json (ไม่มี token อยู่แล้ว)

สถานะปัจจุบัน (ทำเสร็จแล้ว)
- Repo: https://github.com/blurchan0540-design/daily-reminder-notifier (public)
- ตั้ง GitHub Secrets ครบแล้วทั้ง 4 ตัว (DISCORD_WEBHOOK_URL, DISCORD_BOT_TOKEN,
  DISCORD_CHANNEL_ID, LINE_CHANNEL_ACCESS_TOKEN)
- ทดสอบรัน workflow แล้วผ่าน (อ่าน secret ได้ถูกต้อง, คำนวณเวลาไทยถูกต้อง)
- ปิด notifier ตัวเดิมที่รันบนคอมเครื่องนี้แล้ว + ลบ shortcut ออกจาก Startup แล้ว
  (กันไม่ให้ยิงซ้ำกับ GitHub Actions) ถ้าอยากกลับไปรันบนเครื่องเองอีกครั้ง ดับเบิลคลิก
  start_notifier_silent.vbs ได้ตามปกติ แต่ระวังจะยิงซ้ำกับฝั่งคลาวด์

ขั้นตอนถ้าต้องตั้งใหม่ในอนาคต (เช่น ย้ายเครื่อง หรือสร้าง repo ใหม่)
1. git init ในโฟลเดอร์นี้ (หรือ clone repo เดิมกลับมา)
2. gh repo create <ชื่อ> --public --source=. --remote=origin แล้ว git push -u origin main
3. เข้า repo บน GitHub -> Settings -> Secrets and variables -> Actions -> New repository secret
   ใส่ทีละตัว (ค่าจริงอยู่ใน secrets.local.json บนเครื่องนี้):
   - DISCORD_WEBHOOK_URL, DISCORD_BOT_TOKEN, DISCORD_CHANNEL_ID, LINE_CHANNEL_ACCESS_TOKEN
4. ไปที่แท็บ "Actions" -> กด "Run workflow" ที่ workflow "Daily reminder notifier" เพื่อทดสอบ
5. เช็คผลได้ที่แท็บ Actions -> คลิกเข้าไปดู log ของแต่ละรอบว่าเจอ event ตรงเวลาไหมและยิงสำเร็จไหม
   ถ้าจะแก้ schedule.json/config.json ต่อ ให้แก้ในเครื่องนี้แล้ว git add -A && git commit && git push
   (GitHub Actions จะดึงโค้ดล่าสุดของ repo มารันทุกครั้งอัตโนมัติ ไม่ต้องทำอะไรเพิ่ม)

ข้อจำกัดของแนวทาง GitHub Actions
- เวลาที่แจ้งเตือนจริงอาจคลาดเคลื่อนได้ 1-10 นาทีในบางช่วง (GitHub เอกสารระบุว่า scheduled
  workflow อาจถูกดีเลย์ช่วงโหลดสูง) ต่างจากตอนรันบนเครื่องตัวเองที่ตรงเวลาเป๊ะวินาที
- ถ้าดีเลย์ข้ามช่วง 5 นาทีไปเลย (ยกเว้นกรณีร้ายแรง) มีโอกาสพลาด 1 รอบแจ้งเตือนของ event นั้น
  ในวันนั้นได้ (ของเก่าที่รันบนคอมเครื่องตัวเองไม่มีปัญหานี้ เพราะเช็คถี่ทุก 15 วินาที)
