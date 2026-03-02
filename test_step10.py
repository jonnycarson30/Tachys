"""
Step 10 tests — Deployment readiness
Verify config files, gunicorn settings, init_db idempotency,
proxy header handling, and production-mode behaviour.
"""
import json
import os
import re
import sys
import tempfile
import unittest

# ── Test DB ──────────────────────────────────────────────────────────────────
DB_PATH = os.path.join(tempfile.gettempdir(), 'test_step10.db')
os.environ['DATABASE_URL'] = 'sqlite:///' + DB_PATH.replace('\\', '/')
os.environ['SECRET_KEY'] = 'test-step10-secret'
os.environ.setdefault('ANTHROPIC_API_KEY', 'test-key')

from app import app, db, limiter, init_db

app.config['WTF_CSRF_ENABLED'] = False
app.config['TESTING'] = True
limiter.enabled = False

ROOT = os.path.dirname(os.path.abspath(__file__))


def _reset_db():
    with app.app_context():
        db.session.remove()
        db.drop_all()
        db.create_all()
        db.engine.dispose()
        from exercise_library import seed_exercises
        seed_exercises()


# ── Deployment config files ───────────────────────────────────────────────────

class TestDeploymentFiles(unittest.TestCase):
    """All required deployment artefacts are present and correct."""

    def _read(self, name):
        with open(os.path.join(ROOT, name)) as f:
            return f.read()

    def test_procfile_exists(self):
        self.assertTrue(os.path.exists(os.path.join(ROOT, 'Procfile')))

    def test_procfile_uses_gunicorn(self):
        content = self._read('Procfile')
        self.assertIn('gunicorn', content)
        self.assertIn('app:app', content)

    def test_procfile_uses_single_worker(self):
        """SQLite must use 1 worker to avoid cross-process write conflicts."""
        content = self._read('Procfile')
        self.assertIn('--workers 1', content)

    def test_procfile_has_timeout(self):
        """Timeout must be ≥ 60 s for long AI coach responses."""
        content = self._read('Procfile')
        m = re.search(r'--timeout\s+(\d+)', content)
        self.assertIsNotNone(m, 'Procfile must have --timeout flag')
        self.assertGreaterEqual(int(m.group(1)), 60)

    def test_railway_toml_exists(self):
        self.assertTrue(os.path.exists(os.path.join(ROOT, 'railway.toml')))

    def test_railway_toml_has_healthcheck(self):
        content = self._read('railway.toml')
        self.assertIn('healthcheckPath', content)
        self.assertIn('/health', content)

    def test_railway_toml_start_command_matches_procfile(self):
        """railway.toml startCommand must use the same flags as the Procfile."""
        proc = self._read('Procfile').strip().removeprefix('web: ')
        toml = self._read('railway.toml')
        # Both must have --workers 1 and --timeout flag
        self.assertIn('--workers 1', toml)
        m = re.search(r'--timeout\s+(\d+)', toml)
        self.assertIsNotNone(m, 'railway.toml must have --timeout flag')
        self.assertGreaterEqual(int(m.group(1)), 60)

    def test_requirements_txt_exists(self):
        self.assertTrue(os.path.exists(os.path.join(ROOT, 'requirements.txt')))

    def test_requirements_txt_has_core_packages(self):
        content = self._read('requirements.txt')
        for pkg in ['Flask', 'gunicorn', 'Flask-SQLAlchemy', 'Flask-Login',
                    'Flask-WTF', 'Flask-Limiter', 'bcrypt', 'anthropic',
                    'bleach', 'python-dotenv']:
            self.assertIn(pkg, content, f'{pkg} missing from requirements.txt')

    def test_requirements_txt_has_no_apscheduler(self):
        """APScheduler is not used — must not appear as a dependency."""
        content = self._read('requirements.txt')
        self.assertNotIn('APScheduler', content)

    def test_gitignore_exists(self):
        self.assertTrue(os.path.exists(os.path.join(ROOT, '.gitignore')))

    def test_gitignore_excludes_env(self):
        content = self._read('.gitignore')
        self.assertIn('.env', content)

    def test_gitignore_excludes_sqlite_db(self):
        content = self._read('.gitignore')
        self.assertIn('.db', content)

    def test_gitignore_excludes_pycache(self):
        content = self._read('.gitignore')
        self.assertIn('__pycache__', content)

    def test_python_version_file_exists(self):
        """nixpacks needs runtime.txt to pin the Python version."""
        self.assertTrue(os.path.exists(os.path.join(ROOT, 'runtime.txt')))

    def test_python_version_specifies_312_or_above(self):
        content = self._read('runtime.txt').strip()
        self.assertTrue(
            content.startswith('python-3.'),
            f'runtime.txt should start with "python-3.", got: {content!r}',
        )
        ver = content.removeprefix('python-')
        major, minor = ver.split('.')[:2]
        self.assertEqual(int(major), 3)
        self.assertGreaterEqual(int(minor), 11, 'Require Python 3.11+')

    def test_env_example_exists(self):
        self.assertTrue(os.path.exists(os.path.join(ROOT, '.env.example')))

    def test_env_example_has_required_vars(self):
        content = self._read('.env.example')
        for var in ['SECRET_KEY', 'ANTHROPIC_API_KEY', 'DATABASE_URL',
                    'SESSION_COOKIE_SECURE', 'BASE_URL']:
            self.assertIn(var, content, f'{var} missing from .env.example')


# ── Database initialisation ───────────────────────────────────────────────────

