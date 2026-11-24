"""Fail-closed JSON transport for Native Cloud credentials."""
import json
import urllib.request
from core.auth.native_cloud_client import CloudLoginError


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise CloudLoginError("Cloud credential endpoint redirect rejected.")


def post_token_json(url, payload, *, headers=None, timeout=10):
    if not url.startswith("https://"):
        raise CloudLoginError("HTTPS required.")
    request = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"), method="POST",
        headers=dict({"Content-Type": "application/json"}, **(headers or {})))
    opener = urllib.request.build_opener(NoRedirect())
    with opener.open(request, timeout=timeout) as response:
        if response.status != 200:
            raise CloudLoginError("Cloud credential request failed.")
        raw = response.read(16385)
    if len(raw) > 16384:
        raise CloudLoginError("Oversized Cloud credential response.")
    try:
        result = json.loads(raw)
    except (ValueError, UnicodeDecodeError) as exc:
        raise CloudLoginError("Invalid Cloud JSON response.") from exc
    if not isinstance(result, dict):
        raise CloudLoginError("Invalid Cloud token response.")
    return result


def get_session_json(url, access_token, *, timeout=10):
    """Query Cloud session without allowing credential-bearing redirects."""
    if not url.startswith("https://") or not access_token:
        raise CloudLoginError("Verified HTTPS bearer session required.")
    request = urllib.request.Request(url, method="GET",
                                     headers={"Authorization": "Bearer " + access_token})
    opener = urllib.request.build_opener(NoRedirect())
    with opener.open(request, timeout=timeout) as response:
        if response.status != 200:
            raise CloudLoginError("Cloud session verification failed.")
        raw = response.read(4097)
    if len(raw) > 4096:
        raise CloudLoginError("Oversized Cloud session response.")
    try:
        data = json.loads(raw)
    except (UnicodeDecodeError, ValueError) as exc:
        raise CloudLoginError("Invalid Cloud session response.") from exc
    if not isinstance(data, dict):
        raise CloudLoginError("Invalid Cloud session response.")
    return data
