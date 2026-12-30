import logging

from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.backends import ModelBackend
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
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


def _body(request):
    """The JSON object sent, or an empty one for a list, a number or null."""
    return request.data if isinstance(request.data, dict) else {}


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
    data = _body(request)
    username = str(data.get("username", ""))
    if locked(username):
        return Response({"detail": TOO_MANY}, status=429)
    user = authenticate(request._request, username=username, password=str(data.get("password", "")))
    if user is None:
        return Response({"detail": "Usuário ou senha incorretos."}, status=400)
    login(request._request, user)
    return Response({"username": user.get_username()})


@api_view(["POST"])
def logout_view(request):
    logout(request._request)
    return Response(status=204)


def access_link(request, user):
    """A one-time link for `user` to set their own password (docs/plan-login.md 3.2).

    Django's reset token: it dies when the password changes, at the next sign-in, or after
    PASSWORD_RESET_TIMEOUT. It sits after the "#", so no server log or Referer ever holds it.
    """
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    return request.build_absolute_uri(f"/#/acesso/{uid}/{token}")


def _link_user(uid, token):
    User = get_user_model()
    try:
        user = User.objects.get(pk=urlsafe_base64_decode(str(uid)).decode(), is_active=True)
    except (ValueError, TypeError, OverflowError, User.DoesNotExist):
        return None
    return user if default_token_generator.check_token(user, str(token)) else None


@api_view(["POST"])
@permission_classes([AllowAny])
def access_view(request):
    """Body {uid, token}: whose link it is. With "password" too: sets it and signs in.

    POST, so the token travels in the body and stays out of the access logs.
    """
    SessionAuthentication().enforce_csrf(request)
    data = _body(request)
    user = _link_user(data.get("uid", ""), data.get("token", ""))
    if user is None:
        return Response({"detail": "Este link não vale mais. Peça um novo ao Diogo."}, status=400)
    if "password" not in data:
        return Response({"username": user.get_username()})
    password = str(data["password"])
    try:
        validate_password(password, user)
    except ValidationError as error:
        return Response({"detail": " ".join(error.messages)}, status=400)
    user.set_password(password)
    user.save(update_fields=["password"])
    cache.delete(_failures_key(user.get_username()))
    login(request._request, user)
    return Response({"username": user.get_username()})
