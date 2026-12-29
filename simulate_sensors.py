"""
simulate_sensors.py
-------------------
Sends FAKE hive readings to the ingest endpoint, for demos without hardware.
The readings are saved in whatever database the server uses.

Devices with their own key: create sim_devices.json (never commit it):
    {"DEVICE_ID": "key from Admin > Device Keys"}

Devices still on the shared key: set DEVICE_INGEST_KEY (or keep it in .env).

Usage:
    python simulate_sensors.py                      # one reading per device in the file
    python simulate_sensors.py --device HIVE-001    # choose devices (repeatable)
    python simulate_sensors.py --loop               # every 15 seconds
"""
import argparse
import json
import os
import random
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

from dotenv import load_dotenv


def load_keys(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}
    except ValueError:
        sys.exit(f"{path} is not valid JSON.")


def send_reading(base_url, device_id, key, fixed=None):
    payload = {
        "device_id": device_id,
        "temperature": round(random.uniform(34, 37), 1),
        "humidity": round(random.uniform(55, 75), 1),
        "weight": round(random.uniform(39, 41), 1),
        "activity": round(random.uniform(40, 95), 1),
        "battery": round(random.uniform(60, 100), 1),
    }
    payload.update(fixed or {})
    request = urllib.request.Request(
        f"{base_url}/api/sensor-data",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "X-Device-Key": key},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            prediction = json.load(response).get("prediction") or {}
        print(f"[{device_id}] stored (risk={prediction.get('risk', 'n/a')})")
        return True
    except urllib.error.HTTPError as e:
        hint = {401: "wrong, missing or revoked key", 404: "unknown device ID"}.get(e.code, "")
        print(f"[{device_id}] FAILED: {e.code} {hint}")
    except urllib.error.URLError as e:
        print(f"[{device_id}] FAILED: cannot reach server ({e.reason}). Is app.py running?")
    return False


def steady(weight):
    return {"temperature": round(random.gauss(35, 0.15), 2),
            "humidity": round(random.gauss(65, 0.8), 2),
            "weight": round(random.gauss(weight, 0.03), 2)}


def demo(base_url, device_id, key):
    """SIMULATED story: a steady hive, then a sudden 4 kg weight drop."""
    print("Sending 60 steady SIMULATED readings...")
    for _ in range(60):
        if not send_reading(base_url, device_id, key, steady(40)):
            sys.exit(1)
    input("Dashboard should say Normal. Press Enter to drop the weight by 4 kg...")
    if not send_reading(base_url, device_id, key, steady(36)):
        sys.exit(1)
    print("Press 'Check again' on the dashboard: it should show a weight alert.")


def main():
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:5000")
    parser.add_argument("--device", action="append", help="device ID (repeatable)")
    parser.add_argument("--keys", default="sim_devices.json")
    parser.add_argument("--loop", action="store_true", help="keep sending every 15 seconds")
    parser.add_argument("--demo", action="store_true", help="steady data, then a sudden weight drop")
    args = parser.parse_args()

    url = urllib.parse.urlparse(args.url)
    if url.scheme != "https" and url.hostname not in ("127.0.0.1", "localhost"):
        sys.exit("Refusing to send keys over plain HTTP to a remote server. Use https://")

    keys = load_keys(args.keys)
    shared = os.environ.get("DEVICE_INGEST_KEY", "")
    devices = args.device or list(keys)
    if not devices:
        sys.exit("No devices. Use --device ID, or create sim_devices.json.")

    if args.demo:
        return demo(args.url.rstrip("/"), devices[0], keys.get(devices[0]) or shared)

    while True:
        results = [send_reading(args.url.rstrip("/"), d, keys.get(d) or shared) for d in devices]
        if not args.loop:
            sys.exit(0 if all(results) else 1)
        time.sleep(15)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
