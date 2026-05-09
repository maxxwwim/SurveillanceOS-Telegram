"""Flask Web Server for surveillance management."""
import cv2
import time
import threading
from flask import Flask, render_template, Response, jsonify, request
from core.state import state
from core.camera_manager import enumerate_cameras, no_signal_frame

app = Flask(__name__)

# Cache des caméras (pour ne pas bloquer Flask à chaque requête)
_cameras_cache = None
_cameras_lock = threading.Lock()


def _get_cameras():
    """Retourne la liste des caméras avec mise en cache."""
    global _cameras_cache
    with _cameras_lock:
        if _cameras_cache is None:
            _cameras_cache = enumerate_cameras(max_test=5)
    return _cameras_cache

# Instances globales injectées depuis main.py
camera_manager = None
recorder = None
motion_detector = None
config = None


def generate_mjpeg():
    """Génère un flux vidéo MJPEG pour l'interface web (~25 fps max)."""
    no_sig = no_signal_frame(640, 360)  # Frame de secours légère
    while True:
        frame = state.current_frame
        if frame is None:
            frame = no_sig
        ret, jpeg = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if ret:
            frame_bytes = jpeg.tobytes()
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n\r\n')
        time.sleep(0.04)  # ~25 fps, évite la saturation CPU


@app.route('/')
def index():
    cameras = _get_cameras()
    return render_template('index.html', cameras=cameras, current_cam=state.camera_index)


@app.route('/video_feed')
def video_feed():
    return Response(generate_mjpeg(), mimetype='multipart/x-mixed-replace; boundary=frame')


@app.route('/api/status')
def get_status():
    return jsonify({
        "camera_active": state.camera_active,
        "is_recording": state.is_recording,
        "motion_enabled": state.motion_enabled,
        "motion_count": state.motion_count,
        "storage_used_bytes": state.storage_used_bytes,
        "logs": state.get_log()[:20]  # Envoyer seulement les 20 derniers logs
    })


@app.route('/api/camera/select', methods=['POST'])
def select_camera():
    data = request.json
    idx = int(data.get("index", 0))
    config["camera"]["index"] = idx
    success = camera_manager.start(camera_index=idx)
    return jsonify({"success": success})


@app.route('/api/cameras/refresh', methods=['POST'])
def refresh_cameras():
    """Force le re-scan des caméras (utile si caméra branchée à chaud)."""
    global _cameras_cache
    with _cameras_lock:
        _cameras_cache = None
    cameras = _get_cameras()
    return jsonify({"cameras": cameras})


@app.route('/api/motion/toggle', methods=['POST'])
def toggle_motion():
    data = request.json
    enabled = data.get("enabled", False)
    if enabled:
        motion_detector.start()
    else:
        motion_detector.stop()
    return jsonify({"success": True})


@app.route('/api/motion/sensitivity', methods=['POST'])
def set_sensitivity():
    data = request.json
    sens = data.get("sensitivity", 50)
    motion_detector.update_sensitivity(sens)
    return jsonify({"success": True})


@app.route('/api/audio', methods=['POST'])
def record_audio():
    """Déclenche un enregistrement micro de 10s et envoi sur Telegram."""
    from telegram_bot.polling import _record_and_send_audio
    threading.Thread(target=_record_and_send_audio, daemon=True).start()
    return jsonify({"success": True, "message": "Enregistrement audio de 10s lancé..."})


@app.route('/api/snapshot', methods=['POST'])
def manual_snapshot():
    frame = state.current_frame
    if frame is not None:
        from telegram_bot.bot import send_snapshot
        _, jpeg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
        threading.Thread(target=send_snapshot, args=(jpeg.tobytes(),)).start()
        return jsonify({"success": True, "message": "Capture envoyée sur Telegram"})
    return jsonify({"success": False, "message": "Pas d'image disponible"}), 400


def run_server(cfg, cam_mgr, rec, motion):
    global config, camera_manager, recorder, motion_detector
    config = cfg
    camera_manager = cam_mgr
    recorder = rec
    motion_detector = motion

    host = config.get("web", {}).get("host", "0.0.0.0")
    port = config.get("web", {}).get("port", 5000)
    
    app.run(host=host, port=port, debug=False, use_reloader=False)
