# Himrakshak Roadmap

> This is the plan we built from, kept as a record. Some early ideas changed along the way (for example, the crop advice now comes from published advisories, alerts go out at 6 AM and 6 PM, and voice notes come in 10 languages). The [README](README.md) describes what was built.

**Himrakshak** sends Hindi voice frost alerts to farmers. Every evening it checks tonight's forecast for each farm. If frost is likely, it writes 3 short Hindi tips, turns them into a voice note and shows the farm on a map.

**Update, Dec 18:** farmers now use Himrakshak on **WhatsApp**. They sign up by sharing a location pin and saying their crop in a Hindi voice note, and the evening voice alert arrives in the same chat. The website stays as the map dashboard for officers and the judges. Section 9 has the flow and **Rohan's WhatsApp to-do list**.

**Event:** WeMakeDevs × AWS Winter Hacks.
**Hard deadline:** Sun Dec 20, midnight IST.
**Our target:** submitted by Dec 20, 10 PM IST.

| Person | Who | Owns |
|---|---|---|
| **Person 1** | **Rohan** | **Alert engine**: forecast, Bedrock Hindi tips, Polly voice, Step Functions pipeline, daily schedule, alert API, alert card and Run now button, writeup |
| **Person 2** | **Ayaan** | **Farms and app**: repo and SAM skeleton, DynamoDB, farm API, demo farms, React app on Amplify, Location map, add-farm form, layout, README and diagram |
| **Both** | | Registration, API contract, full-flow test, demo video, making the repo public, submission |
| **WhatsApp (Dec 18)** | **Rohan** and **Ayaan** | Rohan: Meta setup, secrets, webhook, phone tests. Ayaan: WhatsApp code PR, deploy. Details in section 9 |

---

## 1. Ground rules

1. **Region:** everything runs in **Asia Pacific (Mumbai), `ap-south-1`**. Check the region picker before creating anything.
2. **Stack:**
   - Python 3.12 Lambdas.
   - AWS SAM for infrastructure.
   - React + Vite frontend on Amplify Hosting.
   - MapLibre GL JS with an Amazon Location map.
3. **AI model:** Bedrock **Nova Lite** through the Asia profile: `apac.amazon.nova-lite-v1:0`. Mumbai has no in-region copy, so this profile is the only way.
   - If Bedrock is blocked on our account, the **fixed Hindi lines** are used and the build carries on.
4. **One AWS account:** Ayaan's, which is the root login.
   - Ayaan creates an IAM user for Rohan, with console and CLI access, so Rohan never needs the root login.
   - Nobody shares the root password.
5. **No secrets in Git:**
   - The Location API key goes in `frontend/.env.local`, which is git-ignored; Amplify gets it as an environment variable.
   - AWS keys never go in the repo.
   - The Meta access token, app secret and webhook verify token go only into **SSM Parameter Store** (section 9.4). Never in Git, the chat, screenshots or the demo video.
6. **Repo history:**
   - The first commit must be after Dec 17, 8 AM IST. No code from older projects.
   - The repo is private now and **must be public before we submit**.
7. **Branches:**
   - Rohan works on `p1-alert-engine` and Ayaan on `p2-farms-app`.
   - Merge into `main` through pull requests, and keep PRs small.
   - Pull `main` before starting work each session.
8. **Budget:** Ayaan sets an AWS budget alert at US$10 on day one.

---

## 2. Repo layout and who owns each file

