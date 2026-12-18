# हिमरक्षक · Himrakshak

**Hindi voice frost alerts for farmers, built on AWS.**

Every evening Himrakshak checks tonight's forecast for each farm. If frost is likely, it writes 3 short Hindi tips, turns them into a voice note and shows the farm on a map in red or amber.

Built for **WeMakeDevs × AWS Winter Hacks** (17 to 20 December 2026) by Ayaan and Rohan.

| | |
|---|---|
| 🎥 **Demo video** | **[TODO before submit: YouTube link]** |
| 🌐 **Live app** | **[TODO before submit: Amplify URL, or "run it locally" below]** |
| 📝 **Writeup** | [docs/WRITEUP.md](docs/WRITEUP.md) |

<!-- TODO before submit: add a phone screenshot of the map with red and amber pins, e.g. docs/screenshot.png -->

**In one line:** EventBridge Scheduler → Step Functions → Lambda reads tonight's forecast → Amazon Bedrock writes 3 Hindi steps → Amazon Polly speaks them → the farmer taps ▶ सुनें on an Amazon Location map hosted on Amplify.

## The problem

A few nights of ground frost can undo a whole season. In January 2023 a cold spell hit north India's winter crops:

- **Haryana:** in Mahendragarh district, the agriculture department's first survey found frost losses on 87,000 of the 95,000 hectares sown with mustard ([The Tribune, 20 Jan 2023](https://www.tribuneindia.com/news/haryana/frost-damages-90-mustard-in-mahendragarh-471990)).
- **Rajasthan:** the state's joint director of agriculture (statistics) estimated that about 25% of the sown mustard was affected after a spell of rain, hail and ground frost ([Down To Earth, 30 Jan 2023](https://www.downtoearth.org.in/agriculture/rain-frost-damage-acres-of-mustard-crop-sown-this-rabi-season-87375)).
- **Punjab:** a potato farmer in Jalandhar district said his late-variety crop had turned black, with 80% damage ([Down To Earth, 20 Jan 2023](https://www.downtoearth.org.in/climate-change/frost-causes-heavy-damage-to-potato-vegetable-crops-in-north-india-87256)).

The standard frost advice is cheap: a light irrigation in the evening, covering nurseries and young plants, and smoke at the field edges. It only helps if the farmer knows in time, for their own field, in words they can simply listen to.

**Himrakshak** checks each farm's forecast every evening and, when frost is likely, sends the farmer a short Hindi voice note with what to do tonight.

## What you can do in the app

- **See tonight's risk on a map:** every farm is a pin, red for severe frost, amber for risk and green for safe.
- **Hear the alert:** tap **▶ सुनें** on a farm to play its Hindi voice note (Amazon Polly, voice Kajal). Without a voice note, the phone reads the Hindi lines aloud.
- **Check the live forecast:** each farm shows tonight's lowest temperature from Open-Meteo, fetched in one small request and kept for 30 minutes to save data.
- **Add a farm:** tap its spot on the map and fill in three fields.
- **Run now:** start the whole pipeline on demand instead of waiting for 6 PM.

## How it works

![Himrakshak architecture](docs/architecture.png)

1. Farms are added on the map (name, village, crop and location) and saved in DynamoDB.
2. At **6 PM IST** every day, EventBridge Scheduler starts a Step Functions workflow. **Run now** in the app starts the same workflow on demand.
3. For each farm it takes tonight's lowest temperature (6 PM to 8 AM IST) from Open-Meteo and sets the level:

   | Tonight's minimum | Level | Pin | Voice note |
   |---|---|---|---|
   | 0°C or below | severe | red | yes |
   | above 0°C, up to 2°C | risk | amber | yes |
   | above 2°C | safe | green | no |

4. Amazon Bedrock (Nova Lite) rewrites standard frost advice into 3 simple Hindi lines for that crop. If Bedrock is unavailable, fixed Hindi lines are used instead.
5. Amazon Polly reads the alert aloud in Hindi (neural voice Kajal) and the MP3 is saved to S3.
6. The app shows each farm's pin colour, the Hindi lines and a player for the voice note.

## AWS services

| Service | What it does here |
|---|---|
| AWS Lambda (Python 3.12) | Farm API, alert API and each workflow step |
| Amazon API Gateway (HTTP API) | The JSON API the app calls |
| Amazon DynamoDB | `Farms` and `Alerts` tables, on-demand billing |
| AWS Step Functions | The nightly pipeline: forecast, advice, voice, save, 5 farms at a time |
| Amazon EventBridge Scheduler | Runs the pipeline at 6 PM IST every day |
| Amazon Bedrock (Nova Lite, APAC profile) | Simple Hindi advice for the farmer's crop |
| Amazon Polly | Hindi voice notes |
| Amazon S3 | Voice notes, shared through 1-hour presigned links, deleted after 30 days |
| Amazon Location Service | The map (Standard style, API key) |
| AWS Amplify Hosting | Hosts the React app and redeploys on every push to `main` |
| AWS SAM | All backend infrastructure as code |

Everything runs in **Asia Pacific (Mumbai), `ap-south-1`**.

## Built to keep working

- **Advice never goes missing:** Bedrock's output is checked (exactly 3 lines, mostly Devanagari, each under 15 words). If it fails the check, fixed Hindi tips are used, and the alert card says which one the farmer got.
- **No invented farming advice:** the model only rewrites a fixed list of standard frost practices.
- **One bad farm doesn't stop the rest:** each step retries twice, then the failure is logged and the other farms finish.
- **Safe to run twice:** alerts are keyed by farm and date, so a second run replaces that day's alert.
- **Works on a cheap phone:** the voice note falls back to the phone's own Hindi voice, then to text on screen; the live forecast is one small request cached for 30 minutes.

## Repo layout

```
backend/    SAM template, Lambdas (src/farms, src/alerts, src/common), state machine, seed script, tests
frontend/   React + Vite app (MapLibre GL JS with Amazon Location)
docs/       Architecture diagram and writeup
amplify.yml Amplify Hosting build settings (app root: frontend)
```

## Deploy it

You need an AWS account, the [AWS CLI](https://docs.aws.amazon.com/cli/) signed in, [AWS SAM CLI](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html), Python 3.12 and Node.js 20 or newer.

### 1. Backend

```bash
cd backend
sam build
sam deploy            # samconfig.toml sets the stack name and region ap-south-1
```

Copy the `ApiUrl` output (it ends in `/prod`), then add the demo farms:

```bash
python3 scripts/seed_farms.py --api-url https://<api-id>.execute-api.ap-south-1.amazonaws.com/prod
curl https://<api-id>.execute-api.ap-south-1.amazonaws.com/prod/farms
```

### 2. Map key

In the Amazon Location console (Mumbai), create an **API key** with **Maps** permissions. Limit its referrers to your Amplify domain and `http://localhost:5173/*`.

### 3. Frontend on Amplify Hosting

1. In the Amplify console (Mumbai), choose **Deploy an app**, connect this GitHub repo and the `main` branch.
2. Tick **My app is a monorepo** and set the app root to `frontend`. Amplify reads `amplify.yml`.
3. Add these environment variables:

   | Name | Value |
   |---|---|
   | `VITE_API_URL` | the `ApiUrl` output |
   | `VITE_LOCATION_KEY` | the Location API key |
   | `AMPLIFY_MONOREPO_APP_ROOT` | `frontend` (Amplify usually adds this itself) |

4. Once Amplify gives you the app URL, allow it in the API's CORS settings and deploy the backend again:

   ```bash
   cd backend
   sam deploy --parameter-overrides AppOrigin=https://main.<app-id>.amplifyapp.com
   ```

### Run the app locally

```bash
cd frontend
npm ci
cp .env.example .env.local   # leave VITE_API_URL empty for mock data
npm run dev                  # http://localhost:5173
```

With `VITE_API_URL` empty the app runs on `src/mock.json`, so it works before the backend is deployed; the live forecast line and the phone voice still work. Without `VITE_LOCATION_KEY` it shows a basic preview map.

### Tests

```bash
cd backend
python3 -m pip install -r requirements-dev.txt
python3 -m pytest
sam validate --lint
cd ../frontend && npm test
```

## API

Base URL: `https://<api-id>.execute-api.ap-south-1.amazonaws.com/prod`. Errors look like `{ "error": "message" }`.

| Method and path | Request | Response |
|---|---|---|
| `POST /farms` | `{ "name", "village", "crop", "lat", "lon" }` | `201 { "farmId" }` |
| `GET /farms` | none | `200 [ { "farmId", "name", "village", "crop", "lat", "lon", "lastLevel", "lastMinTempC", "lastAlertDate" } ]` |
| `GET /alerts?farmId=…` | none | `200 [ { "date", "minTempC", "level", "textHi", "audioUrl", "source" } ]`, newest first, at most 7 |
| `POST /run` | `{}` or `{ "farmId" }` | `202 { "executionArn", "startedAt" }` |
| `GET /run/status?executionArn=…` | none | `200 { "status" }` |

`POST /farms` checks that `name` and `village` are 1 to 60 characters, `lat` is 6 to 37 and `lon` is 68 to 98 (India).

## Team

- **Ayaan** ([@moonylit](https://github.com/moonylit)): farms, API, app, map, README and diagram
- **Rohan** ([@rohanmoholkar](https://github.com/rohanmoholkar)): alert engine, Bedrock, Polly, Step Functions, schedule and writeup

## AI tools used

- **Amazon Bedrock (Nova Lite)** and **Amazon Polly (Kajal)** run inside the app, for the Hindi advice and voice notes.
- **Claude (Anthropic)**, through Claude Code and the Claude app, helped plan the build and write much of the code, tests and docs. We reviewed and merged every change.

## Credits

- Weather data by [Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0)
- Maps by Amazon Location Service, rendered with [MapLibre GL JS](https://maplibre.org/)
- Hindi font: Noto Sans Devanagari
