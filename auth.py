#!/usr/bin/env python3
"""FordPass auth automation — gets token via B2C login."""
import requests, re, json, hashlib, base64, secrets, time
from urllib.parse import urlparse, parse_qs, urlencode

OAUTH_ID = "4566605f-43a7-400a-946e-89cc9fdb0bd7"
CLIENT_ID = "09852200-05fd-41f6-8c21-d36d3497dc64"
APP_ID_NA = "BFE8C5ED-D687-4C19-A5DD-F92CDFC4503A"
LOGIN_URL = "https://login.ford.com"
LOCALE = "en-US"
SIGN_UP = "B2C_1A_SignInSignUp_"
REDIRECT_SCHEMA = "fordapp"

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

USERNAME = ""
PASSWORD = ""
VIN = ""

# Generate PKCE
code_verifier = base64.urlsafe_b64encode(secrets.token_bytes(96)).decode("utf-8").rstrip("=")
hashed = hashlib.sha256(code_verifier.encode("utf-8")).digest()
code_challenge = base64.urlsafe_b64encode(hashed).decode("utf-8").rstrip("=")

auth_url = (
    f"{LOGIN_URL}/{OAUTH_ID}/{SIGN_UP}{LOCALE}/oauth2/v2.0/authorize?"
    f"redirect_uri={REDIRECT_SCHEMA}://userauthorized"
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

session = requests.Session()
session.headers.update({
    'User-Agent': 'okhttp/4.12.0',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'en-US',
})

# Step 1: GET authorize page
print("Step 1: GET authorize page...")
r = session.get(auth_url)
print(f"  Status: {r.status_code}, page size: {len(r.text)}")

csrf_match = re.search(r'"csrf":"([^"]+)"', r.text)
transId_match = re.search(r'"transId":"StateProperties=([^"]+)"', r.text)

if not csrf_match or not transId_match:
    print("ERROR: Could not extract CSRF or transId from login page")
    exit(1)

csrf = csrf_match.group(1)
transId_raw = transId_match.group(1)
print(f"  CSRF: {csrf[:40]}...")
print(f"  transId: {transId_raw[:40]}...")

# Step 2: POST credentials to SelfAsserted endpoint
confirm_url = f"{LOGIN_URL}/{OAUTH_ID}/{SIGN_UP}{LOCALE}/SelfAsserted"

post_data = {
    'request_type': 'RESPONSE',
    'signInName': USERNAME,
    'password': PASSWORD,
}

params = {
    'p': f'B2C_1A_SignInSignUp_{LOCALE}',
    'tx': f'StateProperties={transId_raw}',
    'csrf': csrf,
}

headers = {
    'User-Agent': 'okhttp/4.12.0',
    'Content-Type': 'application/x-www-form-urlencoded',
    'Accept': 'text/html,application/xhtml+xml',
    'Accept-Language': 'en-US',
    'X-CSRF-TOKEN': csrf,
    'Referer': auth_url,
}

print(f"\nStep 2: POST credentials...")
r2 = session.post(confirm_url, data=post_data, headers=headers, params=params, allow_redirects=False)
print(f"  Status: {r2.status_code}")
loc = r2.headers.get('Location', '')
print(f"  Location: {loc[:200]}")

auth_code = None

if r2.status_code == 200:
    # Look for code in response
    code_match = re.search(r'code=([^"&\s<]+)', r2.text)
    if code_match:
        auth_code = code_match.group(1)
        print(f"  FOUND CODE: {auth_code[:40]}...")
    else:
        # Look for fordapp redirect
        redirect_urls = re.findall(r'(fordapp://[^\s"\'<>]+)', r2.text)
        print(f"  Ford app URLs: {redirect_urls}")
        # Look for any JSON response
        try:
            j = r2.json()
            print(f"  JSON response: {j}")
        except:
            print(f"  Response (first 500): {r2.text[:500]}")
elif r2.status_code == 302:
    if 'code=' in loc:
        code_match = re.search(r'code=([^&]+)', loc)
        if code_match:
            auth_code = code_match.group(1)
            print(f"  FOUND CODE in redirect: {auth_code[:40]}...")
    elif 'fordapp://' in loc:
        print("  Found fordapp redirect!")
        code_match = re.search(r'code=([^&]+)', loc)
        if code_match:
            auth_code = code_match.group(1)
    else:
        # Follow redirect chain
        print(f"  Following redirect chain...")
        r3 = session.get(loc, allow_redirects=False)
        print(f"  Step 3: {r3.status_code}")
        loc3 = r3.headers.get('Location', '')
        print(f"  Location: {loc3[:300]}")
        if 'code=' in loc3:
            code_match = re.search(r'code=([^&]+)', loc3)
            if code_match:
                auth_code = code_match.group(1)
                print(f"  FOUND CODE: {auth_code[:40]}...")
        elif r3.status_code == 200:
            code_match = re.search(r'fordapp://userauthorized/\?code=([^"&\s<]+)', r3.text)
            if code_match:
                auth_code = code_match.group(1)
                print(f"  FOUND CODE: {auth_code[:40]}...")
            else:
                redirect_urls = re.findall(r'(fordapp://[^\s"\'<>]+)', r3.text)
                print(f"  Ford app URLs: {redirect_urls}")
                code_urls = re.findall(r'code=([^&\s"\'<>]+)', r3.text)
                print(f"  Code values: {[c[:30]+'...' for c in code_urls]}")
else:
    print(f"  Body: {r2.text[:500]}")

if not auth_code:
    print("\nFAILED: Could not obtain authorization code")
    exit(1)

print(f"\nStep 3: Exchange code for B2C token...")
token_url = f"{LOGIN_URL}/{OAUTH_ID}/{SIGN_UP}{LOCALE}/oauth2/v2.0/token"
token_data = {
    "client_id": CLIENT_ID,
    "scope": f"{CLIENT_ID} openid",
    "redirect_uri": f"{REDIRECT_SCHEMA}://userauthorized",
    "grant_type": "authorization_code",
    "resource": "",
    "code": auth_code,
    "code_verifier": code_verifier,
}

r4 = requests.post(token_url, data=token_data, headers=LOGIN_HEADERS)
print(f"  Status: {r4.status_code}")
if r4.status_code != 200:
    print(f"  Error: {r4.text[:500]}")
    exit(1)

b2c_token = r4.json()
print(f"  B2C access_token: {b2c_token.get('access_token', '')[:40]}...")
print(f"  B2C refresh_token: {b2c_token.get('refresh_token', '')[:40]}...")

print(f"\nStep 4: Exchange B2C token for CAT token...")
cat_url = f"{FORD_FOUNDATIONAL_API}/token/v2/cat-with-b2c-access-token"
cat_headers = {**API_HEADERS, "Application-Id": APP_ID_NA}
cat_data = {"idpToken": b2c_token["access_token"]}

r5 = requests.post(cat_url, json=cat_data, headers=cat_headers)
print(f"  Status: {r5.status_code}")
if r5.status_code != 200:
    print(f"  Error: {r5.text[:500]}")
    exit(1)

cat_token = r5.json()
print(f"  CAT access_token: {cat_token.get('access_token', '')[:40]}...")
print(f"  CAT refresh_token: {cat_token.get('refresh_token', '')[:40]}...")
print(f"  expires_in: {cat_token.get('expires_in')}")

# Save to config.json
config = {
    "access_token": cat_token["access_token"],
    "refresh_token": cat_token.get("refresh_token"),
    "expires_at": time.time() + cat_token.get("expires_in", 7200),
    "vin": VIN,
}
with open("/root/FordWatchApp/config.json", "w") as f:
    json.dump(config, f, indent=2)

print(f"\nSUCCESS! Token saved to /root/FordWatchApp/config.json")
print(f"  Expires at: {time.ctime(config['expires_at'])}")
