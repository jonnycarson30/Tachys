"""
PACR — Running Training PWA
Main Flask application.
"""
import os
import sqlite3
import time
from datetime import datetime, date, timedelta

import bcrypt
import bleach
import anthropic
from flask import (
    Flask, render_template, request, redirect, url_for,
    session, jsonify, flash, g, abort,
)
from flask_login import (
    LoginManager, login_user, logout_user,
    login_required, current_user,
)
from flask_wtf.csrf import CSRFProtect, generate_csrf
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.middleware.proxy_fix import ProxyFix
from sqlalchemy import event
from sqlalchemy.engine import Engine
from dotenv import load_dotenv

from models import (
    db, User, TrainingPlan, PlanWeek, PlanSession,
    PlanAdaptation, StravaActivity, ExerciseLibrary,
    CoachMessage, CoachDailyLimit,
)
from plan_templates import (
    generate_plan, adapt_next_session,
    RACE_DISTANCES_KM, RACE_DISTANCE_LABELS,
)
from exercise_library import seed_exercises, get_session_exercises
import strava as strava_module
import garmin as garmin_module

load_dotenv()

# ---------------------------------------------------------------------------
# App factory
# ---------------------------------------------------------------------------
app = Flask(__name__)

app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-insecure-change-me')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get(
    'DATABASE_URL', 'sqlite:///pacr.db'
)
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
    'pool_pre_ping': True,
}
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Session security
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SECURE'] = (
    os.environ.get('SESSION_COOKIE_SECURE', 'false').lower() == 'true'
)
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=30)

# CSRF
app.config['WTF_CSRF_ENABLED'] = True
app.config['WTF_CSRF_TIME_LIMIT'] = 3600

# ProxyFix — needed for Railway / any reverse proxy
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

# ---------------------------------------------------------------------------
# SQLite WAL mode
# ---------------------------------------------------------------------------
@event.listens_for(Engine, 'connect')
def set_sqlite_pragma(dbapi_connection, _connection_record):
    if isinstance(dbapi_connection, sqlite3.Connection):
        cursor = dbapi_connection.cursor()
        cursor.execute('PRAGMA journal_mode=WAL')
        cursor.execute('PRAGMA foreign_keys=ON')
        cursor.close()


# ---------------------------------------------------------------------------
# Extensions
# ---------------------------------------------------------------------------
db.init_app(app)
csrf = CSRFProtect(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Please log in to access this page.'
login_manager.login_message_category = 'info'

limiter = Limiter(
    app=app,
    key_func=get_remote_address,
    default_limits=['500 per day', '100 per hour'],
    storage_uri='memory://',
)


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# ---------------------------------------------------------------------------
# Security headers
# ---------------------------------------------------------------------------
@app.after_request
def add_security_headers(response):
    maps_key = os.environ.get('GOOGLE_MAPS_API_KEY', '')
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'SAMEORIGIN'
    response.headers['X-XSS-Protection'] = '1; mode=block'
    response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
    response.headers['Content-Security-Policy'] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' https://maps.googleapis.com "
        "https://maps.gstatic.com https://cdn.jsdelivr.net; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com; "
        "img-src 'self' data: blob: https:; "
        "connect-src 'self' https://maps.googleapis.com https://maps.gstatic.com "
        "https://www.googleapis.com https://api.strava.com; "
        "worker-src 'self';"
    )
    return response


# ---------------------------------------------------------------------------
# Template filters & context processors
# ---------------------------------------------------------------------------
@app.template_filter('urlencode')
def urlencode_filter(s):
    from urllib.parse import quote_plus
    return quote_plus(str(s))


@app.template_filter('pace_fmt')
def pace_fmt(seconds):
    """Format seconds/km → MM:SS/km string."""
    if not seconds:
        return '--:--'
    mins = int(seconds) // 60
    secs = int(seconds) % 60
    return f"{mins}:{secs:02d}"


@app.template_filter('duration_fmt')
def duration_fmt(seconds):
    """Format seconds → H:MM:SS or M:SS."""
    if not seconds:
        return '--'
    seconds = int(seconds)
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    if h:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"


