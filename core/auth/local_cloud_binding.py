"""Conservative Cloud-to-local binding: never creates a browser session.

Only recognizes an already independently authenticated local account when its
stable UUID matches the independently validated Cloud principal. Any mismatch
requires reauthentication through the existing local login.
"""
import uuid
from core.auth.cloud_principal_binding import resolve_cloud_principal, CloudIdentityBindingError
from core.auth.service import get_user_by_id, principal_from_user


class LocalCloudBindingError(ValueError):
    pass


def check_existing_local_cloud_binding(db, local_session, access_token, *,
                                       token_secret, device_id,
                                       shared_identity_authority=False):
    # UUID equality is insufficient across independently provisioned databases.
    # Callers must have established that both accounts use the SAME users table.
    if shared_identity_authority is not True:
        raise LocalCloudBindingError("Shared identity authority not verified.")
    raw_id = local_session.get("user_id") if isinstance(local_session, dict) else None
    try:
        local_id = uuid.UUID(str(raw_id))
    except (TypeError, ValueError) as exc:
        raise LocalCloudBindingError("Independent local login required.") from exc
    try:
        cloud = resolve_cloud_principal(db, access_token,
                                        token_secret=token_secret, device_id=device_id)
    except CloudIdentityBindingError as exc:
        raise LocalCloudBindingError("Cloud identity verification failed.") from exc
    if cloud.user_id != local_id:
        raise LocalCloudBindingError("Local and Cloud account mismatch.")
    user = get_user_by_id(db, local_id)
    if user is None or not user.is_active:
        raise LocalCloudBindingError("Local account inactive or missing.")
    local = principal_from_user(user)
    if not local.is_active or local.user_id != cloud.user_id:
        raise LocalCloudBindingError("Local principal invalid.")
    # No session.clear(), session['user_id'], elevated roles or new cookies.
    return local
