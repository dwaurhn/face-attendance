from flask import Flask, render_template, Response, request, jsonify, send_file
from flask_socketio import SocketIO
from dotenv import load_dotenv
from app.models import (
    get_all_students, get_all_subjects, get_all_sections,
    create_subject, create_section, get_attendance_stats,
    get_attendance_by_section, get_all_alerts, delete_student,
    get_schedules_by_section
)
from app.face_register_new import register_student
from app.face_engine import (
    generate_frames, reload_students, release_camera, attendance_log
)
from app.supabase_client import get_supabase
import os
from datetime import datetime, timedelta, date

load_dotenv()
app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY')
socketio = SocketIO(app, cors_allowed_origins="*")

# ─── TRANG ───────────────────────────────────────────────
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register')
def register():
    return render_template('register.html')

@app.route('/attendance')
def attendance():
    sections = get_all_sections()
    return render_template('attendance.html', sections=sections)

@app.route('/dashboard')
def dashboard():
    return render_template('dashboard.html')

@app.route('/students')
def students():
    return render_template('students.html')

@app.route('/alerts')
def alerts():
    return render_template('alerts.html')

@app.route('/subjects')
def subjects():
    return render_template('subjects.html')

# ─── API CAMERA ──────────────────────────────────────────
@app.route('/video_feed')
def video_feed():
    section_id = request.args.get('section_id')
    schedule_id = request.args.get('schedule_id')
    return Response(
        generate_frames(section_id, schedule_id),
        mimetype='multipart/x-mixed-replace; boundary=frame'
    )

@app.route('/api/stop_camera')
def stop_camera():
    release_camera()
    return jsonify({'ok': True})

@app.route('/api/reload_students')
def api_reload():
    count = reload_students()
    return jsonify({'count': count})

@app.route('/api/attendance_log')
def api_log():
    return jsonify(attendance_log)

# ─── API ĐĂNG KÝ ─────────────────────────────────────────
@app.route('/api/register', methods=['POST'])
def api_register():
    d = request.get_json()
    # ĐÃ SỬA: Đổi tên hàm thành register_student và xếp đúng thứ tự (name, student_id)
    ok, msg = register_student(
        d['full_name'],
        d['student_code'],
        d.get('class_name', ''),
        d.get('faculty', ''),
        d['frames']
    )
    return jsonify({'success': ok, 'message': msg})

# ─── API SINH VIÊN ────────────────────────────────────────
@app.route('/api/students')
def api_students():
    rows = get_all_students()
    for r in rows:
        r.pop('face_encoding', None)
    return jsonify(rows)

@app.route('/api/students/<student_id>', methods=['DELETE'])
def api_delete(student_id):
    delete_student(student_id)
    return jsonify({'ok': True})

# ─── API MÔN HỌC ─────────────────────────────────────────
@app.route('/api/subjects', methods=['GET'])
def api_subjects():
    return jsonify(get_all_subjects())

@app.route('/api/subjects', methods=['POST'])
def api_create_subject():
    d = request.get_json()
    r = create_subject(
        d['subject_code'],
        d['subject_name'],
        d.get('credits', 3)
    )
    return jsonify(r)

# ─── API LỚP HỌC PHẦN ────────────────────────────────────
@app.route('/api/sections', methods=['GET'])
def api_sections():
    return jsonify(get_all_sections())

@app.route('/api/sections', methods=['POST'])
def api_create_section():
    d = request.get_json()
    r = create_section(
        d['section_code'], d['subject_id'],
        d['teacher_name'], d['room'], d['semester']
    )
    return jsonify(r)

@app.route('/api/sections/<section_id>/schedules', methods=['GET'])
def api_schedules(section_id):
    return jsonify(get_schedules_by_section(section_id))

# ─── API LỊCH HỌC ────────────────────────────────────────
@app.route('/api/schedules', methods=['POST'])
def api_create_schedule():
    d = request.get_json()
    db = get_supabase()
    res = db.table('schedules').insert({
        'section_id': d['section_id'],
        'day_of_week': d['day_of_week'],
        'start_time': d['start_time'],
        'end_time': d['end_time'],
        'late_threshold_minutes': d.get('late_threshold_minutes', 15)
    }).execute()
    return jsonify(res.data[0] if res.data else {})

# ─── API THỐNG KÊ & ĐIỂM DANH ───────────────────────────
@app.route('/api/stats')
def api_stats():
    stats = get_attendance_stats()
    db = get_supabase()
    labels, data = [], []
    
    # ĐÃ SỬA: Loại bỏ các dòng import trùng lặp bên trong hàm
    for i in range(6, -1, -1):
        d = (date.today() - timedelta(days=i)).isoformat()
        res = db.table('attendance_logs')\
            .select('id', count='exact')\
            .eq('date', d).execute()
        labels.append(d[5:])
        data.append(res.count or 0)
        
    stats['chart_labels'] = labels
    stats['chart_data'] = data
    return jsonify(stats)

@app.route('/api/attendance')
def api_attendance():
    section_id = request.args.get('section_id')
    date_str = request.args.get('date')
    return jsonify(get_attendance_by_section(section_id, date_str))

# ─── API CẢNH BÁO ────────────────────────────────────────
@app.route('/api/alerts')
def api_alerts():
    return jsonify(get_all_alerts())

if __name__ == '__main__':
    socketio.run(app, debug=True, host='0.0.0.0', port=5000)