@app.template_filter('km_fmt')
def km_fmt(val):
    if val is None:
        return '--'
    return f"{float(val):.1f} km"


@app.context_processor
def inject_globals():
    csrf_token = generate_csrf()
    return {
        'csrf_token': csrf_token,
        'google_maps_key': os.environ.get('GOOGLE_MAPS_API_KEY', ''),
        'now': datetime.utcnow(),
    }


# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------
ALLOWED_TAGS = []  # bleach strips all HTML from user text inputs


def sanitise(text, max_len=2000):
    if text is None:
        return ''
    return bleach.clean(str(text), tags=ALLOWED_TAGS, strip=True)[:max_len]


def hash_password(plain):
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt(rounds=12)).decode()


def check_password(plain, hashed):
    return bcrypt.checkpw(plain.encode(), hashed.encode())


def get_today_session(plan):
    """Return the PlanSession for today within the active plan, or None."""
    if not plan:
        return None
    current_week_num = plan.current_week_number
    today_dow = date.today().weekday()  # 0=Mon
    week = PlanWeek.query.filter_by(
        plan_id=plan.id, week_number=current_week_num
    ).first()
    if not week:
        return None
    return PlanSession.query.filter_by(
        week_id=week.id, day_of_week=today_dow
    ).first()


def get_week_sessions(plan):
    """Return Mon-Sun sessions for the current week."""
    if not plan:
        return []
    current_week_num = plan.current_week_number
    week = PlanWeek.query.filter_by(
        plan_id=plan.id, week_number=current_week_num
    ).first()
    if not week:
        return []
    return sorted(week.sessions, key=lambda s: s.day_of_week)


def get_upcoming_sessions(plan, days=3):
    """Return the next `days` incomplete sessions after today."""
    if not plan:
        return []
    today_dow = date.today().weekday()
    current_week_num = plan.current_week_number
    upcoming = []

    for wk_offset in range(3):
        wk_num = current_week_num + wk_offset
        week = PlanWeek.query.filter_by(plan_id=plan.id, week_number=wk_num).first()
        if not week:
            continue
        for s in sorted(week.sessions, key=lambda x: x.day_of_week):
            if s.is_completed:
                continue
            if wk_offset == 0 and s.day_of_week <= today_dow:
                continue
            upcoming.append(s)
            if len(upcoming) >= days:
                return upcoming
    return upcoming


def get_coach_messages_today(user_id):
    today = date.today()
    return (
        CoachMessage.query
        .filter(
            CoachMessage.user_id == user_id,
            db.func.date(CoachMessage.created_at) == today,
        )
        .order_by(CoachMessage.created_at.asc())
        .all()
    )


def get_daily_message_count(user_id):
    today = date.today()
    limit_row = CoachDailyLimit.query.filter_by(
        user_id=user_id, date=today
    ).first()
    return limit_row.message_count if limit_row else 0


DAILY_MESSAGE_LIMIT = 30


