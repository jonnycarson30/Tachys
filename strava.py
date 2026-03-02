"""
Strava OAuth2 and activity sync helpers.
"""
import time
import os
import requests
from datetime import datetime

STRAVA_AUTH_URL = 'https://www.strava.com/oauth/authorize'
STRAVA_TOKEN_URL = 'https://www.strava.com/oauth/token'
STRAVA_API_BASE = 'https://www.strava.com/api/v3'

SYNC_COOLDOWN_SECONDS = 30 * 60  # 30 minutes


def get_client_id():
    return os.environ.get('STRAVA_CLIENT_ID', '')


def get_client_secret():
    return os.environ.get('STRAVA_CLIENT_SECRET', '')


def get_redirect_uri():
    base = os.environ.get('BASE_URL', 'http://localhost:5000').rstrip('/')
    return f"{base}/strava/callback"


def build_auth_url():
    """Return the Strava OAuth authorisation URL."""
    params = (
        f"client_id={get_client_id()}"
        f"&redirect_uri={get_redirect_uri()}"
        f"&response_type=code"
        f"&scope=activity:read_all"
    )
    return f"{STRAVA_AUTH_URL}?{params}"


def exchange_code(code):
    """Exchange authorisation code for tokens. Returns token dict or None."""
    try:
        resp = requests.post(STRAVA_TOKEN_URL, data={
            'client_id': get_client_id(),
            'client_secret': get_client_secret(),
            'code': code,
            'grant_type': 'authorization_code',
        }, timeout=10)
        resp.raise_for_status()
        return resp.json()
    except Exception:
        return None


def refresh_token(user):
    """
    Refresh the user's Strava access token if it has expired.
    Updates and commits the user record. Returns the valid access token or None.
    """
    from models import db

    if not user.strava_refresh_token:
        return None

    # Token still valid
    if user.strava_token_expires and user.strava_token_expires > time.time() + 60:
        return user.strava_token

    try:
        resp = requests.post(STRAVA_TOKEN_URL, data={
            'client_id': get_client_id(),
            'client_secret': get_client_secret(),
            'grant_type': 'refresh_token',
            'refresh_token': user.strava_refresh_token,
        }, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        user.strava_token = data['access_token']
        user.strava_refresh_token = data['refresh_token']
        user.strava_token_expires = data['expires_at']
        db.session.commit()
        return user.strava_token
    except Exception:
        return None


def sync_activities(user, force=False):
    """
    Pull the last 10 Strava activities for the user and upsert into DB.
    Respects a 30-minute cooldown unless force=True.
    Returns (synced_count, error_message).
    """
    from models import db, StravaActivity

    if not user.strava_token:
        return 0, 'Strava not connected'

    # Cooldown check: look at most recent synced_at
    latest = (
        StravaActivity.query
        .filter_by(user_id=user.id)
        .order_by(StravaActivity.synced_at.desc())
        .first()
    )
    if not force and latest:
        elapsed = (datetime.utcnow() - latest.synced_at).total_seconds()
        if elapsed < SYNC_COOLDOWN_SECONDS:
            return 0, None  # within cooldown, silently skip

    token = refresh_token(user)
    if not token:
        return 0, 'Could not refresh Strava token'

    try:
        resp = requests.get(
            f"{STRAVA_API_BASE}/athlete/activities",
            headers={'Authorization': f'Bearer {token}'},
            params={'per_page': 10},
            timeout=15,
        )
        resp.raise_for_status()
        activities = resp.json()
    except Exception as e:
        return 0, f'Strava API error: {str(e)}'

    synced = 0
    for act in activities:
        existing = StravaActivity.query.filter_by(strava_id=act['id']).first()
        if existing:
            continue  # already stored

        start_date = None
        try:
            start_date = datetime.strptime(act['start_date'], '%Y-%m-%dT%H:%M:%SZ')
        except Exception:
            pass

        activity = StravaActivity(
            user_id=user.id,
            strava_id=act['id'],
            name=act.get('name', '')[:255],
            distance_m=act.get('distance'),
            moving_time_s=act.get('moving_time'),
            elapsed_time_s=act.get('elapsed_time'),
            average_speed=act.get('average_speed'),
            average_heartrate=act.get('average_heartrate'),
            start_date=start_date,
            activity_type=act.get('type', 'Run'),
        )
        db.session.add(activity)
        synced += 1

    db.session.commit()
    return synced, None


def calculate_load_ratio(strava_activity, plan_session):
    """
    Compare a completed Strava activity against its planned session.
    Returns load_ratio (float) or None if data is insufficient.

    load_ratio > 1.3 → athlete overcooking it → soften next session
    """
    if not plan_session.distance_km or not strava_activity.distance_m:
        return None
    if not plan_session.target_pace_per_km or not strava_activity.moving_time_s:
        return None

    actual_distance_km = strava_activity.distance_m / 1000
    planned_distance = plan_session.distance_km

    actual_pace = strava_activity.moving_time_s / actual_distance_km  # secs/km
    planned_pace = plan_session.target_pace_per_km  # secs/km

    # actual_effort = (how far they went vs planned) × (how fast vs planned)
    # A ratio > 1 means they did more work than planned.
    # planned_pace / actual_pace → if they ran faster, this is > 1
    if actual_pace <= 0:
        return None

    actual_effort = (actual_distance_km / planned_distance) * (planned_pace / actual_pace)
    return round(actual_effort, 3)


def check_and_adapt_from_strava(user):
    """
    After a Strava sync, find recently completed sessions where the athlete
    over-exerted (load_ratio > 1.3) and adapt the next session accordingly.
    """
    from models import db, StravaActivity, PlanSession, PlanWeek
    from plan_templates import adapt_next_session

    plan = user.active_plan
    if not plan:
        return

    # Look at activities from the last 7 days
    from datetime import timedelta
    cutoff = datetime.utcnow() - timedelta(days=7)
    recent_activities = (
        StravaActivity.query
        .filter(
            StravaActivity.user_id == user.id,
            StravaActivity.start_date >= cutoff,
            StravaActivity.activity_type.in_(['Run', 'TrailRun']),
        )
        .order_by(StravaActivity.start_date.desc())
        .limit(5)
        .all()
    )

    if not recent_activities:
        return

    # Find the most recently completed plan session that hasn't been adapted yet
    current_week_num = plan.current_week_number
    for wk_offset in range(-1, 2):
        wk_num = current_week_num + wk_offset
        week = PlanWeek.query.filter_by(plan_id=plan.id, week_number=wk_num).first()
        if not week:
            continue
        for session in week.sessions:
            if not session.is_completed or session.adapted:
                continue
            if session.session_type in ('rest', 'strength'):
                continue

            # Try to match a Strava activity by date
            if not session.completed_at:
                continue
            session_date = session.completed_at.date()
            matching_act = next(
                (a for a in recent_activities
                 if a.start_date and a.start_date.date() == session_date),
                None
            )
            if not matching_act:
                continue

            ratio = calculate_load_ratio(matching_act, session)
            if ratio and ratio > 1.3:
                adapt_next_session(
                    plan,
                    reason=f'Load ratio {ratio:.2f} detected from Strava activity "{matching_act.name}"',
                    triggered_by='auto',
                )
                return  # Only adapt once per sync
