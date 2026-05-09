"""Thread-safe shared application state."""
import threading
import time
from collections import deque


class AppState:
    def __init__(self):
        self._lock = threading.RLock()

        # Camera
        self.current_frame = None
        self.camera_index = 0
        self.available_cameras = []
        self.camera_active = False

        # Recording
        self.is_recording = False
        self.recording_file = None
        self.recording_start_time = None
        self.segment_start_time = None

        # Motion detection
        self.motion_enabled = False
        self.last_alert_time = 0.0
        self.motion_count = 0

        # System log (dernières 200 entrées)
        self.log = deque(maxlen=200)
        self.storage_used_bytes = 0

    def add_log(self, message: str):
        ts = time.strftime("%H:%M:%S")
        with self._lock:
            self.log.appendleft(f"[{ts}] {message}")

    def get_log(self):
        with self._lock:
            return list(self.log)


# Instance globale unique
state = AppState()