```
himrakshak/
├── README.md                         P2 (Ayaan)
├── ROADMAP.md                        both
├── docs/
│   ├── architecture.png              P2 (Ayaan)
│   └── WRITEUP.md                    P1 (Rohan)
├── backend/
│   ├── template.yaml                 P2 owns the file and the "FARMS" section,
│   │                                 P1 owns the "ALERT ENGINE" section
│   ├── samconfig.toml                P2
│   ├── statemachine/
│   │   └── himrakshak.asl.json       P1
│   ├── src/
│   │   ├── common/                   P2 (shared helpers, P1 may add)
│   │   │   ├── db.py                 table names from env vars
│   │   │   └── http.py               JSON + CORS response helper
│   │   ├── farms/                    P2
│   │   │   ├── create_farm.py        POST /farms
│   │   │   └── list_farms.py         GET /farms
│   │   └── alerts/                   P1
│   │       ├── load_farms.py         step: read farms for the run
│   │       ├── forecast.py           step: Open-Meteo, then the level
│   │       ├── advice.py             step: Bedrock Hindi lines, with fallback
│   │       ├── fallback_lines.py     fixed Hindi lines
│   │       ├── voice.py              step: Polly MP3 to S3
│   │       ├── save_alert.py         step: write Alerts, update Farms.last*
│   │       ├── get_alerts.py         GET /alerts
│   │       ├── run_now.py            POST /run
│   │       └── run_status.py         GET /run/status
│   └── scripts/
│       └── seed_farms.py             P2
└── frontend/
    ├── .env.example                  P2 (VITE_API_URL, VITE_LOCATION_KEY)
    ├── index.html                    P2
    └── src/
        ├── api.js                    P2 (real calls + mock mode)
        ├── mock.json                 P2 (fake data in the contract's shape)
        ├── App.jsx                   P2
        ├── components/
        │   ├── FarmMap.jsx           P2
        │   ├── FarmForm.jsx          P2
        │   ├── FarmList.jsx          P2
        │   ├── AlertCard.jsx         P1
        │   └── RunNowButton.jsx      P1
        └── styles.css                P2
```

**Rules for shared files:**
- **`template.yaml`:** keep two clearly marked sections, `# ===== FARMS (P2) =====` and `# ===== ALERT ENGINE (P1) =====`. Each person edits only their own section. Shared parts (Globals, Outputs, the API) are changed by telling the other person first.
- **Frontend:** P1's components use only the functions in `api.js`. If P1 needs a new API function, P1 adds it to `api.js` in the same PR as the component and tells P2.

---

## 3. Data model (DynamoDB, on-demand billing)

**Table `Farms`.** P2 creates it. P1 updates the three `last*` fields.

| Field | Type | Notes |
|---|---|---|
| `farmId` | S (partition key) | uuid4 |
| `name` | S | farmer or farm name |
| `village` | S | |
| `crop` | S | e.g. potato, mustard, wheat, peas |
| `lat`, `lon` | N | 4 decimal places is enough |
| `createdAt` | S | ISO time |
| `lastLevel` | S | `severe`, `risk`, `safe`; empty until the first run |
| `lastMinTempC` | N | |
| `lastAlertDate` | S | `YYYY-MM-DD` (IST date) |

**Table `Alerts`.** P1 creates it.

| Field | Type | Notes |
|---|---|---|
| `farmId` | S (partition key) | |
| `date` | S (sort key) | `YYYY-MM-DD`, IST date of the evening run |
| `minTempC` | N | tonight's lowest forecast temperature |
| `level` | S | `severe`, `risk`, `safe` |
| `textHi` | L of S | 3 Hindi lines (1 line for `safe`) |
| `audioKey` | S | S3 key of the MP3; empty for `safe` |
| `source` | S | `bedrock` or `fallback` |
| `createdAt` | S | ISO time |

**S3 bucket** (P1): `himrakshak-audio-<account-id>`. It's private, objects are read only through presigned URLs, and a 30-day lifecycle rule deletes old audio.

---

## 4. Risk rule

Tonight's minimum is the lowest hourly forecast temperature from 6 PM today to 8 AM tomorrow, IST.

| Tonight's minimum | `level` | Pin colour | Voice note? |
|---|---|---|---|
| 0°C or below | `severe` | red `#D32F2F` | yes |
| above 0°C, up to 2°C | `risk` | amber `#F9A825` | yes |
| above 2°C | `safe` | green `#2E7D32` | no |

---

## 5. API contract (frozen once both agree; change it only after telling each other)

Base URL: `https://<api-id>.execute-api.ap-south-1.amazonaws.com/prod`

All responses are JSON, with CORS allowed for the Amplify domain and `http://localhost:5173`. Errors look like `{ "error": "message" }`, with status 400 or 500.

