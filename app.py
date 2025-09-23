from flask import Flask, Response, jsonify
from flask_sock import Sock
from flask_cors import CORS  # <-- TAMBAHAN: Impor library CORS
import cv2
from ultralytics import YOLO
import json
import numpy as np
import mysql.connector
from datetime import datetime

# --- Konfigurasi ---
app = Flask(__name__)
CORS(app)  # <-- TAMBAHAN: Terapkan CORS ke aplikasi Flask Anda
sock = Sock(app)
model = YOLO('yolov8n.pt')

# --- Konfigurasi Database ---
db_config = {
    'host': 'localhost',
    'user': 'root',
    'password': '',
    'database': 'cctv_db'
}

def get_db_connection():
    """Mendapatkan koneksi ke database."""
    try:
        return mysql.connector.connect(**db_config)
    except mysql.connector.Error as err:
        print(f"Error connecting to database: {err}")
        return None

# Kumpulan klien WebSocket yang terhubung
clients = set()
# Variabel global untuk melacak status deteksi pada frame sebelumnya
person_detected_in_previous_frame = False

# --- Fungsi untuk Menyiarkan Video & Data ---
def generate_video_and_stats():
    """Generator untuk stream video dan mengirim data statistik via WebSocket."""
    global person_detected_in_previous_frame

    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("Error: Tidak bisa membuka webcam.")
        # Buat frame placeholder jika kamera tidak ditemukan
        placeholder = np.zeros((480, 640, 3), dtype=np.uint8)
        cv2.putText(placeholder, 'Camera Not Found', (100, 240),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255), 2)
        while True:
            ret, buffer = cv2.imencode('.jpg', placeholder)
            frame_bytes = buffer.tobytes()
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')

    while True:
        success, frame = cap.read()
        if not success:
            break

        # Lakukan pelacakan objek (khusus kelas 'person')
        results = model.track(frame, classes=0, persist=True, verbose=False)
        annotated_frame = results[0].plot()

        human_count = len(results[0].boxes)
        current_frame_has_person = human_count > 0

        room_status = "NOT CLEAR" if current_frame_has_person else "CLEAR"

        # Simpan ke database hanya saat ada perubahan status dari 'CLEAR' ke 'NOT CLEAR'
        if current_frame_has_person and not person_detected_in_previous_frame:
            conn = get_db_connection()
            if conn:
                cursor = conn.cursor()
                query = ("INSERT INTO detection_events (timestamp, human_count, room_status) "
                         "VALUES (%s, %s, %s)")
                cursor.execute(query, (datetime.now(), human_count, room_status))
                conn.commit()
                cursor.close()
                conn.close()

        person_detected_in_previous_frame = current_frame_has_person

        # Ambil total deteksi dari database
        conn = get_db_connection()
        total_detections = 0
        if conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(id) FROM detection_events")
            result = cursor.fetchone()
            if result:
                total_detections = result[0]
            cursor.close()
            conn.close()

        # Siapkan data statistik untuk dikirim via WebSocket
        stats_data = {
            "room_status": room_status,
            "human_count": human_count,
            "total_detections": total_detections
        }

        # Kirim data ke semua klien WebSocket yang terhubung
        for client in list(clients):
            try:
                client.send(json.dumps(stats_data))
            except Exception:
                clients.remove(client)

        # Encode frame video untuk streaming
        ret, buffer = cv2.imencode('.jpg', annotated_frame)
        if not ret:
            continue

        frame_bytes = buffer.tobytes()
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')

    cap.release()

# --- Rute API (Hanya Endpoint Data) ---

@app.route('/video_feed')
def video_feed():
    """Endpoint untuk streaming video dari kamera."""
    return Response(generate_video_and_stats(), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/api/detection_trends')
def detection_trends():
    """Endpoint API untuk memberikan data tren deteksi 24 jam terakhir."""
    conn = get_db_connection()
    if not conn:
        return jsonify({"error": "Database connection failed"}), 500
    
    cursor = conn.cursor(dictionary=True)
    query = """
        SELECT DATE_FORMAT(timestamp, '%H:00') as hour, COUNT(id) as count
        FROM detection_events
        WHERE timestamp >= NOW() - INTERVAL 24 HOUR
        GROUP BY HOUR(timestamp)
        ORDER BY HOUR(timestamp) ASC;
    """
    cursor.execute(query)
    data = cursor.fetchall()
    cursor.close()
    conn.close()
    
    # Siapkan data untuk Chart.js
    labels = [f"{h:02d}:00" for h in range(24)]
    counts = {label: 0 for label in labels}
    for row in data:
        counts[row['hour']] = row['count']
    
    chart_data = {"labels": labels, "data": list(counts.values())}
    return jsonify(chart_data)

@sock.route('/stats_feed')
def stats_feed(ws):
    """Endpoint WebSocket untuk menerima koneksi dari klien."""
    clients.add(ws)
    try:
        while True:
            message = ws.receive()
    finally:
        clients.remove(ws)

# --- Menjalankan Aplikasi ---
if __name__ == '__main__':
    # debug=False direkomendasikan untuk environment produksi
    app.run(host='0.0.0.0', port=5000, debug=False)