#!/usr/bin/env python3
"""
FordPass API Proxy — standalone REST server for Wear OS watch app.
Runs on :8647, binds to 127.0.0.1 (localhost only).
Handles auth (token refresh) and exposes clean endpoints for the watch.

Auth flow:
1. CAT token (from foundational API) — used for Ford vehicle API calls
2. Auto token (from Autonomic) — used for telemetry + commands
Both auto-refresh.

Endpoints:
  GET  /status         — battery %, odometer, range, charge state, doors, lock, tires
  GET  /climate        — remote climate control profile (temperature, seat settings)
  POST /start          — remote start engine (activates climate)
  POST /stop           — cancel remote start
  POST /lock           — lock doors
  POST /unlock         — unlock doors
  PUT  /climate/temp   — set cabin temperature (body: {"temp": 72})
  GET  /token          — check token status
  POST /auth           — submit fordapp:// code URL (one-time)
  GET  /authurl        — get the authorize URL for browser login
"""
import json, time, os, hashlib, base64, secrets
from urllib.parse import urlparse, parse_qs
from http.server import HTTPServer, BaseHTTPRequestHandler
import requests

CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")

# FordPass constants
OAUTH_ID = "4566605f-43a7-400a-946e-89cc9fdb0bd7"
CLIENT_ID = "09852200-05fd-41f6-8c21-d36d3497dc64"
APP_ID_NA = "BFE8C5ED-D687-4C19-A5DD-F92CDFC4503A"
LOCALE = "en-US"
SIGN_UP = "B2C_1A_SignInSignUp_"
REDIRECT_SCHEMA = "fordapp"
LOGIN_URL = "https://login.ford.com"
FORD_FOUNDATIONAL_API = "https://api.foundational.ford.com/api"
FORD_VEHICLE_API = "https://api.vehicle.ford.com/api"
FORD_MPS = "https://api.mps.ford.com"
AUTONOMIC_URL = "https://api.autonomic.ai/v1"
AUTONOMIC_ACCOUNT_URL = "https://accounts.autonomic.ai/v1"

API_HEADERS = {
    "Accept-Encoding": "gzip",
    "Connection": "keep-alive",
    "Content-Type": "application/json",
    "User-Agent": "okhttp/4.12.0",
}
LOGIN_HEADERS = {
    "Accept-Encoding": "gzip",
    "Connection": "keep-alive",
    "Content-Type": "application/x-www-form-urlencoded",
    "User-Agent": "okhttp/4.12.0",
}

class TokenStore:
    def __init__(self):
        self.access_token = None
        self.refresh_token = None
        self.expires_at = None
        self.auto_access_token = None
        self.auto_refresh_token = None
        self.auto_expires_at = None
        self.code_verifier = None
        self.vin = None
        self.load()

    def load(self):
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, "r") as f:
                data = json.load(f)
                self.access_token = data.get("access_token")
                self.refresh_token = data.get("refresh_token")
                self.expires_at = data.get("expires_at")
                self.auto_access_token = data.get("auto_access_token")
                self.auto_refresh_token = data.get("auto_refresh_token")
                self.auto_expires_at = data.get("auto_expires_at")
                self.vin = data.get("vin")

    def save(self):
        with open(CONFIG_FILE, "w") as f:
            json.dump({
                "access_token": self.access_token,
                "refresh_token": self.refresh_token,
                "expires_at": self.expires_at,
                "auto_access_token": self.auto_access_token,
                "auto_refresh_token": self.auto_refresh_token,
                "auto_expires_at": self.auto_expires_at,
                "vin": self.vin,
            }, f, indent=2)

    def is_valid(self):
        return self.access_token and self.refresh_token and (self.expires_at is None or time.time() < self.expires_at)


