"""Disk quota management and file rotation."""
import os
import glob
import time
from core.state import state


class StorageManager:
    def __init__(self, config: dict):
        self.cfg = config
        self.output_dir = self.cfg.get("output_dir", "recordings")
        self.max_bytes = self.cfg.get("max_storage_gb", 50) * 1024 * 1024 * 1024
        os.makedirs(self.output_dir, exist_ok=True)

    def _get_files(self):
        """Retourne la liste des fichiers vidéo triés du plus ancien au plus récent."""
        pattern = os.path.join(self.output_dir, "*.avi")
        files = glob.glob(pattern)
        files.sort(key=os.path.getctime)
        return files

    def enforce_quota(self):
        """Vérifie l'espace utilisé et supprime les fichiers les plus anciens si nécessaire."""
        try:
            files = self._get_files()
            total_size = sum(os.path.getsize(f) for f in files)
            state.storage_used_bytes = total_size

            if total_size > self.max_bytes:
                state.add_log(f"Quota dépassé ({total_size // (1024**3)} Go). Nettoyage...")
                while total_size > self.max_bytes and files:
                    oldest = files.pop(0)
                    # Ne pas supprimer le fichier en cours d'enregistrement
                    if oldest == state.recording_file:
                        if files:
                            oldest = files.pop(0)
                        else:
                            break
                    
                    size = os.path.getsize(oldest)
                    os.remove(oldest)
                    total_size -= size
                    state.add_log(f"Supprimé: {os.path.basename(oldest)}")
                state.storage_used_bytes = total_size
        except Exception as e:
            state.add_log(f"Erreur gestion stockage: {e}")

    def update_stats(self):
        """Met à jour les statistiques de stockage pour l'interface web."""
        try:
            files = self._get_files()
            total_size = sum(os.path.getsize(f) for f in files)
            state.storage_used_bytes = total_size
        except Exception:
            pass
