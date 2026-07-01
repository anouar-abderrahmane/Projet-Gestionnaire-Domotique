# 🏠 Domotique AHA — Simulateur de Maison Connectée

![Status](https://img.shields.io/badge/status-active-success)
![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![Tkinter](https://img.shields.io/badge/GUI-Tkinter-informational)
![Pillow](https://img.shields.io/badge/Imaging-Pillow-yellowgreen)
![SQLite](https://img.shields.io/badge/Database-SQLite-003B57?logo=sqlite&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-green)

## Contexte du projet

**Domotique AHA** est une application desktop développée en Python/Tkinter simulant le tableau de bord d'une maison connectée. Le projet a été réalisé dans le cadre du module *MI0A401T — Ingénierie des Systèmes Interactifs / Programmation Web* (Licence MIASHS).

L'objectif pédagogique était de concevoir une interface graphique ergonomique appliquant un **modèle de gestion d'état** (chaque appareil possède un état persistant), une **architecture par rôles** (contrôle d'accès selon le profil de l'utilisateur) et une **persistance des données** (pièces, appareils et scénarios personnalisés), sans dépendre d'un backend distant.

L'application permet à un utilisateur de piloter les équipements de plusieurs pièces (éclairage, volets, portes, caméra, chauffage) à travers une interface graphique responsive, avec une gestion fine des permissions selon trois niveaux d'habilitation.

## Fonctionnalités clés

- 🔐 **Authentification par rôles** (`user`, `manager`, `admin`) avec base de données SQLite locale
- 🛋️ **Gestion dynamique des pièces** : ajout/suppression de pièces personnalisées et de leurs appareils
- 💡 **Contrôle des équipements** : lampes, prises connectées, volets, portes, caméras, électroménager
- 🌡️ **Thermostat interactif** : réglage de la température par glisser-déposer sur un thermomètre graphique
- 🎬 **Scénarios domotiques** : création de macros d'automatisation combinant plusieurs actions (réservé aux administrateurs)
- 💾 **Persistance des données** : pièces, appareils et scénarios sauvegardés dans `rooms.json`
- 🖼️ **Interface graphique complète** basée sur Tkinter avec chargement dynamique d'images (Pillow)

## Architecture / Stack Technique

| Composant             | Technologie                          |
|-----------------------|---------------------------------------|
| Langage               | Python 3.13                           |
| Interface graphique   | Tkinter                               |
| Traitement d'images   | Pillow (PIL)                          |
| Authentification      | SQLite3 (stdlib) + PBKDF2-HMAC-SHA256 |
| Persistance des données | Fichier JSON (`rooms.json`)         |
| Rapport / documentation académique | R Markdown (`Rapport/`)  |

## Prérequis & Installation

- Python 3.11+ installé ([python.org](https://www.python.org/downloads/))
- Sous Linux, le paquet système `python3-tk` peut être nécessaire (`sudo apt install python3-tk`)

```bash
# 1. Cloner le dépôt
git clone https://github.com/<votre-utilisateur>/domotique-aha.git
cd domotique-aha

# 2. Créer et activer un environnement virtuel
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

# 3. Installer les dépendances
pip install -r requirements.txt

# 4. Lancer l'application
python main.py
```

Au premier lancement, une base SQLite locale (`smarthome_auth.db`) est créée automatiquement avec trois comptes de démonstration :

| Identifiant | Mot de passe  | Rôle      |
|-------------|---------------|-----------|
| `admin`     | `admin123`    | admin     |
| `manager`   | `manager123`  | manager   |
| `user`      | `user123`     | user      |

## Aperçu

![Aperçu du projet](lien_vers_image)

## Auteur

**Abderrahmane Anouar** — Licence MIASHS.

## Licence

Distribué sous licence [MIT](LICENSE).