| Method and path | Owner | Request | Response |
|---|---|---|---|
| `POST /farms` | P2 | `{ "name", "village", "crop", "lat", "lon" }` | `201 { "farmId" }` |
| `GET /farms` | P2 | none | `200 [ { "farmId","name","village","crop","lat","lon","lastLevel","lastMinTempC","lastAlertDate" } ]` |
| `GET /alerts?farmId=…` | P1 | none | `200 [ { "date","minTempC","level","textHi":[…],"audioUrl","source" } ]` newest first, at most 7; `audioUrl` is a presigned link valid for 1 hour, or `null` |
| `POST /run` | P1 | `{}` for all farms, or `{ "farmId" }` for one | `202 { "executionArn","startedAt" }` |
| `GET /run/status?executionArn=…` | P1 | none | `200 { "status": "RUNNING" or "SUCCEEDED" or "FAILED" }` |

**Validation for `POST /farms`:**
- `name` and `village` are each 1 to 60 characters.
- `lat` is from 6 to 37, and `lon` is from 68 to 98, which covers India.
- `crop` is any short text.

---

## 6. Person 1: Rohan, alert engine

### P1.1 Account checks (first thing)
- [ ] Log in with the IAM user that Ayaan made. Region: Mumbai.
- [ ] In CloudShell, run the Polly test:
  ```
  aws polly synthesize-speech --region ap-south-1 --engine neural --voice-id Kajal --language-code hi-IN --output-format mp3 --text "आज रात पाला पड़ने का खतरा है" test.mp3 && ls -l test.mp3
  ```
- [ ] Run the Bedrock test:
  ```
  aws bedrock-runtime converse --region ap-south-1 --model-id apac.amazon.nova-lite-v1:0 --messages '[{"role":"user","content":[{"text":"Give 3 short lines of frost advice for a potato farmer, in Hindi."}]}]' --query 'output.message.content[0].text' --output text
  ```
- **Done when:** both results are posted in the team chat. If Bedrock fails, tell Ayaan, then build `advice.py` to use the fallback lines only.

### P1.2 Fixed Hindi lines (`fallback_lines.py`)
- [ ] 3 lines for `risk` and 3 for `severe`, plus 1 line for `safe`.
- [ ] Base them on standard frost advice:
  - light irrigation in the evening
  - cover nurseries and young plants
  - smoke or burn crop waste at field edges at night (where local rules allow)
  - don't spray or add fertilizer during frost
- [ ] Each line is under 15 words, in simple Hindi.
- **Done when:** the lines are reviewed by both of you and sound natural when Polly reads them.

### P1.3 `forecast.py` (step)
- [ ] Input: one farm. Output: the farm plus `minTempC` and `level`.
- [ ] Call `https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&hourly=temperature_2m&timezone=Asia%2FKolkata&forecast_days=2`.
- [ ] Take the minimum from 18:00 today to 08:00 tomorrow, then apply the risk rule (section 4).
- [ ] 5-second timeout. On failure, raise, so Step Functions retries.
- **Done when:** a unit test with a saved sample response gives the right level for -1°C, 1.5°C and 4°C.

### P1.4 `advice.py` (step)
- [ ] Skip when `level` is `safe`, using the 1 safe line.
- [ ] Call Bedrock `converse` with `modelId = apac.amazon.nova-lite-v1:0`, `temperature 0.3` and `maxTokens 250`.
  - Prompt: "Rewrite only these tips in simple Hindi for a {crop} farmer. Exactly 3 lines, each under 15 words. Do not add new advice." Then the fixed lines for that level.
- [ ] Check the output: exactly 3 non-empty lines, mostly in Devanagari. If the check fails or Bedrock errors, use the fallback lines.
- [ ] Set `source` to `bedrock` or `fallback`.
- [ ] IAM: allow `bedrock:InvokeModel` on two resources:
  - `arn:aws:bedrock:ap-south-1:<account>:inference-profile/apac.amazon.nova-lite-v1:0`
  - `arn:aws:bedrock:*::foundation-model/amazon.nova-lite-v1:0`
- **Done when:** 3 runs give 3 clean Hindi lines each, and a forced error (wrong model ID) falls back without crashing.

