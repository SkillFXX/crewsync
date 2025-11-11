from flask import render_template, session, redirect, url_for, request, flash
from auth.utils import login_required
from . import groups_bp
import database
from database import (
    save_upload,
    delete_upload,
    allowed_file,
    get_user_role_in_group,
    MAX_FILE_SIZE,
)


@groups_bp.route("/")
@login_required
def groups():
    user_id = session.get("user_id")
    user_groups = database.get_groups_by_user_id(user_id)
    return render_template("view-groups.html", user_groups=user_groups)


@groups_bp.route("/create", methods=["GET", "POST"])
@login_required
def create():
    if request.method == "POST":
        group_name = request.form.get("group_name")
        group_description = request.form.get("group_description")

        database.create_group(group_name, group_description, session["user_id"])
        return redirect(url_for("main.home"))
    elif request.method == "GET":
        return render_template("create-group.html")


@groups_bp.route("/<int:group_id>/update", methods=["GET", "POST"])
@login_required
def update(group_id):
    if get_user_role_in_group(session.get("user_id"), group_id) != "admin":
        flash("Vous n'avez pas la permission de modifier ce groupe.", "error")
        return redirect(url_for("groups.view", group_id=group_id))

    group_infos = database.get_group_by_id(group_id)
    if request.method == "POST":
        group_name = request.form.get("group_name")
        group_description = request.form.get("group_description")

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
                if group_infos["profile_picture"]:
                    delete_upload(group_infos["profile_picture"])

                # Sauvegarder la nouvelle photo
                new_picture_path = save_upload(file)
                if new_picture_path:
                    group_profile_picture = new_picture_path
                else:
                    flash("Erreur lors de l'upload de la photo", "error")
                    return redirect(url_for("users.update"))

        database.update_group(
            group_id,
            name=group_name,
            description=group_description,
            profile_picture=group_profile_picture,
        )
        return redirect(url_for("groups.view", group_id=group_id))
    elif request.method == "GET":
        if group_infos is None:
            return redirect(url_for("groups.groups"))
        return render_template("update-group-profile.html", group_infos=group_infos)


@groups_bp.route("/<int:group_id>", methods=["GET"])
@login_required
def view(group_id):
    group_infos = database.get_group_by_id(group_id)
    if group_infos is None:
        return redirect(url_for("groups.groups"))
    # Récupérer les événements à venir pour ce groupe
    events = database.get_upcoming_events_by_group(group_id)
    return render_template(
        "view-group.html", group_infos=group_infos, upcoming_events=events
    )


@groups_bp.route("/<int:group_id>/members", methods=["GET"])
@login_required
def members(group_id):
    user_id = session.get("user_id")
    # optional: require membership to view members
    role = get_user_role_in_group(user_id, group_id)
    if role is None:
        flash(
            "Vous devez être membre du groupe pour voir la liste des membres.", "error"
        )
        return redirect(url_for("groups.view", group_id=group_id))

    group_infos = database.get_group_by_id(group_id)
    members = database.get_group_members_with_userinfo(group_id)
    return render_template(
        "view-group-members.html", group_infos=group_infos, members=members
    )
