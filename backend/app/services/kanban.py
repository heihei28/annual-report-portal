from datetime import datetime, timezone

from fastapi import HTTPException

from ..supabase_client import supabase_admin as sb
from .notify import people_names

DEFAULT_COLUMNS = ["To Do", "In Progress", "Done"]


def _now():
    return datetime.now(timezone.utc).isoformat()


def get_or_create_personal_board(user):
    rows = (
        sb.table("kanban_boards")
        .select("id")
        .eq("owner_id", user.id)
        .limit(1)
        .execute()
        .data
    )

    if rows:
        return rows[0]["id"]

    b = sb.table("kanban_boards").insert({
        "department_id": user.department_id,
        "owner_id": user.id,
        "scope": "personal",
        "title": "My Tasks",
    }).execute().data[0]

    return b["id"]


def get_or_create_dept_board(dept_id, dept_code):
    rows = (sb.table("kanban_boards").select("id").eq("department_id", dept_id)
            .eq("scope", "department").limit(1).execute().data)
    if rows:
        return rows[0]["id"]
    b = sb.table("kanban_boards").insert({
        "department_id": dept_id, "owner_id": None, "scope": "department",
        "title": f"{dept_code} Department Board",
    }).execute().data[0]
    sb.table("kanban_columns").insert(
        [{"board_id": b["id"], "title": t, "position": i} for i, t in enumerate(DEFAULT_COLUMNS)]
    ).execute()
    return b["id"]


def list_boards(user):
    out = [{"id": get_or_create_personal_board(user), "scope": "personal", "title": "My Tasks"}]
    if user.role == "hod":
        d = sb.table("departments").select("id,code").eq("id", user.department_id).limit(1).execute().data[0]
        out.append({"id": get_or_create_dept_board(d["id"], d["code"]),
                   "scope": "department", "title": f"{d['code']} Department Board"})
    elif user.role == "admin":
        for d in sb.table("departments").select("id,code").order("id").execute().data:
            out.append({"id": get_or_create_dept_board(d["id"], d["code"]),
                       "scope": "department", "title": f"{d['code']} Department Board"})
    elif user.role == "faculty":
        d = sb.table("departments").select("id,code").eq("id", user.department_id).limit(1).execute().data[0]
        out.append({"id": get_or_create_dept_board(d["id"], d["code"]),
                   "scope": "department", "title": f"{d['code']} Department Board"})
    return out


def load_board(user, board_id):
    rows = sb.table("kanban_boards").select("*").eq("id", board_id).limit(1).execute().data
    if not rows:
        raise HTTPException(404, "Board not found")
    b = rows[0]
    if b["scope"] == "personal":
        if b["owner_id"] != user.id:
            raise HTTPException(403, "This is another user's personal board")
    else:
        if user.role != "admin" and b["department_id"] != user.department_id:
            raise HTTPException(403, "This board belongs to another department")
    return b


def board_detail(user, board_id):
    b = load_board(user, board_id)
    cols = sb.table("kanban_columns").select("*").eq("board_id", board_id).order("position").execute().data
    cards = sb.table("kanban_cards").select("*").eq("board_id", board_id).order("position").execute().data
    nm = people_names([c["assignee_id"] for c in cards] + [c["created_by"] for c in cards])
    for c in cards:
        c["assignee_name"] = nm.get(c["assignee_id"])
        c["created_by_name"] = nm.get(c["created_by"])
    return {"board": b, "columns": cols, "cards": cards}


def assignable_users(user, board):
    if board["scope"] == "personal":
        return [{"id": user.id, "name": user.full_name}]
    rows = (sb.table("profiles").select("id,full_name").eq("department_id", board["department_id"])
            .in_("role", ["faculty", "hod"]).order("full_name").execute().data)
    return [{"id": r["id"], "name": r["full_name"]} for r in rows]


def create_card(user, board_id, data):
    b = load_board(user, board_id)
    col = (sb.table("kanban_columns").select("id").eq("id", data["column_id"])
           .eq("board_id", board_id).limit(1).execute().data)
    if not col:
        raise HTTPException(400, "That column does not belong to this board")
    if b["scope"] == "department" and user.role == "faculty" and data.get("assignee_id") not in (None, user.id):
        raise HTTPException(403, "You can only assign tasks to yourself on the department board")

    n = len(sb.table("kanban_cards").select("id").eq("column_id", data["column_id"]).execute().data)
    return sb.table("kanban_cards").insert({
        "board_id": board_id, "column_id": data["column_id"], "title": data["title"],
        "description": data.get("description"), "assignee_id": data.get("assignee_id") or user.id,
        "due_date": data.get("due_date"), "priority": data.get("priority", "normal"),
        "source": data.get("source", "manual"), "link": data.get("link"),
        "position": n, "created_by": user.id,
    }).execute().data[0]


def move_card(user, card_id, column_id, position):
    rows = sb.table("kanban_cards").select("*").eq("id", card_id).limit(1).execute().data
    if not rows:
        raise HTTPException(404, "Card not found")
    card = rows[0]
    load_board(user, card["board_id"])
    if column_id is not None:
        col = (sb.table("kanban_columns").select("id").eq("id", column_id)
               .eq("board_id", card["board_id"]).limit(1).execute().data)
        if not col:
            raise HTTPException(400, "That column does not belong to this board")
    sb.table("kanban_cards").update({
        "column_id": column_id if column_id is not None else card["column_id"],
        "position": position, "updated_at": _now(),
    }).eq("id", card_id).execute()
    return {"moved": True}


def update_card(user, card_id, patch):
    rows = sb.table("kanban_cards").select("*").eq("id", card_id).limit(1).execute().data
    if not rows:
        raise HTTPException(404, "Card not found")
    load_board(user, rows[0]["board_id"])
    fields = {k: v for k, v in patch.items() if v is not None and
              k in ("title", "description", "assignee_id", "due_date", "priority")}
    if not fields:
        raise HTTPException(400, "Nothing to update")
    fields["updated_at"] = _now()
    sb.table("kanban_cards").update(fields).eq("id", card_id).execute()
    return {"updated": True}


def delete_card(user, card_id):
    rows = sb.table("kanban_cards").select("board_id,created_by").eq("id", card_id).limit(1).execute().data
    if not rows:
        raise HTTPException(404, "Card not found")
    b = load_board(user, rows[0]["board_id"])
    if user.role == "faculty" and b["scope"] == "department" and rows[0]["created_by"] != user.id:
        raise HTTPException(403, "You can only delete tasks you created")
    sb.table("kanban_cards").delete().eq("id", card_id).execute()
    return {"deleted": True}


def quick_task(user, title, due_date, link, description, source="manual"):
    """Drops a card straight into the caller's personal To Do column, used by Alerts and Reports."""
    board_id = get_or_create_personal_board(user)
    todo = (sb.table("kanban_columns").select("id").eq("board_id", board_id)
            .order("position").limit(1).execute().data)
    return create_card(user, board_id, {
        "column_id": todo[0]["id"], "title": title, "description": description,
        "due_date": due_date, "source": source, "link": link, "assignee_id": user.id,
    })