from ultralytics import YOLO
import cv2
import math

# Load model hasil training
model = YOLO("best.pt")
classNames = model.names
print("Daftar kelas di dalam model:", classNames)

cap = cv2.VideoCapture(0)
cap.set(3, 640)
cap.set(4, 480)

while True:
    success, img = cap.read()
    if not success:
        break

    results = model(img, stream=True, conf=0.75, verbose=False)

    for r in results:
        for box in r.boxes:
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            confidence = math.ceil((box.conf[0] * 100)) / 100
            cls = int(box.cls[0])
            label = classNames[cls]

            # Gambar kotak & tampilkan label + nilai confidence
            cv2.rectangle(img, (x1, y1), (x2, y2), (255, 0, 255), 3)
            cv2.putText(img, f"{label} ({confidence})", (x1, y1 - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 0, 0), 2)

            if confidence > 0.70:
                print(f"TERDETEKSI KUAT: {label} | Confidence: {confidence}")

    cv2.imshow("Test Model YOLO", img)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()