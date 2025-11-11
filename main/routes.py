from flask import render_template, session, redirect, url_for
from auth.utils import login_required
from . import main_bp
import database


@main_bp.route("/")
@login_required
def home():
    user_id = session.get("user_id")
    username = session.get("username")
    upcoming = []
    groups = database.get_groups_by_user_id(user_id)
    try:
        raw_events = database.get_upcoming_events_for_user(user_id)
        # enrich each event with participation counts and user's status
        enriched = []
        for e in raw_events:
            ev = dict(e)
            counts = database.get_participation_counts(ev["id"])
            ev["responded_count"] = counts.get("total", 0)
            ev["attending_count"] = counts.get("attending", 0)
            ev["not_attending_count"] = counts.get("not_attending", 0)
            ev["pending_count"] = counts.get("pending", 0)
            ev["user_status"] = database.get_user_participation(ev["id"], user_id)
            enriched.append(ev)
        upcoming = enriched
    except Exception:
        upcoming = []
    return render_template(
        "home.html", username=username, upcoming_events=upcoming, groups=groups
    )
