CampusProcure — Web Deployment Guide
====================================
College Procurement Management System, version 1.0.0

This folder is the hosted build of the application. It is the same Flask app
you already have, with the pieces a server needs: a WSGI entry point, gunicorn,
a Postgres driver, a health probe, proxy handling, and configuration read only
from environment variables.

The repository also includes a **static GitHub Pages preview** in `docs/`.
GitHub Pages cannot run this Flask application: the preview uses sample data,
does not provide sign-in, and does not save or process requisitions. Push to
`main` to update the preview. To enable it, open the repository's Settings >
Pages and choose **Deploy from a branch**, branch `main`, folder `/docs`.
The site URL is `https://opkrn.github.io/PMS-web/`. For the full application,
use the Render blueprint below.

Copy the contents of this folder into the root of your GitHub repository,
commit, and push. Then pick one of the four hosting routes below.

    CampusProcure-Web/
      wsgi.py                 gunicorn entry point
      Procfile                start command for Render, Railway, Heroku, Fly
      render.yaml             one-click blueprint: web service + Postgres
      Dockerfile              container image, non-root, with a health check
      docs/                   static GitHub Pages preview (sample data only)
      requirements.txt        production dependencies
      .env.example            every setting, with notes
      .gitignore  .dockerignore  .python-version
      run.py                  local development server (waitress)
      campusprocure/          the application
      tests/                  26 tests, one per functional requirement


------------------------------------------------------------------------
WHAT CHANGED FOR HOSTING
------------------------------------------------------------------------
1.  wsgi.py exposes `app` so gunicorn can load it: `gunicorn wsgi:app`.
2.  ProxyFix is enabled when RENDER is set, or when BEHIND_PROXY=1, so
    redirects and cookies use your public https address rather than the
    internal one.
3.  The session cookie is marked Secure automatically on a hosted platform
    (override with COOKIE_SECURE=0 if you serve plain http on a LAN).
4.  /healthz answers {"status": "ok"} and checks the database, so the
    platform can tell a live instance from a hung one.
5.  Schema creation retries for up to 20 seconds, because a managed Postgres
    often accepts connections a moment after the web service starts.
6.  Seeding is now safe with several workers. Every gunicorn worker runs the
    seed on boot; before this fix the second worker crashed on a unique
    constraint when two of them inserted the same demonstration account.
7.  DEMO_PASSWORD is read from the environment, so the public site does not
    have to run on the password printed in the report.
8.  SEED_SAMPLE=1 also creates six sample requisitions, for a demo site.


------------------------------------------------------------------------
ROUTE 1 — RENDER (recommended, free, about 10 minutes)
------------------------------------------------------------------------
Render runs Python and Postgres together on its free plan and deploys from
GitHub automatically on every push.

A. With the blueprint (fastest)
   1. Push this folder to GitHub.
   2. render.com > New + > Blueprint.
   3. Choose your repository. Render reads render.yaml and shows a web
      service plus a database called campusprocure-db.
   4. It asks for DEMO_PASSWORD — type a password of your own.
   5. Apply. The first build takes 3-5 minutes.
   6. Your site is at https://campusprocure.onrender.com (or the name you
      chose). Sign in with requester@campus.test and the password you set.

B. By hand, if you prefer the dashboard
   1. New + > PostgreSQL, free plan, copy the Internal Database URL.
   2. New + > Web Service, connect the repository.
        Runtime        Python 3
        Build command  pip install -r requirements.txt
        Start command  gunicorn wsgi:app --bind 0.0.0.0:$PORT --workers 3 --threads 4 --timeout 60
        Health check   /healthz
   3. Environment variables:
        SECRET_KEY      (Render can generate it)
        DATABASE_URL    the Internal Database URL from step 1
        DEMO_PASSWORD   your own password
        COOKIE_SECURE   1
        PYTHON_VERSION  3.12.6
   4. Deploy.

Render's free web service sleeps after 15 minutes idle and takes about 30
seconds to wake. That is normal, not a bug. The free Postgres instance is
also time-limited on the free plan — check the current terms before you rely
on it for a submission.


------------------------------------------------------------------------
ROUTE 2 — RAILWAY
------------------------------------------------------------------------
1. Push this folder to GitHub.
2. railway.app > New Project > Deploy from GitHub repo.
3. Add a database: New > Database > PostgreSQL. Railway injects DATABASE_URL
   into the service automatically.
4. Variables: SECRET_KEY (any 64-character hex), DEMO_PASSWORD, COOKIE_SECURE=1.
5. Railway reads the Procfile for the start command. No other setting needed.


