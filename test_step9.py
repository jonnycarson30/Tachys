"""
Step 9 tests — Polish
Loading states, error handling, empty states, form validation feedback.
"""
import os
import sys
import tempfile
import unittest
from datetime import date, timedelta

# ── Test DB must be set BEFORE importing app ─────────────────────────────
DB_PATH = os.path.join(tempfile.gettempdir(), 'test_step9.db')
os.environ['DATABASE_URL'] = 'sqlite:///' + DB_PATH.replace('\\', '/')
os.environ['SECRET_KEY'] = 'test-step9-secret'
os.environ.setdefault('ANTHROPIC_API_KEY', 'test-key')

from app import app, db, limiter

app.config['WTF_CSRF_ENABLED'] = False
app.config['WTF_CSRF_CHECK_DEFAULT'] = False
app.config['TESTING'] = True

# Flask-Limiter 3.x stores enabled as an instance attribute set at init_app()
# time via config.setdefault — setting app.config['RATELIMIT_ENABLED'] afterward
# has no effect. We must disable it on the instance directly.
limiter.enabled = False


def _reset_db():
    """Drop all tables and recreate them (called at start of each setUp)."""
    with app.app_context():
        db.session.remove()
        db.drop_all()
        db.create_all()
        # Dispose connection pool so subsequent requests get fresh connections
        # that see the newly-created schema (guards against SQLite WAL stale reads).
        db.engine.dispose()
        from exercise_library import seed_exercises
        seed_exercises()


def _make_user_in_db(name='Tester', email='test9@example.com', password='password123',
                     gym_preference=5):
    """Create a user directly in the DB and return their ID."""
    import bcrypt
    from models import User
    with app.app_context():
        user = User(
            name=name,
            email=email,
            password_hash=bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=4)).decode(),
            gym_preference=gym_preference,
        )
        db.session.add(user)
        db.session.commit()
        return user.id


def _login(client, email='test9@example.com', password='password123'):
    client.post('/login', data={'email': email, 'password': password},
                follow_redirects=False)


class TestAuthForms(unittest.TestCase):
    """Form validation feedback for login and register."""

    def setUp(self):
        _reset_db()
        # Create user in DB without HTTP (client starts unauthenticated)
        _make_user_in_db()
        self.client = app.test_client()

    def tearDown(self):
        with app.app_context():
            db.session.remove()

    # ── Login ─────────────────────────────────────────────────────────────

    def test_login_page_loads(self):
        r = self.client.get('/login')
        self.assertEqual(r.status_code, 200)
        self.assertIn(b'Sign in', r.data)
        self.assertIn(b'email', r.data)
        self.assertIn(b'password', r.data)

    def test_login_wrong_password_shows_error(self):
        r = self.client.post('/login', data={
            'email': 'test9@example.com',
            'password': 'wrongpassword',
        })
        self.assertEqual(r.status_code, 200)
        self.assertIn(b'Invalid email or password', r.data)

    def test_login_unknown_email_shows_error(self):
        r = self.client.post('/login', data={
            'email': 'nobody@example.com',
            'password': 'password123',
        })
        self.assertEqual(r.status_code, 200)
        self.assertIn(b'Invalid email or password', r.data)

    def test_login_success_redirects(self):
        r = self.client.post('/login', data={
            'email': 'test9@example.com',
            'password': 'password123',
        })
        self.assertEqual(r.status_code, 302)

    def test_login_redirects_authenticated_user(self):
        _login(self.client)  # log in first
        r = self.client.get('/login')
        self.assertEqual(r.status_code, 302)

    # ── Register ──────────────────────────────────────────────────────────

    def test_register_page_loads(self):
        r = self.client.get('/register')
        self.assertEqual(r.status_code, 200)
        self.assertIn(b'Create account', r.data)
        self.assertIn(b'min. 8 characters', r.data)

    def test_register_short_password_error(self):
        r = self.client.post('/register', data={
            'name': 'Alice', 'email': 'alice@example.com',
            'password': 'short', 'confirm_password': 'short',
        })
        self.assertEqual(r.status_code, 200)
        self.assertIn(b'8 characters', r.data)

    def test_register_mismatched_passwords_error(self):
        r = self.client.post('/register', data={
            'name': 'Alice', 'email': 'alice@example.com',
            'password': 'password123', 'confirm_password': 'different123',
        })
        self.assertEqual(r.status_code, 200)
        self.assertIn(b'do not match', r.data)

    def test_register_empty_name_error(self):
        r = self.client.post('/register', data={
            'name': '', 'email': 'alice@example.com',
            'password': 'password123', 'confirm_password': 'password123',
        })
        self.assertEqual(r.status_code, 200)
        self.assertIn(b'required', r.data)

    def test_register_duplicate_email_error(self):
        r = self.client.post('/register', data={
            'name': 'Alice', 'email': 'test9@example.com',  # already exists
            'password': 'password123', 'confirm_password': 'password123',
        })
        self.assertEqual(r.status_code, 200)
        self.assertIn(b'already exists', r.data)

    def test_register_success_redirects(self):
        r = self.client.post('/register', data={
            'name': 'New User', 'email': 'newuser@example.com',
            'password': 'password123', 'confirm_password': 'password123',
        })
        self.assertEqual(r.status_code, 302)

    def test_register_has_minlength_attribute(self):
        r = self.client.get('/register')
        self.assertIn(b'minlength="8"', r.data)

    def test_register_has_confirm_password_field(self):
        r = self.client.get('/register')
        self.assertIn(b'confirm_password', r.data)


