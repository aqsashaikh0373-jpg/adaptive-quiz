import re

from flask import Flask

import csrf


def make_app(monkeypatch):
    monkeypatch.delenv("CSRF_DISABLED", raising=False)
    app = Flask(__name__)
    app.config["SECRET_KEY"] = "t"
    csrf.init_csrf(app)

    @app.route("/form")
    def form():
        return '<html><form method="post" action="/submit"></form></html>'

    @app.route("/submit", methods=["POST"])
    def submit():
        return "ok"

    return app


def test_post_without_token_rejected(monkeypatch):
    client = make_app(monkeypatch).test_client()
    assert client.post("/submit").status_code == 400


def test_token_injected_and_accepted(monkeypatch):
    client = make_app(monkeypatch).test_client()
    html = client.get("/form").get_data(as_text=True)
    token = re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)
    assert client.post("/submit", data={"csrf_token": token}).status_code == 200
    assert client.post("/submit", headers={"X-CSRF-Token": token}).status_code == 200
    assert client.post("/submit", data={"csrf_token": "wrong"}).status_code == 400
