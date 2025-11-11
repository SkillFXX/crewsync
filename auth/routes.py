from flask import render_template, request, redirect, url_for, flash, session
from werkzeug.security import check_password_hash
from . import auth_bp
import database as db


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    # Rediriger si déjà connecté
    if "user_id" in session:
        return redirect(url_for("main.home"))

    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        # Validation basique
        if not email or not password:
            flash("Veuillez remplir tous les champs", "error")
            return render_template("login.html")

        user = db.get_user_by_email(email)

        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["username"] = user["first_name"]
            # store profile picture in session for quick access in templates
            session["profile_picture"] = (
                user["profile_picture"] if user.get("profile_picture") else None
            )
            flash("Connexion réussie !", "success")

            # Redirection vers la page demandée ou home
            next_page = request.args.get("next")
            if next_page:
                return redirect(next_page)
            return redirect(url_for("main.home"))
        else:
            flash("Email ou mot de passe incorrect", "error")

    return render_template("login.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    # Rediriger si déjà connecté
    if "user_id" in session:
        return redirect(url_for("main.home"))

    if request.method == "POST":
        first_name = request.form.get("first_name", "").strip()
        last_name = request.form.get("last_name", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        password_confirm = request.form.get("password_confirm", "")

        # Validation des données
        valid, message = db.validate_user_data(
            first_name=first_name,
            last_name=last_name,
            email=email,
            password=password,
            password_confirm=password_confirm,
        )

        if not valid:
            flash(message, "error")
            return render_template(
                "register.html", first_name=first_name, last_name=last_name, email=email
            )

        try:
            db.create_user(first_name, last_name, email, password)
            flash("Inscription réussie ! Vous pouvez vous connecter.", "success")
            return redirect(url_for("auth.login"))
        except Exception as e:
            flash("Une erreur est survenue lors de l'inscription", "error")
            return render_template(
                "register.html", first_name=first_name, last_name=last_name, email=email
            )

    return render_template("register.html")


@auth_bp.route("/logout")
def logout():
    session.clear()
    flash("Déconnexion réussie", "success")
    return redirect(url_for("auth.login"))
