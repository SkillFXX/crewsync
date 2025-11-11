from flask import render_template, session, redirect, url_for, request, flash
from auth.utils import login_required
from . import events_bp
import database
from database import (
    get_admin_groups_by_user_id,
    create_event,
    get_event_by_id,
    get_event_participation,
    add_or_update_event_participation,
)


@events_bp.route("/create", methods=["GET", "POST"])
@login_required
def create():
    user_id = session.get("user_id")
    # Récupérer uniquement les groupes où l'utilisateur est admin
    admin_groups = get_admin_groups_by_user_id(user_id)

    if request.method == "POST":
        group_id = request.form.get("group_id")
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip() or None
        start_time = request.form.get("start_time")
        end_time = request.form.get("end_time") or None
        location = request.form.get("location", "").strip() or None

        # Validations basiques
        if not group_id:
            flash("Veuillez sélectionner un groupe.", "error")
            return redirect(url_for("events.create"))

        try:
            group_id = int(group_id)
        except (TypeError, ValueError):
            flash("Groupe invalide.", "error")
            return redirect(url_for("events.create"))

        # Vérifier que l'utilisateur est admin du groupe sélectionné
        if not any(g["id"] == group_id for g in admin_groups):
            flash(
                "Vous devez être administrateur du groupe pour créer un événement.",
                "error",
            )
            return redirect(url_for("groups.groups"))

        if not name:
            flash("Le nom de l'événement est requis.", "error")
            return redirect(url_for("events.create"))

        if not start_time:
            flash("La date et l'heure de début sont requises.", "error")
            return redirect(url_for("events.create"))

        # Créer l'événement
        try:
            event_id = create_event(
                group_id, name, description, start_time, end_time, location, user_id
            )
            flash("Événement créé avec succès.", "success")
            return redirect(url_for("groups.view", group_id=group_id))
        except Exception as e:
            print(e)
            flash("Erreur lors de la création de l'événement.", "error")
            return redirect(url_for("events.create"))

    # GET
    return render_template("create-event.html", admin_groups=admin_groups)


@events_bp.route("/<int:event_id>/", methods=["GET", "POST"])
@login_required
def view(event_id):
    user_id = session.get("user_id")
    event = get_event_by_id(event_id)

    if event is None:
        flash("Événement introuvable.", "error")
        return redirect(url_for("main.home"))

    if request.method == "POST":
        status = request.form.get("status")
        if status not in ["attending", "not_attending", "pending"]:
            flash("Statut invalide.", "error")
            return redirect(url_for("events.view", event_id=event_id))
        try:
            add_or_update_event_participation(event_id, user_id, status)
            flash("Votre disponibilité a été enregistrée.", "success")
        except Exception as e:
            print(e)
            flash("Erreur lors de l'enregistrement de votre disponibilité.", "error")
        return redirect(url_for("events.view", event_id=event_id))

    participation = get_event_participation(event_id)
    counts = database.get_participation_counts(event_id)
    total_members = database.get_total_group_members(event["group_id"])
    # déterminer le statut actuel de l'utilisateur si présent
    user_status = None
    for p in participation:
        if (
            p["email"]
            and session.get("user_id")
            and p["user_id"] == session.get("user_id")
        ):
            user_status = p["status"]
            break

    return render_template(
        "view-event.html",
        event=event,
        participation=participation,
        user_status=user_status,
        counts=counts,
        total_members=total_members,
    )


@events_bp.route("/<int:event_id>/stats", methods=["GET"])
@login_required
def stats(event_id):
    event = get_event_by_id(event_id)
    if event is None:
        flash("Événement introuvable.", "error")
        return redirect(url_for("main.home"))

    counts = database.get_participation_counts(event_id)
    total_members = database.get_total_group_members(event["group_id"])

    attended = counts.get("attending", 0)
    not_attending = counts.get("not_attending", 0)
    pending = counts.get("pending", 0)
    responded = counts.get("total", 0)

    response_rate = round((responded / total_members * 100), 1) if total_members else 0
    attending_pct = round((attended / total_members * 100), 1) if total_members else 0
    pending_pct = round((pending / total_members * 100), 1) if total_members else 0

    return render_template(
        "event-stats.html",
        event=event,
        attending=attended,
        not_attending=not_attending,
        pending=pending,
        responded=responded,
        total_members=total_members,
        response_rate=response_rate,
        attending_pct=attending_pct,
        pending_pct=pending_pct,
    )
