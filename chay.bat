@echo off
title He Thong Diem Danh Dai Hoc
cd /d D:\face_attendance
call venv\Scripts\activate
echo.
echo ===================================
echo  HE THONG DIEM DANH KHUON MAT
echo  Ket noi Supabase...
echo ===================================
echo.
start http://127.0.0.1:5000
python main_new.py
pause