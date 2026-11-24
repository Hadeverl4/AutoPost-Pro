"""Browser consent page, source-only staging implementation."""
import html
import secrets
from urllib.parse import parse_qs
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from core.db.session import get_db
from core.auth.cloud_oauth_issue import validate_native_request
from core.auth.cloud_oauth_router import AuthorizeBody, authorize

router = APIRouter(prefix="/oauth", tags=["oauth-consent"])
_KEYS = ("client_id", "redirect_uri", "code_challenge", "state")


@router.get("/authorize")
def browser_authorize(request: Request):
    q = request.query_params
    if q.get("response_type") != "code" or q.get("code_challenge_method") != "S256":
        raise HTTPException(400, "Unsupported authorization request.")
    fields = {key: q.get(key, "") for key in _KEYS}
    try:
        validate_native_request(fields["client_id"], fields["redirect_uri"], fields["code_challenge"], fields["state"])
    except ValueError as exc:
        raise HTTPException(400, "Invalid authorization request.") from exc
    nonce = secrets.token_urlsafe(32)
    request.session["oauth_pending"] = {"nonce": nonce, "fields": fields}
    hidden = "".join('<input type="hidden" name="%s" value="%s">' % (html.escape(k), html.escape(v, quote=True)) for k, v in fields.items())
    page = ('<!doctype html><html><head><meta charset="utf-8"><title>AutoPost Pro</title></head>'
            '<body><h1>Authorize AutoPost Pro Native</h1><p>Approve only if you started this login.</p>'
            '<form method="post" action="/oauth/authorize/confirm">' + hidden +
            '<input type="hidden" name="nonce" value="' + html.escape(nonce, quote=True) + '">' +
            '<button type="submit">Authorize</button></form></body></html>')
    return HTMLResponse(page, headers={"Cache-Control": "no-store", "Content-Security-Policy": "default-src 'none'; form-action 'self'; base-uri 'none'"})


@router.post("/authorize/confirm")
async def confirm(request: Request, db: Session = Depends(get_db)):
    if request.headers.get("content-type", "").split(";")[0].strip() != "application/x-www-form-urlencoded":
        raise HTTPException(415, "Form encoding required.")
    raw = await request.body()
    if len(raw) > 4096:
        raise HTTPException(413, "Form too large.")
    values = parse_qs(raw.decode("utf-8"), keep_blank_values=True, strict_parsing=True)
    pending = request.session.pop("oauth_pending", None)
    if not pending or set(values) != set(_KEYS + ("nonce",)):
        raise HTTPException(403, "Authorization confirmation expired.")
    if any(len(value) != 1 for value in values.values()):
        raise HTTPException(403, "Invalid authorization confirmation.")
    if not secrets.compare_digest(values["nonce"][0], pending["nonce"]):
        raise HTTPException(403, "Invalid authorization confirmation.")
    if any(values[key][0] != pending["fields"][key] for key in _KEYS):
        raise HTTPException(403, "Authorization request changed.")
    payload = AuthorizeBody(**pending["fields"], code_challenge_method="S256")
    return authorize(request, payload, db)
