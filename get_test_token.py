import os
from getpass import getpass

import httpx
from dotenv import load_dotenv

load_dotenv()

supabase_url = os.getenv("SUPABASE_URL")
supabase_key = os.getenv("SUPABASE_ANON_KEY")

email = input("Test account email: ")
password = getpass("Test account password: ")

response = httpx.post(
    f"{supabase_url.rstrip('/')}/auth/v1/token?grant_type=password",
    headers={
        "apikey": supabase_key,
        "Content-Type": "application/json"
    },
    json={
        "email": email,
        "password": password
    },
    timeout=10
)

if response.is_success:
    access_token = response.json()["access_token"]
    print("\nSign-in successful!")
    print("\nAccess token:\n")
    print(access_token)
else:
    print("Sign-in failed:")
    print(response.json())