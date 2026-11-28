from pathlib import Path
from typing import List, Optional, Tuple

from modules.phone_classifier import PhoneClassifier


class PhoneDetector:
    """Detect phone candidates with YOLOv8 and verify them with MobileNetV3.

    YOLO class 67 (COCO: cell phone) proposes candidate bounding boxes.
    Each candidate crop must be verified by a trained PhoneClassifier. If the
    classifier is unavailable, candidates are rejected rather than treated as
    confirmed phones.

    Detection tuple format:
        (x1, y1, x2, y2, confidence)

    Candidate tuples contain YOLO confidence; confirmed tuples contain CNN
    phone probability.
    """

    PHONE_CLASS_ID = 67
    PERSON_CLASS_ID = 0

    # YOLO tu tin cao (class 67) duoc chap nhan ngay, CNN chi co quyen phu
    # quyet khi no that su chac day khong phai dien thoai. Cach nay giup bat
    # dien thoai ngay khi vua vao khung hinh du CNN (huan luyen it anh) con
    # do du.
    STRONG_YOLO_CONFIDENCE = 0.45
    CNN_VETO_PROBABILITY = 0.20

    def __init__(
        self,
        model_path: Optional[str] = None,
        confidence: float = 0.25,
        model=None,
        classifier_path: Optional[str] = None,
        classifier_threshold: float = 0.50,
        classifier=None,
        use_classifier_if_available: bool = True,
    ) -> None:

        self.confidence = float(confidence)
        self.model = model
        self.use_classifier_if_available = bool(
            use_classifier_if_available
        )

        project_root = Path(__file__).resolve().parent.parent

        self.model_path = (
            Path(model_path)
            if model_path is not None
            else project_root / "yolov8n.pt"
        )

        if classifier is not None:
            self.classifier = classifier
        else:
            self.classifier = PhoneClassifier(
                model_path=classifier_path,
                threshold=classifier_threshold,
            )

        self._fallback_warning_shown = False

    @property
    def classifier_ready(self) -> bool:
        """Kiểm tra CNN đã tải trọng số thành công hay chưa."""

        return bool(
            getattr(self.classifier, "ready", False)
        )

    def load_model(self) -> None:
        """Load YOLO nếu chưa được truyền model dùng chung."""

        if self.model is not None:
            return

        if not self.model_path.is_file():
            raise FileNotFoundError(
                f"Không tìm thấy YOLO model: {self.model_path}"
            )

        from ultralytics import YOLO

        self.model = YOLO(str(self.model_path))

        print("[INFO] YOLO Phone Detector Loaded")

    def load_classifier(self) -> bool:
        """Thử tải CNN để xác minh ứng viên YOLO."""

        if not self.use_classifier_if_available:
            return False

        try:
            return bool(
                self.classifier.load_model()
            )

        except Exception as error:
            print(f"[WARNING] Không tải được Phone CNN: {error}")

            return False

    def parse_results(
        self,
        results
    ) -> List[Tuple[int, int, int, int, float]]:
        """Lấy các ứng viên cell phone từ kết quả YOLO."""

        candidates = []

        if results is None:
            return candidates

        if not isinstance(results, (list, tuple)):
            results = [results]

        for result in results:

            boxes = getattr(result, "boxes", None)

            if boxes is None:
                continue

            for box in boxes:

                try:
                    class_id = int(
                        box.cls[0].item()
                    )

                    if class_id != self.PHONE_CLASS_ID:
                        continue

                    yolo_confidence = float(
                        box.conf[0].item()
                    )

                    if yolo_confidence < self.confidence:
                        continue

                    x1, y1, x2, y2 = (
                        box.xyxy[0].tolist()
                    )

                    candidates.append(
                        (
                            int(x1),
                            int(y1),
                            int(x2),
                            int(y2),
                            yolo_confidence,
                        )
                    )

                except (
                    AttributeError,
                    IndexError,
                    TypeError,
                    ValueError
                ) as error:

                    print(
                        "[WARNING] Bỏ qua kết quả YOLO không hợp lệ: "
                        f"{error}"
                    )

        return candidates

    def _person_phone_proposals(self, results, frame):
        """Use compact YOLO person boxes as extra phone-classifier crops.

        Phones held close to the camera are sometimes detected as a person.
        Expanded crops recover the part of the phone that can fall outside the
        imperfect person box.
        """
        height, width = frame.shape[:2]
        frame_area = float(height * width)
        proposals = []
        if not isinstance(results, (list, tuple)):
            results = [results]

        for result in results:
            boxes = getattr(result, "boxes", None)
            if boxes is None:
                continue
            for box in boxes:
                try:
                    if int(box.cls[0].item()) != self.PERSON_CLASS_ID:
                        continue
                    confidence = float(box.conf[0].item())
                    x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                    box_w, box_h = x2 - x1, y2 - y1
                    area_ratio = (box_w * box_h) / frame_area
                    aspect = box_w / max(1, box_h)
                    if (confidence < 0.15 or box_w < 30 or box_h < 40
                            or not 0.25 <= aspect <= 1.60
                            or not 0.005 <= area_ratio <= 0.55):
                        continue
                    proposals.append((x1, y1, x2, y2, confidence))
                except (AttributeError, IndexError, TypeError, ValueError):
                    continue
        return proposals

    @staticmethod
    def _crop_candidate(
        frame,
        candidate,
        padding: float = 0.20
    ):
        """Cắt vùng vật thể YOLO và thêm một ít vùng xung quanh."""

        if frame is None or getattr(frame, "size", 0) == 0:
            return None

        height, width = frame.shape[:2]

        x1, y1, x2, y2, _ = candidate

        box_width = int(x2) - int(x1)
        box_height = int(y2) - int(y1)

        if box_width <= 1 or box_height <= 1:
            return None

        pad_x = int(box_width * padding)
        pad_y = int(box_height * padding)

        left = max(0, int(x1) - pad_x)
        top = max(0, int(y1) - pad_y)

        right = min(width, int(x2) + pad_x)
        bottom = min(height, int(y2) + pad_y)

        if right <= left or bottom <= top:
            return None

        crop = frame[top:bottom, left:right]

        if crop.size == 0:
            return None

        return crop.copy()

    @staticmethod
    def _deduplicate(detections, iou_threshold: float = 0.50):
        """Keep the strongest box when YOLO class proposals overlap."""
        kept = []
        for detection in sorted(detections, key=lambda item: item[4], reverse=True):
            x1, y1, x2, y2, _ = detection
            duplicate = False
            for other in kept:
                ox1, oy1, ox2, oy2, _ = other
                ix1, iy1 = max(x1, ox1), max(y1, oy1)
                ix2, iy2 = min(x2, ox2), min(y2, oy2)
                intersection = max(0, ix2 - ix1) * max(0, iy2 - iy1)
                area_a = max(0, x2 - x1) * max(0, y2 - y1)
                area_b = max(0, ox2 - ox1) * max(0, oy2 - oy1)
                union = area_a + area_b - intersection
                if union and intersection / union >= iou_threshold:
                    duplicate = True
                    break
            if not duplicate:
                kept.append(detection)
        return kept

    def detect_phone(self, frame, results=None):
        """Return CNN-confirmed phones from phone and person-class proposals."""

        if frame is None or getattr(frame, "size", 0) == 0:
            return []

        # Nếu không có kết quả YOLO được truyền vào,
        # tự chạy YOLO độc lập.
        if results is None:

            self.load_model()

            results = self.model.predict(
                source=frame,
                classes=[self.PHONE_CLASS_ID],
                conf=self.confidence,
                imgsz=640,
                device="cpu",
                verbose=False,
            )

        # Bước 1: Lấy ứng viên điện thoại từ YOLO.
        candidates = self.parse_results(results)
        person_proposals = self._person_phone_proposals(results, frame)

        if not candidates and not person_proposals:
            return []

        # A YOLO proposal alone is not reliable enough to report a phone.

        # Require the phone/not-phone classifier to confirm both direct phone
        # detections and person-class proposals. Raw YOLO class 67 detections
        # alone can include computer mice and other small objects.

        if not self.load_classifier():

            if not self._fallback_warning_shown:

                print(
                    "[WARNING] Phone CNN unavailable; ignoring YOLO "
                    "candidates to avoid false positives. Train "
                    "models/phone_classifier.pth to enable verification."
                )

                self._fallback_warning_shown = True

            return []

        # Class 67 candidates and person-class fallback boxes both go through
        # the phone CNN; the lower threshold favors recall for small phones.
        # CNN confirms both COCO phone proposals and plausible class-0 boxes,
        # since the base detector can mistake a phone held close to camera for
        # a person.
        confirmed = []
        direct_candidates = set(candidates)
        for candidate in candidates + person_proposals:

            crop = self._crop_candidate(
                frame,
                candidate
            )

            if crop is None:
                continue

            prediction = self.classifier.predict(crop)

            if prediction is None:
                continue

            phone_probability = float(
                prediction.get("phone_probability", 0.0)
            )
            threshold = getattr(self.classifier, "threshold", 0.15)
            x1, y1, x2, y2, yolo_conf = candidate

            cnn_accepts = phone_probability >= threshold
            yolo_accepts = (
                candidate in direct_candidates
                and yolo_conf >= self.STRONG_YOLO_CONFIDENCE
                and phone_probability >= self.CNN_VETO_PROBABILITY
            )

            if not (cnn_accepts or yolo_accepts):
                continue

            confirmed.append((x1, y1, x2, y2, phone_probability))

        # YOLO often boxes only a portion of a close phone as "person". Expand
        # the crop substantially so the CNN sees the whole handset.
        for candidate in person_proposals:
            crop = self._crop_candidate(frame, candidate, padding=0.45)

            if crop is None:
                continue

            prediction = self.classifier.predict(crop)

            if prediction is None:
                # CNN lỗi khi dự đoán thì không xác nhận
                # vật thể là điện thoại.
                continue

            phone_probability = float(
                prediction.get("phone_probability", 0.0)
            )
            if phone_probability < getattr(self.classifier, "threshold", 0.15):
                continue

            x1, y1, x2, y2, _ = candidate
            height, width = frame.shape[:2]
            pad_x = int((x2 - x1) * 0.45)
            pad_y = int((y2 - y1) * 0.45)
            confirmed.append((
                max(0, x1 - pad_x),
                max(0, y1 - pad_y),
                min(width, x2 + pad_x),
                min(height, y2 + pad_y),
                phone_probability,
            ))

        return self._deduplicate(confirmed)