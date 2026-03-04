from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime, date

db = SQLAlchemy()


class User(UserMixin, db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    dob = db.Column(db.Date, nullable=True)
    height_cm = db.Column(db.Float, nullable=True)
    weight_kg = db.Column(db.Float, nullable=True)
    strava_token = db.Column(db.String(512), nullable=True)
    strava_refresh_token = db.Column(db.String(512), nullable=True)
    strava_token_expires = db.Column(db.BigInteger, nullable=True)
    strava_athlete_id = db.Column(db.BigInteger, nullable=True)
    gym_preference = db.Column(db.Integer, default=5)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    plans = db.relationship('TrainingPlan', backref='user', lazy=True,
                            cascade='all, delete-orphan')
    activities = db.relationship('StravaActivity', backref='user', lazy=True,
                                 cascade='all, delete-orphan')
    coach_messages = db.relationship('CoachMessage', backref='user', lazy=True,
                                     cascade='all, delete-orphan')
    daily_limits = db.relationship('CoachDailyLimit', backref='user', lazy=True,
                                   cascade='all, delete-orphan')

    # Garmin integration fields
    garmin_token = db.Column(db.String(512), nullable=True)
    garmin_refresh_token = db.Column(db.String(512), nullable=True)
    garmin_token_expires = db.Column(db.BigInteger, nullable=True)
    garmin_athlete_id = db.Column(db.String(100), nullable=True)

    @property
    def active_plan(self):
        """Returns the most recently created active plan (for backward compat)."""
        return TrainingPlan.query.filter_by(
            user_id=self.id, is_active=True
        ).order_by(TrainingPlan.created_at.desc()).first()

    @property
    def active_plans(self):
        """Returns all active plans ordered by most recent first."""
        return TrainingPlan.query.filter_by(
            user_id=self.id, is_active=True
        ).order_by(TrainingPlan.created_at.desc()).all()


class TrainingPlan(db.Model):
    __tablename__ = 'training_plans'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    race_distance = db.Column(db.String(20), nullable=False)  # 5k/10k/half/marathon/ultra
    target_time_seconds = db.Column(db.Integer, nullable=False)
    race_date = db.Column(db.Date, nullable=False)
    gym_level = db.Column(db.Integer, default=5)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)

    weeks = db.relationship('PlanWeek', backref='plan', lazy=True,
                            order_by='PlanWeek.week_number',
                            cascade='all, delete-orphan')
    adaptations = db.relationship('PlanAdaptation', backref='plan', lazy=True,
                                  cascade='all, delete-orphan')

    @property
    def race_distance_km(self):
        distances = {'5k': 5.0, '10k': 10.0, 'half': 21.1, 'marathon': 42.2, 'ultra': 50.0}
        return distances.get(self.race_distance, 5.0)

    @property
    def race_pace_secs(self):
        """Target race pace in seconds per km"""
        return int(self.target_time_seconds / self.race_distance_km)

    @property
    def current_week_number(self):
        """1-based current week number within the plan"""
        today = date.today()
        plan_start = self.created_at.date()
        days_since_monday = plan_start.weekday()
        week1_monday = plan_start - __import__('datetime').timedelta(days=days_since_monday)
        elapsed = (today - week1_monday).days
        return max(1, elapsed // 7 + 1)

    @property
    def weeks_remaining(self):
        today = date.today()
        delta = (self.race_date - today).days
        return max(0, delta // 7)

    @property
    def total_weeks(self):
        return len(self.weeks)


class PlanWeek(db.Model):
    __tablename__ = 'plan_weeks'

    id = db.Column(db.Integer, primary_key=True)
    plan_id = db.Column(db.Integer, db.ForeignKey('training_plans.id'), nullable=False)
    week_number = db.Column(db.Integer, nullable=False)
    total_distance_km = db.Column(db.Float, default=0.0)
    notes = db.Column(db.Text, nullable=True)

    sessions = db.relationship('PlanSession', backref='week', lazy=True,
                               order_by='PlanSession.day_of_week',
                               cascade='all, delete-orphan')


class PlanSession(db.Model):
    __tablename__ = 'plan_sessions'

    id = db.Column(db.Integer, primary_key=True)
    week_id = db.Column(db.Integer, db.ForeignKey('plan_weeks.id'), nullable=False)
    day_of_week = db.Column(db.Integer, nullable=False)  # 0=Mon, 6=Sun
    session_type = db.Column(db.String(20), nullable=False)
    # easy_run / tempo / intervals / long_run / strength / rest
    distance_km = db.Column(db.Float, nullable=True)
    duration_mins = db.Column(db.Integer, nullable=True)
    target_pace_per_km = db.Column(db.Integer, nullable=True)  # seconds/km
    description = db.Column(db.Text, nullable=True)
    is_completed = db.Column(db.Boolean, default=False)
    completed_at = db.Column(db.DateTime, nullable=True)
    adapted = db.Column(db.Boolean, default=False)
    original_session_type = db.Column(db.String(20), nullable=True)

    adaptations = db.relationship('PlanAdaptation', backref='session', lazy=True)

    DAY_NAMES = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
    TYPE_COLORS = {
        'easy_run': '#10b981',
        'tempo': '#f59e0b',
        'intervals': '#ef4444',
        'long_run': '#7c3aed',
        'strength': '#3b82f6',
        'rest': '#6b7280',
    }
    TYPE_LABELS = {
        'easy_run': 'Easy Run',
        'tempo': 'Tempo',
        'intervals': 'Intervals',
        'long_run': 'Long Run',
        'strength': 'Strength',
        'rest': 'Rest',
    }

    @property
    def day_name(self):
        return self.DAY_NAMES[self.day_of_week]

    @property
    def color(self):
        return self.TYPE_COLORS.get(self.session_type, '#6b7280')

    @property
    def label(self):
        return self.TYPE_LABELS.get(self.session_type, self.session_type.title())

    @property
    def is_run(self):
        return self.session_type in ('easy_run', 'tempo', 'intervals', 'long_run')


class PlanAdaptation(db.Model):
    __tablename__ = 'plan_adaptations'

    id = db.Column(db.Integer, primary_key=True)
    plan_id = db.Column(db.Integer, db.ForeignKey('training_plans.id'), nullable=False)
    session_id = db.Column(db.Integer, db.ForeignKey('plan_sessions.id'), nullable=False)
    reason = db.Column(db.Text, nullable=True)
    triggered_by = db.Column(db.String(20), default='auto')  # auto / coach
    original_type = db.Column(db.String(20), nullable=True)
    new_type = db.Column(db.String(20), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class StravaActivity(db.Model):
    __tablename__ = 'strava_activities'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    strava_id = db.Column(db.BigInteger, unique=True, nullable=False)
    name = db.Column(db.String(255), nullable=True)
    distance_m = db.Column(db.Float, nullable=True)
    moving_time_s = db.Column(db.Integer, nullable=True)
    elapsed_time_s = db.Column(db.Integer, nullable=True)
    average_speed = db.Column(db.Float, nullable=True)  # m/s
    average_heartrate = db.Column(db.Float, nullable=True)
    start_date = db.Column(db.DateTime, nullable=True)
    activity_type = db.Column(db.String(50), nullable=True)
    source = db.Column(db.String(20), default='strava')  # strava / garmin / apple
    synced_at = db.Column(db.DateTime, default=datetime.utcnow)

    @property
    def distance_km(self):
        return (self.distance_m or 0) / 1000

    @property
    def pace_secs_per_km(self):
        """Average pace in seconds/km"""
        if self.average_speed and self.average_speed > 0:
            return int(1000 / self.average_speed)
        return None


class ExerciseLibrary(db.Model):
    __tablename__ = 'exercise_library'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    muscle_group = db.Column(db.String(50), nullable=True)
    description = db.Column(db.Text, nullable=True)
    youtube_id = db.Column(db.String(20), nullable=True)
    difficulty = db.Column(db.String(20), nullable=True)  # beginner/intermediate/advanced
    category = db.Column(db.String(20), default='strength')  # strength / mobility


class CoachMessage(db.Model):
    __tablename__ = 'coach_messages'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    role = db.Column(db.String(10), nullable=False)  # user / assistant
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class CoachDailyLimit(db.Model):
    __tablename__ = 'coach_daily_limits'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    date = db.Column(db.Date, nullable=False, default=date.today)
    message_count = db.Column(db.Integer, default=0)

    __table_args__ = (
        db.UniqueConstraint('user_id', 'date', name='uq_user_date'),
    )
