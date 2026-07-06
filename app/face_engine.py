import cv2
import numpy as np
import threading
import json
from deepface import DeepFace
from app.face_recognize import load_all_encodings, recognize_face
from app.models import mark_attendance, save_alert
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont

# ─── BIẾN TOÀN CỤC ĐỒNG BỘ HỆ THỐNG ──────────────────────
camera = None
students_db = []
attendance_log = []
tracked_ids = {} 
unknown_frame_count = 0
UNKNOWN_THRESHOLD = 8

recognition_result = {
    'label': '',
    'color': (128, 128, 128),
    'student_db_id': None,
    'student_code': None,
    'student_name': None,
    'score': 0
}
recognition_lock = threading.Lock()
is_recognizing = False  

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
    print(f"[+] Đã nạp {len(students_db)} sinh viên từ Supabase vào RAM.")
    return len(students_db)

def put_vietnamese_text(img, text, position, font_size, color):
    """Vẽ chữ tiếng Việt có dấu bằng Pillow tránh lỗi font OpenCV"""
    img_pil = Image.fromarray(img)
    draw = ImageDraw.Draw(img_pil)
    try:
        font = ImageFont.truetype("arial.ttf", font_size)
    except:
        font = ImageFont.load_default()
    
    color_rgb = (color[2], color[1], color[0])
    draw.text(position, text, font=font, fill=color_rgb)
    return np.array(img_pil)

def recognize_in_background(frame_bgr, section_id, schedule_id):
    """Xử lý DeepFace trên luồng phụ độc lập (Thread ngầm)"""
    global is_recognizing, unknown_frame_count, attendance_log, tracked_ids
    is_recognizing = True
    
    # Thực hiện trích xuất và so khớp vector trên RAM
    student, score = recognize_face(frame_bgr, students_db)
    
    with recognition_lock:
        if student:
            recognition_result['label'] = f"{student['name']} ({score:.0%})"
            recognition_result['color'] = (0, 200, 0) # Khung xanh lá khi đúng sinh viên
            recognition_result['student_db_id'] = student['id']
            recognition_result['student_code'] = student['student_code']
            recognition_result['student_name'] = student['name']
            recognition_result['score'] = score
            unknown_frame_count = 0
            
            student_db_id = student['id']          # UUID dùng làm khóa chính/khóa ngoại Supabase
            student_code = student['student_code']   # MSSV dùng làm key chống spam trên RAM
            now_ts = datetime.now().timestamp()
            
            # Khống chế chống spam điểm danh liên tục (30 giây mỗi sinh viên)
            if now_ts - tracked_ids.get(student_code, 0) > 30:
                # ĐỒNG BỘ: Đảm bảo có chọn lớp học phần và ca học từ Frontend xuống
                if section_id and schedule_id:
                    try:
                        # Gọi hàm mark_attendance mới từ models.py để nhận về tuple 3 tham số (success, status, s_info)
                        success, status, s_info = mark_attendance(student_db_id, section_id, schedule_id, score)
                        
                        if success and s_info:
                            # Ghi nhận mốc thời gian điểm danh của sinh viên này trên RAM
                            tracked_ids[student_code] = now_ts
                            sl = ' ✓ Đúng giờ' if status == 'present' else ' ⚠ Muộn'
                            
                            # Đẩy bản ghi log điểm danh mới nhất lên đầu danh sách hiển thị cho Frontend
                            attendance_log.insert(0, {
                                'name': s_info['full_name'],
                                'code': s_info['student_code'],
                                'time': datetime.now().strftime('%H:%M:%S'),
                                'status': status,
                                'status_label': sl,
                                'score': f"{score:.0%}"
                            })
                            if len(attendance_log) > 20:
                                attendance_log.pop()
                        else:
                            print(f"[-] Không thể ghi nhận. Trạng thái phản hồi: {status}")
                    except Exception as e:
                        print(f"[-] Thất bại khi ghi nhận điểm danh. Lỗi thực tế: {e}")
        else:
            recognition_result['label'] = "Người lạ!"
            recognition_result['color'] = (0, 0, 220) # Khung đỏ khi phát hiện người lạ
            recognition_result['student_db_id'] = None
            recognition_result['student_code'] = None
            recognition_result['student_name'] = None
            unknown_frame_count += 1
            
            # Kích hoạt hệ thống chụp ảnh lưu nhật ký cảnh báo nếu người lạ đứng lâu
            if unknown_frame_count >= UNKNOWN_THRESHOLD:
                try:
                    save_alert("Phát hiện người lạ trước camera")
                except:
                    pass
                unknown_frame_count = 0
                
    is_recognizing = False

def generate_frames(section_id=None, schedule_id=None):
    global students_db, attendance_log
    cam = get_camera()
    frame_count = 0
    
    while True:
        success, frame = cam.read()
        if not success:
            break
            
        frame_count += 1
        display = frame.copy()
        
        # Tách luồng xử lý AI (cứ mỗi 5 frames camera chạy trích xuất 1 lần)
        if frame_count % 5 == 0 and not is_recognizing and len(students_db) > 0:
            small_frame = cv2.resize(frame, (320, 240))
            t = threading.Thread(
                target=recognize_in_background,
                args=(small_frame, section_id, schedule_id),
                daemon=True
            )
            t.start()
            
        h, w = display.shape[:2]
        with recognition_lock:
            current_label = recognition_result['label']
            current_color = recognition_result['color']
            
        # Vẽ bounding box quét trung tâm camera
        cv2.rectangle(display, (w//2-130, h//2-130), (w//2+130, h//2+130), current_color, 2)
        
        # Hiển thị nhãn tên tiếng Việt có dấu chuẩn UI
        if current_label:
            cv2.rectangle(display, (w//2-130, h//2-165), (w//2+130, h//2-130), current_color, -1)
            display = put_vietnamese_text(
                img=display, 
                text=current_label, 
                position=(w//2-120, h//2-160), 
                font_size=18, 
                color=(255, 255, 255)
            )
                        
        # Hiển thị đồng hồ hệ thống dưới góc phải video
        now_str = datetime.now().strftime('%H:%M:%S')
        cv2.putText(display, now_str, (w-110, h-12),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (200, 200, 200), 1)
                    
        ret, buffer = cv2.imencode('.jpg', display, [cv2.IMWRITE_JPEG_QUALITY, 80])
        yield (b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')