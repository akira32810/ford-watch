#!/usr/bin/env python3
"""Generate FordPass OAuth2 authorize URL with PKCE. One-time use."""
import hashlib, base64, secrets, json, time

OAUTH_ID = "4566605f-43a7-400a-946e-89cc9fdb0bd7"
CLIENT_ID = "09852200-05fd-41f6-8c21-d36d3497dc64"
APP_ID_NA = "BFE8C5ED-D687-4C19-A5DD-F92CDFC4503A"
LOCALE = "en-US"
SIGN_UP = "B2C_1A_SignInSignUp_"

# Generate PKCE
code_verifier = base64.urlsafe_b64encode(secrets.token_bytes(96)).decode("utf-8").rstrip("=")
hashed = hashlib.sha256(code_verifier.encode("utf-8")).digest()
code_challenge = base64.urlsafe_b64encode(hashed).decode("utf-8").rstrip("=")

# Save code_verifier for token exchange
with open("/root/FordWatchApp/pkce_state.json", "w") as f:
    json.dump({"code_verifier": code_verifier, "created": time.time()}, f)

# Build URL
auth_url = (
    f"https://login.ford.com/{OAUTH_ID}/{SIGN_UP}{LOCALE}/oauth2/v2.0/authorize?"
    f"redirect_uri=fordapp://userauthorized"
    f"&response_type=code"
    f"&max_age=3600"
    f"&code_challenge={code_challenge}"
    f"&code_challenge_method=S256"
    f"&scope=%20{CLIENT_ID}%20openid"
    f"&client_id={CLIENT_ID}"
    f"&ui_locales={LOCALE}"
    f"&language_code={LOCALE}"
    f"&ford_application_id={APP_ID_NA}"
    f"&country_code=USA"
)

print(auth_url)
