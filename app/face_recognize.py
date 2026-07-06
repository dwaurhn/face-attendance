import cv2
import numpy as np
import json
from deepface import DeepFace
from app.supabase_client import supabase
from datetime import datetime

def load_all_encodings():
    """Tải toàn bộ sinh viên đã đăng ký từ Supabase về RAM"""
    try:
        # BỔ SUNG: Lấy thêm trường id (UUID) để phục vụ điểm danh
        response = supabase.table("students").select("id, student_code, full_name, face_encoding").execute()
        
        students = []
        for row in response.data:
            if row['face_encoding']:
                try:
                    # Giải mã chuỗi JSON TEXT ngược lại thành danh sách số thực
                    encoding = json.loads(row['face_encoding'])
                    students.append({
                        'id': row['id'], # Cung cấp id khóa chính UUID cho face_engine
                        'student_code': row['student_code'],
                        'name': row['full_name'],
                        'encoding': np.array(encoding)
                    })
                except Exception as e:
                    print(f"[-] Bỏ qua 1 dòng lỗi mã hóa vector: {e}")
                    continue
        print(f"[+] Hệ thống đã nạp thành công {len(students)} sinh viên vào RAM.")
        return students
    except Exception as e:
        print(f"[-] Lỗi khi kết nối lấy dữ liệu từ Supabase: {e}")
        return []

def cosine_similarity(a, b):
    """Tính toán khoảng cách góc Cosine giữa hai vector khuôn mặt"""
    return np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))

def recognize_face(frame_bgr, students, threshold=0.45):
    """Nhận diện khuôn mặt cắt từ camera thời gian thực"""
    try:
        # SỬA LỖI HỆ MÀU: Chuyển đổi từ BGR (OpenCV) sang RGB (DeepFace)
        frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)

        result = DeepFace.represent(
            img_path=frame_rgb,
            model_name="Facenet",
            enforce_detection=True,
            detector_backend="opencv"
        )
        encoding = np.array(result[0]['embedding'])
    except:
        return None, 0

    best_match = None
    best_score = -1

    # Quét vòng lặp so khớp cực nhanh trực tiếp trên RAM
    for student in students:
        score = cosine_similarity(encoding, student['encoding'])
        if score > best_score:
            best_score = score
            best_match = student

    # Đối với Facenet + Cosine, mức >= 0.45 là chính xác
    if best_score >= threshold:
        return best_match, best_score
    return None, best_score