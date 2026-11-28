from typing import Dict, List


class ViolationLogger:
    """Keep violation events recorded during the current application session."""

    def __init__(self) -> None:
        self.logs: List[Dict[str, object]] = []

    def log_violation(
        self,
        timestamp: str,
        violation_type: str,
        focus_score: float,
    ) -> None:
        self.logs.append({
            "timestamp": timestamp,
            "type": violation_type,
            "focus_score": focus_score,
        })

    def get_logs(self) -> List[Dict[str, object]]:
        return list(self.logs)