### P1.5 `voice.py` (step)
- [ ] Skip when `level` is `safe`.
- [ ] Text: "नमस्ते {name} जी। आज रात {village} में तापमान {minTempC} डिग्री तक गिर सकता है।" followed by the 3 lines.
- [ ] Polly `synthesize_speech` with Engine `neural`, VoiceId `Kajal`, LanguageCode `hi-IN` and OutputFormat `mp3`.
- [ ] Save to `s3://himrakshak-audio-<account>/audio/{farmId}/{date}.mp3`. Return `audioKey`.
- **Done when:** the MP3 plays in a browser and reads the numbers and village name correctly.

### P1.6 `save_alert.py` (step)
- [ ] Write the row to `Alerts`, then update `Farms.lastLevel`, `lastMinTempC` and `lastAlertDate`.
- [ ] Running twice on the same day overwrites that day's row (same keys), and never duplicates it.
- **Done when:** after a run, `GET /farms` shows the new `lastLevel` for every farm.

### P1.7 Step Functions pipeline (`himrakshak.asl.json`)
- [ ] `LoadFarms`: reads all farms, or one if `farmId` is given.
- [ ] Then a `Map` over farms, with max concurrency 5: `Forecast`, then `Advice`, then `Voice`, then `SaveAlert`.
- [ ] Each Task retries 2 times with backoff. A `Catch` on each farm logs the error and moves on, so one bad farm doesn't fail the run.
- [ ] Standard workflow. Defined in your section of `template.yaml`.
- **Done when:** a run with the 5 seeded farms shows all green in the Step Functions console graph. Take a screenshot for the video.

### P1.8 Daily schedule
- [ ] EventBridge Scheduler: `cron(0 18 * * ? *)` with `ScheduleExpressionTimezone: Asia/Kolkata`, targeting the state machine.
- **Done when:** the schedule shows as enabled, with its next run at 6 PM IST. Optional: set a test schedule 5 minutes ahead and watch it fire.

### P1.9 Alert API
- [ ] `GET /alerts`, `POST /run` and `GET /run/status`, as in section 5.
- [ ] `get_alerts.py` makes presigned URLs, valid for 1 hour.
- [ ] `run_now.py` starts an execution. `run_status.py` calls `DescribeExecution`.
- **Done when:** the curl examples below work against the deployed API.
  ```
  curl -X POST $API/run -d '{}'
  curl "$API/run/status?executionArn=..."
  curl "$API/alerts?farmId=..."
  ```

### P1.10 Frontend: `AlertCard.jsx` and `RunNowButton.jsx`
- [ ] **AlertCard:**
  - Big temperature, coloured level badge, 3 Hindi lines and an `<audio controls>` player.
  - Shows "No alert yet" when the farm has no alerts.
- [ ] **RunNowButton:**
  - Calls `POST /run`, then polls `/run/status` every 3 seconds, for up to 2 minutes.
  - Shows a spinner, then "Done" or an error message, and triggers a refresh of farms and alerts.
- [ ] Use the shared font and colours from `styles.css`.
- **Done when:** clicking Run now on the live app turns at least one pin red or amber and the audio plays in the card.

### P1.11 Writeup (`docs/WRITEUP.md`, pasted into the form)
- [ ] Problem: frost destroys standing crops in north India within one night, and alerts are rarely in the farmer's language or in voice.
- [ ] What we built.
- [ ] Where AWS fits, one line per service.
- [ ] **AI tools used**, all of them, including Bedrock Nova Lite, Polly and any coding assistants either of you used.
- [ ] Limits and what's next.
- **Done when:** both of you have read it and it fits the form's fields.

---

## 7. Person 2: Ayaan, farms and app

### P2.1 Account and access (first thing)
- [ ] Finish AWS account activation. Region: Mumbai.
- [ ] Set a budget alert at US$10.
- [ ] Create an IAM user for Rohan with console access and the permissions the build needs. Send the login privately, not in the repo.
- **Done when:** Rohan can open the Mumbai console and CloudShell.

### P2.2 Repo setup and SAM skeleton
- [ ] Create the folders from section 2, plus a `.gitignore` (node_modules, .aws-sam, .env*, __pycache__).
- [ ] `template.yaml`: Globals (Python 3.12, 15-second timeout, env vars for the table names) and the HTTP API with CORS, plus the two marked sections.
- [ ] `samconfig.toml` with `region = "ap-south-1"`, so `sam build && sam deploy` works without flags.
- [ ] `src/common/http.py` with `ok(body, status)` and `error(msg, status)`, adding the CORS headers.
- **Done when:** `sam deploy` creates the stack and a test route returns `200`. Push to `main`, then tell Rohan to branch from it.

