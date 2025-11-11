import sqlite3
from contextlib import contextmanager
import re
import os
from werkzeug.utils import secure_filename
import uuid
from email_validator import validate_email, EmailNotValidError
from werkzeug.security import generate_password_hash
from datetime import date

DATABASE = "app.db"

UPLOAD_FOLDER = "static/uploads"
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5MB

# Pré-compiler les expressions régulières pour améliorer les performances
PASSWORD_UPPER_REGEX = re.compile(r"[A-Z]")
PASSWORD_LOWER_REGEX = re.compile(r"[a-z]")
PASSWORD_DIGIT_REGEX = re.compile(r"[0-9]")


def allowed_file(filename):
    """Vérifie si l'extension du fichier est autorisée"""
    if not filename or "." not in filename:
        return False
    return filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


@contextmanager
def get_db():
    """Context manager pour la connexion à la base de données"""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def init_db():
    """Initialise la base de données avec les tables nécessaires"""
    with get_db() as conn:
        # Exécuter toutes les créations en une seule transaction
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                first_name TEXT NOT NULL,
                last_name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                year_birth INTEGER,
                weight REAL,
                height REAL,
                gender INTEGER,
                profile_picture TEXT,
                city TEXT,
                bio TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS groups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT,
                visibility TEXT DEFAULT 'private',
                profile_picture TEXT,
                created_by INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(created_by) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS group_members (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                group_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                role TEXT DEFAULT 'member',
                joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(group_id, user_id),
                FOREIGN KEY(group_id) REFERENCES groups(id),
                FOREIGN KEY(user_id) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                group_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                description TEXT,
                start_time TIMESTAMP NOT NULL,
                end_time TIMESTAMP,
                location TEXT,
                created_by INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(group_id) REFERENCES groups(id),
                FOREIGN KEY(created_by) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS event_participation (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                status TEXT DEFAULT 'pending',
                responded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(event_id, user_id),
                FOREIGN KEY(event_id) REFERENCES events(id),
                FOREIGN KEY(user_id) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS comments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                parent_id INTEGER,
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(event_id) REFERENCES events(id),
                FOREIGN KEY(user_id) REFERENCES users(id),
                FOREIGN KEY(parent_id) REFERENCES comments(id)
            );

            -- Index pour améliorer les performances des requêtes fréquentes
            CREATE INDEX IF NOT EXISTS idx_group_members_user ON group_members(user_id);
            CREATE INDEX IF NOT EXISTS idx_group_members_group ON group_members(group_id);
            CREATE INDEX IF NOT EXISTS idx_events_group ON events(group_id);
            CREATE INDEX IF NOT EXISTS idx_events_start_time ON events(start_time);
            CREATE INDEX IF NOT EXISTS idx_event_participation_event ON event_participation(event_id);
            CREATE INDEX IF NOT EXISTS idx_event_participation_user ON event_participation(user_id);
        """
        )


def get_user_by_email(email):
    """Récupère un utilisateur par son email"""
    if not email:
        return None
    with get_db() as conn:
        return conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()


def get_user_by_id(user_id):
    """Récupère un utilisateur par son ID"""
    if not user_id:
        return None
    with get_db() as conn:
        return conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def create_user(first_name, last_name, email, password):
    """Crée un nouvel utilisateur"""
    hashed = generate_password_hash(password)
    with get_db() as conn:
        conn.execute(
            "INSERT INTO users (first_name, last_name, email, password) VALUES (?, ?, ?, ?)",
            (first_name, last_name, email, hashed),
        )
        conn.commit()


def create_group(name, description, created_by):
    """Crée un nouveau groupe"""
    with get_db() as conn:
        cur = conn.execute(
            "INSERT INTO groups (name, description, created_by) VALUES (?, ?, ?)",
            (name, description, created_by),
        )
        group_id = cur.lastrowid
        # Ajouter le créateur comme membre admin du groupe
        conn.execute(
            "INSERT INTO group_members (group_id, user_id, role) VALUES (?, ?, ?)",
            (group_id, created_by, "admin"),
        )
        conn.commit()
        return group_id


def validate_user_data(
    first_name=None,
    last_name=None,
    email=None,
    password=None,
    password_confirm=None,
    year_birth=None,
    weight=None,
    height=None,
    gender=None,
    city=None,
    bio=None,
    profile_picture=None,
):
    """Valide les données utilisateur."""
    # Prénom
    if first_name is not None:
        first_name = first_name.strip() if first_name else ""
        if not first_name:
            return False, "Le prénom est requis"
        if len(first_name) < 2:
            return False, "Le prénom doit contenir au moins 2 caractères"
        if len(first_name) > 50:
            return False, "Le prénom ne peut pas dépasser 50 caractères"

    # Nom
    if last_name is not None:
        last_name = last_name.strip() if last_name else ""
        if not last_name:
            return False, "Le nom de famille est requis"
        if len(last_name) < 2:
            return False, "Le nom de famille doit contenir au moins 2 caractères"
        if len(last_name) > 50:
            return False, "Le nom de famille ne peut pas dépasser 50 caractères"

    # Email
    if email is not None:
        email = email.strip() if email else ""
        if not email:
            return False, "L'email est requis"
        try:
            validate_email(email)
        except EmailNotValidError:
            return False, "L'email n'est pas valide"
        if get_user_by_email(email):
            return False, "Cet email est déjà utilisé"

    # Mot de passe - utiliser les regex pré-compilées
    if password is not None:
        if not password:
            return False, "Le mot de passe est requis"
        pwd_len = len(password)
        if pwd_len < 8:
            return False, "Le mot de passe doit contenir au moins 8 caractères"
        if pwd_len > 128:
            return False, "Le mot de passe ne peut pas dépasser 128 caractères"
        if not PASSWORD_UPPER_REGEX.search(password):
            return False, "Le mot de passe doit contenir au moins une majuscule"
        if not PASSWORD_LOWER_REGEX.search(password):
            return False, "Le mot de passe doit contenir au moins une minuscule"
        if not PASSWORD_DIGIT_REGEX.search(password):
            return False, "Le mot de passe doit contenir au moins un chiffre"
        if password_confirm is not None and password != password_confirm:
            return False, "Les mots de passe ne correspondent pas"

    # Poids
    if weight is not None:
        try:
            weight_val = float(weight)
            if weight_val <= 0 or weight_val > 500:
                return False, "Le poids doit être entre 0 et 500 kg"
        except (ValueError, TypeError):
            return False, "Le poids doit être un nombre valide"

    # Taille
    if height is not None:
        try:
            height_val = float(height)
            if height_val <= 0 or height_val > 300:
                return False, "La taille doit être entre 0 et 300 cm"
        except (ValueError, TypeError):
            return False, "La taille doit être un nombre valide"

    # Année de naissance
    if year_birth is not None:
        try:
            year_val = int(year_birth)
            current_year = date.today().year
            min_year = current_year - 120
            if year_val < min_year or year_val > current_year:
                return (
                    False,
                    f"L'année de naissance doit être entre {min_year} et {current_year}",
                )
        except (ValueError, TypeError):
            return False, "L'année de naissance doit être un nombre valide"

    # Genre
    if gender is not None:
        if not isinstance(gender, int) or gender not in (0, 1, 2, 9):
            return False, "Le genre doit être valide (0, 1, 2 ou 9)"

    # Ville
    if city is not None and len(city) > 100:
        return False, "Le nom de la ville ne peut pas dépasser 100 caractères"

    # Biographie
    if bio is not None and len(bio) > 500:
        return False, "La biographie ne peut pas dépasser 500 caractères"

    return True, "OK"


def update_user_data(user_id, **kwargs):
    if not kwargs:
        return False, "Aucune donnée à mettre à jour"

    kwargs_to_validate = kwargs.copy()
    password_confirm = kwargs_to_validate.pop("password_confirm", None)
    if password_confirm is not None and "password" in kwargs_to_validate:
        kwargs_to_validate["password_confirm"] = password_confirm

    is_valid, message = validate_user_data(**kwargs_to_validate)
    if not is_valid:
        return False, message

    update_data = {k: v for k, v in kwargs.items() if k != "password_confirm"}

    if "password" in update_data and update_data["password"]:
        update_data["password"] = generate_password_hash(update_data["password"])

    if not update_data:
        return False, "Aucune donnée valide à mettre à jour"

    fields = ", ".join(f"{key} = ?" for key in update_data.keys())
    values = tuple(update_data.values()) + (user_id,)

    try:
        with get_db() as conn:
            conn.execute(f"UPDATE users SET {fields} WHERE id = ?", values)
            conn.commit()
        return True, "Profil mis à jour avec succès"
    except sqlite3.IntegrityError as e:
        if "email" in str(e):
            return False, "Cet email est déjà utilisé"
        return False, "Erreur lors de la mise à jour"
    except Exception as e:
        return False, f"Erreur lors de la mise à jour: {str(e)}"


def save_upload(file):
    if not file or not file.filename:
        return None

    if not allowed_file(file.filename):
        return None

    # Créer le dossier s'il n'existe pas
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)

    # Générer un nom unique
    ext = file.filename.rsplit(".", 1)[1].lower()
    filename = f"{uuid.uuid4().hex}.{ext}"
    filepath = os.path.join(UPLOAD_FOLDER, filename)

    # Sauvegarder le fichier
    file.save(filepath)

    # Retourner le chemin relatif pour la DB
    return filename


def delete_upload(filepath):
    """Supprime une photo de profil du serveur"""
    if filepath and filepath != "default.png":
        try:
            full_path = os.path.join("static", filepath)
            if os.path.exists(full_path):
                os.remove(full_path)
        except Exception:
            pass  # Ignorer les erreurs de suppression


def get_groups_by_user_id(user_id):
    """Récupère les groupes d'un utilisateur par son ID"""
    with get_db() as conn:
        return conn.execute(
            """
            SELECT g.*
            FROM groups g
            JOIN group_members gm ON g.id = gm.group_id
            WHERE gm.user_id = ?
            """,
            (user_id,),
        ).fetchall()


def get_group_by_id(group_id):
    """Récupère un groupe par son ID"""
    with get_db() as conn:
        return conn.execute("SELECT * FROM groups WHERE id = ?", (group_id,)).fetchone()


def get_events_by_group_id(group_id):
    """Récupère les événements d'un groupe par son ID"""
    with get_db() as conn:
        return conn.execute(
            "SELECT * FROM events WHERE group_id = ?", (group_id,)
        ).fetchall()


def get_admin_groups_by_user_id(user_id):
    """Récupère les groupes dont l'utilisateur est admin"""
    with get_db() as conn:
        return conn.execute(
            """
            SELECT g.*
            FROM groups g
            JOIN group_members gm ON g.id = gm.group_id
            WHERE gm.user_id = ? AND gm.role = 'admin'
            """,
            (user_id,),
        ).fetchall()


def create_event(
    group_id, name, description, start_time, end_time, location, created_by
):
    """Crée un nouvel événement et retourne son id"""
    with get_db() as conn:
        cur = conn.execute(
            "INSERT INTO events (group_id, name, description, start_time, end_time, location, created_by) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (group_id, name, description, start_time, end_time, location, created_by),
        )
        conn.commit()
        return cur.lastrowid


def get_upcoming_events_for_user(user_id):
    """Récupère les événements à venir pour tous les groupes où l'utilisateur est membre."""
    with get_db() as conn:
        return conn.execute(
            """
            SELECT e.*, g.name as group_name, g.profile_picture as group_profile_picture,
                u.first_name as creator_first_name, u.last_name as creator_last_name, u.profile_picture as creator_profile_picture
            FROM events e
            JOIN groups g ON e.group_id = g.id
            JOIN group_members gm ON g.id = gm.group_id
            JOIN users u ON e.created_by = u.id
            WHERE gm.user_id = ? AND e.start_time >= CURRENT_TIMESTAMP
            ORDER BY e.start_time ASC
            """,
            (user_id,),
        ).fetchall()


def get_upcoming_events_by_group(group_id):
    """Récupère les événements à venir pour un groupe donné."""
    with get_db() as conn:
        return conn.execute(
            """
            SELECT e.*, u.first_name as creator_first_name, u.last_name as creator_last_name, u.profile_picture as creator_profile_picture
            FROM events e
            JOIN users u ON e.created_by = u.id
            WHERE e.group_id = ? AND e.start_time >= CURRENT_TIMESTAMP
            ORDER BY e.start_time ASC
            """,
            (group_id,),
        ).fetchall()


def get_event_by_id(event_id):
    """Récupère un événement par son ID (avec nom du groupe)."""
    with get_db() as conn:
        return conn.execute(
            """
            SELECT e.*, g.name as group_name,
                   u.first_name as creator_first_name, u.last_name as creator_last_name, u.profile_picture as creator_profile_picture
            FROM events e
            JOIN groups g ON e.group_id = g.id
            JOIN users u ON e.created_by = u.id
            WHERE e.id = ?
            """,
            (event_id,),
        ).fetchone()


def get_event_participation(event_id):
    """Récupère les participations (RSVP) pour un événement avec infos utilisateur."""
    with get_db() as conn:
        return conn.execute(
            """
            SELECT ep.*, u.first_name, u.last_name, u.email, u.profile_picture
            FROM event_participation ep
            JOIN users u ON ep.user_id = u.id
            WHERE ep.event_id = ?
            ORDER BY ep.responded_at ASC
            """,
            (event_id,),
        ).fetchall()


def get_participation_counts(event_id):
    """Retourne un dict avec le nombre de réponses par statut pour un événement."""
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT status, COUNT(*) as cnt
            FROM event_participation
            WHERE event_id = ?
            GROUP BY status
            """,
            (event_id,),
        ).fetchall()

        counts = {"attending": 0, "not_attending": 0, "pending": 0, "total": 0}
        for r in rows:
            status = r["status"]
            cnt = r["cnt"]
            counts[status] = cnt
            counts["total"] += cnt
        return counts


def get_user_participation(event_id, user_id):
    """Retourne le statut d'un utilisateur pour un événement (ou None)."""
    with get_db() as conn:
        row = conn.execute(
            "SELECT status FROM event_participation WHERE event_id = ? AND user_id = ?",
            (event_id, user_id),
        ).fetchone()
        return row["status"] if row else None


def get_total_group_members(group_id):
    """Retourne le nombre total de membres d'un groupe."""
    with get_db() as conn:
        row = conn.execute(
            "SELECT COUNT(*) as cnt FROM group_members WHERE group_id = ?", (group_id,)
        ).fetchone()
        return row["cnt"] if row else 0


def add_or_update_event_participation(event_id, user_id, status):
    """Ajoute ou met à jour la participation d'un utilisateur à un événement."""
    with get_db() as conn:
        try:
            conn.execute(
                "INSERT INTO event_participation (event_id, user_id, status) VALUES (?, ?, ?)",
                (event_id, user_id, status),
            )
        except sqlite3.IntegrityError:
            conn.execute(
                "UPDATE event_participation SET status = ?, responded_at = CURRENT_TIMESTAMP WHERE event_id = ? AND user_id = ?",
                (status, event_id, user_id),
            )
        conn.commit()


def get_group_members_with_userinfo(group_id):
    """Récupère les membres d'un groupe avec les informations utilisateurs."""
    with get_db() as conn:
        return conn.execute(
            """
            SELECT gm.user_id, gm.role, gm.joined_at, u.first_name, u.last_name, u.email, u.profile_picture
            FROM group_members gm
            JOIN users u ON gm.user_id = u.id
            WHERE gm.group_id = ?
            ORDER BY gm.joined_at ASC
            """,
            (group_id,),
        ).fetchall()


def update_group(group_id, name=None, description=None, profile_picture=None):
    """Met à jour les informations d'un groupe"""
    update_fields = {}
    if name is not None:
        update_fields["name"] = name
    if description is not None:
        update_fields["description"] = description
    if profile_picture is not None:
        update_fields["profile_picture"] = profile_picture

    if not update_fields:
        return

    fields = ", ".join(f"{key} = ?" for key in update_fields.keys())
    values = tuple(update_fields.values()) + (group_id,)

    with get_db() as conn:
        conn.execute(f"UPDATE groups SET {fields} WHERE id = ?", values)
        conn.commit()


def get_user_role_in_group(user_id, group_id):
    """Récupère le rôle d'un utilisateur dans un groupe"""
    with get_db() as conn:
        row = conn.execute(
            "SELECT role FROM group_members WHERE user_id = ? AND group_id = ?",
            (user_id, group_id),
        ).fetchone()
        return row["role"] if row else None


def get_number_of_responses_for_event(event_id):
    """Récupère le nombre de réponses pour un événement"""
    with get_db() as conn:
        row = conn.execute(
            "SELECT COUNT(*) as response_count FROM event_participation WHERE event_id = ?",
            (event_id,),
        ).fetchone()
        return row["response_count"] if row else 0


def get_number_of_response_type_for_event(event_id, status):
    """Récupère le nombre de réponses d'un type spécifique pour un événement"""
    with get_db() as conn:
        row = conn.execute(
            "SELECT COUNT(*) as response_count FROM event_participation WHERE event_id = ? AND status = ?",
            (event_id, status),
        ).fetchone()
        return row["response_count"] if row else 0
