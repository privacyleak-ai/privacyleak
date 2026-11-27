#!/usr/bin/env python3
"""PrivacyLeak OSS client: detect whether an image is AI-generated.

This script has no API key and no local model. It posts the image to
PrivacyLeak's public endpoint. Free quota is enforced on the server:
10 detections per public IP per day, 500 detections per day across all IPs.
"""

from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
import sys
import urllib.error
import urllib.request

DEFAULT_API = "https://privacyleak.ai/api/public/v1/ai-detect-oss"
MAX_BYTES = 4 * 1024 * 1024
UA = "PrivacyLeak-OSS/1.0"


def die(msg: str, code: int = 1) -> None:
    print(msg, file=sys.stderr)
    raise SystemExit(code)


def read_image(path: str) -> tuple[bytes, str, str]:
    if not os.path.isfile(path):
        die(f"File not found: {path}")
    with open(path, "rb") as f:
        data = f.read()
    if not data:
        die("Image is empty")
    if len(data) > MAX_BYTES:
        die("Image exceeds 4MB")
    mime, _ = mimetypes.guess_type(path)
    if not mime or not mime.startswith("image/"):
        mime = "image/jpeg"
    return data, mime, os.path.basename(path)


def request_json(method: str, url: str, body: dict | None = None) -> tuple[int, dict]:
    payload = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        method=method,
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "User-Agent": UA,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as res:
            raw = res.read().decode("utf-8")
            data = json.loads(raw) if raw else {}
            return res.status, data
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8", errors="replace")
        try:
            data = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            data = {"error": raw or err.reason}
        return err.code, data
    except urllib.error.URLError as err:
        die(f"Network error: {err.reason}")


def print_quota(data: dict) -> None:
    remaining = data.get("remainingFree")
    global_left = data.get("remainingGlobal")
    ip_daily = data.get("ipDaily", 10)
    global_daily = data.get("globalDaily", 500)
    print(f"Quota: {remaining} / {ip_daily} left for this IP today")
    print(f"Shared pool: {global_left} / {global_daily} left today")


def print_result(data: dict) -> None:
    is_ai = data.get("isAiGenerated")
    prob = data.get("aiProbability")
    label = "YES" if is_ai else "NO"
    print(f"AI-generated: {label} — {prob}%")
    deepfake = data.get("type", {}).get("deepfake") if isinstance(data.get("type"), dict) else None
    if isinstance(deepfake, (int, float)):
        print(f"Deepfake: {round(deepfake * 100)}%")
    models = data.get("models") or []
    if models:
        top = ", ".join(
            f"{m.get('name')} {round(float(m.get('score') or 0) * 100)}%"
            for m in models[:3]
            if isinstance(m, dict)
        )
        if top:
            print(f"Likely models: {top}")
    print_quota(data)
    upgrade = data.get("upgradeUrl") or "https://privacyleak.ai/ai-detection"
    print(f"Full report / more checks: {upgrade}")


def print_limit(data: dict) -> None:
    err = data.get("error") or "Free quota reached"
    print(err, file=sys.stderr)
    print_quota({**data, "remainingFree": data.get("remainingFree", 0)})
    upgrade = data.get("upgradeUrl") or "https://privacyleak.ai/ai-detection"
    print(f"Continue here: {upgrade}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Detect whether an image is AI-generated (PrivacyLeak free quota)."
    )
    parser.add_argument("image", nargs="?", help="Path to a local image file")
    parser.add_argument(
        "--quota",
        action="store_true",
        help="Only show remaining free detections for this IP",
    )
    parser.add_argument(
        "--api",
        default=os.environ.get("PRIVACYLEAK_AI_DETECT_URL", DEFAULT_API),
        help="Override API URL (for testing)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Print the raw JSON response",
    )
    args = parser.parse_args()

    if args.quota:
        status, data = request_json("GET", args.api)
        if args.as_json:
            print(json.dumps(data, indent=2, ensure_ascii=False))
        else:
            print_quota(data)
            if data.get("error"):
                print(data["error"], file=sys.stderr)
        raise SystemExit(0 if status < 400 else 1)

    if not args.image:
        parser.print_help()
        raise SystemExit(2)

    blob, mime, name = read_image(args.image)
    status, data = request_json(
        "POST",
        args.api,
        {
            "imageBase64": base64.b64encode(blob).decode("ascii"),
            "mimeType": mime,
            "fileName": name,
        },
    )
    if args.as_json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        raise SystemExit(0 if status < 400 else 1)

    if status == 429:
        print_limit(data)
        raise SystemExit(2)
    if status >= 400:
        die(data.get("error") or f"HTTP {status}", 1)
    print_result(data)


if __name__ == "__main__":
    main()
