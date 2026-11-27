## New Feature — AI Image Detection

Check whether an image is AI-generated with ai_detect.py. The lightweight Python client uploads a local image to PrivacyLeak’s public API and displays AI-generation probability, Deepfake scores, and likely generation models when available. Supports quota checks and raw JSON output, with no API key or additional Python dependencies required.

See the [AI Image Detection guide](AI_DETECTION.md) for usage instructions.

# AI Image Detector

Open-source CLI for [PrivacyLeak](https://privacyleak.ai/ai-detection). It tells you whether a photo is **AI-generated**.

**This repo is a client, not a model.** No neural net and no API key live here. `ai_detect.py` POSTs the image to PrivacyLeak; PrivacyLeak calls a **paid** detector and returns the score. Quota is enforced on the server — editing the script does not add free uses.

Live endpoint:

```text
https://privacyleak.ai/api/public/v1/ai-detect-oss
```

---

## Free quota

| Limit | Value | When exceeded |
| --- | --- | --- |
| Per public IP | **10 / day** | HTTP `429`, `errorCode=OSS_IP_DAILY_LIMIT` |
| All IPs combined | **500 / day** | HTTP `429`, `errorCode=OSS_GLOBAL_DAILY_LIMIT` |

More checks: https://privacyleak.ai/ai-detection

Do not rotate proxies to farm free calls. The shared 500/day pool is the hard ceiling.

---

## 1. Command-line client (recommended)

Requires **Python 3.9+**. No `pip install` (stdlib only).

```bash
git clone <this-repo>
cd oss-ai-detector

python ai_detect.py --quota
python ai_detect.py photo.jpg
python ai_detect.py photo.jpg --json
```

Windows:

```bat
python ai_detect.py C:\Users\you\Desktop\photo.jpg
```

Example success output:

```text
AI-generated: YES — 82%
Deepfake: 3%
Likely models: flux 40%
Quota: 9 / 10 left for this IP today
Shared pool: 499 / 500 left today
Full report / more checks: https://privacyleak.ai/ai-detection
```

| Flag | Meaning |
| --- | --- |
| `photo.jpg` | Local image (jpeg / png / webp / gif / bmp, max 4MB) |
| `--quota` | Show remaining quota only (does **not** consume a detection) |
| `--json` | Print the raw API JSON |
| `--api URL` | Override endpoint (testing only) |

`--quota` does not consume a free detection. A successful `photo.jpg` run consumes **1**.

---

## 2. HTTP API (same endpoint)

No API key. No login. `Content-Type: application/json`.

### GET — remaining quota (free, no consume)

```bash
curl -s https://privacyleak.ai/api/public/v1/ai-detect-oss
```

```json
{
  "free": true,
  "source": "oss-cli",
  "upgradeUrl": "https://privacyleak.ai/ai-detection",
  "ipDaily": 10,
  "globalDaily": 500,
  "remainingFree": 10,
  "remainingGlobal": 500
}
```

| Field | Meaning |
| --- | --- |
| `remainingFree` | Detections left **today for this public IP** |
| `remainingGlobal` | Detections left today for everyone on this channel |
| `upgradeUrl` | Website for extra checks |

### POST — detect an image (consumes 1 if successful)

Body: send `imageBase64` **or** `imageUrl`.

| Field | Required | Notes |
| --- | --- | --- |
| `imageBase64` | one of two | Raw base64 or `data:image/jpeg;base64,...` |
| `imageUrl` | one of two | Public **https** image URL (no localhost / private IPs) |
| `mimeType` | no | Default `image/jpeg` |
| `fileName` | no | Log label only |

Linux:

```bash
B64=$(base64 -w0 photo.jpg)

curl -s -X POST https://privacyleak.ai/api/public/v1/ai-detect-oss \
  -H "Content-Type: application/json" \
  -d "{\"imageBase64\":\"${B64}\",\"mimeType\":\"image/jpeg\",\"fileName\":\"photo.jpg\"}"
```

Windows PowerShell:

```powershell
$b64 = [Convert]::ToBase64String([IO.File]::ReadAllBytes("photo.jpg"))
$body = @{ imageBase64 = $b64; mimeType = "image/jpeg"; fileName = "photo.jpg" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "https://privacyleak.ai/api/public/v1/ai-detect-oss" `
  -ContentType "application/json" -Body $body
```

Success (truncated):

```json
{
  "free": true,
  "cost": 0,
  "isAiGenerated": true,
  "aiProbability": 82,
  "models": [{ "name": "flux", "score": 0.4 }],
  "remainingFree": 9,
  "remainingGlobal": 499,
  "upgradeUrl": "https://privacyleak.ai/ai-detection",
  "source": "oss-cli"
}
```

| Field | Meaning |
| --- | --- |
| `isAiGenerated` | `true` if AI score ≥ 0.5 |
| `aiProbability` | 0–100 integer percent |
| `models` | Guessed generators, highest score first |
| `remainingFree` | This IP’s remaining count **after** this call |

### Status codes

| Status | Meaning |
| --- | --- |
| `200` | OK |
| `400` | Missing / invalid image, or unsafe `imageUrl` |
| `413` | Image larger than 4MB |
| `429` | IP hit 10 or global hit 500 |
| `502` | Upstream detector failed (**not counted**) |
| `503` | Detector not configured |

`429` example:

```json
{
  "error": "This IP has used today's 10 free detections. Continue on the website for more checks.",
  "errorCode": "OSS_IP_DAILY_LIMIT",
  "used": 10,
  "limit": 10,
  "remainingFree": 0,
  "upgradeUrl": "https://privacyleak.ai/ai-detection"
}
```

Global cap uses `errorCode=OSS_GLOBAL_DAILY_LIMIT` and `limit=500`.

---

## What this is / is not

- **Is:** a thin client for PrivacyLeak’s AI-image authenticity check
- **Is not:** face search, leak search, NSFW search, or a local model
- **Is not:** unlimited free inference

## Privacy

The image is uploaded to PrivacyLeak for a one-shot detection. Do not send photos you are not allowed to process.

## License

The client script is provided as-is for the public PrivacyLeak endpoint.  
The detection service itself is a commercial product of PrivacyLeak.