class FordPassAPI:
    def __init__(self, ts: TokenStore):
        self.ts = ts

    def get_auth_url(self):
        verifier = base64.urlsafe_b64encode(secrets.token_bytes(96)).decode("utf-8").rstrip("=")
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("utf-8")).digest()).decode("utf-8").rstrip("=")
        self.ts.code_verifier = verifier
        url = (
            f"{LOGIN_URL}/{OAUTH_ID}/{SIGN_UP}{LOCALE}/oauth2/v2.0/authorize?"
            f"redirect_uri={REDIRECT_SCHEMA}://userauthorized"
            f"&response_type=code&max_age=3600"
            f"&code_challenge={challenge}&code_challenge_method=S256"
            f"&scope=%20{CLIENT_ID}%20openid&client_id={CLIENT_ID}"
            f"&ui_locales={LOCALE}&language_code={LOCALE}"
            f"&ford_application_id={APP_ID_NA}&country_code=USA"
        )
        return url

    def exchange_code(self, code_url):
        parsed = urlparse(code_url)
        code = parse_qs(parsed.query).get("code", [None])[0]
        if not code:
            return {"error": "No 'code' parameter in URL"}

        # B2C token
        r = requests.post(f"{LOGIN_URL}/{OAUTH_ID}/{SIGN_UP}{LOCALE}/oauth2/v2.0/token",
            data={"client_id": CLIENT_ID, "scope": f"{CLIENT_ID} openid",
                  "redirect_uri": f"{REDIRECT_SCHEMA}://userauthorized",
                  "grant_type": "authorization_code", "resource": "",
                  "code": code, "code_verifier": self.ts.code_verifier},
            headers=LOGIN_HEADERS)
        if r.status_code != 200:
            return {"error": f"B2C token failed: {r.status_code}", "detail": r.text[:200]}
        b2c = r.json()

        # CAT token
        r2 = requests.post(f"{FORD_FOUNDATIONAL_API}/token/v2/cat-with-b2c-access-token",
            json={"idpToken": b2c["access_token"]},
            headers={**API_HEADERS, "Application-Id": APP_ID_NA})
        if r2.status_code != 200:
            return {"error": f"CAT token failed: {r2.status_code}", "detail": r2.text[:200]}
        cat = r2.json()

        self.ts.access_token = cat["access_token"]
        self.ts.refresh_token = cat.get("refresh_token")
        self.ts.expires_at = time.time() + cat.get("expires_in", 7200)
        self.ts.auto_access_token = None  # Force re-fetch
        self.ts.save()
        return {"status": "ok", "expires_at": self.ts.expires_at}

    def refresh_cat_token(self):
        if not self.ts.refresh_token:
            return False
        r = requests.post(f"{FORD_FOUNDATIONAL_API}/token/v2/cat-with-refresh-token",
            json={"refresh_token": self.ts.refresh_token},
            headers={**API_HEADERS, "Application-Id": APP_ID_NA})
        if r.status_code != 200:
            return False
        data = r.json()
        if "access_token" not in data:
            return False
        self.ts.access_token = data["access_token"]
        self.ts.refresh_token = data.get("refresh_token", self.ts.refresh_token)
        self.ts.expires_at = time.time() + data.get("expires_in", 7200)
        self.ts.auto_access_token = None
        self.ts.save()
        return True

    def ensure_auto_token(self):
        if self.ts.auto_access_token and self.ts.auto_expires_at and time.time() < self.ts.auto_expires_at - 10:
            return True
        if not self.ts.is_valid():
            if not self.refresh_cat_token():
                return False
        r = requests.post(f"{AUTONOMIC_ACCOUNT_URL}/auth/oidc/token",
            data={"subject_token": self.ts.access_token, "subject_issuer": "fordpass",
                  "client_id": "fordpass-prod",
                  "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
                  "subject_token_type": "urn:ietf:params:oauth:token-type:jwt"},
            headers={"accept": "*/*", "content-type": "application/x-www-form-urlencoded"})
        if r.status_code != 200:
            return False
        auto = r.json()
        self.ts.auto_access_token = auto["access_token"]
        self.ts.auto_refresh_token = auto.get("refresh_token")
        self.ts.auto_expires_at = time.time() + auto.get("expires_in", 300)
        self.ts.save()
        return True

    def _ensure_tokens(self):
        if not self.ts.is_valid():
            if not self.refresh_cat_token():
                return False
        return self.ensure_auto_token()

    def get_status(self):
        if not self._ensure_tokens():
            return {"error": "No valid token — need to authenticate"}
        vin = self.ts.vin
        r = requests.get(f"{AUTONOMIC_URL}/telemetry/sources/fordpass/vehicles/{vin}",
            params={"lrdt": "01-01-1970 00:00:00"},
            headers={**API_HEADERS, "Authorization": f"Bearer {self.ts.auto_access_token}"})
        if r.status_code != 200:
            return {"error": f"API {r.status_code}", "detail": r.text[:200]}

        data = r.json()
        metrics = data.get("metrics", {})

        # Extract key metrics
        result = {
            "battery_soc": metrics.get("xevBatteryStateOfCharge", {}).get("value"),
            "battery_actual_soc": metrics.get("xevBatteryActualStateOfCharge", {}).get("value"),
            "battery_range": metrics.get("xevBatteryRange", {}).get("value"),
            "battery_max_range": metrics.get("xevBatteryMaximumRange", {}).get("value"),
            "battery_energy_remaining": metrics.get("xevBatteryEnergyRemaining", {}).get("value"),
            "battery_capacity": metrics.get("xevBatteryCapacity", {}).get("value"),
            "battery_temp": metrics.get("xevBatteryTemperature", {}).get("value"),
            "battery_voltage": metrics.get("xevBatteryVoltage", {}).get("value"),
            "charge_status": metrics.get("xevBatteryChargeDisplayStatus", {}).get("value"),
            "charge_time_remaining": metrics.get("xevBatteryTimeToFullCharge", {}).get("value"),
            "charger_current": metrics.get("xevBatteryChargerCurrentOutput", {}).get("value"),
            "charger_voltage": metrics.get("xevBatteryChargerVoltageOutput", {}).get("value"),
            "odometer": metrics.get("odometer", {}).get("value"),
            "ignition_status": metrics.get("ignitionStatus", {}).get("value"),
            "outside_temp": metrics.get("outsideTemperature", {}).get("value"),
            "ambient_temp": metrics.get("ambientTemp", {}).get("value"),
            "alarm_status": metrics.get("alarmStatus", {}).get("value"),
            "fuel_range": metrics.get("fuelRange", {}).get("value"),
            "12v_battery_soc": metrics.get("batteryStateOfCharge", {}).get("value"),
            "12v_battery_voltage": metrics.get("batteryVoltage", {}).get("value"),
            "remote_start_timer": metrics.get("remoteStartCountdownTimer", {}).get("value"),
            "update_time": data.get("updateTime"),
        }

        # Door lock status
        lock_status = metrics.get("doorLockStatus", [])
        if lock_status:
            result["door_lock_status"] = lock_status[0].get("value") if isinstance(lock_status, list) else None

        # Door status
        door_status = metrics.get("doorStatus", [])
        if door_status and isinstance(door_status, list):
            result["doors_closed"] = all(d.get("value") == "CLOSED" for d in door_status)

        # Tire pressure
        tire_pressure = metrics.get("tirePressure", [])
        if tire_pressure and isinstance(tire_pressure, list):
            result["tire_pressures"] = [t.get("value") for t in tire_pressure]

        # Tire pressure status
        tire_status = metrics.get("tirePressureStatus", [])
        if tire_status and isinstance(tire_status, list):
            result["tire_status"] = [t.get("value") for t in tire_status]

        # Window status
        window_status = metrics.get("windowStatus", [])
        if window_status and isinstance(window_status, list):
            result["windows_closed"] = all(abs(w.get("value", 0)) < 1 for w in window_status if isinstance(w.get("value"), (int, float)))

        return result

    def get_climate(self):
        if not self._ensure_tokens():
            return {"error": "No valid token"}
        vin = self.ts.vin
        r = requests.post(f"{FORD_VEHICLE_API}/rcc/profile/status",
            json={"vin": vin},
            headers={**API_HEADERS, "auth-token": self.ts.access_token, "Application-Id": APP_ID_NA})
        if r.status_code != 200:
            return {"error": f"API {r.status_code}", "detail": r.text[:200]}
        return r.json()

    def set_climate_temp(self, temp_f):
        if not self._ensure_tokens():
            return {"error": "No valid token"}
        vin = self.ts.vin
        # Ford API expects Celsius in format "XX_Y" = XX.Y°C
        # Value must end in 0 or 5 (0.5° steps)
        celsius = (temp_f - 32.0) * 5.0 / 9.0
        # Round to nearest 0.5
        celsius = round(celsius * 2) / 2
        c_int = int(celsius)
        c_dec = int(round((celsius - c_int) * 10))
        if c_dec == 10:
            c_int += 1
            c_dec = 0
        temp_str = f"{c_int}_{c_dec}"
        # Get current profile
        r = requests.post(f"{FORD_VEHICLE_API}/rcc/profile/status",
            json={"vin": vin},
            headers={**API_HEADERS, "auth-token": self.ts.access_token, "Application-Id": APP_ID_NA})
        if r.status_code != 200:
            return {"error": f"Failed to get current profile: {r.status_code}"}
        profile = r.json()
        profiles = profile.get("rccUserProfiles", [])

        # Update the temperature setting
        updated = False
        for p in profiles:
            if p.get("preferenceType") == "SetPointTemp_Rq":
                p["preferenceValue"] = temp_str
                updated = True
                break
        if not updated:
            profiles.append({"preferenceType": "SetPointTemp_Rq", "preferenceValue": temp_str})

        # Send the update — Ford API expects "userPreferences" not "rccUserProfiles"
        update_data = {"crccStateFlag": "On", "userPreferences": profiles, "vin": vin}
        r2 = requests.put(f"{FORD_VEHICLE_API}/rcc/profile/update",
            json=update_data,
            headers={**API_HEADERS, "auth-token": self.ts.access_token, "Application-Id": APP_ID_NA})
        if r2.status_code != 200:
            return {"error": f"Failed to set temperature: {r2.status_code}", "detail": r2.text[:200]}
        return {"status": "ok", "temperature_f": temp_f, "temperature_c": round(celsius, 1), "temp_string": temp_str}

    def _send_command(self, command_type):
        if not self._ensure_tokens():
            return {"error": "No valid token"}
        vin = self.ts.vin
        data = {"properties": {}, "tags": {}, "type": command_type, "wakeUp": True}
        headers = {**API_HEADERS, "Authorization": f"Bearer {self.ts.auto_access_token}"}
        r = requests.post(f"{AUTONOMIC_URL}/command/vehicles/{vin}/commands",
            json=data, headers=headers)

        # 403 = auto token likely expired, force refresh and retry once
        if r.status_code in (401, 403):
            self.ts.auto_access_token = None
            self.ts.auto_expires_at = None
            self.ts.save()
            if self._ensure_tokens():
                headers["Authorization"] = f"Bearer {self.ts.auto_access_token}"
                r = requests.post(f"{AUTONOMIC_URL}/command/vehicles/{vin}/commands",
                    json=data, headers=headers)

        # Ford API returns 200 or 201 for successful commands
        if r.status_code in (200, 201):
            try:
                return r.json()
            except:
                return {"status": "ok", "command": command_type}
        return {"error": f"Command failed: {r.status_code}", "detail": r.text[:200]}

    def start_engine(self):
        return self._send_command("remoteStart")

    def stop_engine(self):
        return self._send_command("cancelRemoteStart")

    def lock(self):
        return self._send_command("lock")

    def unlock(self):
        return self._send_command("unlock")


