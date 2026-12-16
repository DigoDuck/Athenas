import logging

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.backends import ModelBackend
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

logger = logging.getLogger(__name__)

MAX_FAILURES = 5
LOCK_SECONDS = 15 * 60
TOO_MANY = "Muitas tentativas. Tente de novo em 15 minutos."


def _failures_key(username):
    return f"login-failures:{username.lower()}"


def locked(username):
    return cache.get(_failures_key(username), 0) >= MAX_FAILURES


class ThrottledBackend(ModelBackend):
    """Django's backend, refusing a username after 5 wrong passwords for 15 minutes.

    In the backend, so the app's login and /admin/ share one counter (docs/plan-login.md 3.5).
    Keyed by username: behind the host and nginx every request comes from the same address.
    shortcut: the default cache lives in each gunicorn worker (2), so the real limit is twice as
    high and a restart clears it; a shared cache only if the logs show an attack.
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is None:
            return None
        if locked(username):
            raise PermissionDenied  # authenticate() stops and sends user_login_failed
        user = super().authenticate(request, username, password, **kwargs)
        key = _failures_key(username)
        if user is not None:
            cache.delete(key)
            return user
        cache.add(key, 0, LOCK_SECONDS)
        failures = cache.incr(key)
        if failures >= MAX_FAILURES:
            cache.set(key, failures, LOCK_SECONDS)  # the lock runs 15 minutes from the last try
        logger.warning("Failed sign-in for %r (%d in a row)", username, failures)
        return None


@ensure_csrf_cookie
@api_view(["GET"])
@permission_classes([AllowAny])
def me(request):
    """Who is signed in. Also sets the CSRF cookie the screens send back on every write."""
    if not request.user.is_authenticated:
        return Response({"detail": "Entre para continuar."}, status=403)
    return Response({"username": request.user.get_username()})


@api_view(["POST"])
@permission_classes([AllowAny])
def login_view(request):
    # DRF only checks CSRF for a signed-in session; a login form needs it too (login CSRF).
    SessionAuthentication().enforce_csrf(request)
    username = str(request.data.get("username", ""))
    if locked(username):
        return Response({"detail": TOO_MANY}, status=429)
    user = authenticate(
        request._request, username=username, password=str(request.data.get("password", ""))
    )
    if user is None:
        return Response({"detail": "Usuário ou senha incorretos."}, status=400)
    login(request._request, user)
    return Response({"username": user.get_username()})


@api_view(["POST"])
def logout_view(request):
    logout(request._request)
    return Response(status=204)
