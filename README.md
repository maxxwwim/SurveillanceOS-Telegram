# SurveillanceOS 🛡️

SurveillanceOS est un système de vidéosurveillance complet et avancé écrit en Python. Il est conçu pour tourner 24h/24 et  7j /7 sans jamais saturer votre disque dur, tout en vous offrant un contrôle total à distance via Telegram et une interface web moderne.  

## ✨ Fonctionnalités Principales

*   **Enregistrement Continu (Rotation Auto)** : Enregistre des séquences de 30 minutes. Une fois le quota disque atteint (ex: 50 Go), la vidéo la plus ancienne est supprimée pour faire de la place. Idéal pour filmer des jours entiers.
*   **Détection de Mouvement Intelligente** : Envoie immédiatement une photo sur votre Telegram en cas de mouvement. Un "cooldown" (temps de repos) est configurable pour éviter le spam.
*   **Auto-Healing** : Le système redémarre automatiquement la caméra si le signal est perdu (bug USB, câble débranché, etc.).
*   **Dashboard Web Premium** : Une interface locale (`http://localhost:5000`) au style moderne pour visualiser la caméra en direct, régler la sensibilité et voir les logs.
*   **Contrôle Telegram Bi-directionnel** : Contrôlez le système via des commandes, enregistrez le microphone du PC, ou envoyez un message vocal depuis votre téléphone pour qu'il soit joué en direct sur les haut-parleurs de l'ordinateur !

---

## 🛠️ Installation

1.  Assurez-vous d'avoir installé **Python 3.8+** sur votre machine.
2.  Ouvrez un terminal dans le dossier du projet et installez les dépendances :
    ```bash
    pip install -r requirements.txt
    ```
3.  Configurez vos identifiants dans le fichier `config.yaml` (voir section suivante).
4.  Lancez le système :
    ```bash
    python main.py
    ```
5.  Ouvrez votre navigateur sur **http://localhost:5000** (attention, `http://` ).

---

## 📱 Configuration de Telegram (Bot & Chat ID)

Pour que le système puisse vous envoyer des alertes et recevoir vos commandes, il doit être connecté à un Bot Telegram privé.

### Étape 1 : Créer le Bot
1.  Ouvrez Telegram et cherchez le compte **@BotFather**.
2.  Envoyez la commande `/newbot`.
3.  Donnez un nom à votre bot (ex: `MaMaison_Bot`) et un nom d'utilisateur finissant par bot (ex: `MaMaison_surveillance_bot`).
4.  BotFather vous donnera un **Token d'accès HTTP API** (une longue suite de lettres et chiffres).
5.  Copiez ce token dans `config.yaml` à la ligne `bot_token`.

### Étape 2 : Obtenir votre Chat ID (My ID)
1.  Toujours sur Telegram, cherchez le compte **@userinfobot** ou **@myidbot**.
2.  Lancez-le, il vous répondra avec votre ID unique (une série de chiffres, ex: `7711267730`).
3.  Copiez ce numéro dans `config.yaml` à la ligne `chat_id`.
4.  **Important** : Cherchez votre propre bot (celui créé à l'étape 1) sur Telegram et envoyez-lui un message (ex: "Hello") pour ouvrir la conversation et l'autoriser à vous écrire !

---

## 🎮 Commandes Telegram

Une fois le système lancé, vous pouvez interagir avec votre bot directement depuis l'application Telegram. Seul **votre Chat ID** est autorisé à envoyer des commandes (sécurité totale).

### Commandes Texte
*   `/status` : Affiche l'état en direct du système (caméra, enregistrement, alertes).
*   `/snapshot` : Force la caméra à prendre une photo immédiate et à vous l'envoyer.
*   `/arm` : Active le détecteur de mouvement.
*   `/disarm` : Désactive le détecteur de mouvement.
*   `/audio` : Enregistre secrètement 10 secondes d'audio via le micro du PC et vous l'envoie en message vocal.
*   `/help` : Liste de toutes les commandes disponibles.

### Messages Vocaux (Interphone)
*   **Envoyez un message vocal** depuis votre téléphone à votre Bot Telegram.
*   Le PC téléchargera automatiquement votre vocal et **le jouera instantanément sur ses haut-parleurs**. (Idéal pour dissuader quelqu'un à distance ou parler à votre animal de compagnie !).