# ---------------------------------------------------------------------------
# Auth routes
# ---------------------------------------------------------------------------
@app.route('/login', methods=['GET', 'POST'])
@limiter.limit('10 per minute', methods=['POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    error = None
    if request.method == 'POST':
        email = sanitise(request.form.get('email', '')).lower()
        password = request.form.get('password', '')

        user = User.query.filter_by(email=email).first()
        if user and check_password(password, user.password_hash):
            login_user(user, remember=True)
            next_page = request.args.get('next')
            if next_page and next_page.startswith('/'):
                return redirect(next_page)
            return redirect(url_for('dashboard'))
        error = 'Invalid email or password.'

    return render_template('auth/login.html', error=error)


@app.route('/register', methods=['GET', 'POST'])
@limiter.limit('5 per hour', methods=['POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    error = None
    if request.method == 'POST':
        name = sanitise(request.form.get('name', ''), max_len=100)
        email = sanitise(request.form.get('email', ''), max_len=255).lower()
        password = request.form.get('password', '')
        confirm = request.form.get('confirm_password', '')

        if not name or not email or not password:
            error = 'All fields are required.'
        elif len(password) < 8:
            error = 'Password must be at least 8 characters.'
        elif password != confirm:
            error = 'Passwords do not match.'
        elif User.query.filter_by(email=email).first():
            error = 'An account with that email already exists.'
        else:
            user = User(
                name=name,
                email=email,
                password_hash=hash_password(password),
                gym_preference=5,
            )
            db.session.add(user)
            db.session.commit()
            login_user(user, remember=True)
            flash('Welcome to PACR! Create your first training plan to get started.', 'success')
            return redirect(url_for('dashboard'))

    return render_template('auth/register.html', error=error)


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------
@app.route('/')
@login_required
def dashboard():
    # Support plan selection via query param or session storage
    all_plans = current_user.active_plans
    selected_plan_id = request.args.get('plan_id', type=int)

    if selected_plan_id:
        plan = TrainingPlan.query.filter_by(
            id=selected_plan_id, user_id=current_user.id, is_active=True
        ).first() or (all_plans[0] if all_plans else None)
    else:
        plan = all_plans[0] if all_plans else None

    # Attempt background Strava sync (respects 30-min cooldown)
    if current_user.strava_token:
        strava_module.sync_activities(current_user)
    if current_user.garmin_token:
        garmin_module.sync_activities(current_user)

    today_session = get_today_session(plan)
    week_sessions = get_week_sessions(plan)
    upcoming = get_upcoming_sessions(plan)
    recent_activities = (
        StravaActivity.query
        .filter_by(user_id=current_user.id)
        .filter(StravaActivity.activity_type.in_(['Run', 'TrailRun', 'VirtualRun']))
        .order_by(StravaActivity.start_date.desc())
        .limit(3)
        .all()
    )

    today_name = date.today().strftime('%A')
    today_dow = date.today().weekday()

    return render_template(
        'dashboard.html',
        plan=plan,
        all_plans=all_plans,
        today_session=today_session,
        week_sessions=week_sessions,
        upcoming=upcoming,
        recent_activities=recent_activities,
        today_name=today_name,
        today_dow=today_dow,
        race_distance_labels=RACE_DISTANCE_LABELS,
    )


# ---------------------------------------------------------------------------
# Training Plan
# ---------------------------------------------------------------------------
@app.route('/plan')
@login_required
def plan_redirect():
    plan = current_user.active_plan
    if plan:
        return redirect(url_for('plan_detail', plan_id=plan.id))
    return redirect(url_for('plan_create'))


@app.route('/plan/create', methods=['GET', 'POST'])
@login_required
def plan_create():
    error = None
    if request.method == 'POST':
        race_distance = sanitise(request.form.get('race_distance', ''))
        target_time_raw = sanitise(request.form.get('target_time', ''))
        race_date_raw = sanitise(request.form.get('race_date', ''))
        gym_level_raw = request.form.get('gym_level', '5')

        valid_distances = list(RACE_DISTANCES_KM.keys())
        if race_distance not in valid_distances:
            error = 'Please select a valid race distance.'
        else:
            # Parse target time HH:MM:SS or MM:SS
            try:
                parts = target_time_raw.strip().split(':')
                if len(parts) == 3:
                    h, m, s = int(parts[0]), int(parts[1]), int(parts[2])
                elif len(parts) == 2:
                    h, m, s = 0, int(parts[0]), int(parts[1])
                else:
                    raise ValueError
                target_seconds = h * 3600 + m * 60 + s
                if target_seconds <= 0:
                    raise ValueError
            except (ValueError, IndexError):
                error = 'Please enter a valid target time (HH:MM:SS or MM:SS).'

            if not error:
                try:
                    race_date = date.fromisoformat(race_date_raw)
                    if race_date <= date.today():
                        error = 'Race date must be in the future.'
                except ValueError:
                    error = 'Please enter a valid race date.'

            if not error:
                try:
                    gym_level = max(1, min(10, int(gym_level_raw)))
                except ValueError:
                    gym_level = 5

                plan = TrainingPlan(
                    user_id=current_user.id,
                    race_distance=race_distance,
                    target_time_seconds=target_seconds,
                    race_date=race_date,
                    gym_level=gym_level,
                )
                db.session.add(plan)
                db.session.commit()

                generate_plan(plan)

                flash('Your training plan has been created!', 'success')
                return redirect(url_for('plan_detail', plan_id=plan.id))

    return render_template(
        'plan/create.html',
        error=error,
        race_distances=RACE_DISTANCE_LABELS,
        min_race_date=(date.today() + timedelta(days=1)).isoformat(),
    )


@app.route('/plan/<int:plan_id>')
@login_required
def plan_detail(plan_id):
    plan = TrainingPlan.query.filter_by(
        id=plan_id, user_id=current_user.id
    ).first_or_404()

    current_week_num = plan.current_week_number
    weeks_remaining = plan.weeks_remaining

    return render_template(
        'plan/detail.html',
        plan=plan,
        current_week_num=current_week_num,
        weeks_remaining=weeks_remaining,
        race_label=RACE_DISTANCE_LABELS.get(plan.race_distance, plan.race_distance),
    )


@app.route('/api/plan/<int:plan_id>/delete', methods=['POST'])
@login_required
def api_plan_delete(plan_id):
    plan = TrainingPlan.query.filter_by(
        id=plan_id, user_id=current_user.id
    ).first_or_404()
    plan.is_active = False
    db.session.commit()
    flash('Training plan removed.', 'info')
    return redirect(url_for('profile'))


@app.route('/plan/session/<int:session_id>')
@login_required
def session_detail(session_id):
    session_obj = PlanSession.query.get_or_404(session_id)
    # Verify ownership
    week = session_obj.week
    plan = week.plan
    if plan.user_id != current_user.id:
        abort(403)

    exercises = []
    if session_obj.session_type == 'strength':
        exercises = get_session_exercises(
            current_user.gym_preference,
            count=6 if current_user.gym_preference >= 7 else 4,
        )

    return render_template(
        'plan/session.html',
        session=session_obj,
        plan=plan,
        week=week,
        exercises=exercises,
    )


# ---------------------------------------------------------------------------
# API — Session complete
# ---------------------------------------------------------------------------
@app.route('/api/session/<int:session_id>/complete', methods=['POST'])
@login_required
def api_session_complete(session_id):
    session_obj = PlanSession.query.get_or_404(session_id)
    week = session_obj.week
    plan = week.plan
    if plan.user_id != current_user.id:
        return jsonify({'error': 'Forbidden'}), 403

    session_obj.is_completed = not session_obj.is_completed
    session_obj.completed_at = datetime.utcnow() if session_obj.is_completed else None
    db.session.commit()

    return jsonify({
        'completed': session_obj.is_completed,
        'session_id': session_id,
    })


# ---------------------------------------------------------------------------
# AI Coach
# ---------------------------------------------------------------------------
@app.route('/coach')
@login_required
def coach():
    plan = current_user.active_plan
    messages = get_coach_messages_today(current_user.id)
    count = get_daily_message_count(current_user.id)
    remaining = max(0, DAILY_MESSAGE_LIMIT - count)

    return render_template(
        'coach.html',
        plan=plan,
        messages=messages,
        messages_remaining=remaining,
        daily_limit=DAILY_MESSAGE_LIMIT,
    )


@app.route('/api/coach/message', methods=['POST'])
@login_required
@limiter.limit('60 per day', key_func=get_remote_address)
def api_coach_message():
    # Per-user daily limit
    count = get_daily_message_count(current_user.id)
    if count >= DAILY_MESSAGE_LIMIT:
        return jsonify({'error': f'Daily limit of {DAILY_MESSAGE_LIMIT} messages reached.'}), 429

    data = request.get_json(silent=True) or {}
    user_text = sanitise(data.get('message', ''), max_len=1000).strip()
    if not user_text:
        return jsonify({'error': 'Message cannot be empty.'}), 400

    plan = current_user.active_plan
    api_key = os.environ.get('ANTHROPIC_API_KEY', '')
    if not api_key:
        return jsonify({'error': 'AI coach is not configured (missing API key).'}), 503

    # Build context for the system prompt
    plan_context = ''
    if plan:
        current_week = plan.current_week_number
        total_weeks = plan.total_weeks
        race_label = RACE_DISTANCE_LABELS.get(plan.race_distance, plan.race_distance)
        upcoming = get_upcoming_sessions(plan, days=3)
        plan_context = (
            f"Current plan: {race_label} on {plan.race_date.strftime('%d %b %Y')}. "
            f"Week {current_week} of {total_weeks}. "
            f"Target time: {plan.target_time_seconds // 3600}h "
            f"{(plan.target_time_seconds % 3600) // 60}m. "
        )
        if upcoming:
            plan_context += "Upcoming sessions: " + ", ".join(
                f"{s.label} {s.distance_km or ''}km" for s in upcoming
            ) + ". "

    strava_context = ''
    recent_acts = (
        StravaActivity.query
        .filter_by(user_id=current_user.id)
        .order_by(StravaActivity.start_date.desc())
        .limit(3)
        .all()
    )
    if recent_acts:
        act_summaries = []
        for a in recent_acts:
            parts = [f"{a.distance_km:.1f} km"]
            if a.pace_secs_per_km:
                parts.append(f"@ {a.pace_secs_per_km // 60}:{a.pace_secs_per_km % 60:02d}/km")
            if a.average_heartrate:
                parts.append(f"HR {int(a.average_heartrate)} bpm")
            act_summaries.append(f"{a.name or 'Run'} ({', '.join(parts)})")
        strava_context = "Recent runs: " + "; ".join(act_summaries) + ". "

    system_prompt = (
        f"You are an expert running coach with deep sports science knowledge. "
        f"You are coaching {current_user.name}. "
        f"{plan_context}"
        f"{strava_context}"
        f"Give personalised, evidence-based advice. Be encouraging but honest. "
        f"Keep responses concise and practical (2-4 short paragraphs max). "
        f"If the athlete reports significant fatigue, injury signs, or overtraining symptoms, "
        f"include [ADAPT_NEXT_SESSION] in your response so the system can automatically "
        f"soften their next session. This tag will be stripped before display."
    )

    # Retrieve today's conversation history for context
    today_messages = get_coach_messages_today(current_user.id)
    history = [
        {'role': m.role, 'content': m.content}
        for m in today_messages[-10:]  # last 10 messages for context
    ]
    history.append({'role': 'user', 'content': user_text})

    # Save user message
    user_msg = CoachMessage(
        user_id=current_user.id,
        role='user',
        content=user_text,
    )
    db.session.add(user_msg)

    # Update daily limit counter
    today = date.today()
    limit_row = CoachDailyLimit.query.filter_by(
        user_id=current_user.id, date=today
    ).first()
    if not limit_row:
        limit_row = CoachDailyLimit(user_id=current_user.id, date=today, message_count=0)
        db.session.add(limit_row)
    limit_row.message_count += 1
    db.session.commit()

    # Call Claude API
    try:
        client = anthropic.Anthropic(api_key=api_key)
        response = client.messages.create(
            model='claude-opus-4-5',
            max_tokens=600,
            system=system_prompt,
            messages=history,
        )
        reply_text = response.content[0].text
    except Exception as e:
        return jsonify({'error': 'AI coach temporarily unavailable. Please try again.'}), 503

    # Check for adaptation flag
    adapt_triggered = '[ADAPT_NEXT_SESSION]' in reply_text
    reply_clean = reply_text.replace('[ADAPT_NEXT_SESSION]', '').strip()

    if adapt_triggered and plan:
        adapt_next_session(
            plan,
            reason='AI coach recommended session adaptation.',
            triggered_by='coach',
        )

    # Save assistant response
    assistant_msg = CoachMessage(
        user_id=current_user.id,
        role='assistant',
        content=reply_clean,
    )
    db.session.add(assistant_msg)
    db.session.commit()

    remaining = max(0, DAILY_MESSAGE_LIMIT - limit_row.message_count)

    return jsonify({
        'reply': reply_clean,
        'adapted': adapt_triggered,
        'messages_remaining': remaining,
    })


# ---------------------------------------------------------------------------
# Strava
# ---------------------------------------------------------------------------
@app.route('/strava/connect')
@login_required
def strava_connect():
    if not os.environ.get('STRAVA_CLIENT_ID'):
        flash('Strava integration is not configured.', 'error')
        return redirect(url_for('profile'))
    auth_url = strava_module.build_auth_url()
    return redirect(auth_url)


@app.route('/strava/callback')
@login_required
def strava_callback():
    code = request.args.get('code')
    error = request.args.get('error')

    if error or not code:
        flash('Strava authorisation was denied or failed.', 'error')
        return redirect(url_for('profile'))

    data = strava_module.exchange_code(code)
    if not data or 'access_token' not in data:
        flash('Failed to connect Strava. Please try again.', 'error')
        return redirect(url_for('profile'))

    current_user.strava_token = data['access_token']
    current_user.strava_refresh_token = data['refresh_token']
    current_user.strava_token_expires = data['expires_at']
    athlete = data.get('athlete', {})
    current_user.strava_athlete_id = athlete.get('id')
    db.session.commit()

    # Immediately sync recent activities
    strava_module.sync_activities(current_user, force=True)

    flash('Strava connected successfully!', 'success')
    return redirect(url_for('profile'))


@app.route('/strava/disconnect', methods=['POST'])
@login_required
def strava_disconnect():
    current_user.strava_token = None
    current_user.strava_refresh_token = None
    current_user.strava_token_expires = None
    current_user.strava_athlete_id = None
    db.session.commit()
    flash('Strava disconnected.', 'info')
    return redirect(url_for('profile'))


@app.route('/api/strava/sync', methods=['POST'])
@login_required
def api_strava_sync():
    if not current_user.strava_token:
        return jsonify({'error': 'Strava not connected'}), 400

    synced, err = strava_module.sync_activities(current_user, force=True)
    if err:
        return jsonify({'error': err}), 502

    # Check for over-exertion and adapt plan if needed
    strava_module.check_and_adapt_from_strava(current_user)

    return jsonify({'synced': synced})


# ---------------------------------------------------------------------------
# Garmin
# ---------------------------------------------------------------------------
@app.route('/garmin/connect')
@login_required
def garmin_connect():
    if not os.environ.get('GARMIN_CLIENT_ID'):
        flash('Garmin integration is not configured.', 'error')
        return redirect(url_for('profile'))
    auth_url = garmin_module.build_auth_url()
    return redirect(auth_url)


@app.route('/garmin/callback')
@login_required
def garmin_callback():
    code = request.args.get('code')
    error = request.args.get('error')

    if error or not code:
        flash('Garmin authorisation was denied or failed.', 'error')
        return redirect(url_for('profile'))

    data = garmin_module.exchange_code(code)
    if not data or 'access_token' not in data:
        flash('Failed to connect Garmin. Please try again.', 'error')
        return redirect(url_for('profile'))

    import time as _time
    current_user.garmin_token = data['access_token']
    current_user.garmin_refresh_token = data.get('refresh_token')
    current_user.garmin_token_expires = int(_time.time()) + data.get('expires_in', 3600)
    db.session.commit()

    garmin_module.sync_activities(current_user, force=True)
    flash('Garmin connected successfully!', 'success')
    return redirect(url_for('profile'))


@app.route('/garmin/disconnect', methods=['POST'])
@login_required
def garmin_disconnect():
    current_user.garmin_token = None
    current_user.garmin_refresh_token = None
    current_user.garmin_token_expires = None
    current_user.garmin_athlete_id = None
    db.session.commit()
    flash('Garmin disconnected.', 'info')
    return redirect(url_for('profile'))


@app.route('/api/garmin/sync', methods=['POST'])
@login_required
def api_garmin_sync():
    if not current_user.garmin_token:
        return jsonify({'error': 'Garmin not connected'}), 400
    synced, err = garmin_module.sync_activities(current_user, force=True)
    if err:
        return jsonify({'error': err}), 502
    return jsonify({'synced': synced})


# ---------------------------------------------------------------------------
# Explore tab (merged Routes + Near Me)
# ---------------------------------------------------------------------------
@app.route('/explore')
@login_required
def explore():
    return render_template('explore.html')


# Backward-compat redirects
@app.route('/routes')
@login_required
def routes():
    return redirect(url_for('explore'))


@app.route('/nearby')
@login_required
def nearby():
    return redirect(url_for('explore'))


# ---------------------------------------------------------------------------
# Profile
# ---------------------------------------------------------------------------
@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    error = None
    if request.method == 'POST':
        action = request.form.get('action', 'update_profile')

        if action == 'update_profile':
            name = sanitise(request.form.get('name', ''), max_len=100)
            dob_raw = sanitise(request.form.get('dob', ''))
            height_raw = request.form.get('height_cm', '')
            weight_raw = request.form.get('weight_kg', '')
            gym_raw = request.form.get('gym_preference', '5')

            if not name:
                error = 'Name cannot be empty.'
            else:
                current_user.name = name
                try:
                    current_user.dob = date.fromisoformat(dob_raw) if dob_raw else None
                except ValueError:
                    current_user.dob = None
                try:
                    current_user.height_cm = float(height_raw) if height_raw else None
                except ValueError:
                    current_user.height_cm = None
                try:
                    current_user.weight_kg = float(weight_raw) if weight_raw else None
                except ValueError:
                    current_user.weight_kg = None
                try:
                    current_user.gym_preference = max(1, min(10, int(gym_raw)))
                except ValueError:
                    pass
                db.session.commit()
                flash('Profile updated.', 'success')
                return redirect(url_for('profile'))

        elif action == 'delete_account':
            confirm = request.form.get('confirm_delete', '')
            if confirm != 'DELETE':
                error = 'Type DELETE to confirm account deletion.'
            else:
                db.session.delete(current_user)
                db.session.commit()
                logout_user()
                flash('Your account has been deleted.', 'info')
                return redirect(url_for('login'))

    strava_connected = bool(current_user.strava_token)
    garmin_connected = bool(current_user.garmin_token)
    all_plans = current_user.active_plans
    return render_template(
        'profile.html',
        strava_connected=strava_connected,
        garmin_connected=garmin_connected,
        all_plans=all_plans,
        error=error,
        race_distance_labels=RACE_DISTANCE_LABELS,
    )


# ---------------------------------------------------------------------------
# Service worker — served from root so its scope covers all pages
# ---------------------------------------------------------------------------
@app.route('/sw.js')
def service_worker():
    from flask import send_from_directory, make_response
    resp = make_response(send_from_directory(app.static_folder, 'sw.js'))
    resp.headers['Service-Worker-Allowed'] = '/'
    resp.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    return resp


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------
@app.route('/health')
def health():
    return jsonify({'status': 'ok', 'timestamp': datetime.utcnow().isoformat()})


# ---------------------------------------------------------------------------
# Error handlers
# ---------------------------------------------------------------------------
@app.errorhandler(404)
def not_found(e):
    return render_template('errors/404.html'), 404


@app.errorhandler(500)
def server_error(e):
    return render_template('errors/500.html'), 500


@app.errorhandler(403)
def forbidden(e):
    return render_template('errors/404.html'), 403


# ---------------------------------------------------------------------------
# Database initialisation
# ---------------------------------------------------------------------------
def _migrate_db():
    """Add new columns to existing databases (ALTER TABLE with try/except)."""
    migrations = [
        ("users", "garmin_token", "VARCHAR(512)"),
        ("users", "garmin_refresh_token", "VARCHAR(512)"),
        ("users", "garmin_token_expires", "BIGINT"),
        ("users", "garmin_athlete_id", "VARCHAR(100)"),
        ("strava_activities", "source", "VARCHAR(20) DEFAULT 'strava'"),
    ]
    with app.app_context():
        with db.engine.connect() as conn:
            for table, column, col_type in migrations:
                try:
                    conn.execute(
                        db.text(f"ALTER TABLE {table} ADD COLUMN {column} {col_type}")
                    )
                    conn.commit()
                except Exception:
                    pass  # Column already exists


def init_db():
    with app.app_context():
        db.create_all()
        _migrate_db()
        seed_exercises()


if __name__ == '__main__':
    init_db()
    app.run(debug=os.environ.get('FLASK_ENV') == 'development', host='0.0.0.0')
else:
    # Called by gunicorn — still initialise DB
    init_db()
