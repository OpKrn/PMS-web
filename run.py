"""Start CampusProcure: creates the database on first run, then serves it."""
import os
import sys
import threading
import webbrowser

from campusprocure import create_app

app = create_app()


def _open_browser(url):
    try:
        webbrowser.open(url)
    except Exception:
        pass


def main():
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "5000"))
    url = "http://%s:%d" % (host, port)

    print("CampusProcure v%s" % app.config.get("APP_VERSION", "1.0.0"))
    print("  database : %s" % app.config["SQLALCHEMY_DATABASE_URI"])
    print("  listening: %s" % url)
    print("  sign in  : requester@campus.test / officer@campus.test / approver@campus.test")
    print("  password : campus123")
    print("Press Ctrl+C to stop.")

    if os.environ.get("NO_BROWSER") != "1":
        threading.Timer(1.5, _open_browser, args=[url]).start()

    try:
        from waitress import serve
        serve(app, host=host, port=port, threads=8)
    except ImportError:
        app.run(host=host, port=port, debug=False, use_reloader=False)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped.")
        sys.exit(0)
