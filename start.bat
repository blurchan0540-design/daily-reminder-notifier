@echo off
chcp 65001 >nul
title Discord Notifier (test/manual)
cd /d "%~dp0"
echo ================================================
echo  Discord แจ้งเตือนตามเวลา - โหมดรันมือ (เห็น log)
echo  ปิดได้ด้วย Ctrl+C   ^| ทดสอบ: start.bat test
echo ================================================
py notifier.py %*
pause