class TestDashboardEmptyStates(unittest.TestCase):
    """Empty states shown when plan is absent or Strava not connected."""

    def setUp(self):
        _reset_db()
        _make_user_in_db(name='Tester', email='dash9@example.com')
        self.client = app.test_client()
        _login(self.client, email='dash9@example.com')

    def tearDown(self):
        with app.app_context():
            db.session.remove()

    def test_no_plan_shows_create_cta(self):
        r = self.client.get('/')
        self.assertEqual(r.status_code, 200)
        self.assertIn(b'No training plan yet', r.data)
        self.assertIn(b'Create my plan', r.data)

    def test_no_strava_shows_connect_banner(self):
        r = self.client.get('/')
        self.assertEqual(r.status_code, 200)
        self.assertIn(b'Connect Strava', r.data)

    def test_dashboard_shows_greeting_with_name(self):
        r = self.client.get('/')
        self.assertEqual(r.status_code, 200)
        self.assertIn(b'Hey, Tester', r.data)

    def test_dashboard_with_plan_shows_session_and_week_strip(self):
        """With an active plan the dashboard shows week strip and session/rest day."""
        with app.app_context():
            from models import User, TrainingPlan
            from plan_templates import generate_plan
            user = User.query.filter_by(email='dash9@example.com').first()
            plan = TrainingPlan(
                user_id=user.id, race_distance='5k',
                target_time_seconds=1800,
                race_date=date.today() + timedelta(days=45),
                gym_level=5,
            )
            db.session.add(plan)
            db.session.commit()
            generate_plan(plan)
        r = self.client.get('/')
        self.assertEqual(r.status_code, 200)
        # Week strip is present when a plan exists
        self.assertIn(b'This Week', r.data)
        # Either shows today's session or rest day
        has_session = b"Today's Session" in r.data
        has_rest = b"Rest day today" in r.data
        self.assertTrue(has_session or has_rest,
                        "Dashboard should show session card or rest day")


