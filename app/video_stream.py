import cv2
import numpy as np
from app.face_recognize import load_all_encodings, recognize_face, mark_attendance
from app.alert import save_alert
from datetime import datetime

camera = None
students_db = []
attendance_log = []
unknown_frame_count = 0
UNKNOWN_THRESHOLD = 8

def get_camera():
    global camera
    if camera is None or not camera.isOpened():
        camera = cv2.VideoCapture(0)
        camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    return camera

def release_camera():
    global camera
    if camera:
        camera.release()
        camera = None

def reload_students():
    global students_db
    students_db = load_all_encodings()
    return len(students_db)

def generate_frames():
    global students_db, attendance_log, unknown_frame_count
    cam = get_camera()
    frame_count = 0
    last_label = ""
    last_color = (128, 128, 128)

    while True:
        success, frame = cam.read()
        if not success:
            break

        frame_count += 1
        display = frame.copy()

        if frame_count % 3 == 0 and len(students_db) > 0:
            small = cv2.resize(frame, (0, 0), fx=0.5, fy=0.5)
            student, score = recognize_face(small, students_db)

            if student:
                last_label = f"{student['name']} ({score:.0%})"
                last_color = (0, 200, 0)
                unknown_frame_count = 0
                is_new = mark_attendance(student['student_id'], student['name'])
                if is_new:
                    attendance_log.append({
                        'name': student['name'],
                        'student_id': student['student_id'],
                        'time': datetime.now().strftime('%H:%M:%S')
                    })
                    if len(attendance_log) > 20:
                        attendance_log.pop(0)
            else:
                last_label = "Nguoi la!"
                last_color = (0, 0, 220)
                unknown_frame_count += 1
                if unknown_frame_count == UNKNOWN_THRESHOLD:
                    save_alert(frame_bgr=frame, description="Phat hien nguoi la truoc camera")
                    unknown_frame_count = 0

        h, w = display.shape[:2]
        cv2.rectangle(display, (w//2-130, h//2-130), (w//2+130, h//2+130), last_color, 2)

        if last_label:
            (tw, th), _ = cv2.getTextSize(last_label, cv2.FONT_HERSHEY_SIMPLEX, 0.8, 2)
            cv2.rectangle(display, (10, 8), (tw+20, th+20), last_color, -1)
            cv2.putText(display, last_label, (15, th+12),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255,255,255), 2)

        now = datetime.now().strftime('%H:%M:%S')
        cv2.putText(display, now, (w-110, h-12),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.55, (200,200,200), 1)

        ret, buffer = cv2.imencode('.jpg', display, [cv2.IMWRITE_JPEG_QUALITY, 80])
        yield (b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')