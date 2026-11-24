"""Server-side Cloud identity -> local principal check, no session minting.

Never trusts UI-supplied roles or bearer-derived user IDs without signature,
database session validation and active user lookup. Does not modify RBAC.
"""
from core.auth.cloud_access_tokens import verify_access_token, InvalidAccessToken
from core.auth.service import get_user_by_id, principal_from_user


class CloudIdentityBindingError(ValueError):
    pass


def resolve_cloud_principal(db, access_token, *, token_secret, device_id):
    if not isinstance(access_token, str) or not access_token:
        raise CloudIdentityBindingError("Cloud bearer required.")
    if not isinstance(device_id, str) or not device_id:
        raise CloudIdentityBindingError("Expected device required.")
    try:
        cloud_session = verify_access_token(db, access_token, secret=token_secret)
    except InvalidAccessToken as exc:
        raise CloudIdentityBindingError("Invalid Cloud session.") from exc
    if cloud_session.device_id != device_id:
        raise CloudIdentityBindingError("Device mismatch.")
    user = get_user_by_id(db, cloud_session.user_id)
    if user is None or not user.is_active or user.id != cloud_session.user_id:
        raise CloudIdentityBindingError("Unknown or inactive Cloud user.")
    principal = principal_from_user(user)
    if not principal.is_active:
        raise CloudIdentityBindingError("Inactive principal.")
    return principal
