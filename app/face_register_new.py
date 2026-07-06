import cv2
import numpy as np
import base64
import json
from deepface import DeepFace
# Import client supabase từ dự án của bạn
from app.supabase_client import supabase  

def get_face_encoding(image_bgr):
    try:
        # SỬA LỖI HỆ MÀU: Chuyển từ BGR (OpenCV) sang RGB (DeepFace)
        image_rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
        
        result = DeepFace.represent(
            img_path=image_rgb,
            model_name="Facenet",
            enforce_detection=True,
            detector_backend="opencv"
        )
        return np.array(result[0]['embedding'])
    except Exception as e:
        print(f"[-] Lỗi trích xuất một gương mặt: {e}")
        return None

def register_student(name, student_id, class_name, faculty, frames_b64):
    encodings = []

    for index, frame_b64 in enumerate(frames_b64):
        try:
            # Giải mã dữ liệu ảnh Base64 gửi từ Web lên
            img_data = base64.b64decode(frame_b64.split(',')[1])
            np_arr = np.frombuffer(img_data, np.uint8)
            frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
            
            encoding = get_face_encoding(frame)
            if encoding is not None:
                encodings.append(encoding)
        except Exception as e:
            print(f"[-] Lỗi giải mã Base64 ở ảnh thứ {index}: {e}")
            continue

    if len(encodings) < 5:
        return False, f"Chỉ nhận được {len(encodings)} ảnh hợp lệ, cần ít nhất 5 ảnh rõ mặt. Hãy thử lại!"

    # Tính trung bình cộng các vector mẫu thu về
    avg_encoding = np.mean(encodings, axis=0)
    
    # Chuyển mảng numpy sang định dạng list và ép thành chuỗi JSON string để lưu trữ
    encoding_list = avg_encoding.tolist()
    encoding_json = json.dumps(encoding_list)

    try:
        # ĐỒNG BỘ TÊN CỘT: Map chính xác 100% với bảng public.students trên Supabase
        student_data = {
            "student_code": student_id,   # Cột mã số sinh viên
            "full_name": name,            # Cột họ và tên
            "class_name": class_name,     # Cột tên lớp
            "faculty": faculty,           # Cột khoa
            "face_encoding": encoding_json # Cột lưu trữ vector đặc trưng
        }
        
        # Thực hiện cập nhật hoặc chèn mới (Upsert) dựa trên khóa trùng lặp student_code
        supabase.table("students").upsert(student_data, on_conflict="student_code").execute()
        return True, f"Đã đăng ký thành công sinh viên {name} với {len(encodings)} ảnh mẫu ổn định!"
        
    except Exception as e:
        print(f"[-] Lỗi ghi lên Supabase: {str(e)}")
        return False, f"Lỗi đồng bộ dữ liệu đám mây: {str(e)}"