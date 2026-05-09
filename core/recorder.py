"""Continuous video recorder with 30-min segment rotation and disk quota management."""
import threading
import time
import os
import cv2
from core.state import state
from storage.manager import StorageManager


class Recorder:
    def __init__(self, config: dict, storage: StorageManager):
        self.cfg = config
        self.storage = storage
        self._writer = None
        self._thread = None
        self._running = False
        self._lock = threading.Lock()

    def start(self):
        if self._running:
            return
        self._running = True
        state.is_recording = True
        state.recording_start_time = time.time()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        state.add_log("Enregistrement démarré.")

    def stop(self):
        self._running = False
        state.is_recording = False
        if self._thread:
            self._thread.join(timeout=5)
        self._close_writer()
        state.recording_file = None
        state.add_log("Enregistrement arrêté.")

    def _new_writer(self):
        self._close_writer()
        # Nettoyage disque si nécessaire
        self.storage.enforce_quota()
        os.makedirs(self.cfg["output_dir"], exist_ok=True)
        filename = os.path.join(
            self.cfg["output_dir"],
            time.strftime("rec_%Y-%m-%d_%H-%M-%S.avi")
        )
        fourcc = cv2.VideoWriter_fourcc(*"XVID")
        w = 1280
        h = 720
        # Lire les vraies dimensions du premier frame disponible
        if state.current_frame is not None:
            h, w = state.current_frame.shape[:2]
        fps = 20
        with self._lock:
            self._writer = cv2.VideoWriter(filename, fourcc, fps, (w, h))
        state.recording_file = filename
        state.segment_start_time = time.time()
        state.add_log(f"Nouveau segment : {os.path.basename(filename)}")

    def _close_writer(self):
        with self._lock:
            if self._writer:
                self._writer.release()
                self._writer = None

    def _loop(self):
        segment_duration = self.cfg.get("segment_duration", 1800)
        fps = 20
        delay = 1.0 / fps
        self._new_writer()

        while self._running:
            frame = state.current_frame
            if frame is not None:
                with self._lock:
                    if self._writer:
                        self._writer.write(frame)

            # Rotation toutes les N secondes
            if state.segment_start_time and (time.time() - state.segment_start_time) >= segment_duration:
                self._new_writer()

            time.sleep(delay)

        self._close_writer()
