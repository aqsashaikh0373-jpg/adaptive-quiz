"""Small CSRF layer so existing templates keep working.

- Every POST/PUT/PATCH/DELETE needs a matching token (form field `csrf_token` or header `X-CSRF-Token`).
- The token is auto-inserted into every <form method="post"> in rendered HTML.
- Templates/JS can also call {{ csrf_token() }}.
Disable for tests with CSRF_DISABLED=1.
"""
from __future__ import annotations

import hmac
import os
import re
import secrets

from flask import abort, request, session

_FORM_RE = re.compile(r"(<form\b[^>]*\bmethod\s*=\s*[\"']?post[\"']?[^>]*>)", re.IGNORECASE)


def get_token() -> str:
    token = session.get("_csrf")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf"] = token
    return token


def init_csrf(app) -> None:
    app.jinja_env.globals["csrf_token"] = get_token
    if os.getenv("CSRF_DISABLED") == "1":
        return

    @app.before_request
    def _check_csrf():
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token", "")
            expected = session.get("_csrf", "")
            if not expected or not hmac.compare_digest(str(sent), str(expected)):
                abort(400, "Invalid or missing CSRF token.")

    @app.after_request
    def _inject_token(response):
        if response.mimetype != "text/html" or response.direct_passthrough:
            return response
        html = response.get_data(as_text=True)
        if "<form" not in html.lower() or 'name="csrf_token"' in html:
            return response
        field = f'<input type="hidden" name="csrf_token" value="{get_token()}">'
        response.set_data(_FORM_RE.sub(lambda m: m.group(1) + field, html))
        return response