class TestProfileValidation(unittest.TestCase):
    """Profile form validation and POST-redirect-GET pattern."""

    def setUp(self):
        _reset_db()
        _make_user_in_db(name='Tester', email='prof9@example.com')
        self.client = app.test_client()
        _login(self.client, email='prof9@example.com')

    def tearDown(self):
        with app.app_context():
            db.session.remove()

    def test_profile_page_loads(self):
        r = self.client.get('/profile')
        self.assertEqual(r.status_code, 200)
        self.assertIn(b'Personal Details', r.data)

    def test_profile_empty_name_shows_error(self):
        r = self.client.post('/profile', data={
            'action': 'update_profile',
            'name': '',
            'gym_preference': '5',
        })
        self.assertEqual(r.status_code, 200)
        self.assertIn(b'Name cannot be empty', r.data)

    def test_profile_valid_update_redirects(self):
        """Successful profile update must redirect (POST-Redirect-GET)."""
        r = self.client.post('/profile', data={
            'action': 'update_profile',
            'name': 'Updated Name',
            'gym_preference': '7',
        })
        self.assertEqual(r.status_code, 302)
        self.assertIn('/profile', r.location)

    def test_profile_update_persists_new_name(self):
        self.client.post('/profile', data={
            'action': 'update_profile',
            'name': 'Changed Name',
            'gym_preference': '5',
        })
        r = self.client.get('/profile')
        self.assertIn(b'Changed Name', r.data)

    def test_profile_delete_wrong_confirm_shows_error(self):
        r = self.client.post('/profile', data={
            'action': 'delete_account',
            'confirm_delete': 'delete',  # lowercase — wrong
        })
        self.assertEqual(r.status_code, 200)
        self.assertIn(b'DELETE', r.data)

    def test_profile_delete_correct_confirm_redirects_to_login(self):
        r = self.client.post('/profile', data={
            'action': 'delete_account',
            'confirm_delete': 'DELETE',
        })
        self.assertEqual(r.status_code, 302)
        self.assertIn('/login', r.location)

    def test_profile_has_danger_zone_details_element(self):
        """Danger zone uses <details> to prevent accidental deletion."""
        r = self.client.get('/profile')
        self.assertIn(b'<details>', r.data)
        self.assertIn(b'Delete account', r.data)

    def test_profile_has_strava_section(self):
        r = self.client.get('/profile')
        self.assertIn(b'Strava', r.data)

    def test_profile_has_install_app_section(self):
        r = self.client.get('/profile')
        self.assertIn(b'Install App', r.data)
        self.assertIn(b'installPwaBtn', r.data)


class TestPlanCreateValidation(unittest.TestCase):
    """Plan creation form validation feedback."""

    def setUp(self):
        _reset_db()
        _make_user_in_db(email='plan9@example.com')
        self.client = app.test_client()
        _login(self.client, email='plan9@example.com')

    def tearDown(self):
        with app.app_context():
            db.session.remove()

    def test_create_plan_page_loads(self):
        r = self.client.get('/plan/create')
        self.assertEqual(r.status_code, 200)
        self.assertIn(b'New Plan', r.data)

    def test_invalid_race_distance_shows_error(self):
        r = self.client.post('/plan/create', data={
            'race_distance': 'ultramarathon',
            'target_time': '4:00:00',
            'race_date': (date.today() + timedelta(days=60)).isoformat(),
            'gym_level': '5',
        })
        self.assertEqual(r.status_code, 200)
        self.assertIn(b'valid race distance', r.data)

    def test_invalid_target_time_shows_error(self):
        r = self.client.post('/plan/create', data={
            'race_distance': '5k',
            'target_time': 'not-a-time',
            'race_date': (date.today() + timedelta(days=60)).isoformat(),
            'gym_level': '5',
        })
        self.assertEqual(r.status_code, 200)
        self.assertIn(b'valid target time', r.data)

    def test_race_date_today_shows_error(self):
        """Today's date must be rejected — not in the future."""
        r = self.client.post('/plan/create', data={
            'race_distance': '5k',
            'target_time': '0:30:00',
            'race_date': date.today().isoformat(),
            'gym_level': '5',
        })
        self.assertEqual(r.status_code, 200)
        self.assertIn(b'future', r.data)

    def test_race_date_min_is_tomorrow(self):
        """Date input min attribute must be tomorrow to match server validation."""
        r = self.client.get('/plan/create')
        tomorrow = (date.today() + timedelta(days=1)).isoformat().encode()
        self.assertIn(tomorrow, r.data)

    def test_js_max_weeks_matches_server(self):
        """JS preview maxWeeks must match server-side MAX_TEMPLATE_WEEKS."""
        r = self.client.get('/plan/create')
        html = r.data.decode()
        self.assertIn("'half': 11", html)
        self.assertIn("'marathon': 15", html)
        self.assertIn("'ultra': 16", html)
        # Old (wrong) values must NOT appear
        self.assertNotIn("'half': 12", html)
        self.assertNotIn("'marathon': 16", html)
        self.assertNotIn("'ultra': 20", html)

    def test_plan_create_success_redirects(self):
        r = self.client.post('/plan/create', data={
            'race_distance': '5k',
            'target_time': '0:30:00',
            'race_date': (date.today() + timedelta(days=45)).isoformat(),
            'gym_level': '5',
        })
        self.assertEqual(r.status_code, 302)
        self.assertIn('/plan/', r.location)


