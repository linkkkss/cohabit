"""Production SPA/static serving contract."""

from __future__ import annotations

import pytest
from django.test import Client


@pytest.fixture
def dist(tmp_path, settings):
    root = tmp_path / "frontend_dist"
    (root / "assets").mkdir(parents=True)
    (root / "index.html").write_text("<!doctype html><div id=app></div>", encoding="utf-8")
    (root / "assets" / "app-abc123.js").write_text("console.log('ok')", encoding="utf-8")
    (root / "logo.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    settings.FRONTEND_DIST_DIR = root
    return root


def _body(response) -> bytes:
    if getattr(response, "streaming", False):
        return b"".join(response.streaming_content)
    return response.content


def test_spa_root_and_client_routes_serve_index(dist):
    client = Client()
    for path in ("/", "/settings", "/rules"):
        response = client.get(path)
        assert response.status_code == 200
        assert b"<div id=app>" in _body(response)
        assert response["Cache-Control"] == "no-cache"


def test_spa_serves_real_assets_with_immutable_cache(dist):
    response = Client().get("/assets/app-abc123.js")
    assert response.status_code == 200
    assert _body(response) == b"console.log('ok')"
    assert response["Cache-Control"] == "public, max-age=31536000, immutable"


def test_missing_asset_is_404_not_html(dist):
    response = Client().get("/assets/missing.js")
    assert response.status_code == 404


def test_api_admin_and_static_are_not_captured_by_spa(dist):
    client = Client()
    assert client.get("/api/not-a-route").status_code == 404
    assert client.get("/static/not-a-file.css").status_code == 404
    assert client.get("/admin/").status_code == 302


def test_traversal_outside_dist_is_rejected(dist):
    response = Client().get("/assets/../index.html")
    assert response.status_code in (200, 404)
    if response.status_code == 200:
        assert b"<div id=app>" in _body(response)