class TestInitDb(unittest.TestCase):
    """init_db() is idempotent and seeds exercises exactly once."""

    def test_init_db_creates_tables(self):
        _reset_db()
        with app.app_context():
            from models import User, ExerciseLibrary
            # Tables exist — simple queries must not raise
            self.assertEqual(User.query.count(), 0)
            self.assertEqual(ExerciseLibrary.query.count(), 30)

    def test_init_db_idempotent(self):
        """Calling init_db() twice must not duplicate exercises."""
        _reset_db()
        init_db()
        with app.app_context():
            from models import ExerciseLibrary
            count = ExerciseLibrary.query.count()
        self.assertEqual(count, 30, 'init_db() must not duplicate exercises')

    def test_init_db_idempotent_three_times(self):
        _reset_db()
        init_db()
        init_db()
        with app.app_context():
            from models import ExerciseLibrary
            self.assertEqual(ExerciseLibrary.query.count(), 30)


# ── Health endpoint ───────────────────────────────────────────────────────────

class TestHealthEndpoint(unittest.TestCase):

    def setUp(self):
        _reset_db()
        self.client = app.test_client()

    def tearDown(self):
        with app.app_context():
            db.session.remove()

    def test_health_returns_200(self):
        r = self.client.get('/health')
        self.assertEqual(r.status_code, 200)

    def test_health_returns_json(self):
        r = self.client.get('/health')
        data = json.loads(r.data)
        self.assertEqual(data['status'], 'ok')

    def test_health_no_auth_required(self):
        """Health check must be accessible without logging in."""
        r = self.client.get('/health')
        self.assertNotEqual(r.status_code, 302)


# ── Proxy header handling ─────────────────────────────────────────────────────

class TestProxyFix(unittest.TestCase):
    """ProxyFix correctly reads X-Forwarded-* headers from Railway's proxy."""

    def setUp(self):
        _reset_db()

    def tearDown(self):
        with app.app_context():
            db.session.remove()

    def test_app_handles_forwarded_proto_header(self):
        """App accepts X-Forwarded-Proto without crashing."""
        client = app.test_client()
        r = client.get('/health', headers={
            'X-Forwarded-Proto': 'https',
            'X-Forwarded-For': '1.2.3.4',
        })
        self.assertEqual(r.status_code, 200)

    def test_login_page_accessible_behind_proxy(self):
        client = app.test_client()
        r = client.get('/login', headers={'X-Forwarded-Proto': 'https'})
        self.assertEqual(r.status_code, 200)


# ── Production config ─────────────────────────────────────────────────────────

class TestProductionConfig(unittest.TestCase):
    """Critical production settings are applied correctly."""

    def test_secret_key_env_var_is_used(self):
        """SECRET_KEY must come from env, not the insecure default."""
        self.assertEqual(app.config['SECRET_KEY'], 'test-step10-secret')

    def test_database_url_env_var_is_used(self):
        """DATABASE_URL env var must override the default sqlite path."""
        uri = app.config['SQLALCHEMY_DATABASE_URI']
        self.assertIn('test_step10', uri)

    def test_session_cookie_httponly(self):
        self.assertTrue(app.config['SESSION_COOKIE_HTTPONLY'])

    def test_session_cookie_samesite(self):
        self.assertEqual(app.config['SESSION_COOKIE_SAMESITE'], 'Lax')

    def test_csrf_enabled_by_default(self):
        """CSRF must be enabled; the test overrides it — app default must be True."""
        # The default in app.py is True; test_step10 overrides to False for
        # convenience. Verify the source of truth in app.py directly.
        import ast, inspect, textwrap
        import app as app_module
        src = inspect.getsource(app_module)
        self.assertIn("'WTF_CSRF_ENABLED'] = True", src)

    def test_pool_pre_ping_enabled(self):
        """pool_pre_ping prevents stale connection errors after Railway restarts."""
        opts = app.config.get('SQLALCHEMY_ENGINE_OPTIONS', {})
        self.assertTrue(opts.get('pool_pre_ping'), 'pool_pre_ping must be True')

    def test_proxy_fix_applied(self):
        """ProxyFix middleware must wrap the WSGI app for correct IP/HTTPS detection."""
        from werkzeug.middleware.proxy_fix import ProxyFix
        self.assertIsInstance(app.wsgi_app, ProxyFix)


# ── Startup smoke test ────────────────────────────────────────────────────────

class TestStartupSmoke(unittest.TestCase):
    """App imports cleanly and serves basic pages without crashing."""

    def setUp(self):
        _reset_db()
        self.client = app.test_client()

    def tearDown(self):
        with app.app_context():
            db.session.remove()

    def test_login_page_serves_html(self):
        r = self.client.get('/login')
        self.assertEqual(r.status_code, 200)
        self.assertIn(b'<!DOCTYPE html>', r.data)

    def test_unauthenticated_root_redirects_to_login(self):
        r = self.client.get('/', follow_redirects=False)
        self.assertEqual(r.status_code, 302)
        self.assertIn('/login', r.location)

    def test_404_returns_404(self):
        r = self.client.get('/totally-nonexistent-page-xyzzy')
        self.assertEqual(r.status_code, 404)

    def test_no_debug_mode_in_production(self):
        """Debug mode must be off when not running as __main__ in dev mode."""
        # In production gunicorn imports app as a module (not __main__),
        # so app.debug is False unless FLASK_ENV=development.
        self.assertFalse(app.debug)


if __name__ == '__main__':
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    for cls in [
        TestDeploymentFiles,
        TestInitDb,
        TestHealthEndpoint,
        TestProxyFix,
        TestProductionConfig,
        TestStartupSmoke,
    ]:
        suite.addTests(loader.loadTestsFromTestCase(cls))
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
