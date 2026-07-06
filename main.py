from flask import Flask, render_template, Response, request, jsonify, send_file
from app.database import init_db, get_connection
from app.face_register import register_student
from app.video_stream import generate_frames, reload_students, release_camera, attendance_log
from app.report import get_dashboard_stats, get_attendance_history, export_excel
from app.alert import get_alerts
from datetime import datetime, timedelta

app = Flask(__name__)
init_db()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register')
def register():
    return render_template('register.html')

@app.route('/attendance')
def attendance():
    return render_template('attendance.html')

@app.route('/dashboard')
def dashboard():
    return render_template('dashboard.html')

@app.route('/students')
def students():
    return render_template('students.html')

@app.route('/alerts')
def alerts():
    return render_template('alerts.html')

@app.route('/api/register', methods=['POST'])
def api_register():
    data = request.get_json()
    success, message = register_student(
        name=data['name'],
        student_id=data['student_id'],
        class_name=data.get('class_name', ''),
        faculty=data.get('faculty', ''),
        frames_b64=data['frames']
    )
    return jsonify({'success': success, 'message': message})

@app.route('/video_feed')
def video_feed():
    return Response(generate_frames(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/api/reload_students')
def api_reload():
    count = reload_students()
    return jsonify({'count': count})

@app.route('/api/stop_camera')
def api_stop():
    release_camera()
    return jsonify({'ok': True})

@app.route('/api/attendance_log')
def api_log():
    return jsonify(attendance_log)

@app.route('/api/stats')
def api_stats():
    stats = get_dashboard_stats()
    conn = get_connection()
    cursor = conn.cursor()
    labels, data = [], []
    for i in range(6, -1, -1):
        d = (datetime.now() - timedelta(days=i)).strftime('%Y-%m-%d')
        cursor.execute("SELECT COUNT(DISTINCT student_id) as c FROM attendance WHERE date=?", (d,))
        row = cursor.fetchone()
        labels.append(d[5:])
        data.append(row['c'] if row else 0)
    conn.close()
    stats['chart_labels'] = labels
    stats['chart_data'] = data
    return jsonify(stats)

@app.route('/api/history')
def api_history():
    date = request.args.get('date')
    rows = get_attendance_history(date=date)
    return jsonify(rows)

@app.route('/api/export')
def api_export():
    date = request.args.get('date')
    path = export_excel(date=date)
    return send_file(path, as_attachment=True,
                     download_name=f'diemdanh_{date or "tatca"}.xlsx')

@app.route('/api/students')
def api_students():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT s.*, COUNT(a.id) as attendance_count
        FROM students s
        LEFT JOIN attendance a ON s.student_id = a.student_id
        GROUP BY s.id ORDER BY s.created_at DESC
    ''')
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    for r in rows:
        r.pop('encoding', None)
    return jsonify(rows)

@app.route('/api/students/<student_id>', methods=['DELETE'])
def api_delete_student(student_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM students WHERE student_id=?", (student_id,))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})
@app.route('/api/schedules', methods=['POST'])
def api_create_schedule():
    d = request.get_json()
    from app.supabase_client import get_supabase
    db = get_supabase()
    res = db.table('schedules').insert({
        'section_id': d['section_id'],
        'day_of_week': d['day_of_week'],
        'start_time': d['start_time'],
        'end_time': d['end_time'],
        'late_threshold_minutes': d.get('late_threshold_minutes', 15)
    }).execute()
    return jsonify(res.data[0] if res.data else {})
@app.route('/api/alerts')
def api_alerts():
    return jsonify(get_alerts())

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)