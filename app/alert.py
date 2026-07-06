from app.database import get_connection
from datetime import datetime
import cv2, os, base64, numpy as np

ALERT_DIR = os.path.join('static', 'alerts')
os.makedirs(ALERT_DIR, exist_ok=True)

def save_alert(frame_bgr=None, description="Nguoi la xuat hien"):
    conn = get_connection()
    cursor = conn.cursor()
    image_path = None

    if frame_bgr is not None:
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"alert_{timestamp}.jpg"
        image_path = os.path.join(ALERT_DIR, filename)
        cv2.imwrite(image_path, frame_bgr)

    cursor.execute('''
        INSERT INTO alerts (description, image_path, timestamp)
        VALUES (?, ?, ?)
    ''', (description, image_path, datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
    conn.commit()
    conn.close()

def get_alerts(limit=50):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM alerts ORDER BY timestamp DESC LIMIT ?", (limit,))
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows