# Ford Watch

This project was built with the help of AI.

Wear OS remote for a Ford vehicle, plus the Python proxy that talks to FordPass.

The watch calls a small HTTPS API for status, lock, unlock, remote start, and cabin climate. `ford_proxy.py` holds the FordPass session, refreshes tokens, and exposes those commands on localhost. `auth.py`, `gen_auth_url.py`, and `exchange_token.py` are the one-time login helpers (PKCE, then token exchange).

## Watch screens

- Status (battery, range, doors, lock)
- Controls (lock, unlock, start, stop)
- Climate (readout and temperature setpoint)

The watch is pointed at `https://strivetechies.com/ford/`.

## Setup

1. Open the Android project in Android Studio and install it on a Wear OS watch. Sign the APK with your own keystore.
2. Copy `config.example.json` to `config.json`. Leave the token fields empty until login succeeds.
3. Copy `pkce_state.example.json` to `pkce_state.json` if you use the manual exchange script.
4. Set `FORD_USERNAME`, `FORD_PASSWORD`, and `FORD_VIN` in the environment before running `auth.py`. Do not commit them.
5. Run `ford_proxy.py` and put it behind your own HTTPS reverse proxy.

Login passwords, refresh tokens, the VIN, and PKCE verifiers are not in this repo.
