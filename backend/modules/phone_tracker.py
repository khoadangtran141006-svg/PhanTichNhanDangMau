import time
from typing import Callable, List, Optional, Tuple

Detection = Tuple[int, int, int, int, float]


class PhoneTracker:
    """Giu ket qua dien thoai on dinh theo thoi gian (hysteresis).

    - Vao nhanh: chi can 1 lan phat hien la hien ngay (nhay khi vua dua vao).
    - Ra cham: khi mat vai frame, van giu lan phat hien cuoi trong
      `hold_seconds` roi moi coi la het dien thoai. Nhờ vậy thanh trang thai
      khong nhay Detected/None va moi lan cam dien thoai chi tinh 1 vi pham.
    """

    def __init__(
        self,
        hold_seconds: float = 1.5,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.hold_seconds = float(hold_seconds)
        self._clock = clock
        self._last: List[Detection] = []
        self._last_seen: Optional[float] = None

    def update(
        self,
        detections: List[Detection],
        now: Optional[float] = None,
    ) -> List[Detection]:
        now = self._clock() if now is None else now

        if detections:
            self._last = list(detections)
            self._last_seen = now
            return list(detections)

        if (
            self._last
            and self._last_seen is not None
            and now - self._last_seen <= self.hold_seconds
        ):
            return list(self._last)

        self._last = []
        self._last_seen = None
        return []

    def reset(self) -> None:
        self._last = []
        self._last_seen = None
