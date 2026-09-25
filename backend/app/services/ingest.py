import csv
import io
import math
from datetime import date, datetime

from fastapi import HTTPException
from openpyxl import load_workbook

from ..auth.deps import CurrentUser
from ..supabase_client import supabase_admin as sb
from .analytics import fetch_all
from .notify import people_names

MAX_BYTES = 2 * 1024 * 1024
MAX_ROWS = 5000

ALIASES = {
    "roll_no": {"roll_no", "rollno", "roll", "roll_number", "reg_no", "register_no"},
    "score": {"score", "marks", "mark", "obtained", "marks_obtained"},
    "date": {"date", "day"},
    "status": {"status", "attendance"},
}
STATUS_MAP = {
    "present": "present", "p": "present",
    "absent": "absent", "a": "absent",
    "od": "od", "o": "od", "on duty": "od", "on_duty": "od",
}


# ---------- access ----------
def load_offering_for_edit(user: CurrentUser, offering_id: int) -> dict:
    """The backend bypasses RLS, so the write rule is repeated here:
    admin any class, HoD own department, faculty only classes they teach."""
    rows = (sb.table("course_offerings")
            .select("id,faculty_id,courses!inner(code,name,department_id)")
            .eq("id", offering_id).limit(1).execute().data)
    if not rows:
        raise HTTPException(404, "Class not found")
    o = rows[0]
    dept = o["courses"]["department_id"]
    ok = (user.role == "admin"
          or (user.role == "faculty" and o["faculty_id"] == user.id)
          or (user.role == "hod" and user.department_id == dept))
    if not ok:
        raise HTTPException(403, "You can only enter data for classes you teach")
    return {"id": o["id"], "dept_id": dept, "code": o["courses"]["code"], "name": o["courses"]["name"]}


def roster(offering_id: int):
    enr = fetch_all(lambda: sb.table("enrollments").select("student_id")
                    .eq("offering_id", offering_id).order("student_id"))
    ids = [e["student_id"] for e in enr]
    sts = []
    for i in range(0, len(ids), 50):
        sts += sb.table("students").select("id,roll_no").in_("id", ids[i:i + 50]).execute().data
    names = people_names(ids)
    out = [{"student_id": s["id"], "roll_no": s["roll_no"], "full_name": names.get(s["id"])} for s in sts]
    return sorted(out, key=lambda r: r["roll_no"])


# ---------- file parsing ----------
def canon(h) -> str:
    h = str(h or "").strip().lower().replace(" ", "_").replace("-", "_")
    for key, names in ALIASES.items():
        if h in names:
            return key
    return h


def parse_upload(filename, raw: bytes):
    """Returns (header, [(row_number, {column: value})]). Values are only ever parsed
    as numbers, dates or matched against known roll numbers, never stored as free text."""
    if len(raw) > MAX_BYTES:
        raise HTTPException(413, "File is larger than 2 MB")
    name = (filename or "").lower()
    if name.endswith(".csv"):
        table = list(csv.reader(io.StringIO(raw.decode("utf-8-sig", errors="replace"))))
    elif name.endswith(".xlsx"):
        try:
            wb = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
            table = [list(r) for r in wb.worksheets[0].iter_rows(values_only=True)]
            wb.close()
        except Exception:
            raise HTTPException(400, "Could not read this Excel file")
    else:
        raise HTTPException(400, "Only .csv and .xlsx files are supported")

    if not table:
        raise HTTPException(400, "The file is empty")
    header = [canon(h) for h in table[0]]
    out = []
    for i, r in enumerate(table[1:], start=2):
        if all(c is None or str(c).strip() == "" for c in r):
            continue
        out.append((i, {header[j]: r[j] for j in range(min(len(header), len(r)))}))
    if len(out) > MAX_ROWS:
        raise HTTPException(400, f"Too many rows (max {MAX_ROWS})")
    if not out:
        raise HTTPException(400, "No data rows found under the header")
    return header, out


def require_columns(header, needed):
    missing = [c for c in needed if c not in header]
    if missing:
        found = ", ".join(h for h in header if h) or "none"
        raise HTTPException(400, f"Missing column(s): {', '.join(missing)}. Columns found: {found}")


# ---------- value parsing ----------
def parse_number(v):
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        x = float(v)
    else:
        s = str(v).strip()
        if not s:
            return None
        try:
            x = float(s)
        except ValueError:
            return None
    return x if math.isfinite(x) else None


def parse_date(v):
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = str(v or "").strip()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


def _err(row, roll, msg):
    return {"row": row, "roll_no": roll, "message": msg}


# ---------- validation ----------
def validate_marks(rows, lookup, max_marks):
    valid, errors, seen = [], [], set()
    for n, r in rows:
        roll = str(r.get("roll_no") or "").strip()
        if not roll:
            errors.append(_err(n, None, "Missing roll_no"))
            continue
        key = roll.upper()
        stu = lookup.get(key)
        if not stu:
            errors.append(_err(n, roll, "Not enrolled in this class"))
            continue
        if key in seen:
            errors.append(_err(n, roll, "Duplicate roll_no in the file"))
            continue
        seen.add(key)
        score = parse_number(r.get("score"))
        if score is None:
            errors.append(_err(n, roll, "Score is missing or not a number"))
            continue
        if score < 0 or score > max_marks:
            errors.append(_err(n, roll, f"Score {score:g} is outside 0 to {max_marks:g}"))
            continue
        valid.append({"row": n, "roll_no": stu["roll_no"], "name": stu["full_name"],
                      "student_id": stu["student_id"], "score": round(score, 2)})
    return valid, errors


def validate_attendance(rows, lookup, today):
    valid, errors, seen = [], [], set()
    for n, r in rows:
        roll = str(r.get("roll_no") or "").strip()
        if not roll:
            errors.append(_err(n, None, "Missing roll_no"))
            continue
        stu = lookup.get(roll.upper())
        if not stu:
            errors.append(_err(n, roll, "Not enrolled in this class"))
            continue
        d = parse_date(r.get("date"))
        if d is None:
            errors.append(_err(n, roll, "Date must look like 2026-09-14 or 14-09-2026"))
            continue
        if d > today:
            errors.append(_err(n, roll, "Date is in the future"))
            continue
        status = STATUS_MAP.get(str(r.get("status") or "").strip().lower())
        if status is None:
            errors.append(_err(n, roll, "Status must be present, absent or od"))
            continue
        key = (roll.upper(), d.isoformat())
        if key in seen:
            errors.append(_err(n, roll, "Duplicate roll_no and date in the file"))
            continue
        seen.add(key)
        valid.append({"row": n, "roll_no": stu["roll_no"], "name": stu["full_name"],
                      "student_id": stu["student_id"], "date": d.isoformat(), "status": status})
    return valid, errors