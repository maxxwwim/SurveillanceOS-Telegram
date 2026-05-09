document.addEventListener('DOMContentLoaded', () => {
    
    // Éléments UI
    const camSelect = document.getElementById('camera-select');
    const motionToggle = document.getElementById('motion-toggle');
    const sensitivitySlider = document.getElementById('sensitivity-slider');
    const sensitivityVal = document.getElementById('sensitivity-val');
    const btnSnapshot = document.getElementById('btn-snapshot');
    const logContainer = document.getElementById('log-container');
    const recIndicator = document.getElementById('rec-indicator');
    
    const motionCount = document.getElementById('motion-count');
    const storageUsed = document.getElementById('storage-used');
    const statusDot = document.getElementById('status-dot');
    const statusText = document.getElementById('status-text');

    // Toast System
    function showToast(message, isError = false) {
        const toast = document.getElementById('toast');
        const icon = document.getElementById('toast-icon');
        const msg = document.getElementById('toast-message');
        
        msg.textContent = message;
        
        if (isError) {
            icon.className = "ph-fill ph-warning-circle text-red-500 text-xl";
            toast.classList.replace('border-gray-700', 'border-red-500/50');
        } else {
            icon.className = "ph-fill ph-check-circle text-accent text-xl";
            toast.classList.replace('border-red-500/50', 'border-gray-700');
        }

        toast.classList.remove('translate-y-20', 'opacity-0');
        
        setTimeout(() => {
            toast.classList.add('translate-y-20', 'opacity-0');
        }, 3000);
    }

    // Polling Status
    async function updateStatus() {
        try {
            const res = await fetch('/api/status');
            const data = await res.json();

            // Status Global
            if (data.camera_active) {
                statusDot.className = "w-2 h-2 rounded-full bg-green-500 animate-pulse";
                statusText.textContent = "Système Actif";
            } else {
                statusDot.className = "w-2 h-2 rounded-full bg-red-500";
                statusText.textContent = "Caméra Inactive";
            }

            // Enregistrement
            if (data.is_recording) {
                recIndicator.classList.remove('hidden');
            } else {
                recIndicator.classList.add('hidden');
            }

            // Mouvement UI
            if (motionToggle.checked !== data.motion_enabled) {
                motionToggle.checked = data.motion_enabled;
            }
            motionCount.textContent = data.motion_count;

            // Stockage
            const gb = (data.storage_used_bytes / (1024 * 1024 * 1024)).toFixed(2);
            storageUsed.textContent = `${gb} GB`;

            // Logs
            updateLogs(data.logs);

        } catch (err) {
            console.error("Erreur polling:", err);
            statusDot.className = "w-2 h-2 rounded-full bg-red-500";
            statusText.textContent = "Hors ligne";
        }
    }

    function updateLogs(logs) {
        logContainer.innerHTML = '';
        logs.forEach(log => {
            const div = document.createElement('div');
            // Mettre en rouge les alertes
            if (log.includes("🚨")) {
                div.className = "text-red-400";
            } else if (log.includes("Nouveau segment") || log.includes("démarré")) {
                div.className = "text-accent";
            }
            div.textContent = log;
            logContainer.appendChild(div);
        });
    }

    // Événements
    
    // Changement de caméra
    camSelect.addEventListener('change', async (e) => {
        const idx = parseInt(e.target.value);
        try {
            await fetch('/api/camera/select', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ index: idx })
            });
            showToast(`Caméra ${idx} sélectionnée`);
            // Petit delay pour laisser la caméra s'initialiser et recharger le feed
            setTimeout(() => {
                document.getElementById('video-feed').src = '/video_feed?' + new Date().getTime();
            }, 1000);
        } catch (err) {
            showToast("Erreur sélection caméra", true);
        }
    });

    // Toggle Mouvement
    motionToggle.addEventListener('change', async (e) => {
        try {
            await fetch('/api/motion/toggle', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ enabled: e.target.checked })
            });
            showToast(e.target.checked ? "Détection activée" : "Détection désactivée");
        } catch (err) {
            showToast("Erreur d'activation", true);
            e.target.checked = !e.target.checked; // revert
        }
    });

    // Sensibilité
    sensitivitySlider.addEventListener('input', (e) => {
        sensitivityVal.textContent = `${e.target.value}%`;
    });

    sensitivitySlider.addEventListener('change', async (e) => {
        try {
            await fetch('/api/motion/sensitivity', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ sensitivity: parseInt(e.target.value) })
            });
            showToast("Sensibilité mise à jour");
        } catch (err) {
            showToast("Erreur", true);
        }
    });

    // Capture Manuelle
    btnSnapshot.addEventListener('click', async () => {
        try {
            const res = await fetch('/api/snapshot', { method: 'POST' });
            const data = await res.json();
            if (data.success) {
                showToast("Capture envoyée sur Telegram !");
            } else {
                showToast("Erreur capture", true);
            }
        } catch (err) {
            showToast("Erreur réseau", true);
        }
    });

    // Lancer le polling
    setInterval(updateStatus, 1000);
    updateStatus(); // 1er appel immédiat
});
