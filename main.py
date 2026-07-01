# Importation des bibliothèques nécessaires pour l'interface graphique et la gestion des données
import tkinter as tk  # Pour créer l'interface graphique
from tkinter import font, messagebox, Toplevel, Entry  # Modules pour polices, messages, fenêtres et champs de saisie
from PIL import Image, ImageTk  # Pour manipuler et afficher des images
from datetime import datetime  # Pour gérer la date et l'heure
import json  # Pour lire et écrire des fichiers JSON
import os  # Pour vérifier si des fichiers existent
import sqlite3  # Base de données locale pour les comptes utilisateurs
import hashlib  # Hachage des mots de passe
import secrets  # Génération de sels cryptographiques


# Gère les comptes utilisateurs dans une base SQLite locale.
# Remplace l'authentification via Google Sheets (nécessitait des identifiants Google
# externes non fournis avec le projet) afin que l'application fonctionne entièrement
# hors-ligne, sans dépendance à un service tiers.
class AuthManager:
    # Comptes de démonstration créés automatiquement au premier lancement
    DEFAULT_USERS = [
        ("admin", "admin123", "admin"),
        ("manager", "manager123", "manager"),
        ("user", "user123", "user"),
    ]

    def __init__(self, db_path="smarthome_auth.db"):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    username TEXT PRIMARY KEY,
                    salt TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL
                )
            """)
            count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            if count == 0:
                for username, password, role in self.DEFAULT_USERS:
                    self._create_user(conn, username, password, role)
            conn.commit()

    @staticmethod
    def _hash_password(password, salt):
        # PBKDF2-HMAC-SHA256 : dérivation lente du mot de passe pour résister au brute-force
        return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 100_000).hex()

    def _create_user(self, conn, username, password, role):
        salt = secrets.token_hex(16)
        password_hash = self._hash_password(password, salt)
        conn.execute("INSERT INTO users (username, salt, password_hash, role) VALUES (?, ?, ?, ?)",
                     (username, salt, password_hash, role))

    def authenticate(self, username, password):
        """Retourne le rôle de l'utilisateur si les identifiants sont valides, sinon None."""
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute("SELECT salt, password_hash, role FROM users WHERE username = ?",
                                (username,)).fetchone()
        if row is None:
            return None
        salt, password_hash, role = row
        return role if self._hash_password(password, salt) == password_hash else None


# Définition de la classe RoomManager pour gérer les pièces, appareils et scénarios
class RoomManager:
    def __init__(self, filename="rooms.json"):
        self.filename = filename  # Nom du fichier où on stocke les données
        self.data = {"rooms": [], "devices": {}, "scenarios": []}  # Structure de base : pièces, appareils, scénarios
        self.load_data()  # Charge les données au démarrage

    def load_data(self):
        # Charge les données depuis le fichier JSON
        if os.path.exists(self.filename):  # Vérifie si le fichier existe
            try:
                with open(self.filename, 'r') as f:
                    loaded_data = json.load(f)  # Lit le fichier JSON
                    # Vérifie que les données ont la bonne structure
                    if isinstance(loaded_data, dict) and all(k in loaded_data for k in ["rooms", "devices", "scenarios"]):
                        self.data = loaded_data  # Si oui, on les utilise
                    else:
                        print("Avertissement : données non valides dans rooms.json, réinitialisation par défaut.")  # Sinon, réinitialise
                        self.data = {"rooms": [], "devices": {}, "scenarios": []}
            except (json.JSONDecodeError, IOError) as e:
                print(f"Erreur lors du chargement de rooms.json : {e}. Initialisation avec les données par défaut.")  # Erreur de lecture
                self.data = {"rooms": [], "devices": {}, "scenarios": []}
        else:
            self.data = {"rooms": [], "devices": {}, "scenarios": []}  # Si fichier absent, initialise vide

    def save_data(self):
        # Sauvegarde les données dans le fichier JSON
        with open(self.filename, 'w') as f:
            json.dump(self.data, f, indent=4)  # Écrit avec indentation pour lisibilité

    def add_room(self, room_name, room_type):
        # Ajoute une nouvelle pièce si elle n'existe pas déjà
        if not any(room["name"] == room_name for room in self.data["rooms"]):
            self.data["rooms"].append({"name": room_name, "type": room_type})  # Ajoute la pièce
            self.data["devices"][room_name] = []  # Initialise une liste d'appareils
            self.save_data()  # Sauvegarde

    def delete_room(self, room_name):
        # Supprime une pièce et ses appareils
        self.data["rooms"] = [room for room in self.data["rooms"] if room["name"] != room_name]  # Filtre la pièce
        if room_name in self.data["devices"]:
            del self.data["devices"][room_name]  # Supprime les appareils associés
        self.save_data()  # Sauvegarde

    def add_device(self, room_name, device_name):
        # Ajoute un appareil à une pièce
        if room_name not in self.data["devices"]:
            self.data["devices"][room_name] = []  # Crée la liste si elle n'existe pas
        if device_name not in self.data["devices"][room_name]:
            self.data["devices"][room_name].append(device_name)  # Ajoute l'appareil
            self.save_data()  # Sauvegarde

    def remove_device(self, room_name, device_name):
        # Supprime un appareil d'une pièce
        if room_name in self.data["devices"] and device_name in self.data["devices"][room_name]:
            self.data["devices"][room_name].remove(device_name)  # Retire l'appareil
            self.save_data()  # Sauvegarde

    def get_rooms(self):
        # Retourne la liste des pièces avec leur type
        return [(room["name"], room["type"]) for room in self.data["rooms"]]

    def get_devices(self, room_name):
        # Retourne la liste des appareils d'une pièce
        return self.data["devices"].get(room_name, [])

    def add_scenario(self, scenario_name, actions):
        # Ajoute un scénario si le nom est unique
        if not any(s["name"] == scenario_name for s in self.data["scenarios"]):
            self.data["scenarios"].append({"name": scenario_name, "actions": actions})  # Ajoute le scénario
            self.save_data()  # Sauvegarde

    def delete_scenario(self, scenario_name):
        # Supprime un scénario par son nom
        self.data["scenarios"] = [s for s in self.data["scenarios"] if s["name"] != scenario_name]
        self.save_data()  # Sauvegarde

    def get_scenarios(self):
        # Retourne la liste des scénarios
        return self.data["scenarios"]


