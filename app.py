from flask import Flask, session
import database as db
from auth import auth_bp
from main import main_bp
from users import users_bp
from groups import groups_bp
from events import events_bp

app = Flask(__name__)
app.secret_key = "votre-clé-secrète-très-sécurisée"

# Enregistrer les blueprints
app.register_blueprint(main_bp)
app.register_blueprint(auth_bp)
app.register_blueprint(users_bp)
app.register_blueprint(groups_bp)
app.register_blueprint(events_bp)

# Initialiser la base de données
with app.app_context():
    db.init_db()

if __name__ == "__main__":
    app.run(debug=True)
