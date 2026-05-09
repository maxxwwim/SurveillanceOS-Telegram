"""Camera enumeration and capture loop."""
import threading
import time
import cv2
import numpy as np
from core.state import state


def enumerate_cameras(max_test: int = 6) -> list:
    """Détecte les caméras disponibles sur Windows (DSHOW puis MSMF)."""
    import os
    os.environ["OPENCV_LOG_LEVEL"] = "OFF"
    found = []
    # On protège la caméra active pour ne pas couper son flux
    active_idx = state.camera_index if state.camera_active else -1

    try:
        backends = [
            (cv2.CAP_DSHOW, "DSHOW"),
            (cv2.CAP_MSMF, "MSMF"),
        ]
        seen = set()
        for i in range(max_test):
            if i == active_idx:
                seen.add(i)
                found.append({"index": i, "name": f"Caméra {i} (Active)", "backend": -1})
                continue
                
            for backend, bname in backends:
                cap = cv2.VideoCapture(i, backend)
                if cap.isOpened():
                    ret, _ = cap.read()
                    cap.release()
                    if ret and i not in seen:
                        seen.add(i)
                        found.append({"index": i, "name": f"Caméra {i} ({bname})", "backend": backend})
                        break
                else:
                    cap.release()
    except Exception as e:
        state.add_log(f"Erreur enum cam: {e}")
    return found


def no_signal_frame(width: int = 1280, height: int = 720) -> np.ndarray:
    """Génère une image 'NO SIGNAL' quand la caméra est inactive."""
    frame = np.zeros((height, width, 3), dtype=np.uint8)
    cv2.putText(frame, "NO SIGNAL", (width // 2 - 200, height // 2),
                cv2.FONT_HERSHEY_SIMPLEX, 3, (40, 40, 40), 6)
    return frame


class CameraManager:
    def __init__(self, config: dict):
        self.config = config
        self._cap = None
        self._thread = None
        self._running = False
        self._lock = threading.Lock()

    def start(self, camera_index: int = None):
        self.stop()
        idx = camera_index if camera_index is not None else self.config.get("index", 0)
        w = self.config.get("width", 1280)
        h = self.config.get("height", 720)
        fps = self.config.get("fps", 20)

        import os
        os.environ["OPENCV_LOG_LEVEL"] = "OFF"
        
        cap = None
        backend_name = ""
        for backend, bname in [(cv2.CAP_DSHOW, "DSHOW"), (cv2.CAP_MSMF, "MSMF"), (cv2.CAP_ANY, "AUTO")]:
            c = cv2.VideoCapture(idx, backend)
            if c.isOpened():
                ret, _ = c.read()
                if ret:
                    cap = c
                    backend_name = bname
                    break
                c.release()
            else:
                c.release()

        if cap is None:
            state.camera_active = False
            state.current_frame = no_signal_frame()
            state.add_log(f"❌ Caméra {idx} introuvable (tous backends testés).")
            return False

        cap.set(cv2.CAP_PROP_FRAME_WIDTH, w)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
        cap.set(cv2.CAP_PROP_FPS, fps)

        with self._lock:
            self._cap = cap

        state.camera_index = idx
        state.camera_active = True
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        state.add_log(f"✅ Caméra {idx} démarrée via {backend_name} ({w}x{h} @ {fps}fps)")
        return True

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=2)
        with self._lock:
            if self._cap:
                self._cap.release()
                self._cap = None
        state.camera_active = False
        state.current_frame = no_signal_frame()

    def _loop(self):
        fps = self.config.get("fps", 20)
        delay = 1.0 / fps
        fail_count = 0
        while self._running:
            with self._lock:
                if self._cap and self._cap.isOpened():
                    ret, frame = self._cap.read()
                    if ret:
                        state.current_frame = frame
                        fail_count = 0
                    else:
                        fail_count += 1
                        
            if fail_count > int(fps * 2.5):  # 2.5 secondes sans image = perte de signal
                state.add_log("⚠️ Perte de signal caméra, redémarrage automatique...")
                # Lancement de la reconnexion dans un thread séparé pour ne pas bloquer
                threading.Thread(target=self.start, args=(state.camera_index,), daemon=True).start()
                break  # Ce thread meurt, le nouveau prendra le relais
                
            time.sleep(delay)
