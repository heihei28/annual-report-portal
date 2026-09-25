from fastapi import HTTPException

from ..auth.deps import CurrentUser
from ..supabase_client import supabase_admin as sb


def assert_can_view_student(user: CurrentUser, student: dict):
    if user.role == "admin":
        return
    if user.role == "student" and user.id == student["id"]:
        return
    if user.role in ("faculty", "hod") and user.department_id == student["department_id"]:
        return
    if user.role == "parent":
        link = (sb.table("parent_student_link").select("student_id")
                .eq("parent_id", user.id).eq("student_id", student["id"])
                .limit(1).execute().data)
        if link:
            return
    raise HTTPException(403, "You are not allowed to view this student")