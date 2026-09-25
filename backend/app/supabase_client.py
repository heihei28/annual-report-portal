from supabase import create_client

from .config import SUPABASE_SERVICE_ROLE_KEY, SUPABASE_URL

# Service-role client: bypasses RLS. Use only inside the backend, after checking the user's role.
supabase_admin = create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)