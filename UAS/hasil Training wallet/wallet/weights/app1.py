import time
import math
import cv2
import serial as s
from ultralytics import YOLO

# --- KONFIGURASI ---
PORT = "COM9"          # Sesuaikan dengan port COM ESP32 di Device Manager
BAUDRATE = 115200
MODEL_PATH = "best.pt"  # Pastikan nama file sesuai model hasil training wallet
TARGET_CLASS = "wallet" # Sesuaikan dengan output 'Daftar kelas' saat program jalan
CONF_THRESHOLD = 0.65   # Naikkan ke 0.80 jika wajah masih sering terdeteksi

# --- KONEKSI SERIAL KE ESP32 ---
try:
    ser = s.Serial(PORT, BAUDRATE, timeout=1)
    time.sleep(2)  # Beri jeda agar ESP32 selesai inisialisasi serial
    ser.write(b'0')  # Pastikan robot diam saat program baru mulai
    print(f"Terhubung ke {PORT} pada {BAUDRATE} baudrate.")
except Exception as e:
    print(f"Gagal membuka port {PORT}: {e}")
    exit()

# --- INISIALISASI WEBCAM & MODEL YOLO ---
cap = cv2.VideoCapture(0)
cap.set(3, 640)
cap.set(4, 480)

model = YOLO(MODEL_PATH)
classNames = model.names
print("Daftar kelas dalam model:", classNames)

last_cmd = b'0'  # Menyimpan status terakhir agar tidak spam perintah ke ESP32

while True:
    success, img = cap.read()
    if not success:
        break

    results = model(img, stream=True, conf=CONF_THRESHOLD, verbose=False)
    wallet_detected = False

    for r in results:
        for box in r.boxes:
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            confidence = math.ceil((box.conf[0] * 100)) / 100
            cls = int(box.cls[0])
            label = classNames[cls]

            # Gambar bounding box dan tampilkan nama kelas + confidence
            cv2.rectangle(img, (x1, y1), (x2, y2), (255, 0, 255), 3)
            cv2.putText(img, f"{label} {confidence}", (x1, y1 - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 0, 0), 2)

            if label.lower() == TARGET_CLASS.lower() and confidence >= CONF_THRESHOLD:
                wallet_detected = True

    # Logika gerak: Maju ('1') jika wallet terdeteksi, Berhenti ('0') jika hilang
    target_cmd = b'1' if wallet_detected else b'0'
    if target_cmd != last_cmd:
        ser.write(target_cmd)
        last_cmd = target_cmd
        status = "MAJU (1) - Wallet terdeteksi" if target_cmd == b'1' else "BERHENTI (0) - Tidak ada wallet"
        print(f"Kirim ke robot: {status}")

    cv2.imshow('Webcam Robot YOLO', img)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        ser.write(b'0')
        break

cap.release()
cv2.destroyAllWindows()
ser.close()