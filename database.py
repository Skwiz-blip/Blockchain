import os
from supabase import create_client, Client
from dotenv import load_dotenv

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL", "https://mfibuhqkoyiqgctvosvj.supabase.co")
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Im1maWJ1aHFrb3lpcWdjdHZvc3ZqIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NjIxNTM0MDgsImV4cCI6MjA3NzcyOTQwOH0.TprSgAWUOLQ_0CXVNS6JKyb9BIegLB7UjUSQGaRqtZ0")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise ValueError(
        "SUPABASE_URL et SUPABASE_KEY doivent être définis dans le fichier .env\n"
        "Créez un fichier .env avec:\n"
        "SUPABASE_URL=votre_url\n"
        "SUPABASE_KEY=votre_clé"
    )

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

def get_db():
    return supabase

def test_connection():
    try:
        result = supabase.table("users").select("*").limit(1).execute()
        print("Database connection successful!")
        return True
    except Exception as e:
        print(f"Database connection failed: {str(e)}")
        return False

if __name__ == "__main__":
    test_connection()