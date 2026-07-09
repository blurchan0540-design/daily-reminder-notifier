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