# Classe pour afficher un thermomètre graphique
class ThermometerFrame(tk.Frame):
    def __init__(self, parent, room, device_states, app):
        super().__init__(parent, bg="#1E3A8A")  # Initialise un cadre avec fond bleu foncé
        self.room = room  # Nom de la pièce
        self.device_states = device_states  # État des appareils (ex: température)
        self.app = app  # Référence à l'application principale

        # Si la température n'est pas définie, on la met à 12°C
        if f"{room}_temp" not in self.device_states:
            self.device_states[f"{room}_temp"] = 12

        # Crée un canvas pour dessiner le thermomètre
        self.canvas = tk.Canvas(self, width=100, height=300, bg="#1E3A8A", bd=0, highlightthickness=0)
        self.canvas.pack(pady=20)  # Ajoute un espace autour

        # Associe des événements pour glisser la température
        self.canvas.bind("<B1-Motion>", self.drag_thermometer)  # Quand on bouge avec clic gauche
        self.canvas.bind("<Button-1>", self.drag_thermometer)  # Quand on clique

        # Si l'utilisateur est manager et pas dans chambre2, on change le curseur
        if self.app.current_user_role == "manager" and self.room != "chambre2":
            self.canvas.config(cursor="circle")  # Curseur "interdit"

        self.update_thermometer()  # Dessine le thermomètre au départ

    def drag_thermometer(self, event):
        # Vérifie les permissions avant de modifier
        if self.app.current_user_role == "manager" and self.room != "chambre2":
            messagebox.showerror( "Autorisation refusée" , "Les gestionnaires ne peuvent régler la température que dans la chambre 2 !")
            return  # Stop si pas autorisé

        # Calcule la nouvelle température en fonction de la position du clic
        y = max(20, min(250, event.y))  # Limite entre 20 et 250 pixels
        self.device_states[f"{self.room}_temp"] = round(12 + ((250 - y) / 230) * 12)  # Converti en température (12-24°C)
        self.update_thermometer()  # Met à jour l'affichage

    def update_thermometer(self):
        # Met à jour le dessin du thermomètre
        self.canvas.delete("all")  # Efface tout
        temp = self.device_states[f"{self.room}_temp"]  # Récupère la température

        # Choisit la couleur selon la température
        if temp < 16:
            color = "blue"
        elif temp < 20:
            color = "green"
        else:
            color = "red"

        # Dessine le thermomètre (rectangle + bulbe)
        self.canvas.create_rectangle(40, 20, 60, 250, outline="black", width=2)  # Tube
        self.canvas.create_oval(30, 250, 70, 290, outline="black", width=2)  # Bulbe

        # Calcule la hauteur du remplissage
        fill_height = 250 - ((temp - 12) / 12 * 230)
        self.canvas.create_rectangle(41, fill_height, 59, 250, fill=color)  # Remplissage du tube
        self.canvas.create_oval(32, 250, 68, 288, fill=color, outline=color)  # Remplissage du bulbe

        # Ajoute les graduations (12 à 24°C)
        for i in range(12, 25, 2):
            y = 250 - ((i - 12) / 12 * 230)
            self.canvas.create_text(20, y, text=f"{i}°", font=("Roboto Mono", 10))  # Texte
            self.canvas.create_line(35, y, 40, y, width=2)  # Trait

        # Affiche la température actuelle en haut
        self.canvas.create_text(50, 10, text=f"{temp}°", font=("Roboto Mono", 12, "bold"), fill=color)


