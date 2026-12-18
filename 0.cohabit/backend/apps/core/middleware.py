"""Narrow middleware for platform health probes.

Poteto's internal health checker connects to the container over the private
network and sends the container IP as ``Host``.  The public production
settings intentionally keep ALLOWED_HOSTS limited to the published domains.
For the public, read-only health endpoint only, normalise that probe host to
one of the configured allowed hosts so Django's host validation accepts it.
No other path is affected.
"""

from __future__ import annotations

from django.conf import settings


class HealthHostMiddleware:
    """Allow an internal platform probe to reach only ``/api/health``."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path in ("/api/health", "/api/health/"):
            allowed = [host for host in settings.ALLOWED_HOSTS if host and host != "*"]
            if allowed:
                request.META["HTTP_HOST"] = allowed[0].lstrip(".")
            else:
                request.META["HTTP_HOST"] = "localhost"
        return self.get_response(request)
