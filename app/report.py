from app.database import get_connection
from datetime import datetime
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
import os

def get_dashboard_stats():
    conn = get_connection()
    cursor = conn.cursor()
    today = datetime.now().strftime('%Y-%m-%d')

    cursor.execute("SELECT COUNT(*) as total FROM students")
    total_students = cursor.fetchone()['total']

    cursor.execute("SELECT COUNT(DISTINCT student_id) as total FROM attendance WHERE date=?", (today,))
    today_attendance = cursor.fetchone()['total']

    cursor.execute("SELECT COUNT(*) as total FROM alerts")
    total_alerts = cursor.fetchone()['total']

    cursor.execute('''
        SELECT a.student_name, a.student_id, a.time_in, a.date
        FROM attendance a ORDER BY a.date DESC, a.time_in DESC LIMIT 10
    ''')
    recent = [dict(row) for row in cursor.fetchall()]

    conn.close()
    return {
        'total_students': total_students,
        'today_attendance': today_attendance,
        'total_alerts': total_alerts,
        'rate': round((today_attendance / total_students * 100) if total_students > 0 else 0),
        'recent': recent
    }

def get_attendance_history(date=None, student_id=None):
    conn = get_connection()
    cursor = conn.cursor()
    query = "SELECT * FROM attendance WHERE 1=1"
    params = []
    if date:
        query += " AND date=?"
        params.append(date)
    if student_id:
        query += " AND student_id=?"
        params.append(student_id)
    query += " ORDER BY date DESC, time_in DESC"
    cursor.execute(query, params)
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows

def export_excel(date=None):
    rows = get_attendance_history(date=date)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Diem danh"

    header_fill = PatternFill("solid", fgColor="4F46E5")
    header_font = Font(bold=True, color="FFFFFF", size=12)
    headers = ['STT', 'Họ và tên', 'MSSV', 'Ngày', 'Giờ vào', 'Trạng thái']

    for col, h in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=h)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal='center')

    for i, row in enumerate(rows, 2):
        ws.cell(row=i, column=1, value=i-1)
        ws.cell(row=i, column=2, value=row['student_name'])
        ws.cell(row=i, column=3, value=row['student_id'])
        ws.cell(row=i, column=4, value=row['date'])
        ws.cell(row=i, column=5, value=row['time_in'])
        ws.cell(row=i, column=6, value=row['status'])

    ws.column_dimensions['A'].width = 6
    ws.column_dimensions['B'].width = 24
    ws.column_dimensions['C'].width = 16
    ws.column_dimensions['D'].width = 14
    ws.column_dimensions['E'].width = 12
    ws.column_dimensions['F'].width = 14

    path = os.path.join('database', f'diemdanh_{date or "tatca"}.xlsx')
    wb.save(path)
    return path