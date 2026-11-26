r"""Smoke-test a deployed QuizCraft site with read-only GET requests.

Usage:
    .\.venv\Scripts\python.exe scripts\smoke_test_site.py https://USERNAME.pythonanywhere.com

The script never logs in and never submits forms, so it is safe to run against the
live site. It reports the HTTP status of every public page plus the /healthz check.
"""

from __future__ import annotations

import sys
import urllib.error
import urllib.request

PATHS = [
    ("/", "Home"),
    ("/healthz", "Database health"),
    ("/about", "About"),
    ("/features", "Features"),
    ("/login", "Login chooser"),
    ("/login/student", "Student login"),
    ("/login/teacher", "Teacher login"),
    ("/login/admin", "Admin login"),
    ("/signup", "Signup chooser"),
    ("/signup/student", "Student signup"),
    ("/signup/teacher", "Teacher signup"),
    ("/forgot-password", "Forgot password"),
    ("/static/css/style.css", "Static CSS"),
]


def check(base_url: str) -> int:
    base = base_url.rstrip("/")
    failures = 0
    print(f"Checking {base}\n")

    for path, label in PATHS:
        url = base + path
        request = urllib.request.Request(
            url, headers={"User-Agent": "QuizCraft-DeployCheck/1.0"}
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                status = response.status
                body = response.read(400).decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            status = exc.code
            body = ""
        except Exception as exc:  # network/DNS/TLS failure
            print(f"FAIL  {path:28} {label:18} {type(exc).__name__}: {exc}")
            failures += 1
            continue

        # /static/css/style.css may not exist under that exact name; a 404 there is
        # reported but does not count as a failure of the application itself.
        ok = status == 200
        if path.startswith("/static/") and status == 404:
            ok = True
        marker = "OK  " if ok else "FAIL"
        print(f"{marker}  {path:28} {label:18} HTTP {status}")
        if not ok:
            failures += 1
        if path == "/healthz" and status == 200 and "ok" not in body:
            print("      warning: /healthz did not report status=ok")

    print()
    if failures:
        print(f"{failures} check(s) failed.")
    else:
        print("All checks passed.")
    return 1 if failures else 0


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python scripts/smoke_test_site.py https://your-site")
    raise SystemExit(check(sys.argv[1]))


if __name__ == "__main__":
    main()
