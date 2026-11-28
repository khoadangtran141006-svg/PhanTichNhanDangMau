"""Cong cu chan doan: xem tung tang loc cua nhan dien dien thoai.

Chay:  python debug_phone.py      (nhan Q de thoat)

Moi khung hinh in ra: YOLO co thay vat the nao khong, do tin cay cua YOLO,
va xac suat CNN. Tu do biet minh bi mat o tang nao (YOLO khong thay /
CNN tu choi).
"""
import cv2
from pathlib import Path
from ultralytics import YOLO

from modules.phone_classifier import PhoneClassifier
from modules.phone_detector import PhoneDetector

root = Path(__file__).resolve().parent
model = YOLO(str(root / "yolov8n.pt"))
detector = PhoneDetector(model=model, confidence=0.05)
classifier = detector.classifier
classifier.load_model()

cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
n = 0
while True:
    ok, frame = cap.read()
    if not ok:
        break
    n += 1
    results = model.predict(frame, classes=[0, 67], conf=0.05,
                            imgsz=640, device="cpu", verbose=False)
    phones = detector.parse_results(results)
    persons = detector._person_phone_proposals(results, frame)

    lines = []
    for tag, boxes, pad in (("PHONE-YOLO", phones, 0.20),
                            ("PERSON-BOX", persons, 0.45)):
        for b in boxes:
            crop = detector._crop_candidate(frame, b, padding=pad)
            pred = classifier.predict(crop) if crop is not None else None
            p = pred["phone_probability"] if pred else -1
            lines.append(f"{tag} yolo={b[4]:.2f} cnn={p:.2f}")
            x1, y1, x2, y2 = b[:4]
            color = (0, 255, 0) if tag == "PHONE-YOLO" else (255, 128, 0)
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
    if not phones:
        lines.append("YOLO khong thay class cell phone nao")
    if n % 5 == 0:
        print(" | ".join(lines))
    for i, t in enumerate(lines):
        cv2.putText(frame, t, (10, 25 + 22 * i),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
    cv2.imshow("debug_phone", frame)
    if cv2.waitKey(1) & 0xFF in (ord("q"), ord("Q")):
        break
cap.release()
cv2.destroyAllWindows()