class TestErrorHandlers(unittest.TestCase):
    """404/403 handlers return correct templates and status codes."""

    def setUp(self):
        _reset_db()
        self.client = app.test_client()

    def tearDown(self):
        with app.app_context():
            db.session.remove()

    def test_404_returns_correct_status(self):
        r = self.client.get('/this-page-does-not-exist-at-all')
        self.assertEqual(r.status_code, 404)

    def test_404_renders_page_not_found(self):
        r = self.client.get('/this-page-does-not-exist-at-all')
        self.assertIn(b'Page not found', r.data)
        self.assertIn(b'404', r.data)

    def test_404_has_go_home_link(self):
        r = self.client.get('/nonexistent')
        self.assertIn(b'Go home', r.data)

    def test_health_endpoint_ok(self):
        r = self.client.get('/health')
        self.assertEqual(r.status_code, 200)
        import json
        data = json.loads(r.data)
        self.assertEqual(data['status'], 'ok')


class TestServiceWorker(unittest.TestCase):
    """Service worker served from root with correct headers."""

    def setUp(self):
        _reset_db()
        self.client = app.test_client()

    def tearDown(self):
        with app.app_context():
            db.session.remove()

    def test_sw_js_served_from_root(self):
        r = self.client.get('/sw.js')
        self.assertEqual(r.status_code, 200)

    def test_sw_js_has_service_worker_allowed_header(self):
        r = self.client.get('/sw.js')
        self.assertEqual(r.headers.get('Service-Worker-Allowed'), '/')

    def test_sw_js_has_no_cache_header(self):
        r = self.client.get('/sw.js')
        cc = r.headers.get('Cache-Control', '')
        self.assertIn('no-cache', cc)

    def test_main_js_registers_sw_from_root(self):
        """/sw.js (not /static/sw.js) must be registered in main.js."""
        r = self.client.get('/static/js/main.js')
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"register('/sw.js')", r.data)
        self.assertNotIn(b"register('/static/sw.js')", r.data)