### P2.3 `Farms` table and farm API
- [ ] `Farms` table as in section 3.
- [ ] `create_farm.py`: validate (section 5), make the uuid, save, return `201`.
- [ ] `list_farms.py`: scan, return the list sorted by `name`.
- **Done when:** these work, and a bad latitude returns `400`.
  ```
  curl -X POST $API/farms -d '{"name":"Gurpreet","village":"Moga","crop":"potato","lat":30.8165,"lon":75.1717}'
  curl $API/farms
  ```

### P2.4 Seed 5 demo farms (`scripts/seed_farms.py`)
- [ ] Pick cold places in Punjab, Himachal, Haryana, west UP and Rajasthan (for example Moga, Mandi, Hisar, Meerut, Sikar).
- [ ] Use crops that frost damages: potato, mustard, peas, chickpea, vegetables.
- [ ] The script calls `POST /farms`, so it also tests the API.
- **Done when:** `GET /farms` shows the 5 farms and the map shows 5 grey (no data yet) pins.

### P2.5 React app on Amplify Hosting
- [ ] Vite + React in `frontend/`.
- [ ] `api.js` reads `VITE_API_URL`. If it's empty, it uses `mock.json`, so the app works before the backend does.
- [ ] Connect the GitHub repo to Amplify Hosting in Mumbai, build from `main`, app root `frontend`, and add the env vars in Amplify.
- **Done when:** the Amplify URL opens and shows mock data. Every push to `main` redeploys.

### P2.6 Location map (`FarmMap.jsx`)
- [ ] In the Amazon Location console (Mumbai), create an **API key** with Maps permissions, limited to the Amplify domain and localhost.
- [ ] MapLibre GL JS with the Amazon Location "Standard" map style, centred on north India (about 29.5, 77.0, zoom 5).
- [ ] One pin per farm, coloured by `lastLevel` (section 4), or grey when empty.
- [ ] Clicking a pin selects the farm and opens its alert card.
- [ ] The map attribution stays visible.
- **Done when:** pins show in the right places and colours change after a run.

### P2.7 Add-farm form (`FarmForm.jsx`)
- [ ] Tapping the map sets latitude and longitude (show a temporary pin). Fields: name, village and crop (dropdown plus "other").
- [ ] Inline validation matching the API. Show a success message, then the new pin appears.
- **Done when:** a new farm added on a phone shows on the map without a page reload.

### P2.8 Layout, Hindi font and credits
- [ ] Mobile first:
  - Map on top, with the farm list and alert card below.
  - Side by side on a laptop.
- [ ] Noto Sans Devanagari for Hindi text. Buttons at least 44 px tall.
- [ ] Short Hindi and English labels ("खेत जोड़ें / Add farm").
- [ ] Footer: "Weather data by Open-Meteo.com (CC BY 4.0)".
- [ ] `FarmList.jsx`: farms sorted by level, severe first.
- [ ] Loading skeletons and error messages, with no blank screens.
- **Done when:** it looks clean on a 360 px wide phone and on a laptop.

### P2.9 README and architecture diagram
- [ ] Architecture diagram (`docs/architecture.png`), using the AWS icons:
  - EventBridge Scheduler or Run now, then API Gateway, then Step Functions.
  - Step Functions calls the Lambdas, which use Open-Meteo, Bedrock, Polly, S3 and DynamoDB.
  - API Gateway, then the Amplify app with the Amazon Location map.
- [ ] README:
  - One-line pitch, the problem, a screenshot, the diagram and the AWS services table.
  - How to deploy (`cd backend && sam build && sam deploy`, then the frontend env vars).
  - Demo video link, team (Ayaan, Rohan) and the Open-Meteo credit.
- **Done when:** someone new could deploy it from the README alone.

---

## 8. Shared work (both)