ts = TokenStore()
api = FordPassAPI(ts)

class Handler(BaseHTTPRequestHandler):
    def _json(self, code, data):
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(json.dumps(data, indent=2, default=str).encode())

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/authurl":
            self._json(200, {"url": api.get_auth_url()})
        elif path == "/status":
            self._json(200, api.get_status())
        elif path == "/climate":
            self._json(200, api.get_climate())
        elif path == "/token":
            self._json(200, {"valid": ts.is_valid(), "expires_at": ts.expires_at,
                             "has_refresh": bool(ts.refresh_token), "vin": ts.vin})
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self):
        path = urlparse(self.path).path
        body = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode() if self.headers.get("Content-Length") else "{}"
        try:
            data = json.loads(body)
        except:
            data = {}

        if path == "/auth":
            code_url = data.get("code_url", "")
            if not code_url:
                self._json(400, {"error": "Missing 'code_url'"})
            result = api.exchange_code(code_url)
            self._json(200 if result.get("status") == "ok" else 400, result)
        elif path == "/start":
            self._json(200, api.start_engine())
        elif path == "/stop":
            self._json(200, api.stop_engine())
        elif path == "/lock":
            self._json(200, api.lock())
        elif path == "/unlock":
            self._json(200, api.unlock())
        elif path == "/climate/temp":
            temp = data.get("temp")
            if temp is None:
                self._json(400, {"error": "Missing 'temp'"})
            result = api.set_climate_temp(float(temp))
            self._json(200 if result.get("status") == "ok" else 400, result)
        else:
            self._json(404, {"error": "not found"})

    def do_PUT(self):
        path = urlparse(self.path).path
        body = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode() if self.headers.get("Content-Length") else "{}"
        try:
            data = json.loads(body)
        except:
            data = {}

        if path == "/climate/temp":
            temp = data.get("temp")
            if temp is None:
                self._json(400, {"error": "Missing 'temp'"})
            result = api.set_climate_temp(float(temp))
            self._json(200 if result.get("status") == "ok" else 400, result)
        else:
            self._json(404, {"error": "not found"})

    def log_message(self, format, *args):
        print(f"[{self.client_address[0]}] {format % args}")


if __name__ == "__main__":
    port = 8647
    server = HTTPServer(("127.0.0.1", port), Handler)
    print(f"FordPass proxy on 127.0.0.1:{port}")
    print(f"Token valid: {ts.is_valid()}")
    if not ts.is_valid():
        print("GET /authurl for login URL")
    server.serve_forever()
