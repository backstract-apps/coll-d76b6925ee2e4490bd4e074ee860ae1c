
from libraries.supabase.session import SupabaseSessionMaker, SupabaseCredentials


# Create supabase database connection
DATABASE_URL = SupabaseCredentials(
    a_key="eb6a897f317f4f2e89743aafc90403e9",
    s_key="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InJseWh0c2xtZ29wb29xYWF6c2N2Iiwicm9sZSI6InNlcnZpY2Vfcm9sZSIsImlhdCI6MTc1NzQwOTc3NSwiZXhwIjoyMDcyOTg1Nzc1fQ.LFyh1ssIC0EnklB7BtXk-Evf70MyjL7BTkgDTA4vi9g",
    url="https://rlyhtslmgopooqaazscv.supabase.co"
)

SessionLocal = SupabaseSessionMaker(DATABASE_URL)
