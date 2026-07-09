' รัน notifier.py แบบเงียบสนิท ไม่มีหน้าต่าง console เด้ง
' ใช้ pythonw.exe (ไม่มี console) + WindowStyle 0 (ซ่อน)
Option Explicit
Dim shell, fso, here, py, script
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

here = fso.GetParentFolderName(WScript.ScriptFullName)
py = "C:\Users\blurc\AppData\Local\Programs\Python\Python314\pythonw.exe"
script = here & "\notifier.py"

' ""..."" = ครอบ quote กัน path มีเว้นวรรค ; 0 = ซ่อนหน้าต่าง ; False = ไม่รอ
shell.Run """" & py & """ """ & script & """", 0, False
