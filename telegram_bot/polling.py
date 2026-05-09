"""Telegram long-polling : écoute les messages entrants et réagit aux vocaux."""
import os
import time
import json
import threading
import tempfile
from typing import Optional
import requests
from core.state import state

# Importé ici pour éviter les imports circulaires
from telegram_bot import bot as _bot

# Offset de polling (API getUpdates)
_offset = 0
_running = False
_thread = None


# ---------------------------------------------------------------------------
# Lecture audio cross-platform (pygame > playsound fallback)
# ---------------------------------------------------------------------------

def _play_audio(path: str):
    """Joue un fichier audio une fois sur les haut-parleurs du PC."""
    try:
        import soundfile as sf
        import sounddevice as sd
        # soundfile peut lire les .ogg (OPUS/Vorbis) avec une version récente de libsndfile
        data, fs = sf.read(path)
        sd.play(data, fs)
        sd.wait()
        return
    except Exception as e:
        state.add_log(f"[Polling] Erreur lecture sounddevice : {e}")

    # Fallback Windows via PowerShell
    try:
        import subprocess
        subprocess.run(
            ["powershell", "-c",
             f"(New-Object Media.SoundPlayer '{path}').PlaySync()"],
            check=False, timeout=30
        )
    except Exception as e:
        state.add_log(f"[Polling] Impossible de lire l'audio : {e}")


# ---------------------------------------------------------------------------
# Téléchargement d'un fichier Telegram
# ---------------------------------------------------------------------------

def _download_file(file_id: str) -> Optional[bytes]:
    """Récupère les bytes d'un fichier via l'API Telegram."""
    cfg = _bot._config
    token = cfg.get("bot_token", "")
    try:
        # 1. Obtenir le file_path
        r = requests.get(
            f"https://api.telegram.org/bot{token}/getFile",
            params={"file_id": file_id}, timeout=10
        )
        if not r.ok:
            return None
        file_path = r.json()["result"]["file_path"]

        # 2. Télécharger le contenu
        r2 = requests.get(
            f"https://api.telegram.org/file/bot{token}/{file_path}",
            timeout=30
        )
        return r2.content if r2.ok else None
    except Exception as e:
        state.add_log(f"[Polling] Erreur téléchargement fichier : {e}")
        return None


# ---------------------------------------------------------------------------
# Handler de mise à jour
# ---------------------------------------------------------------------------

def _handle_update(update: dict):
    """Traite un update Telegram entrant."""
    cfg = _bot._config
    allowed_chat = str(cfg.get("chat_id", ""))

    message = update.get("message") or update.get("edited_message")
    if not message:
        return

    chat_id = str(message.get("chat", {}).get("id", ""))

    # Sécurité : on n'accepte que les messages du compte autorisé
    if chat_id != allowed_chat:
        state.add_log(f"[Polling] Message ignoré (chat_id={chat_id} non autorisé).")
        return

    text = message.get("text", "").strip()

    # --- Commandes texte ---
    if text.startswith("/"):
        _handle_command(text, message)
        return

    # --- Message vocal ---
    voice = message.get("voice")
    if voice:
        file_id = voice.get("file_id")
        state.add_log(f"[Polling] 🎤 Vocal reçu (durée={voice.get('duration')}s) — téléchargement...")
        audio_bytes = _download_file(file_id)
        if audio_bytes:
            # Sauvegarder en temp et lire
            suffix = ".ogg"
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as f:
                f.write(audio_bytes)
                tmp_path = f.name
            state.add_log("[Polling] 🔊 Lecture du vocal sur le PC...")
            threading.Thread(target=_play_and_cleanup, args=(tmp_path,), daemon=True).start()
        else:
            state.add_log("[Polling] ❌ Impossible de télécharger le vocal.")
        return


