"""Serve the built Vite single-page application in production.

The SPA is copied to ``FRONTEND_DIST_DIR`` in the production image. API,
Django admin, static and media prefixes keep their existing URL handlers;
only real files under the dist directory are served directly, with every
other non-API path falling back to ``index.html`` for client-side routing.
"""

from __future__ import annotations

from pathlib import Path

from django.conf import settings
from django.http import FileResponse, Http404
from django.views.decorators.http import require_safe


def _safe_target(root: Path, relative: str) -> Path:
    target = (root / relative).resolve()
    try:
        target.relative_to(root)
    except ValueError as exc:
        raise Http404 from exc
    return target


@require_safe
def frontend_view(request, path=""):
    """Serve a built asset, else the SPA shell, else 404."""
    root = Path(settings.FRONTEND_DIST_DIR).resolve()
    if not root.is_dir():
        raise Http404

    relative = str(path or "").lstrip("/")
    if not relative:
        relative = "index.html"
    target = _safe_target(root, relative)
    if target.is_dir():
        target = _safe_target(root, target.relative_to(root) / "index.html")

    if target.is_file():
        response = FileResponse(target.open("rb"), filename=target.name)
        if relative.startswith("assets/"):
            response["Cache-Control"] = "public, max-age=31536000, immutable"
        else:
            response["Cache-Control"] = "no-cache"
        return response

    # A missing file-like path must not silently return the SPA as HTML.
    if Path(relative).suffix:
        raise Http404

    index = root / "index.html"
    if not index.is_file():
        raise Http404
    response = FileResponse(index.open("rb"))
    response["Content-Type"] = "text/html; charset=utf-8"
    response["Cache-Control"] = "no-cache"
    return response