------------------------------------------------------------------------
ROUTE 3 — DOCKER, ON ANY VPS OR FLY.IO
------------------------------------------------------------------------
    docker build -t campusprocure .
    docker run -d --name campusprocure -p 8000:8000 \
      -e SECRET_KEY=$(python -c "import secrets;print(secrets.token_hex(32))") \
      -e DEMO_PASSWORD=choose-something-else \
      -e COOKIE_SECURE=0 \
      campusprocure

Then open http://your-server:8000. Put nginx or Caddy in front for TLS and
set COOKIE_SECURE=1 once the site is on https.

On Fly.io: `fly launch` reads the Dockerfile, `fly postgres create`, then
`fly secrets set SECRET_KEY=... DEMO_PASSWORD=...`.


------------------------------------------------------------------------
ROUTE 4 — PYTHONANYWHERE (no Docker, free tier)
------------------------------------------------------------------------
1. Upload the folder, then in a Bash console:
       mkvirtualenv --python=/usr/bin/python3.10 campusprocure
       pip install -r requirements.txt
2. Web tab > Add a new web app > Manual configuration > Python 3.10.
3. Set the WSGI file to:

       import sys
       path = "/home/YOURUSERNAME/CampusProcure-Web"
       if path not in sys.path:
           sys.path.insert(0, path)
       from campusprocure import create_app
       application = create_app()

4. Map the static files: URL /static/ -> /home/YOURUSERNAME/CampusProcure-Web/campusprocure/static/
5. Reload the web app.

PythonAnywhere's free tier has no Postgres, so this route runs on SQLite in
the instance folder, which persists there.


------------------------------------------------------------------------
ENVIRONMENT VARIABLES
------------------------------------------------------------------------
  SECRET_KEY      Signs the session cookie. Required on a host: without it a
                  new key is generated at every restart and everyone is
                  signed out. Generate with:
                  python -c "import secrets; print(secrets.token_hex(32))"

  DATABASE_URL    postgresql://user:pass@host:5432/dbname
                  Leave empty to use SQLite in instance/campus.db.
                  A postgres:// prefix is rewritten to postgresql:// for you.

  DEMO_PASSWORD   Password given to the three demonstration accounts on the
                  first start only. Changing it later does not reset them.

  SEED_DEMO       1 (default) creates the three departments, three accounts
                  and three vendors when the database is empty.

  SEED_SAMPLE     1 also creates six sample requisitions in different states.

  COOKIE_SECURE   1 marks the session cookie https-only. Defaults to 1 on a
                  recognised platform, 0 elsewhere.

  BEHIND_PROXY    1 trusts one X-Forwarded-* hop. Defaults to 1 on Render.

  PORT            Set by the platform. Do not set it yourself on a PaaS.


------------------------------------------------------------------------
BEFORE YOU MAKE IT PUBLIC
------------------------------------------------------------------------
  [ ] SECRET_KEY set to a random value, not the generated default.
  [ ] DEMO_PASSWORD changed from campus123.
  [ ] DATABASE_URL points at Postgres, not SQLite, if the platform has an
      ephemeral disk — otherwise every deploy wipes the data.
  [ ] COOKIE_SECURE=1 once the site is on https.
  [ ] You are content for the demonstration accounts to be visible: anyone
      who reads the report knows requester@campus.test exists.

  Known gap, unchanged from the report: the forms carry no CSRF token. For a
  marked demonstration site that is acceptable; before any real use, add
  Flask-WTF and enable CSRFProtect.


------------------------------------------------------------------------
TROUBLESHOOTING
------------------------------------------------------------------------
  "ModuleNotFoundError: No module named 'flask'"
      The build command did not install the requirements, or the start
      command ran in the wrong directory. Build: pip install -r requirements.txt

  "Application failed to respond" / 502
      Check the start command binds 0.0.0.0 and $PORT, not 127.0.0.1:5000.

  "could not create the schema: could not connect"
      DATABASE_URL is wrong or the database is still starting. The app
      retries for 20 seconds; check the URL scheme is postgresql://.

  Signed out on every visit
      SECRET_KEY is missing, so a new key is made at each restart.

  The data disappears after a deploy
      You are on SQLite with an ephemeral disk. Attach Postgres.

  Health check failing
      GET /healthz returns 503 when the database is unreachable; the web
      service itself is fine. Fix DATABASE_URL first.


------------------------------------------------------------------------
RUNNING IT LOCALLY FIRST
------------------------------------------------------------------------
    python -m venv .venv
    source .venv/bin/activate          (Windows: .venv\Scripts\activate)
    pip install -r requirements.txt
    python run.py                      -> http://127.0.0.1:5000

    python -m pytest tests -q          26 tests

To run it exactly as the host will:

    SECRET_KEY=dev COOKIE_SECURE=0 gunicorn wsgi:app --bind 0.0.0.0:8000
