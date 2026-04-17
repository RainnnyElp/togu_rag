from gigachat import GigaChat
from pathlib import Path
from dotenv import load_dotenv
import os

load_dotenv(dotenv_path=".env")

creds = os.getenv("GIGACHAT_AUTH_KEY")
cert = "certs/russian_trusted_root_ca_pem.crt"

# Try B2B endpoints
auth_url = "https://api.giga.chat/v1/oauth"
base_url = "https://api.giga.chat/v1"

try:
    with GigaChat(credentials=creds, auth_url=auth_url, base_url=base_url, verify_ssl_certs=False) as giga:
        models = giga.get_models()
        print("Models:", models)
except Exception as e:
    print("Error:", e)
