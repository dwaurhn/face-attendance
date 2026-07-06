import json
import numpy as np
from datetime import datetime, date
from app.supabase_client import get_supabase

db = get_supabase()

# ─── SINH VIÊN ───────────────────────────────────────────
def get_all_students():
    res = db.table('students').select('*').execute()
    return res.data

def get_student_by_code(code):
    res = db.table('students').select('*').eq('student_code', code).execute()
    return res.data[0] if res.data else None

def create_student(student_code, full_name, email='', class_name='', faculty=''):
    res = db.table('students').insert({
        'student_code': student_code,
        'full_name': full_name,
        'email': email,
        'class_name': class_name,
        'faculty': faculty
    }).execute()
    return res.data[0] if res.data else None

def save_face_encoding(student_code, encoding_array):
    """Lưu trữ vector đặc trưng của sinh viên lên Supabase dưới dạng mảng/JSON"""
    # Chuyển mảng numpy sang định dạng list tiêu chuẩn để lưu trữ an toàn vào cột text/jsonb
    blob_list = encoding_array.tolist()
    db.table('students').update({
        'face_encoding': json.dumps(blob_list)
    }).eq('student_code', student_code).execute()

def load_all_face_encodings():
    """Tải toàn bộ sinh viên và giải mã vector từ Supabase về RAM"""
    res = db.table('students')\
        .select('id, student_code, full_name, face_encoding')\
        .not_.is_('face_encoding', 'null')\
        .execute()
    
    result = []
    for row in res.data:
        if row['face_encoding']:
            try:
                # Kiểm tra và giải mã chuỗi JSON string an toàn ngược thành danh sách số thực
                if isinstance(row['face_encoding'], str):
                    encoding_data = json.loads(row['face_encoding'])
                else:
                    encoding_data = row['face_encoding']
                
                result.append({
                    'id': row['id'],
                    'student_code': row['student_code'],
                    'full_name': row['full_name'],
                    'encoding': np.array(encoding_data)
                })
            except Exception as e:
                print(f"[-] Bỏ qua lỗi dữ liệu mã hóa của sinh viên {row.get('student_code')}: {e}")
                continue
    return result

def delete_student(student_id):
    db.table('students').delete().eq('id', student_id).execute()

# ─── MÔN HỌC ─────────────────────────────────────────────
def get_all_subjects():
    res = db.table('subjects').select('*').execute()
    return res.data

def create_subject(code, name, credits=3):
    res = db.table('subjects').insert({
        'subject_code': code,
        'subject_name': name,
        'credits': credits
    }).execute()
    return res.data[0] if res.data else None

# ─── LỚP HỌC PHẦN ────────────────────────────────────────
def get_all_sections():
    res = db.table('class_sections')\
        .select('*, subjects(subject_name, subject_code)')\
        .execute()
    return res.data

def create_section(section_code, subject_id, teacher_name, room, semester):
    res = db.table('class_sections').insert({
        'section_code': section_code,
        'subject_id': subject_id,
        'teacher_name': teacher_name,
        'room': room,
        'semester': semester
    }).execute()
    return res.data[0] if res.data else None

# ─── LỊCH HỌC ────────────────────────────────────────────
def get_schedules_by_section(section_id):
    res = db.table('schedules')\
        .select('*')\
        .eq('section_id', section_id)\
        .execute()
    return res.data

def get_active_schedule(section_id):
    now = datetime.now()
    day = now.isoweekday() + 1  # Python: 1=Mon, DB: 2=Mon
    time_now = now.strftime('%H:%M:%S')
    res = db.table('schedules')\
        .select('*')\
        .eq('section_id', section_id)\
        .eq('day_of_week', day)\
        .lte('start_time', time_now)\
        .gte('end_time', time_now)\
        .execute()
    return res.data[0] if res.data else None

# ─── ĐIỂM DANH ───────────────────────────────────────────
def mark_attendance(student_id, section_id, schedule_id, confidence):
    """Ghi nhận dữ liệu điểm danh lên Supabase và trả về thông tin để hiển thị lên Web"""
    try:
        now = datetime.now()
        today = date.today().isoformat()

        # 1. Kiểm tra xem sinh viên này đã điểm danh ca này hôm nay chưa
        existing = db.table('attendance_logs')\
            .select('id')\
            .eq('student_id', student_id)\
            .eq('schedule_id', schedule_id)\
            .eq('date', today)\
            .execute()

        if existing.data:
            return False, 'already_marked', None

        # 2. Lấy thông tin ca học để tính toán đi muộn/đúng giờ
        schedule = db.table('schedules')\
            .select('start_time, late_threshold_minutes')\
            .eq('id', schedule_id)\
            .execute().data[0]

        start = datetime.strptime(schedule['start_time'], '%H:%M:%S')
        threshold = schedule['late_threshold_minutes']
        diff = (now - now.replace(
            hour=start.hour, minute=start.minute, second=start.second
        )).total_seconds() / 60

        status = 'late' if diff > threshold else 'present'

        # 3. Chèn dữ liệu điểm danh vào bảng trên Supabase
        insert_res = db.table('attendance_logs').insert({
            'student_id': student_id,
            'section_id': section_id,
            'schedule_id': schedule_id,
            'status': status,
            'confidence_score': round(confidence, 4),
            'date': today
        }).execute()

        # 4. Lấy thêm thông tin tên và MSSV để trả về cho giao diện hiển thị ngay lập tức
        student_info = db.table('students').select('full_name, student_code').eq('id', student_id).execute().data[0]

        return True, status, student_info

    except Exception as e:
        print(f"[-] Lỗi xử lý tại hàm mark_attendance (models.py): {e}")
        return False, 'error', None

def get_attendance_by_section(section_id, date_str=None):
    query = db.table('attendance_logs')\
        .select('*, students(full_name, student_code)')\
        .eq('section_id', section_id)
    if date_str:
        query = query.eq('date', date_str)
    res = query.order('check_in_time', desc=True).execute()
    return res.data

def get_attendance_stats():
    today = date.today().isoformat()
    total = db.table('students').select('id', count='exact').execute()
    today_count = db.table('attendance_logs')\
        .select('id', count='exact')\
        .eq('date', today).execute()
    late_count = db.table('attendance_logs')\
        .select('id', count='exact')\
        .eq('date', today)\
        .eq('status', 'late').execute()
    alerts = db.table('alerts').select('id', count='exact').execute()
    return {
        'total_students': total.count or 0,
        'today_attendance': today_count.count or 0,
        'late_count': late_count.count or 0,
        'alerts': alerts.count or 0,
        'rate': round((today_count.count or 0) / (total.count or 1) * 100)
    }

# ─── CẢNH BÁO ────────────────────────────────────────────
def save_alert(description):
    db.table('alerts').insert({
        'description': description
    }).execute()

def get_all_alerts(limit=50):
    res = db.table('alerts')\
        .select('*')\
        .order('created_at', desc=True)\
        .limit(limit)\
        .execute()
    return res.data