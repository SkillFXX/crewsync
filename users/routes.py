from flask import render_template, session, redirect, url_for, flash, request
from auth.utils import login_required
from . import users_bp
from database import (
    get_user_by_id,
    update_user_data,
    save_upload,
    delete_upload,
    allowed_file,
    MAX_FILE_SIZE,
)


@users_bp.route("/<int:user_id>")
@login_required
def profile(user_id):
    user_infos = get_user_by_id(user_id)
    if user_infos is None:
        flash("Utilisateur non trouvé", "error")
        return redirect(url_for("main.home"))
    return render_template("view-user-profile.html", user_infos=user_infos)


@users_bp.route("/security")
@login_required
def security(user_id):
    user_id = session.get("user_id")
    user_infos = get_user_by_id(user_id)
    return render_template("security.html", user_infos=user_infos)


@users_bp.route("/update", methods=["GET", "POST"])
@login_required
def update():
    user_id = session.get("user_id")
    user_infos = get_user_by_id(user_id)

    if user_infos is None:
        flash("Erreur : utilisateur non trouvé", "error")
        return redirect(url_for("auth.logout"))

    if request.method == "POST":
        # Récupération et nettoyage des champs
        first_name = request.form.get("first_name", "").strip() or None
        last_name = request.form.get("last_name", "").strip() or None
        year_birth = request.form.get("year_birth", "").strip() or None
        gender = request.form.get("gender", "").strip()
        weight = request.form.get("weight", "").strip() or None
        height = request.form.get("height", "").strip() or None
        city = request.form.get("city", "").strip() or None
        bio = request.form.get("bio", "").strip() or None

        # Préparer les données à mettre à jour
        update_fields = {}

        # Ajouter les champs de base s'ils sont fournis
        if first_name:
            update_fields["first_name"] = first_name
        if last_name:
            update_fields["last_name"] = last_name
        if year_birth:
            update_fields["year_birth"] = year_birth
        if weight:
            update_fields["weight"] = weight
        if height:
            update_fields["height"] = height
        if city:
            update_fields["city"] = city
        if bio:
            update_fields["bio"] = bio

        if gender:
            try:
                update_fields["gender"] = int(gender)
            except ValueError:
                pass

        if "profile_picture" in request.files:
            file = request.files["profile_picture"]

            # Vérifier la taille du fichier
            file.seek(0, 2)  # Aller à la fin du fichier
            file_size = file.tell()
            file.seek(0)  # Retourner au début

            if file_size > MAX_FILE_SIZE:
                flash("La photo ne doit pas dépasser 5 MB", "error")
                return redirect(url_for("users.update"))

            if file and file.filename:
                if not allowed_file(file.filename):
                    flash(
                        "Format de fichier non autorisé. Utilisez PNG, JPG, JPEG, GIF ou WEBP",
                        "error",
                    )
                    return redirect(url_for("users.update"))

                # Supprimer l'ancienne photo si elle existe
                if user_infos["profile_picture"]:
                    delete_upload(user_infos["profile_picture"])

                # Sauvegarder la nouvelle photo
                new_picture_path = save_upload(file)
                if new_picture_path:
                    update_fields["profile_picture"] = new_picture_path
                else:
                    flash("Erreur lors de l'upload de la photo", "error")
                    return redirect(url_for("users.update"))

        if not update_fields:
            flash("Aucune modification détectée", "info")
            return redirect(url_for("users.update"))

        # Mise à jour
        try:
            success, msg = update_user_data(user_id, **update_fields)
            if success:
                flash(msg, "success")
                # Mettre à jour le nom dans la session si modifié
                if "first_name" in update_fields:
                    session["username"] = update_fields["first_name"]
                # Mettre à jour la photo dans la session si modifiée
                if "profile_picture" in update_fields:
                    session["profile_picture"] = update_fields["profile_picture"]
            else:
                flash(msg, "error")
        except Exception as e:
            print(e)
            flash("Une erreur est survenue lors de la mise à jour", "error")

        return redirect(url_for("users.update"))

    return render_template("update-user-profile.html", user_infos=user_infos)
