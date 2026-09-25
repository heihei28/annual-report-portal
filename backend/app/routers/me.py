from fastapi import APIRouter, Depends

from ..auth.deps import CurrentUser, get_current_user, require_roles

router = APIRouter(prefix="/api", tags=["me"])


@router.get("/me")
def me(user: CurrentUser = Depends(get_current_user)):
    return user


# Temporary route to prove role guards work. We'll remove it later.
@router.get("/hod-only")
def hod_only(user: CurrentUser = Depends(require_roles("hod", "admin"))):
    return {"ok": True, "message": f"Welcome {user.role}, you may see this."}