class TestAPIErrorResponses(unittest.TestCase):
    """API endpoints return correct status codes on error."""

    def setUp(self):
        _reset_db()
        _make_user_in_db(email='api9@example.com')
        self.client = app.test_client()
        _login(self.client, email='api9@example.com')

    def tearDown(self):
        with app.app_context():
            db.session.remove()

    def test_complete_nonexistent_session_returns_404(self):
        r = self.client.post('/api/session/99999/complete',
                             content_type='application/json')
        self.assertEqual(r.status_code, 404)

    def test_coach_message_empty_returns_400(self):
        r = self.client.post('/api/coach/message',
                             json={'message': ''},
                             content_type='application/json')
        self.assertEqual(r.status_code, 400)
        import json
        data = json.loads(r.data)
        self.assertIn('error', data)

    def test_coach_message_no_api_key_returns_503(self):
        old = os.environ.pop('ANTHROPIC_API_KEY', None)
        try:
            r = self.client.post('/api/coach/message',
                                 json={'message': 'Hello coach'},
                                 content_type='application/json')
            self.assertEqual(r.status_code, 503)
        finally:
            if old:
                os.environ['ANTHROPIC_API_KEY'] = old

    def test_strava_sync_without_connection_returns_400(self):
        r = self.client.post('/api/strava/sync',
                             content_type='application/json')
        self.assertEqual(r.status_code, 400)

    def test_session_complete_other_users_session_returns_403(self):
        """User cannot mark another user's session complete."""
        with app.app_context():
            from models import User, TrainingPlan, PlanWeek, PlanSession
            import bcrypt
            other = User(
                name='Other', email='other9@example.com',
                password_hash=bcrypt.hashpw(b'pass1234', bcrypt.gensalt(rounds=4)).decode(),
                gym_preference=5,
            )
            db.session.add(other)
            db.session.commit()

            plan = TrainingPlan(
                user_id=other.id, race_distance='5k',
                target_time_seconds=1800,
                race_date=date.today() + timedelta(days=30),
                gym_level=5,
            )
            db.session.add(plan)
            db.session.commit()

            from plan_templates import generate_plan
            generate_plan(plan)

            session_obj = PlanSession.query.join(PlanWeek).filter(
                PlanWeek.plan_id == plan.id
            ).first()
            session_id = session_obj.id

        r = self.client.post(f'/api/session/{session_id}/complete',
                             content_type='application/json')
        self.assertEqual(r.status_code, 403)


class TestBaseTemplateStructure(unittest.TestCase):
    """base.html structure — CSRF meta tag, security headers, nav."""

    def setUp(self):
        _reset_db()
        _make_user_in_db(email='base9@example.com')
        self.client = app.test_client()
        _login(self.client, email='base9@example.com')

    def tearDown(self):
        with app.app_context():
            db.session.remove()

    def test_base_has_csrf_meta_tag(self):
        r = self.client.get('/')
        self.assertIn(b'name="csrf-token"', r.data)

    def test_base_has_viewport_meta(self):
        r = self.client.get('/')
        self.assertIn(b'viewport-fit=cover', r.data)

    def test_base_loads_main_js(self):
        r = self.client.get('/')
        self.assertIn(b'main.js', r.data)

    def test_base_loads_pwa_js(self):
        r = self.client.get('/')
        self.assertIn(b'pwa.js', r.data)

    def test_security_headers_on_responses(self):
        r = self.client.get('/')
        self.assertEqual(r.headers.get('X-Content-Type-Options'), 'nosniff')
        self.assertEqual(r.headers.get('X-Frame-Options'), 'SAMEORIGIN')

    def test_csp_header_present(self):
        r = self.client.get('/')
        self.assertIn('Content-Security-Policy', r.headers)

    def test_bottom_nav_present_when_authenticated(self):
        r = self.client.get('/')
        self.assertIn(b'bottom-nav', r.data)
        self.assertIn(b'Today', r.data)
        self.assertIn(b'Coach', r.data)

    def test_bottom_nav_absent_on_login_page(self):
        with app.test_client() as anon:
            r = anon.get('/login')
            self.assertNotIn(b'bottom-nav__item', r.data)


if __name__ == '__main__':
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    for cls in [
        TestAuthForms,
        TestDashboardEmptyStates,
        TestProfileValidation,
        TestPlanCreateValidation,
        TestErrorHandlers,
        TestServiceWorker,
        TestAPIErrorResponses,
        TestBaseTemplateStructure,
    ]:
        suite.addTests(loader.loadTestsFromTestCase(cls))
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
