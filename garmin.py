"""
Garmin Connect OAuth2 and activity sync helpers.

Note: Full Garmin Connect API access requires Garmin developer registration.
Set GARMIN_CLIENT_ID and GARMIN_CLIENT_SECRET environment variables.
The Garmin Connect API uses OAuth 2.0 (PKCE flow) at:
  https://connect.garmin.com/oauth-service/
"""
import time
import os
import requests
from datetime import datetime

GARMIN_AUTH_URL = 'https://connect.garmin.com/oauth-service/oauth/authorize'
GARMIN_TOKEN_URL = 'https://connect.garmin.com/oauth-service/oauth/token'
GARMIN_API_BASE = 'https://apis.garmin.com/wellness-api/rest'

SYNC_COOLDOWN_SECONDS = 30 * 60  # 30 minutes


def get_client_id():
    return os.environ.get('GARMIN_CLIENT_ID', '')


def get_client_secret():
    return os.environ.get('GARMIN_CLIENT_SECRET', '')


def get_redirect_uri():
    base = os.environ.get('BASE_URL', 'http://localhost:5000').rstrip('/')
    return f"{base}/garmin/callback"


def build_auth_url():
    """Return the Garmin OAuth authorisation URL."""
    params = (
        f"client_id={get_client_id()}"
        f"&redirect_uri={get_redirect_uri()}"
        f"&response_type=code"
        f"&scope=ACTIVITY_EXPORT"
    )
    return f"{GARMIN_AUTH_URL}?{params}"


def exchange_code(code):
    """Exchange authorisation code for tokens. Returns token dict or None."""
    try:
        resp = requests.post(GARMIN_TOKEN_URL, data={
            'client_id': get_client_id(),
            'client_secret': get_client_secret(),
            'code': code,
            'grant_type': 'authorization_code',
            'redirect_uri': get_redirect_uri(),
        }, timeout=10)
        resp.raise_for_status()
        return resp.json()
    except Exception:
        return None


def refresh_token(user):
    """
    Refresh the user's Garmin access token if expired.
    Returns valid access token or None.
    """
    from models import db

    if not user.garmin_refresh_token:
        return None

    if user.garmin_token_expires and user.garmin_token_expires > time.time() + 60:
        return user.garmin_token

    try:
        resp = requests.post(GARMIN_TOKEN_URL, data={
            'client_id': get_client_id(),
            'client_secret': get_client_secret(),
            'grant_type': 'refresh_token',
            'refresh_token': user.garmin_refresh_token,
        }, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        user.garmin_token = data['access_token']
        user.garmin_refresh_token = data.get('refresh_token', user.garmin_refresh_token)
        user.garmin_token_expires = int(time.time()) + data.get('expires_in', 3600)
        db.session.commit()
        return user.garmin_token
    except Exception:
        return None


def sync_activities(user, force=False):
    """
    Pull recent Garmin activities and upsert into StravaActivity table (source='garmin').
    Respects a 30-minute cooldown unless force=True.
    Returns (synced_count, error_message).
    """
    from models import db, StravaActivity

    if not user.garmin_token:
        return 0, 'Garmin not connected'

    # Cooldown check using garmin activities
    latest = (
        StravaActivity.query
        .filter_by(user_id=user.id, source='garmin')
        .order_by(StravaActivity.synced_at.desc())
        .first()
    )
    if not force and latest:
        elapsed = (datetime.utcnow() - latest.synced_at).total_seconds()
        if elapsed < SYNC_COOLDOWN_SECONDS:
            return 0, None

    token = refresh_token(user)
    if not token:
        return 0, 'Could not refresh Garmin token'

    # Garmin Wellness API endpoint for activities
    try:
        resp = requests.get(
            f"{GARMIN_API_BASE}/activities",
            headers={'Authorization': f'Bearer {token}'},
            params={'limit': 10},
            timeout=15,
        )
        resp.raise_for_status()
        activities = resp.json()
        if isinstance(activities, dict):
            activities = activities.get('activityList', [])
    except Exception as e:
        return 0, f'Garmin API error: {str(e)}'

    synced = 0
    for act in activities:
        # Garmin uses activityId as the unique identifier
        garmin_id = act.get('activityId')
        if not garmin_id:
            continue

        # We reuse strava_id column for the Garmin activity ID (unique per source)
        existing = StravaActivity.query.filter_by(
            strava_id=int(str(garmin_id)[:18])
        ).first()
        if existing:
            continue

        start_date = None
        raw_start = act.get('startTimeGMT') or act.get('beginTimestamp')
        if raw_start:
            try:
                if isinstance(raw_start, (int, float)):
                    start_date = datetime.utcfromtimestamp(raw_start / 1000)
                else:
                    start_date = datetime.strptime(str(raw_start)[:19], '%Y-%m-%d %H:%M:%S')
            except Exception:
                pass

        # Convert Garmin activity type to Strava-style type
        activity_type_map = {
            'running': 'Run',
            'trail_running': 'TrailRun',
            'treadmill_running': 'Run',
            'cycling': 'Ride',
            'walking': 'Walk',
        }
        raw_type = str(act.get('activityType', {}).get('typeKey', 'running')).lower()
        activity_type = activity_type_map.get(raw_type, 'Run')

        distance_m = act.get('distance', 0) * 1 if act.get('distance') else None
        moving_time_s = act.get('duration') or act.get('movingDuration')
        avg_speed = None
        if distance_m and moving_time_s and moving_time_s > 0:
            avg_speed = distance_m / moving_time_s  # m/s

        activity = StravaActivity(
            user_id=user.id,
            strava_id=int(str(garmin_id)[:18]),
            name=act.get('activityName', 'Garmin Run')[:255],
            distance_m=distance_m,
            moving_time_s=int(moving_time_s) if moving_time_s else None,
            elapsed_time_s=int(moving_time_s) if moving_time_s else None,
            average_speed=avg_speed,
            average_heartrate=act.get('averageHR'),
            start_date=start_date,
            activity_type=activity_type,
            source='garmin',
        )
        db.session.add(activity)
        synced += 1

    if synced:
        db.session.commit()
    return synced, None
