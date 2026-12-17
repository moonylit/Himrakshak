#!/usr/bin/env python3
"""Seed the demo farms through the real API (POST /farms), so it also tests the API.

Usage:
    python scripts/seed_farms.py --api-url https://<api-id>.execute-api.ap-south-1.amazonaws.com/prod
    API_URL=https://... python scripts/seed_farms.py
    python scripts/seed_farms.py --dry-run          # print what would be sent

Safe to run twice: a farm whose name and village already exist is skipped.
Needs only the Python standard library.
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request

# Cold places across the north Indian plains and hills, with frost-sensitive crops.
# Kullu sits in a high Himachal valley where December nights often fall near
# freezing, so the live forecast is likely to show a real frost pin in a demo.
DEMO_FARMS = [
    {"name": "Gurpreet Singh", "village": "Moga", "crop": "potato", "lat": 30.8165, "lon": 75.1717},       # Punjab
    {"name": "Ramesh Thakur", "village": "Mandi", "crop": "peas", "lat": 31.7084, "lon": 76.9320},         # Himachal Pradesh
    {"name": "Sunita Devi", "village": "Hisar", "crop": "chickpea", "lat": 29.1492, "lon": 75.7217},       # Haryana
    {"name": "Anil Tyagi", "village": "Meerut", "crop": "vegetables", "lat": 28.9845, "lon": 77.7064},     # west Uttar Pradesh
    {"name": "Mahendra Choudhary", "village": "Sikar", "crop": "mustard", "lat": 27.6094, "lon": 75.1399},  # Rajasthan
    {"name": "Pushpa Thakur", "village": "Kullu", "crop": "wheat", "lat": 31.9579, "lon": 77.1095},         # Himachal Pradesh, high valley
]


def call(method, url, body=None, timeout=15):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            return res.status, json.loads(res.read() or b"null")
    except urllib.error.HTTPError as exc:
        try:
            payload = json.loads(exc.read() or b"null")
        except json.JSONDecodeError:
            payload = None
        return exc.code, payload


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--api-url", default=os.environ.get("API_URL", ""),
                        help="API base URL (the ApiUrl stack output); defaults to $API_URL")
    parser.add_argument("--dry-run", action="store_true", help="print the farms without calling the API")
    args = parser.parse_args(argv)

    if args.dry_run:
        for farm in DEMO_FARMS:
            print("POST /farms", json.dumps(farm, ensure_ascii=False))
        return 0

    base = args.api_url.rstrip("/")
    if not base.startswith(("https://", "http://127.0.0.1", "http://localhost")):
        parser.error("give the API URL with --api-url or API_URL (the ApiUrl stack output)")

    status, existing = call("GET", f"{base}/farms")
    if status != 200 or not isinstance(existing, list):
        print(f"GET /farms failed with {status}: {existing}", file=sys.stderr)
        return 1
    seen = {(f.get("name"), f.get("village")) for f in existing}

    failures = 0
    for farm in DEMO_FARMS:
        label = f"{farm['name']} ({farm['village']}, {farm['crop']})"
        if (farm["name"], farm["village"]) in seen:
            print(f"skip    {label}: already there")
            continue
        status, body = call("POST", f"{base}/farms", farm)
        if status == 201:
            print(f"created {label}: {body['farmId']}")
        else:
            failures += 1
            print(f"FAILED  {label}: {status} {body}", file=sys.stderr)

    status, farms = call("GET", f"{base}/farms")
    print(f"GET /farms now returns {len(farms) if isinstance(farms, list) else '?'} farm(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
