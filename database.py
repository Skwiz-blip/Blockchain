import os
from supabase import create_client, Client
from dotenv import load_dotenv

load_dotenv()

supabase: Client = create_client(
    os.getenv("https://mfibuhqkoyiqgctvosvj.supabase.co"),
    os.getenv("eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Im1maWJ1aHFrb3lpcWdjdHZvc3ZqIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NjIxNTM0MDgsImV4cCI6MjA3NzcyOTQwOH0.TprSgAWUOLQ_0CXVNS6JKyb9BIegLB7UjUSQGaRqtZ0")
)

def get_db():
    return supabase