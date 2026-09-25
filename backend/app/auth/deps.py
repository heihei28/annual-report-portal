from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from ..supabase_client import supabase_admin

bearer = HTTPBearer(auto_error=False)


class CurrentUser(BaseModel):
    id: str
    email: Optional[str] = None
    full_name: Optional[str] = None
    role: str
    department_id: Optional[int] = None
    status: str = "active"


def get_current_user(creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer)) -> CurrentUser:
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing bearer token")

    try:
        res = supabase_admin.auth.get_user(creds.credentials)
        user = res.user if res else None
    except Exception:
        user = None
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")

    rows = (
        supabase_admin.table("profiles")
        .select("id,email,full_name,role,department_id,status")
        .eq("id", user.id)
        .limit(1)
        .execute()
        .data
    )
    if not rows:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "No profile for this user")
    if rows[0]["status"] != "active":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Account is not active")
    return CurrentUser(**rows[0])


def require_roles(*roles: str):
    """Usage: Depends(require_roles('hod', 'admin'))"""

    def checker(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"Requires role: {', '.join(roles)}")
        return user

    return checker