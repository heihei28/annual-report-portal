from ..supabase_client import supabase_admin as sb


def notify(recipient_ids, title, body, type_, sender_id=None, link=None, payload=None):
    """Insert one notification per recipient. Supabase Realtime pushes it to their browser."""
    rows = [
        {
            "recipient_id": r, "sender_id": sender_id, "type": type_,
            "title": title, "body": body, "link": link, "payload": payload or {},
        }
        for r in dict.fromkeys(recipient_ids) if r
    ]
    if rows:
        sb.table("notifications").insert(rows).execute()
    return len(rows)


def people_names(ids):
    """{profile_id: full_name}. Chunked so the request URL stays short."""
    ids = [i for i in dict.fromkeys(ids) if i]
    out = {}
    for i in range(0, len(ids), 50):
        rows = sb.table("profiles").select("id,full_name").in_("id", ids[i:i + 50]).execute().data
        for p in rows:
            out[p["id"]] = p["full_name"]
    return out