# Classe principale de l'application SmartHome
class SmartHomeApp:
    def __init__(self, root):
        self.root = root  # Fenêtre principale
        self.root.title("Domotique")  # Titre de la fenêtre
        self.root.geometry("1440x1024")  # Taille de la fenêtre
        self.root.configure(bg="#1E3A8A")  # Fond bleu foncé
        # Définit les polices utilisées
        self.fonts = {
            "title": font.Font(family="Roboto Mono", size=18, weight="bold"),
            "pref": font.Font(family="Roboto Mono", size=12, weight="bold"),
            "small": font.Font(family="Roboto Mono", size=10)
        }
        self.device_states = {}  # Dictionnaire pour suivre l'état des appareils
        self.device_buttons = {}  # Dictionnaire pour les boutons des appareils
        self.room_manager = RoomManager()  # Gestion des pièces
        self.auth_manager = AuthManager()  # Gestion des comptes utilisateurs (base SQLite locale)
        self.custom_rooms = self.room_manager.get_rooms()  # Liste des pièces personnalisées
        self.current_user_role = None  # Rôle de l'utilisateur (user, manager, admin)
        self.load_images()  # Charge les images

        # Liste des pièces prédéfinies
        predefined_rooms = ["chambre", "chambre2", "cuisine", "bureau", "salon", "bain"]
        all_rooms = predefined_rooms + [r[0] for r in self.custom_rooms]  # Toutes les pièces
        # Initialise les états de base pour chaque pièce
        for room in all_rooms:
            self.device_states[f"{room}_lampe"] = False  # Lampe éteinte
            self.device_states[f"{room}_temp"] = 12  # Température à 12°C
            if room in ["cuisine", "salon", "bureau", "chambre", "chambre2"]:
                self.device_states[f"{room}_volet"] = False  # Volet fermé
                self.device_states[f"{room}_porte"] = False  # Porte fermée
            if room in ["cuisine", "salon", "bureau"]:
                self.device_states[f"{room}_camera"] = False  # Caméra éteinte

        self.initialize_room_devices()  # Initialise les appareils spécifiques
        self.login_page()  # Affiche la page de connexion au démarrage

    def has_permission(self, required_role):
        """Vérifie si l'utilisateur a le rôle requis"""
        role_hierarchy = {"user": 0, "manager": 1, "admin": 2}  # Hiérarchie des rôles
        current_level = role_hierarchy.get(self.current_user_role, 0)  # Niveau actuel
        required_level = role_hierarchy.get(required_role, 0)  # Niveau requis
        return current_level >= required_level  # Vrai si assez de droits

    def show_permission_error(self):
        # Affiche une erreur si pas de permission
        messagebox.showerror("Permission Refusée", "Vous n'avez pas les permissions nécessaires pour cette action.")

    def initialize_room_devices(self):
        # Initialise les appareils spécifiques pour chaque pièce
        for device in ["aircon", "desklight", "lampechevet"]:
            self.device_states[f"chambre_{device}"] = False  # Chambre
            self.device_states[f"chambre2_{device}"] = False  # Chambre 2
        for device in ["dishwasher", "four", "machinecoffee", "microonde", "plaquecuisson", "airfryer"]:
            self.device_states[f"cuisine_{device}"] = False  # Cuisine
        for device in ["lampe", "smartplug", "speakers", "tv", "ventilator"]:
            self.device_states[f"salon_{device}"] = False  # Salon
        for device in ["mirror", "smartlight", "smartplug", "vacuumcleaner", "washingmachine", "waterheater"]:
            self.device_states[f"bain_{device}"] = False  # Salle de bain
        for device in ["desklamp", "smartplug", "speakers", "whiteboard"]:
            self.device_states[f"bureau_{device}"] = False  # Bureau

        # Ajoute les appareils des pièces personnalisées
        for room_name, room_type in self.custom_rooms:
            template = self.get_room_template(room_type)
            for device, _ in template["devices"]:
                self.device_states[f"{room_name}_{device}"] = False
            for device in self.room_manager.get_devices(room_name):
                self.device_states[f"{room_name}_{device}"] = False

    def get_room_template(self, room_type):
        # Retourne un modèle pour chaque type de pièce (appareils, image, etc.)
        room_templates = {
            "chambre": {
                "devices": [("aircon", "aircon"), ("desklight", "desklight"), ("lampechevet", "lampechevet")],
                "image_path": "Images/chambre.png",
                "device_images": "chambre",
                "extra": ["volet", "porte"]
            },
            "cuisine": {
                "devices": [("dishwasher", "dishwasher"), ("four", "four"), ("machinecoffee", "machinecoffe"),
                            ("microonde", "micronde"), ("plaquecuisson", "plaquecuisson"), ("airfryer", "airfryer")],
                "image_path": "Images/cuisine.png",
                "device_images": "cuisine",
                "extra": ["volet", "porte", "camera"]
            },
            "bureau": {
                "devices": [("desklamp", "desklamp"), ("smartplug", "smartplug"),
                            ("speakers", "speakers"), ("whiteboard", "whiteboard")],
                "image_path": "Images/bureau.png",
                "device_images": "bureau",
                "extra": ["volet", "porte", "camera"]
            },
            "salon": {
                "devices": [("lampe", "lampe"), ("smartplug", "smartplug"), ("speakers", "speakers"),
                            ("tv", "tv"), ("ventilator", "ventilator")],
                "image_path": "Images/salon.png",
                "device_images": "salon",
                "extra": ["volet", "porte", "camera"]
            },
            "salle de bain": {
                "devices": [("mirror", "mirror"), ("smartlight", "smartlight"),
                            ("smartplug", "smartplug"), ("vacuumcleaner", "vacuumcleaner"),
                            ("washingmachine", "washingmachine"), ("waterheater", "waterheater")],
                "image_path": "Images/bain.png",
                "device_images": "bathroom",
            },
            "bain": {
                "devices": [("mirror", "mirror"), ("smartlight", "smartlight"),
                            ("smartplug", "smartplug"), ("vacuumcleaner", "vacuumcleaner"),
                            ("washingmachine", "washingmachine"), ("waterheater", "waterheater")],
                "image_path": "Images/bain.png",
                "device_images": "bathroom",
            }
        }
        return room_templates.get(room_type.lower(), room_templates["chambre"])  # Retourne chambre par défaut

    def load_images(self):
        # Charge toutes les images utilisées dans l'application
        self.images = {}
        try:
            self.images = {
                "user_icon": self._load_image("img-removebg-preview.png", (120, 120)),  # Icône utilisateur
                "lamp": self._load_image("Images/lamp.png", (110, 110)),  # Image lampe
                "objet_connecte": self._load_image("Images/smart-device.png", (110, 100)),  # Appareil connecté
                "volet_fermee": self._load_image("Images/VoletPorte/volet-fermee.png", (110, 100)),  # Volet fermé
                "volet_ouvert": self._load_image("Images/VoletPorte/volet-ouverte.png", (110, 100)),  # Volet ouvert
                "porte_ouverte": self._load_image("Images/VoletPorte/porte-ouverte.png", (110, 100)),  # Porte ouverte
                "porte_fermee": self._load_image("Images/VoletPorte/porte-fermee.png", (110, 100)),  # Porte fermée
                "cameraON": self._load_image("Images/Exterieur/cameraON.png", (110, 100)),  # Caméra allumée
                "cameraOFF": self._load_image("Images/Exterieur/camerOFF.png", (110, 100)),  # Caméra éteinte
                "bureau": {k: self._load_image(f"Images/bureau/{k}.png", (110, 110)) for k in
                           ["desklamp", "smartplug", "speakers", "whiteboard"]},  # Appareils bureau
                "salon": {k: self._load_image(f"Images/Salon/{k}.png", (110, 110)) for k in
                          ["lampe", "smartplug", "speakers", "tv", "ventilator"]},  # Appareils salon
                "cuisine": {k: self._load_image(f"Images/cuisine/{k}.png", (110, 110)) for k in
                            ["dishwasher", "four", "machinecoffe", "micronde", "plaquecuisson", "airfryer"]},  # Cuisine
                "chambre": {k: self._load_image(f"Images/chambre/{k}.png", (110, 110)) for k in
                            ["aircon", "desklight", "lampechevet"]},  # Chambre
                "chambre2": {k: self._load_image(f"Images/chambre/{k}.png", (110, 110)) for k in
                             ["aircon", "desklight", "lampechevet"]},  # Chambre 2
                "bain": {k: self._load_image(f"Images/bathroom/{k}.png", (110, 110)) for k in
                         ["mirror", "smartlight", "smartplug", "vacuumcleaner", "washingmachine", "waterheater"]},  # Bain
                "pieces": {
                    "chambre": self._load_image("Images/chambre.png", (110, 110)),
                    "chambre2": self._load_image("Images/chambre.png", (110, 110)),
                    "cuisine": self._load_image("Images/cuisine.png", (110, 110)),
                    "bureau": self._load_image("Images/bureau.png", (110, 110)),
                    "salon": self._load_image("Images/salon.png", (110, 110)),
                    "bain": self._load_image("Images/bain.png", (110, 110))
                }
            }
            # Charge les images pour les pièces personnalisées
            for room_name, room_type in self.custom_rooms:
                template = self.get_room_template(room_type)
                self.images[room_name] = self.images[template["device_images"].replace("_bathroom", "bathroom")]
                self.images["pieces"][room_name] = self._load_image(template["image_path"], (110, 110))
        except FileNotFoundError as e:
            print(f"Error: Image file not found - {e}")  # Erreur si image manquante
            self.images = {}

    def _load_image(self, path, size):
        # Charge et redimensionne une image
        return ImageTk.PhotoImage(Image.open(path).resize(size, Image.LANCZOS))

    def switch_frame(self, new_frame_func):
        for widget in self.root.winfo_children():
            widget.destroy()
        self.device_buttons.clear()
        self.camera_button = None  
        self.volet_button = None  
        self.porte_button = None 
        new_frame_func()

    def verifier_identifiant(self):
        # Vérifie les identifiants saisis contre la base SQLite locale
        identifiant, mp = self.identifiant_input.get(), self.mp_input.get()
        # Vérifie les règles du mot de passe
        symboles_interdits = ['$', '%', '#', '&', '{', '}', '[', ']', '|', '\\', '^', '~', '<', '>']
        if len(mp) > 16:
            self.erreur_label.config(text="Erreur: Le mot de passe ne doit pas dépasser 16 caractères", bg="red")
            return
        if any(symbole in mp for symbole in symboles_interdits):
            self.erreur_label.config(text="Le mot de passe contient un symbole interdit", bg="red")
            return

        role = self.auth_manager.authenticate(identifiant, mp)
        if role:
            self.current_user_role = role  # Définit le rôle
            self.switch_frame(self.page_pieces)  # Passe à la page des pièces
            return

        self.erreur_label.config(text="Erreur: Identifiant ou mot de passe incorrect", bg="red")

    def update_time(self, label):
        # Met à jour l'heure affichée toutes les secondes
        label.config(text=datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        label.after(1000, self.update_time, label)  # Relance après 1 seconde

    def create_top_frame(self):
        # Crée la barre du haut avec déconnexion et heure
        top_frame = tk.Frame(self.root, bg="#1E3A8A")
        top_frame.pack(fill="x", pady=5)
        tk.Button(top_frame, text="Déconnexion", bg="#1E3A8A", fg="white", font=self.fonts["small"], borderwidth=0,
                  command=lambda: self.switch_frame(self.login_page)).pack(side="left", padx=10)
        tk.Label(top_frame, text="👤", fg="white", bg="#1E3A8A", font=("Arial", 14)).pack(side="left", padx=10)
        date_label = tk.Label(top_frame, fg="white", bg="#1E3A8A", font=self.fonts["pref"])
        date_label.pack(side="right", padx=10, pady=5)
        self.update_time(date_label)  # Lance la mise à jour de l'heure
        tk.Frame(self.root, height=1, bg="white").pack(fill="x", pady=2)  # Ligne séparatrice
        return top_frame

    def login_page(self):
        # Affiche la page de connexion
        tk.Label(self.root, image=self.images.get("user_icon"), bg="#1E3A8A").pack(pady=20)  # Icône utilisateur
        tk.Label(self.root, text="Bienvenue dans votre Domotique AHA", fg="white", bg="#1E3A8A", font=self.fonts["title"]).pack(pady=(0, 20))
        form_frame = tk.Frame(self.root, bg="#1E3A8A")
        form_frame.pack(pady=10)
        # Champs pour identifiant et mot de passe
        for text, var in [("Identifiant", "identifiant_input"), ("Mot de Passe", "mp_input")]:
            tk.Label(form_frame, text=text, fg="white", bg="#1E3A8A", font=self.fonts["pref"]).pack(anchor="w", pady=(0, 5))
            setattr(self, var, tk.Entry(form_frame, width=30, font=self.fonts["small"], relief="flat", bg="white", fg="black",
                                        show="*" if "mp" in var else ""))
            getattr(self, var).pack(ipady=6, pady=(0, 15 if text == "Identifiant" else 20))
        self.erreur_label = tk.Label(self.root, text="", fg="white", bg="#1E3A8A", font=self.fonts["pref"])
        self.erreur_label.pack(pady=(0, 10))
        tk.Button(self.root, text="Connexion", bg="black", fg="white", font=self.fonts["pref"], width=20, height=2,
                  relief="flat", command=self.verifier_identifiant).pack(pady=10)
        tk.Label(self.root, text="Comptes de démonstration : admin/admin123 · manager/manager123 · user/user123",
                 fg="#93C5FD", bg="#1E3A8A", font=self.fonts["small"]).pack(pady=(0, 5))
        tk.Label(self.root, text="Abderrahmane Anouar", fg="white",
             bg="#1E3A8A", font=self.fonts["small"]).pack(side="bottom", pady=10)

    def add_new_room(self):
        # Ajoute une nouvelle pièce (pour managers/admins)
        if not self.has_permission("manager"):
            self.show_permission_error()
            return
        popup = Toplevel(self.root)  # Nouvelle fenêtre
        popup.title("Ajouter une nouvelle pièce")
        popup.geometry("500x500")
        popup.configure(bg="#1E3A8A")
        popup.grab_set()  # Bloque la fenêtre principale
        tk.Label(popup, text="Ajouter une Nouvelle Pièce", fg="white", bg="#1E3A8A", font=self.fonts["title"]).pack(pady=10)
        tk.Label(popup, text="Nom de la pièce:", fg="white", bg="#1E3A8A", font=self.fonts["pref"]).pack(pady=5)
        name_entry = Entry(popup, font=self.fonts["small"], width=25)
        name_entry.pack(pady=5)
        tk.Label(popup, text="Type de pièce:", fg="white", bg="#1E3A8A", font=self.fonts["pref"]).pack(pady=5)
        room_types = ["Chambre", "Cuisine", "Bureau", "Salon", "Salle de Bain"]
        room_type_var = tk.StringVar(value=room_types[0])
        tk.OptionMenu(popup, room_type_var, *room_types).pack(pady=5)

        def submit():
            room_name = name_entry.get().strip().lower()
            room_type = room_type_var.get().lower()
            if not room_name:
                messagebox.showerror("Erreur", "Le nom de la pièce ne peut pas être vide!")
                return
            if room_name in ["chambre", "chambre2", "cuisine", "bureau", "salon", "bain"] or \
                    any(room_name == r[0] for r in self.custom_rooms):
                messagebox.showerror("Erreur", "Ce nom de pièce existe déjà!")
                return
            self.room_manager.add_room(room_name, room_type)
            self.custom_rooms = self.room_manager.get_rooms()
            # Initialise les états pour la nouvelle pièce
            self.device_states[f"{room_name}_lampe"] = False
            self.device_states[f"{room_name}_temp"] = 12
            if room_type in ["cuisine", "salon", "chambre", "bureau"]:
                self.device_states[f"{room_name}_volet"] = False
                self.device_states[f"{room_name}_porte"] = False
            if room_type in ["cuisine", "salon", "bureau"]:
                self.device_states[f"{room_name}_camera"] = False
            template = self.get_room_template(room_type)
            for device, _ in template["devices"]:
                self.device_states[f"{room_name}_{device}"] = False
            self.images[room_name] = self.images[template["device_images"].replace("_bathroom", "bathroom")]
            self.images["pieces"][room_name] = self._load_image(template["image_path"], (110, 110))
            popup.destroy()
            self.switch_frame(self.page_pieces)

        tk.Button(popup, text="Soumettre", bg="green", fg="white", font=self.fonts["pref"], width=15, height=2,
                  command=submit).pack(pady=20)
        tk.Button(popup, text="Annuler", bg="red", fg="white", font=self.fonts["pref"], width=15, height=2,
                  command=popup.destroy).pack(pady=5)

    def delete_room_popup(self):
        # Supprime une pièce personnalisée (pour managers/admins)
        if not self.has_permission("manager"):
            self.show_permission_error()
            return
        if not self.custom_rooms:
            messagebox.showinfo("Information", "Aucune pièce personnalisée à supprimer")
            return
        popup = Toplevel(self.root)
        popup.title("Supprimer une pièce")
        popup.geometry("500x500")
        popup.configure(bg="#1E3A8A")
        popup.grab_set()
        tk.Label(popup, text="Supprimer une Pièce", fg="white", bg="#1E3A8A", font=self.fonts["title"]).pack(pady=10)
        tk.Label(popup, text="Sélectionnez la pièce à supprimer:", fg="white", bg="#1E3A8A",
                 font=self.fonts["pref"]).pack(pady=5)
        room_var = tk.StringVar(value=self.custom_rooms[0][0])
        room_menu = tk.OptionMenu(popup, room_var, *[room[0] for room in self.custom_rooms])
        room_menu.pack(pady=10)

        def delete():
            room_name = room_var.get()
            self.room_manager.delete_room(room_name)
            self.custom_rooms = self.room_manager.get_rooms()
            keys_to_remove = [key for key in self.device_states.keys() if key.startswith(f"{room_name}_")]
            for key in keys_to_remove:
                del self.device_states[key]
            keys_to_remove = [key for key in self.device_buttons.keys() if key.startswith(f"{room_name}_")]
            for key in keys_to_remove:
                del self.device_buttons[key]
            if room_name in self.images:
                del self.images[room_name]
            if room_name in self.images["pieces"]:
                del self.images["pieces"][room_name]
            popup.destroy()
            self.switch_frame(self.page_pieces)

        tk.Button(popup, text="Supprimer", bg="red", fg="white", font=self.fonts["pref"], width=15, height=2,
                  command=delete).pack(pady=20)
        tk.Button(popup, text="Annuler", bg="black", fg="white", font=self.fonts["pref"], width=15, height=2,
                  command=popup.destroy).pack(pady=5)

    def create_room_selection_page(self, title, redirect_func):
        # Crée une page de sélection des pièces
        self.create_top_frame()
        tk.Label(self.root, text=title, fg="white", bg="#1E3A8A", font=self.fonts["pref"]).pack(pady=20)
        grid_frame = tk.Frame(self.root, bg="#1E3A8A")
        grid_frame.pack(expand=True)
        all_rooms = [
            ("chambre", "Chambre", "manager"),
            ("chambre2", "Chambre 2", "user"),
            ("cuisine", "Cuisine", "manager"),
            ("bureau", "Bureau", "manager"),
            ("salon", "Salon", "manager"),
            ("bain", "Salle de Bain", "manager")
        ]
        all_rooms += [(room_name, room_name.capitalize(), "manager") for room_name, _ in self.custom_rooms]
        accessible_rooms = [(img_key, label) for img_key, label, req_role in all_rooms if self.has_permission(req_role)]
        for idx, (img_key, label) in enumerate(accessible_rooms):
            button = tk.Button(grid_frame, text=label, image=self.images.get("pieces", {}).get(img_key), compound="bottom",
                               bg="#1E3A8A", fg="white", font=self.fonts["small"], borderwidth=0, activebackground="#1E3A8A",
                               command=lambda k=img_key: self.switch_frame(lambda: redirect_func(k)))
            button.grid(row=idx // 3, column=idx % 3, padx=30, pady=30, sticky="nsew")
        for i in range(3):
            grid_frame.grid_columnconfigure(i, weight=1)
        for i in range((len(accessible_rooms) + 2) // 3):
            grid_frame.grid_rowconfigure(i, weight=1)
        button_frame = tk.Frame(self.root, bg="#1E3A8A")
        button_frame.pack(pady=30)
        if self.has_permission("manager"):
            tk.Button(button_frame, text="+", font=("Arial", 20), width=3, height=1,
                      bg="#1E3A8A", fg="white", borderwidth=2, relief="solid",
                      command=self.add_new_room).pack(side="left", padx=10)
            if self.custom_rooms:
                tk.Button(button_frame, text="×", font=("Arial", 20), width=3, height=1,
                          bg="#1E3A8A", fg="red", borderwidth=2, relief="solid",
                          command=self.delete_room_popup).pack(side="left", padx=10)
        if self.has_permission("admin"):
            tk.Button(button_frame, text="Scénarios", bg="#1E3A8A", fg="white", font=self.fonts["pref"],
                      command=lambda: self.switch_frame(self.scenarios_page)).pack(side="left", padx=10)

    def page_pieces(self):
        # Affiche la page de sélection des pièces
        self.create_room_selection_page("Choisissez Votre Pièce", self.redirect_to_eclairage)

    def redirect_to_eclairage(self, img_key):
        # Redirige vers la page d'éclairage appropriée
        room_handlers = {
            "chambre": self.eclairage_chambre,
            "chambre2": self.eclairage_chambre2,
            "cuisine": self.eclairage_cuisine,
            "bureau": self.eclairage_bureau,
            "salon": self.eclairage_salon,
            "bain": self.eclairage_bain
        }
        if img_key in [r[0] for r in self.custom_rooms]:
            self.eclairage_generic(img_key, has_devices=True)
        else:
            handler = room_handlers.get(img_key, self.eclairage_generic)
            handler(img_key)

    def eclairage_exterieur(self, room=None):
        # Page pour l'éclairage extérieur
        self.eclairage_generic(room or "exterieur", has_devices=False)

    def toggle_device_state(self, state_key):
        # Change l'état d'un appareil (allumé/éteint)
        room, device = state_key.split("_", 1)
        if self.current_user_role == "admin":  # Admin peut tout faire
            self.device_states[state_key] = not self.device_states[state_key]
            new_color = "green" if self.device_states[state_key] else "red"
            if state_key in self.device_buttons:
                self.device_buttons[state_key].config(bg=new_color)
            return
        if self.current_user_role == "manager":  # Manager a des restrictions
            if device == "temp" and room != "chambre2":
                messagebox.showerror("Autorisation refusée", "Les gestionnaires ne peuvent régler la température que dans la chambre 2 !")
                return
            self.device_states[state_key] = not self.device_states[state_key]
            new_color = "green" if self.device_states[state_key] else "red"
            if state_key in self.device_buttons:
                self.device_buttons[state_key].config(bg=new_color)
            return
        if room == "chambre2" and device == "temp":  # User ne peut que chambre2 temp
            self.device_states[state_key] = not self.device_states[state_key]
            new_color = "green" if self.device_states[state_key] else "red"
            if state_key in self.device_buttons:
                self.device_buttons[state_key].config(bg=new_color)
            return
        self.show_permission_error()

    def eclairage_generic(self, room, has_devices=False):
        self.create_top_frame()
        tk.Label(self.root, text=f"{room}", fg="white", bg="#1E3A8A", font=self.fonts["pref"]).pack(pady=20)
        if self.has_permission("manager") or room == "chambre2":
            tk.Label(self.root, text="Choisissez votre lampe ou appareil", fg="white", bg="#1E3A8A",
                    font=("Roboto Mono", 12)).pack(pady=10)
        content_frame = tk.Frame(self.root, bg="#1E3A8A")
        content_frame.pack(expand=True, pady=30)
        devices_frame = tk.Frame(content_frame, bg="#1E3A8A")
        devices_frame.pack(side="left", padx=20)
        
        # Bouton Lampe
        state_key = f"{room}_lampe"
        button_state = "normal" if (self.has_permission("manager") or room == "chambre2") else "disabled"
        lamp_button = tk.Button(devices_frame, text="Lampe", image=self.images.get("lamp"), compound="bottom",
                                bg="green" if self.device_states[state_key] else "red", borderwidth=5,
                                fg="white", font=self.fonts["small"], command=lambda: self.toggle_device_state(state_key),
                                state=button_state)
        lamp_button.grid(row=0, column=0, padx=20)
        self.device_buttons[state_key] = lamp_button

        # Bouton Appareils (si applicable)
        if self.has_permission("manager"):
            device_command = lambda: self.switch_frame(lambda: self.appareils_generic(room)) if has_devices else None
            tk.Button(devices_frame, text="Appareils", image=self.images.get("objet_connecte"), compound="bottom",
                    bg="#1E3A8A", borderwidth=0, fg="white", font=self.fonts["small"],
                    command=device_command).grid(row=0, column=1, padx=20)

        # Définition des pièces avec volet, porte, caméra
        pieces_avec_volet = ["cuisine", "salon", "bureau", "chambre", "chambre2"]
        pieces_avec_porte = ["cuisine", "chambre", "salon", "bureau", "chambre2"]
        pieces_avec_camera = ["cuisine", "salon", "bureau"]
        custom_volet = room in [r[0] for r in self.custom_rooms if r[1] in pieces_avec_volet]
        custom_porte = room in [r[0] for r in self.custom_rooms if r[1] in pieces_avec_porte]
        custom_camera = room in [r[0] for r in self.custom_rooms if r[1] in pieces_avec_camera]

        # Bouton Volet
        if (room in pieces_avec_volet or custom_volet) and self.has_permission("manager"):
            volet_state_key = f"{room}_volet"
            volet_button = tk.Button(devices_frame, text="Volet",
                                    image=self.images.get("volet_fermee" if self.device_states.get(volet_state_key, False) else "volet_ouvert"),
                                    compound="bottom", bg="#1E3A8A", borderwidth=5, fg="white", font=self.fonts["small"],
                                    command=lambda: self.toggle_volet(room))
            volet_button.grid(row=0, column=2, padx=20)
            self.device_buttons[volet_state_key] = volet_button

        # Bouton Porte
        if (room in pieces_avec_porte or custom_porte) and self.has_permission("manager"):
            porte_state_key = f"{room}_porte"
            porte_button = tk.Button(devices_frame, text="Porte",
                                    image=self.images.get("porte_fermee" if self.device_states.get(porte_state_key, False) else "porte_ouverte"),
                                    compound="bottom", bg="#1E3A8A", borderwidth=5, fg="white", font=self.fonts["small"],
                                    command=lambda: self.toggle_porte(room))
            porte_button.grid(row=0, column=3, padx=20)
            self.device_buttons[porte_state_key] = porte_button

        # Bouton Caméra
        if (room in pieces_avec_camera or custom_camera) and self.has_permission("manager"):
            camera_state_key = f"{room}_camera"
            camera_button = tk.Button(devices_frame, text="Camera",
                                    image=self.images.get("cameraOFF" if self.device_states.get(camera_state_key, False) else "cameraON"),
                                    compound="bottom", bg="#1E3A8A", borderwidth=5, fg="white", font=self.fonts["small"],
                                    command=lambda: self.toggle_camera(room))
            camera_button.grid(row=0, column=4, padx=20)
            self.device_buttons[camera_state_key] = camera_button

        thermometer_frame = ThermometerFrame(content_frame, room, self.device_states, self)
        thermometer_frame.pack(side="right", padx=20)
        tk.Button(self.root, text="Retour", bg="black", fg="white", font=self.fonts["pref"],
                command=lambda: self.switch_frame(self.page_pieces)).pack(pady=10)
    
    def toggle_volet(self, room):
        # Vérifie si l'utilisateur a la permission "manager"
        if not self.has_permission("manager"):
            self.show_permission_error()  # Affiche une erreur si l'utilisateur n'a pas la permission
            return  # Arrête l'exécution de la fonction
        
        state_key = f"{room}_volet"  # Clé d'état du volet pour la pièce donnée

        # Initialise l'état du volet s'il n'existe pas encore
        if state_key not in self.device_states:
            self.device_states[state_key] = False  # Par défaut, le volet est fermé

        # Inverse l'état du volet (ouvert → fermé, fermé → ouvert)
        self.device_states[state_key] = not self.device_states[state_key]

        # Vérifie si le bouton correspondant existe et met à jour l'image affichée
        if state_key in self.device_buttons and self.device_buttons[state_key].winfo_exists():
            self.device_buttons[state_key].config(
                image=self.images.get("volet_fermee" if self.device_states[state_key] else "volet_ouvert")
            )


    def toggle_porte(self, room):
        # Vérifie si l'utilisateur a la permission "manager"
        if not self.has_permission("manager"):
            self.show_permission_error()  # Affiche une erreur si pas autorisé
            return  # Stoppe la fonction

        state_key = f"{room}_porte"  # Clé d'état de la porte pour la pièce donnée

        # Initialise l'état de la porte s'il n'est pas encore défini
        if state_key not in self.device_states:
            self.device_states[state_key] = False  # Par défaut, porte fermée

        # Change l'état de la porte (ouverte ↔ fermée)
        self.device_states[state_key] = not self.device_states[state_key]

        # Met à jour l'image de la porte si le bouton correspondant existe
        if state_key in self.device_buttons and self.device_buttons[state_key].winfo_exists():
            self.device_buttons[state_key].config(
                image=self.images.get("porte_fermee" if self.device_states[state_key] else "porte_ouverte")
            )


    def toggle_camera(self, room):
        # Vérifie si l'utilisateur a la permission "manager"
        if not self.has_permission("manager"):
            self.show_permission_error()  # Affiche une erreur si l'utilisateur n'a pas la permission
            return  # Stoppe la fonction

        state_key = f"{room}_camera"  # Clé d'état de la caméra pour la pièce donnée

        # Initialise l'état de la caméra si ce n'est pas encore fait
        if state_key not in self.device_states:
            self.device_states[state_key] = False  # Par défaut, la caméra est éteinte

        # Bascule l'état de la caméra (éteinte ↔ allumée)
        self.device_states[state_key] = not self.device_states[state_key]

        # Vérifie si le bouton correspondant existe et met à jour son image
        if state_key in self.device_buttons and self.device_buttons[state_key].winfo_exists():
            self.device_buttons[state_key].config(
                image=self.images.get("cameraOFF" if self.device_states[state_key] else "cameraON")
            )


    def eclairage_chambre(self, room):
        # Page éclairage pour chambre
        self.eclairage_generic(room, has_devices=True)

    def eclairage_chambre2(self, room):
        # Page éclairage pour chambre2
        self.eclairage_generic(room, has_devices=True)

    def eclairage_bureau(self, room):
        # Page éclairage pour bureau
        self.eclairage_generic(room, has_devices=True)

    def eclairage_cuisine(self, room):
        # Page éclairage pour cuisine
        self.eclairage_generic(room, has_devices=True)

    def eclairage_salon(self, room):
        # Page éclairage pour salon
        self.eclairage_generic(room, has_devices=True)

    def eclairage_bain(self, room):
        # Page éclairage pour salle de bain
        self.eclairage_generic(room, has_devices=True)

    def add_device_popup(self, room):
        # Ajoute un appareil à une pièce
        if not self.has_permission("manager"):
            self.show_permission_error()
            return
        popup = Toplevel(self.root)
        popup.title(f"Ajouter un appareil à {room}")
        popup.geometry("500x500")
        popup.configure(bg="#1E3A8A")
        popup.grab_set()
        tk.Label(popup, text="Ajouter un Appareil", fg="white", bg="#1E3A8A", font=self.fonts["title"]).pack(pady=10)
        tk.Label(popup, text="Nom de l'appareil:", fg="white", bg="#1E3A8A", font=self.fonts["pref"]).pack(pady=5)
        name_entry = Entry(popup, font=self.fonts["small"], width=25)
        name_entry.pack(pady=5)

        def submit():
            device_name = name_entry.get().strip().lower()
            if not device_name:
                messagebox.showerror("Erreur", "Le nom de l'appareil ne peut pas être vide!")
                return
            room_type = next((r[1] for r in self.custom_rooms if r[0] == room), room)
            template_devices = [d[0] for d in self.get_room_template(room_type)["devices"]]
            all_devices = template_devices + self.room_manager.get_devices(room)
            if device_name in all_devices:
                messagebox.showerror("Erreur", "Cet appareil existe déjà dans cette pièce!")
                return
            self.room_manager.add_device(room, device_name)
            self.device_states[f"{room}_{device_name}"] = False
            if room not in self.images or device_name not in self.images.get(room, {}):
                self.images.setdefault(room, {})[device_name] = self.images["objet_connecte"]
            popup.destroy()
            self.switch_frame(lambda: self.appareils_generic(room))

        tk.Button(popup, text="Soumettre", bg="green", fg="white", font=self.fonts["pref"], width=15, height=2,
                  command=submit).pack(pady=20)
        tk.Button(popup, text="Annuler", bg="red", fg="white", font=self.fonts["pref"], width=15, height=2,
                  command=popup.destroy).pack(pady=5)

    def remove_device_popup(self, room):
        # Supprime un appareil d'une pièce
        if not self.has_permission("manager"):
            self.show_permission_error()
            return
        custom_devices = self.room_manager.get_devices(room)
        if not custom_devices:
            messagebox.showinfo("Information", "Aucun appareil personnalisé à supprimer dans cette pièce")
            return
        popup = Toplevel(self.root)
        popup.title(f"Supprimer un appareil de {room}")
        popup.geometry("500x500")
        popup.configure(bg="#1E3A8A")
        popup.grab_set()
        tk.Label(popup, text="Supprimer un Appareil", fg="white", bg="#1E3A8A", font=self.fonts["title"]).pack(pady=10)
        tk.Label(popup, text="Sélectionnez l'appareil à supprimer:", fg="white", bg="#1E3A8A",
                 font=self.fonts["pref"]).pack(pady=5)
        device_var = tk.StringVar(value=custom_devices[0])
        device_menu = tk.OptionMenu(popup, device_var, *custom_devices)
        device_menu.pack(pady=10)

        def delete():
            device_name = device_var.get()
            self.room_manager.remove_device(room, device_name)
            state_key = f"{room}_{device_name}"
            if state_key in self.device_states:
                del self.device_states[state_key]
            if state_key in self.device_buttons:
                del self.device_buttons[state_key]
            if room in self.images and device_name in self.images[room]:
                del self.images[room][device_name]
            popup.destroy()
            self.switch_frame(lambda: self.appareils_generic(room))

        tk.Button(popup, text="Supprimer", bg="red", fg="white", font=self.fonts["pref"], width=15, height=2,
                  command=delete).pack(pady=20)
        tk.Button(popup, text="Annuler", bg="black", fg="white", font=self.fonts["pref"], width=15, height=2,
                  command=popup.destroy).pack(pady=5)

    def appareils_generic(self, room):
        # Page pour gérer les appareils d'une pièce
        self.create_top_frame()
        tk.Label(self.root, text=f"Appareils: {room}", fg="white", bg="#1E3A8A", font=self.fonts["pref"]).pack(pady=20)
        tk.Label(self.root, text="Choisissez votre appareil", fg="white", bg="#1E3A8A", font=("Roboto Mono", 12)).pack(pady=10)
        devices_frame = tk.Frame(self.root, bg="#1E3A8A")
        devices_frame.pack(expand=True, pady=30)
        room_type = next((r[1] for r in self.custom_rooms if r[0] == room), room)
        template_devices = self.get_room_template(room_type)["devices"]
        custom_devices = self.room_manager.get_devices(room)
        all_devices = template_devices + [(d, d) for d in custom_devices]
        for idx, (device_key, image_key) in enumerate(all_devices):
            state_key = f"{room}_{device_key}"
            button_state = "normal" if self.has_permission("manager") else "disabled"
            button = tk.Button(devices_frame, text=device_key.capitalize(),
                               image=self.images.get(room, {}).get(image_key, self.images["objet_connecte"]),
                               compound="bottom", bg="green" if self.device_states.get(state_key, False) else "red",
                               borderwidth=5, fg="white", font=self.fonts["small"],
                               command=lambda k=state_key: self.toggle_device_state(k), state=button_state)
            button.grid(row=idx // 3, column=idx % 3, padx=20, pady=10)
            self.device_buttons[state_key] = button
        button_frame = tk.Frame(self.root, bg="#1E3A8A")
        button_frame.pack(pady=20)
        if self.has_permission("manager"):
            tk.Button(button_frame, text="+", font=("Arial", 20), width=3, height=1,
                      bg="#1E3A8A", fg="white", borderwidth=2, relief="solid",
                      command=lambda: self.add_device_popup(room)).pack(side="left", padx=10)
            if custom_devices:
                tk.Button(button_frame, text="×", font=("Arial", 20), width=3, height=1,
                          bg="#1E3A8A", fg="red", borderwidth=2, relief="solid",
                          command=lambda: self.remove_device_popup(room)).pack(side="left", padx=10)
        tk.Button(self.root, text="Retour", bg="black", fg="white", font=self.fonts["pref"],
                  command=lambda: self.switch_frame(lambda: self.eclairage_generic(room, has_devices=True))).pack(pady=10)

    def scenarios_page(self):
        # Page pour gérer les scénarios (admins seulement)
        if not self.has_permission("admin"):
            self.show_permission_error()
            self.switch_frame(self.page_pieces)
            return
        self.create_top_frame()
        tk.Label(self.root, text="Gestion des Scénarios", fg="white", bg="#1E3A8A", font=self.fonts["pref"]).pack(pady=20)
        scenarios_frame = tk.Frame(self.root, bg="#1E3A8A")
        scenarios_frame.pack(expand=True, pady=20)
        scenarios = self.room_manager.get_scenarios()
        if not scenarios:
            tk.Label(scenarios_frame, text="Aucun scénario créé", fg="white", bg="#1E3A8A",
                     font=self.fonts["small"]).pack(pady=10)
        else:
            for idx, scenario in enumerate(scenarios):
                frame = tk.Frame(scenarios_frame, bg="#1E3A8A")
                frame.pack(fill="x", pady=5)
                tk.Label(frame, text=scenario["name"], fg="white", bg="#1E3A8A", font=self.fonts["small"]).pack(side="left", padx=10)
                tk.Button(frame, text="Activer", bg="green", fg="white", font=self.fonts["small"],
                          command=lambda s=scenario: self.activate_scenario(s)).pack(side="left", padx=5)
                tk.Button(frame, text="Supprimer", bg="red", fg="white", font=self.fonts["small"],
                          command=lambda n=scenario["name"]: self.delete_scenario(n)).pack(side="left", padx=5)
        button_frame = tk.Frame(self.root, bg="#1E3A8A")
        button_frame.pack(pady=20)
        tk.Button(button_frame, text="+ Ajouter un scénario", bg="#1E3A8A", fg="white", font=self.fonts["pref"],
                  command=self.add_scenario_popup).pack(side="left", padx=10)
        tk.Button(self.root, text="Retour", bg="black", fg="white", font=self.fonts["pref"],
                  command=lambda: self.switch_frame(self.page_pieces)).pack(pady=10)

    def activate_scenario(self, scenario):
        for action in scenario["actions"]:
            room, device, state = action["room"], action["device"], action["state"]
            state_key = f"{room}_{device}"
            self.device_states[state_key] = state  # Met à jour l'état interne
            # Vérifie si le bouton existe avant de le modifier
            if state_key in self.device_buttons and self.device_buttons[state_key].winfo_exists():
                if device == "volet":
                    self.device_buttons[state_key].config(image=self.images.get("volet_fermee" if state else "volet_ouvert"))
                elif device == "porte":
                    self.device_buttons[state_key].config(image=self.images.get("porte_fermee" if state else "porte_ouverte"))
                elif device == "camera":
                    self.device_buttons[state_key].config(image=self.images.get("cameraOFF" if state else "cameraON"))
                else:
                    self.device_buttons[state_key].config(bg="green" if state else "red")
        messagebox.showinfo("Succès", f"Scénario '{scenario['name']}' activé!")
        self.switch_frame(self.scenarios_page)

    def delete_scenario(self, scenario_name):
        # Supprime un scénario
        self.room_manager.delete_scenario(scenario_name)
        self.switch_frame(self.scenarios_page)

    def add_scenario_popup(self):
        # Ajoute un nouveau scénario (admins seulement)
        if not self.has_permission("admin"):
            self.show_permission_error()
            return
        popup = Toplevel(self.root)
        popup.title("Ajouter un Scénario")
        popup.geometry("600x600")
        popup.configure(bg="#1E3A8A")
        popup.grab_set()
        tk.Label(popup, text="Créer un Nouveau Scénario", fg="white", bg="#1E3A8A", font=self.fonts["title"]).pack(pady=10)
        tk.Label(popup, text="Nom du scénario:", fg="white", bg="#1E3A8A", font=self.fonts["pref"]).pack(pady=5)
        name_entry = Entry(popup, font=self.fonts["small"], width=30)
        name_entry.pack(pady=5)
        actions_frame = tk.Frame(popup, bg="#1E3A8A")
        actions_frame.pack(pady=10, fill="both", expand=True)
        actions = []

        def get_devices_for_room(room):
            # Retourne les appareils disponibles pour une pièce
            room_type = next((r[1] for r in self.custom_rooms if r[0] == room), room)
            template = self.get_room_template(room_type)
            devices = ["lampe", "temp"]
            devices.extend([d[0] for d in template["devices"]])
            devices.extend(self.room_manager.get_devices(room))
            if room in ["cuisine", "salon", "bureau", "chambre", "chambre2"] or room_type in ["cuisine", "salon", "chambre", "bureau"]:
                devices.extend(["volet", "porte"])
            if room in ["cuisine", "salon", "bureau"] or room_type in ["cuisine", "salon", "bureau"]:
                devices.append("camera")
            return list(set(devices))

        def add_action():
            # Ajoute une action au scénario
            action_frame = tk.Frame(actions_frame, bg="#1E3A8A")
            action_frame.pack(fill="x", pady=5)
            rooms = ["chambre", "chambre2", "cuisine", "bureau", "salon", "bain"] + [r[0] for r in self.custom_rooms]
            room_var = tk.StringVar(value=rooms[0])
            room_menu = tk.OptionMenu(action_frame, room_var, *rooms)
            room_menu.pack(side="left", padx=5)
            device_var = tk.StringVar()
            state_var = tk.StringVar(value="True")
            state_widget = None

            def update_device_menu(*args):
                nonlocal state_widget
                devices = get_devices_for_room(room_var.get())
                device_var.set(devices[0] if devices else "lampe")
                menu = action_frame.winfo_children()[1]["menu"]
                menu.delete(0, "end")
                for device in devices:
                    menu.add_command(label=device, command=lambda d=device: device_var.set(d))
                update_state_widget()

            def update_state_widget(*args):
                nonlocal state_widget
                if state_widget is not None:
                    state_widget.destroy()
                if device_var.get() == "temp":
                    state_widget = Entry(action_frame, width=5, font=self.fonts["small"])
                    state_widget.insert(0, "20")
                else:
                    state_widget = tk.OptionMenu(action_frame, state_var, "True", "False")
                state_widget.pack(side="left", padx=5)

            room_var.trace("w", update_device_menu)
            devices = get_devices_for_room(room_var.get())
            device_var.set(devices[0] if devices else "lampe")
            device_menu = tk.OptionMenu(action_frame, device_var, *devices)
            device_menu.pack(side="left", padx=5)
            device_var.trace("w", update_state_widget)
            update_state_widget()
            tk.Button(action_frame, text="×", fg="red", bg="#1E3A8A", font=("Arial", 12),
                      command=action_frame.destroy).pack(side="left", padx=5)
            actions.append((action_frame, room_var, device_var, state_var, lambda: state_widget))

        tk.Button(popup, text="+ Ajouter une action", bg="#1E3A8A", fg="white", font=self.fonts["small"],
                  command=add_action).pack(pady=5)

        def submit():
            scenario_name = name_entry.get().strip()
            if not scenario_name:
                messagebox.showerror("Erreur", "Le nom du scénario ne peut pas être vide!")
                return
            if any(s["name"] == scenario_name for s in self.room_manager.get_scenarios()):
                messagebox.showerror("Erreur", "Ce nom de scénario existe déjà!")
                return
            scenario_actions = []
            for action_frame, room_var, device_var, state_var, get_state_widget in actions:
                if action_frame.winfo_exists():
                    device = device_var.get()
                    if device == "temp":
                        try:
                            state = int(get_state_widget().get())
                            if not 12 <= state <= 24:
                                raise ValueError
                        except ValueError:
                            messagebox.showerror("Erreur", "La température doit être entre 12 et 24°C!")
                            return
                    else:
                        state = state_var.get() == "True"
                    scenario_actions.append({"room": room_var.get(), "device": device, "state": state})
            if not scenario_actions:
                messagebox.showerror("Erreur", "Ajoutez au moins une action!")
                return
            self.room_manager.add_scenario(scenario_name, scenario_actions)
            popup.destroy()
            self.switch_frame(self.scenarios_page)

        tk.Button(popup, text="Soumettre", bg="green", fg="white", font=self.fonts["pref"], width=15, height=2,
                  command=submit).pack(pady=20)
        tk.Button(popup, text="Annuler", bg="red", fg="white", font=self.fonts["pref"], width=15, height=2,
                  command=popup.destroy).pack(pady=5)


if __name__ == "__main__":
    root = tk.Tk()  # Crée la fenêtre principale
    app = SmartHomeApp(root)  # Lance l'application
    root.mainloop()  # Boucle principale de l'interface