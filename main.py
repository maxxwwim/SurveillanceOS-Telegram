import os
import sys
import yaml
import threading
import time

from core.state import state
from core.camera_manager import CameraManager
from core.recorder import Recorder
from core.motion_detector import MotionDetector
from storage.manager import StorageManager
from telegram_bot import bot as telegram_bot
from telegram_bot import polling as telegram_polling
from web.server import run_server


def load_config(path="config.yaml"):
    if not os.path.exists(path):
        print(f"Fichier {path} introuvable.")
        sys.exit(1)
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def main():
    print("Démarrage de SurveillanceOS...")
    config = load_config()

    # Initialisation Telegram
    telegram_bot.init(config.get("telegram", {}))

    # Initialisation des managers
    storage = StorageManager(config.get("recording", {}))
    camera = CameraManager(config.get("camera", {}))
    recorder = Recorder(config.get("recording", {}), storage)
    motion = MotionDetector(config.get("motion_detection", {}))

    # Démarrage de la caméra
    camera.start()
    
    # Démarrage enregistrement (si activé dans la config)
    if config.get("recording", {}).get("enabled", True):
        recorder.start()

    # Démarrage détecteur (si activé dans la config)
    if config.get("motion_detection", {}).get("enabled", True):
        motion.start()

    state.add_log("Système entièrement initialisé.")
    telegram_bot.send_message("🟢 Système de surveillance démarré. Tape /help pour les commandes.")

    # Démarrage du polling Telegram (commandes + vocaux entrants)
    telegram_polling.start()

    # Démarrage du serveur web (bloquant)
    # L'interface web gérera l'extinction/démarrage via les routes API
    print(f"Interface web disponible sur http://{config['web']['host']}:{config['web']['port']}")
    run_server(config, camera, recorder, motion)

    # Si on quitte (Ctrl+C sur le run_server)
    print("Arrêt en cours...")
    telegram_polling.stop()
    recorder.stop()
    motion.stop()
    camera.stop()
    telegram_bot.send_message("🔴 Système de surveillance arrêté.")


if __name__ == "__main__":
    main()