### S1. Register and form the team
- [ ] Both: register for Winter Hacks with your own WeMakeDevs account, check in, and be on the same team on the event page. It's one team per person and one submission per team.
- [ ] Both: AWS Builder Center student verification (allowed before or after submitting, but don't leave it).

### S2. Agree the API contract
- [ ] Read section 5 together, change anything now, then freeze it.

### S3. Full-flow test
- [ ] On the live app:
  1. Add a farm.
  2. Press Run now.
  3. The pin turns red or amber.
  4. Open the card, read the Hindi lines and play the audio.
- [ ] Also test:
  - a farm in a warm place (green, no audio)
  - Bedrock forced off (fallback lines)
  - a slow network on a phone

### S4. Demo video (under 3 minutes)
- [ ] Script:
  1. **Problem, about 20 seconds:** one night of frost can wipe out a field, and warnings rarely reach farmers in Hindi or in voice.
  2. **Live app, about 90 seconds:** add a farm, press Run now, the pin turns red, play the Hindi voice note.
  3. **AWS, about 50 seconds:** the diagram, then the Step Functions run graph, the Scheduler at 6 PM IST, the S3 audio files and the Bedrock and Polly calls.
  4. **Close, about 20 seconds:** who it helps and what's next (approved WhatsApp template for alerts outside 24 hours, more languages).
- [ ] The WhatsApp part of the script (sign-up on a phone, then the voice alert arriving) is in section 9.6.
- [ ] Record with both voices if you like. Upload to YouTube (unlisted is fine). Check that it's under 3:00.

### S5. Go public and submit
- [ ] Remove any keys or secrets, check the history, then **make the repo public**.
- [ ] Confirm the Amplify URL works in a private browser window.
- [ ] Submit with the public repo link, YouTube link, writeup (with the AI tools list) and app URL if the form asks.

---

## 9. WhatsApp farmer flow (added Dec 18)

### 9.1 How it works
1. **Sign up:** the farmer sends any message to the Himrakshak WhatsApp number, taps their **language** in a list of 10 (each name in its own script; section 9.8), then taps WhatsApp's **Send location** button to share the farm's location pin.
2. **Crop:** the farmer taps the **picture of the crop** (7 picture cards, a list of 8 more crops, and a second list of fruit and the rest: 23 crops in all, plus "another crop"), and the farm is saved to the `Farms` table. Typing the crop also works, and so does a **Hindi voice note** such as "मेरी फ़सल आलू है, गाँव मोगा", which **Amazon Transcribe** (`hi-IN`) turns into text once Transcribe is on for the account.
3. **Every evening:** the existing 6 PM Step Functions run checks every farm, WhatsApp ones included.
4. **Alert:** for red and amber farms, a new **Notify** step sends the 3 Hindi tips as text plus **Kajal's voice note** (Polly) on WhatsApp.
5. **Dashboard:** the website keeps showing every farm, WhatsApp ones included, as red, amber or green pins.

**WhatsApp's 24-hour rule:** we can send free-form messages, the voice note included, only within 24 hours of the farmer's last message. In the demo the farmer has just messaged, so it works. Outside 24 hours the code skips the send, or uses a Meta-approved template if one is set (section 9.7). This goes in the README as the next step.

**Provider:** Meta's **WhatsApp Cloud API**, called directly from Lambda over HTTPS. Webhook: API Gateway route `/whatsapp`.

### 9.2 Who does what
| Piece | Owner |
|---|---|
| Meta developer account, app, test number, recipients, tokens (9.3) | **Rohan** |
| Putting the secrets into SSM on the AWS account we deploy to (9.4) | **Rohan** |
| Connecting the webhook in Meta after the deploy (9.5) | **Rohan** |
| Phone tests and the WhatsApp shots for the video (9.6) | **Rohan**, with Ayaan |
| Review the PR, because it adds a Notify step to his state machine and his `ALERT ENGINE` section | **Rohan** |
| WhatsApp code: webhook, voice-note crop with Transcribe, Notify step, tests, README | **Ayaan** (with Claude), on a branch with a PR |
| Deploy (`sam build && sam deploy`) from Ayaan's laptop (AWS CLI + SAM CLI; CloudShell is closed on this account) | **Ayaan**, or Rohan's account as the backup |

### 9.3 Rohan: Meta setup (today, about 30 minutes)
- [ ] Go to **developers.facebook.com**, log in with Facebook and register as a developer.
- [ ] **My Apps → Create App.** Name it `Himrakshak`, pick the use case **"Connect with customers through WhatsApp"**, and create a new **business portfolio** when it asks (free; name it `Himrakshak`).
- [ ] In the app: **WhatsApp → API Setup.** Meta gives a free **test phone number**.
- [ ] Under **To**, add **your number and Ayaan's number**. WhatsApp sends each phone a code; enter it. (Only these numbers can get messages from a test number.)
- [ ] Press **Send message** to send the `hello_world` template. Check it arrives on both phones.
- [ ] Hand over in the team chat (these two are **not** secrets):
  - **Phone number ID** (on the API Setup page)
  - **WhatsApp Business Account ID** (same page)
- [ ] **Permanent access token** (the token on API Setup stops working within a day):
  1. **business.facebook.com → Settings → Users → System users → Add.** Name `himrakshak-bot`, role **Admin**.
  2. **Assign assets:** the `Himrakshak` app with full control, and the WhatsApp account with full control.
  3. **Generate token:** pick the `Himrakshak` app, expiry **Never**, and tick `whatsapp_business_messaging` and `whatsapp_business_management`.
  4. Copy it straight into a password manager or a private note. **Do not send it in chat or put it in Git.**
- [ ] **App secret:** in the app, **App settings → Basic → App secret → Show.** Same rule: keep it private.
- [ ] Pick a **verify token**: any long random word you make up, for example from a password generator. Keep it private too.
- **Done when:** `hello_world` reached both phones, and the two IDs are in the team chat.

### 9.4 Rohan: put the secrets into AWS (after the stack is deployed, 5 minutes)
In a terminal signed in to the account we deployed to (Ayaan's laptop with the AWS CLI; CloudShell is closed on this account), region Mumbai (`ap-south-1`). `read -s` keeps each value off the screen and out of the shell history:
```
read -s T && aws ssm put-parameter --region ap-south-1 --type SecureString --overwrite --name /himrakshak/whatsapp/access-token --value "$T"
read -s S && aws ssm put-parameter --region ap-south-1 --type SecureString --overwrite --name /himrakshak/whatsapp/app-secret --value "$S"
read -s V && aws ssm put-parameter --region ap-south-1 --type SecureString --overwrite --name /himrakshak/whatsapp/verify-token --value "$V"
unset T S V
```
Paste the value after each line and press Enter. The Lambdas read these and refresh them every 5 minutes, so a new token needs no redeploy.
- **Done when:** `aws ssm get-parameters-by-path --region ap-south-1 --path /himrakshak/whatsapp --query 'Parameters[].Name'` lists all three names.

### 9.5 Rohan: connect the webhook in Meta (after 9.4)
- [ ] Get the URL: `aws cloudformation describe-stacks --region ap-south-1 --stack-name himrakshak --query "Stacks[0].Outputs[?OutputKey=='WhatsAppWebhookUrl'].OutputValue" --output text`
- [ ] In the Meta app: **WhatsApp → Configuration → Webhook → Edit.** Callback URL = that URL. Verify token = the same verify token from 9.3. Press **Verify and save**.
- [ ] Under **Webhook fields**, **subscribe** to `messages`.
- **Done when:** Meta shows the webhook as verified, and `messages` is subscribed.

### 9.6 Rohan with Ayaan: phone tests and video shots
- [ ] **On Twilio's sandbox (the default now):** send `join too-bottom` to +1 415 523 8886 first. Menus are numbered there: send the number of your language, share the location with 📎 → Location, and send the number on your crop's picture. The checks below are written for Meta's buttons; on Twilio, read "send the number" for "tap".
- [ ] From your phone, send "hi" to the test number. You get a Hindi voice note and a list of 10 languages. Tap **हिन्दी**: you get a Hindi voice note, then the Hindi welcome with a **Send location** button under it. Each later question also comes as a voice note first.
- [ ] Tap the button and share a location. For the demo, use the location search and pick a cold place (for example Kullu or Mandi in Himachal), so the farm turns red or amber.
- [ ] You get 7 crop pictures, each with a button, then a "दूसरी फ़सल" list. Tap **🥔 आलू**: the reply names the crop and the farm appears on the website map.
- [ ] Open the "दूसरी फ़सल" list and tap **फल और बाक़ी फ़सलें**: a second list with banana, papaya, mango, guava, kinnow, apple, rajma and spinach opens. Tap **पपीता**: the reply names it.
- [ ] Also try a row from the "दूसरी फ़सल" list, and "कोई और फ़सल" followed by a typed crop.
- [ ] Only once Transcribe is on for the account: send a voice note, "मेरी फ़सल आलू है, गाँव कुल्लू". You get a reply with the crop and village it heard.
- [ ] Press **Run now** on the website. Within about a minute, WhatsApp shows the Hindi tips and Kajal's voice note.
- [ ] Also check: a typed crop ("aloo") works; a warm location gets no alert; sending "STOP" stops alerts and "START" turns them back on.
- [ ] On the second phone, pick **தமிழ்** or **ਪੰਜਾਬੀ** from the list and sign up: every message and button is in that language. With the Sarvam key in SSM (9.8) the voice is in that language too; without it, it is the Hindi voice note.
- [ ] Send "language" after sign-up: the list comes back, and a new tap changes the language.
- [ ] Screen-record the phone for the video: sign-up (about 30 s) and the alert arriving (about 20 s).
- **Done when:** both phones got a voice alert from a Run now.

### 9.7 Later, not for the demo
- [ ] Submit a WhatsApp message template for approval (category Utility, language Hindi) for alerts outside the 24-hour window. The code already has a setting for its name.
- [ ] Move from the test number to a real business number (needs Meta business verification).
- [ ] Transcribe farmers' voice notes in their own language, not only Hindi, and add Malayalam with a second language list.

### 9.8 Regional languages (added Dec 19)
- [ ] **Ayaan:** get a Sarvam API key (README, Deploy step 5) and put it at `/himrakshak/sarvam/api-key` in SSM as SecureString. Never paste it in chat, Git or the video.
- [ ] **Both:** find a native speaker for each language file in `backend/src/i18n/` (Bengali, Marathi, Telugu, Tamil, Gujarati, Kannada, Punjabi, Odia; English and Hindi too) and fix what they flag. Until then the README says they are unreviewed.
- [ ] After the deploy, check one regional voice message on a phone. Sarvam's voices and timing have only been tested against mocks.

---

## 10. Handoff points (IST)

| When | From | To | What |
|---|---|---|---|
| Dec 17, evening | P2 | P1 | IAM login, repo on `main` with the SAM skeleton |
| Dec 17, 9 PM | both | both | API contract frozen; Polly and Bedrock test results known |
| Dec 18, 3 PM | Rohan | Ayaan | Meta app and test number working; `hello_world` reached both phones; Phone number ID and WhatsApp Business Account ID shared (9.3) |
| Dec 18, 8 PM | Ayaan | Rohan | WhatsApp PR ready for review (webhook, voice-note crop, Notify step) |
| As soon as AWS opens (target Dec 18 night) | Ayaan | both | Stack deployed, 5 farms seeded, Amplify URL showing the map. If Ayaan's account is still locked at 9 PM Dec 18, deploy on Rohan's account |
| Right after the deploy | Rohan | both | Secrets in SSM (9.4), webhook verified in Meta (9.5) |
| Dec 19, 12 PM | both | both | Full flow works: website (S3) and WhatsApp on both phones (9.6) |
| Dec 19, 6 PM | both | both | WhatsApp go or no-go. If it isn't working, the video shows the website flow only |
| Dec 19, 9 PM | both | both | Feature freeze, and the demo script agreed |
| Dec 20, 6 PM | both | both | Video uploaded; README and writeup final |
| Dec 20, 8 PM | P2 | both | Repo public |
| **Dec 20, 10 PM** | both | | **Submitted** (hard deadline midnight) |

---

## 11. Submission checklist
- [ ] Public GitHub repo, all commits Dec 17 or later
- [ ] YouTube demo 3:00 or shorter, clearly showing AWS
- [ ] Writeup: problem, build, where AWS fits, **AI tools used**
- [ ] Live Amplify URL (if asked)
- [ ] Both members registered, checked in and on the team
- [ ] No Meta token, app secret or verify token anywhere in the repo history or the video
- [ ] Submitted by Dec 20, 10 PM IST
