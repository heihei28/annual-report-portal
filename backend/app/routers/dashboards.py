from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from ..auth.deps import CurrentUser, get_current_user, require_roles
from ..services.dashboard_data import (department_dashboard, faculty_dashboard,
                                       get_dept_data, institute_dashboard, student_dashboard)
from ..services.notify import people_names
from ..supabase_client import supabase_admin as sb

router = APIRouter(prefix="/api/dashboard", tags=["dashboards"])


@router.get("/department")
def department_view(dept: Optional[str] = None,
                    year: Optional[int] = Query(None, ge=1, le=4),
                    user: CurrentUser = Depends(require_roles("hod", "admin"))):
    if user.role == "hod":
        row = sb.table("departments").select("id,code,name").eq("id", user.department_id).limit(1).execute().data
        if dept and row and dept.upper() != row[0]["code"]:
            raise HTTPException(403, "You can only view your own department")
    else:
        if not dept:
            raise HTTPException(400, "dept is required")
        row = sb.table("departments").select("id,code,name").eq("code", dept.upper()).limit(1).execute().data
    if not row:
        raise HTTPException(404, "Department not found")
    return department_dashboard(row[0], year)


@router.get("/institute")
def institute_view(user: CurrentUser = Depends(require_roles("admin"))):
    depts = sb.table("departments").select("id,code,name").order("id").execute().data
    for d in depts:  # sequential: the shared Supabase client isn't safe for concurrent HTTP/2 calls
        get_dept_data(d["id"])
    return institute_dashboard(depts)


@router.get("/faculty")
def faculty_view(user: CurrentUser = Depends(require_roles("faculty"))):
    return faculty_dashboard(user.id, user.department_id)


@router.get("/children")
def children(user: CurrentUser = Depends(require_roles("parent"))):
    links = sb.table("parent_student_link").select("student_id").eq("parent_id", user.id).execute().data
    ids = [l["student_id"] for l in links]
    if not ids:
        return []
    sts = sb.table("students").select("id,roll_no").in_("id", ids).execute().data
    nm = people_names(ids)
    return [{"id": s["id"], "roll_no": s["roll_no"], "name": nm.get(s["id"])} for s in sts]


@router.get("/student")
def student_view(student_id: Optional[UUID] = None,
                 user: CurrentUser = Depends(get_current_user)):
    if student_id:
        sid = str(student_id)
    elif user.role == "student":
        sid = user.id
    elif user.role == "parent":
        links = (sb.table("parent_student_link").select("student_id")
                 .eq("parent_id", user.id).limit(1).execute().data)
        if not links:
            raise HTTPException(404, "No child is linked to this account")
        sid = links[0]["student_id"]
    else:
        raise HTTPException(400, "student_id is required")
    return student_dashboard(user, sid)