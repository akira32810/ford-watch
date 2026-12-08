#!/usr/bin/env python3
"""Exchange fordapp:// code for FordPass API tokens."""
import json, time, requests

OAUTH_ID = "4566605f-43a7-400a-946e-89cc9fdb0bd7"
CLIENT_ID = "09852200-05fd-41f6-8c21-d36d3497dc64"
APP_ID_NA = "BFE8C5ED-D687-4C19-A5DD-F92CDFC4503A"
LOCALE = "en-US"
SIGN_UP = "B2C_1A_SignInSignUp_"
REDIRECT_SCHEMA = "fordapp"
LOGIN_URL = "https://login.ford.com"
FORD_FOUNDATIONAL_API = "https://api.foundational.ford.com/api"

LOGIN_HEADERS = {
    "Accept-Encoding": "gzip",
    "Connection": "keep-alive",
    "Content-Type": "application/x-www-form-urlencoded",
    "User-Agent": "okhttp/4.12.0",
}

API_HEADERS = {
    "Accept-Encoding": "gzip",
    "Connection": "keep-alive",
    "Content-Type": "application/json",
    "User-Agent": "okhttp/4.12.0",
}

CODE_URL = ""
VIN = ""

# Load code_verifier
with open("/root/FordWatchApp/pkce_state.json") as f:
    pkce = json.load(f)
code_verifier = pkce["code_verifier"]

# Parse the auth code from the URL
from urllib.parse import urlparse, parse_qs
parsed = urlparse(CODE_URL)
code = parse_qs(parsed.query)["code"][0]
print(f"Auth code: {code[:50]}...")

# Step 1: Exchange code for B2C token
print("\nStep 1: Exchange code for B2C access token...")
token_url = f"{LOGIN_URL}/{OAUTH_ID}/{SIGN_UP}{LOCALE}/oauth2/v2.0/token"
token_data = {
    "client_id": CLIENT_ID,
    "scope": f"{CLIENT_ID} openid",
    "redirect_uri": f"{REDIRECT_SCHEMA}://userauthorized",
    "grant_type": "authorization_code",
    "resource": "",
    "code": code,
    "code_verifier": code_verifier,
}
r = requests.post(token_url, data=token_data, headers=LOGIN_HEADERS)
print(f"  Status: {r.status_code}")
if r.status_code != 200:
    print(f"  Error: {r.text[:500]}")
    exit(1)

b2c = r.json()
print(f"  B2C access_token: {b2c['access_token'][:50]}...")
print(f"  B2C refresh_token: {b2c.get('refresh_token', 'N/A')[:50]}...")

# Step 2: Exchange B2C token for CAT token
print("\nStep 2: Exchange B2C token for CAT token...")
cat_url = f"{FORD_FOUNDATIONAL_API}/token/v2/cat-with-b2c-access-token"
cat_headers = {**API_HEADERS, "Application-Id": APP_ID_NA}
cat_data = {"idpToken": b2c["access_token"]}
r2 = requests.post(cat_url, json=cat_data, headers=cat_headers)
print(f"  Status: {r2.status_code}")
if r2.status_code != 200:
    print(f"  Error: {r2.text[:500]}")
    exit(1)

cat = r2.json()
print(f"  CAT access_token: {cat['access_token'][:50]}...")
print(f"  CAT refresh_token: {cat.get('refresh_token', 'N/A')[:50]}...")
print(f"  expires_in: {cat.get('expires_in', 'N/A')}")

# Save config
config = {
    "access_token": cat["access_token"],
    "refresh_token": cat.get("refresh_token"),
    "expires_at": time.time() + cat.get("expires_in", 7200),
    "vin": VIN,
}
with open("/root/FordWatchApp/config.json", "w") as f:
    json.dump(config, f, indent=2)

print(f"\nSUCCESS! Token saved to /root/FordWatchApp/config.json")
print(f"  VIN: {VIN}")
print(f"  Expires at: {time.ctime(config['expires_at'])}")
