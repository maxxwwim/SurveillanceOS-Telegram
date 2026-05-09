"""Motion detection using OpenCV MOG2 background subtraction."""
import threading
import time
import cv2
import numpy as np
from core.state import state
from telegram_bot.bot import send_photo_alert


class MotionDetector:
    def __init__(self, config: dict):
        self.cfg = config
        self._thread = None
        self._running = False
        self._bg_subtractor = cv2.createBackgroundSubtractorMOG2(
            history=500, varThreshold=25, detectShadows=False
        )

    def _sensitivity_to_min_area(self, sensitivity: int) -> int:
        """Convertit sensibilité (1-100) en surface minimale (pixels²)."""
        sensitivity = max(1, min(100, sensitivity))
        return int(10000 / sensitivity * 5)

    def start(self):
        if self._running:
            return
        self._running = True
        state.motion_enabled = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        state.add_log("Détecteur de mouvement activé.")

    def stop(self):
        self._running = False
        state.motion_enabled = False
        if self._thread:
            self._thread.join(timeout=3)
        state.add_log("Détecteur de mouvement désactivé.")

    def _loop(self):
        cooldown = self.cfg.get("cooldown_seconds", 20)
        sensitivity = self.cfg.get("sensitivity", 50)
        min_area = self._sensitivity_to_min_area(sensitivity)

        while self._running:
            frame = state.current_frame
            if frame is None:
                time.sleep(0.1)
                continue

            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            fgmask = self._bg_subtractor.apply(gray)
            fgmask = cv2.medianBlur(fgmask, 5)
            contours, _ = cv2.findContours(fgmask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

            motion_detected = any(cv2.contourArea(c) >= min_area for c in contours)

            if motion_detected:
                now = time.time()
                if now - state.last_alert_time >= cooldown:
                    state.last_alert_time = now
                    state.motion_count += 1
                    state.add_log(f"🚨 Mouvement détecté ! Alerte #{state.motion_count}")
                    # Encode frame and send
                    _, jpeg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
                    send_photo_alert(jpeg.tobytes(), caption=f"🚨 Mouvement détecté — {time.strftime('%d/%m/%Y %H:%M:%S')}")

            time.sleep(0.1)

    def update_sensitivity(self, sensitivity: int):
        self.cfg["sensitivity"] = sensitivity