def _play_and_cleanup(path: str):
    """Joue le fichier puis supprime le fichier temporaire."""
    try:
        _play_audio(path)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def _handle_command(text: str, message: dict):
    """Gestion des commandes Telegram."""
    cmd = text.split()[0].lower().split("@")[0]

    if cmd == "/status":
        lines = [
            f"📷 Caméra : {'✅ Active' if state.camera_active else '❌ Inactive'}",
            f"⏺  Enregistrement : {'✅ En cours' if state.is_recording else '❌ Arrêté'}",
            f"🚶 Détection mouvement : {'✅ Activée' if state.motion_enabled else '❌ Désactivée'}",
            f"🔔 Alertes déclenchées : {state.motion_count}",
        ]
        _bot.send_message("\n".join(lines))

    elif cmd == "/snapshot":
        frame = state.current_frame
        if frame is not None:
            import cv2
            _, jpeg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
            _bot.send_snapshot(jpeg.tobytes())
        else:
            _bot.send_message("❌ Pas d'image disponible.")

    elif cmd == "/arm":
        import web.server as _srv
        md = _srv.motion_detector
        if md:
            md.start()
            _bot.send_message("🛡️ Détection de mouvement activée.")
        else:
            _bot.send_message("❌ Détecteur non initialisé.")

    elif cmd == "/disarm":
        import web.server as _srv
        md = _srv.motion_detector
        if md:
            md.stop()
            _bot.send_message("😴 Détection de mouvement désactivée.")
        else:
            _bot.send_message("❌ Détecteur non initialisé.")

    elif cmd == "/audio":
        # Enregistre 10s de son et l'envoie
        threading.Thread(target=_record_and_send_audio, daemon=True).start()
        _bot.send_message("🎙️ Enregistrement audio de 10 secondes en cours...")

    elif cmd == "/help":
        _bot.send_message(
            "📋 *Commandes disponibles :*\n"
            "/status — État du système\n"
            "/snapshot — Capture photo immédiate\n"
            "/arm — Activer la détection de mouvement\n"
            "/disarm — Désactiver la détection\n"
            "/audio — Enregistrer 10s de son et envoyer\n"
            "/help — Cette aide"
        )

    else:
        _bot.send_message(f"❓ Commande inconnue : `{cmd}`\nTape /help pour la liste.")


# ---------------------------------------------------------------------------
# Enregistrement micro + envoi Telegram
# ---------------------------------------------------------------------------

def _record_and_send_audio(duration: int = 10):
    """Enregistre le microphone pendant `duration` secondes et envoie sur Telegram."""
    try:
        import sounddevice as sd
        import soundfile as sf
        import numpy as np
    except ImportError:
        state.add_log("[Audio] ❌ Modules manquants : pip install sounddevice soundfile")
        _bot.send_message("❌ Modules audio non installés (sounddevice, soundfile).")
        return

    samplerate = 44100
    state.add_log(f"[Audio] 🎙️ Début enregistrement ({duration}s)...")
    try:
        audio_data = sd.rec(
            int(duration * samplerate),
            samplerate=samplerate,
            channels=1,
            dtype="int16"
        )
        sd.wait()  # Attendre la fin

        # Sauvegarder en WAV temporaire
        with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as f:
            tmp_path = f.name
        sf.write(tmp_path, audio_data, samplerate)

        # Envoyer sur Telegram
        with open(tmp_path, "rb") as af:
            audio_bytes = af.read()
        os.remove(tmp_path)

        _send_voice(audio_bytes)
        state.add_log("[Audio] ✅ Audio envoyé sur Telegram.")
    except Exception as e:
        state.add_log(f"[Audio] ❌ Erreur enregistrement : {e}")
        _bot.send_message(f"❌ Erreur enregistrement audio : {e}")


def _send_voice(wav_bytes: bytes) -> bool:
    """Envoie un fichier audio (WAV) comme message vocal sur Telegram."""
    cfg = _bot._config
    url = f"https://api.telegram.org/bot{cfg.get('bot_token', '')}/sendVoice"
    try:
        r = requests.post(
            url,
            data={"chat_id": cfg.get("chat_id")},
            files={"voice": ("audio.wav", wav_bytes, "audio/wav")},
            timeout=30,
        )
        return r.ok
    except Exception as e:
        state.add_log(f"[Telegram] sendVoice error: {e}")
        return False


# ---------------------------------------------------------------------------
# Boucle de polling principale
# ---------------------------------------------------------------------------

def _polling_loop():
    global _offset, _running
    cfg = _bot._config
    token = cfg.get("bot_token", "")
    url = f"https://api.telegram.org/bot{token}/getUpdates"

    state.add_log("[Polling] 🤖 Bot Telegram actif — en attente de commandes...")

    while _running:
        try:
            r = requests.get(
                url,
                params={
                    "offset": _offset,
                    "timeout": 20,
                    "allowed_updates": json.dumps(["message"]),
                },
                timeout=25,
            )
            if r.ok:
                updates = r.json().get("result", [])
                for update in updates:
                    _offset = update["update_id"] + 1
                    threading.Thread(
                        target=_handle_update, args=(update,), daemon=True
                    ).start()
        except requests.exceptions.Timeout:
            pass  # Normal avec long-polling
        except Exception as e:
            state.add_log(f"[Polling] ⚠️ Erreur : {e}")
            time.sleep(5)


def start():
    """Démarre le polling Telegram en arrière-plan."""
    global _running, _thread
    if _running:
        return
    _running = True
    _thread = threading.Thread(target=_polling_loop, daemon=True, name="TelegramPolling")
    _thread.start()


def stop():
    """Arrête le polling Telegram."""
    global _running
    _running = False
