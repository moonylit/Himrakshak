<p align="center"><img src="docs/logo.png" alt="Himrakshak logo" width="96" height="96"></p>

# हिमरक्षक · Himrakshak

**Frost, rain and fog alerts for farmers, as a voice note in their own language, built on AWS.**

Every morning and evening at 6, Himrakshak checks the forecast for each farm. If frost, heavy rain or snow, or thick fog is coming, it sends the farmer short tips for their crop on WhatsApp, with a voice note in their language, and shows the farm on a map in red, amber or green.

Built for **WeMakeDevs × AWS Winter Hacks** (17 to 20 December 2026) by Ayaan and Rohan.

| | |
|---|---|
| 🎥 **Demo video** | **[TODO before submit: YouTube link]** |
| 🌐 **Live app** | https://main.d3k8ppuokojj6t.amplifyapp.com |
| 📝 **Writeup** | [docs/WRITEUP.md](docs/WRITEUP.md) |

<!-- TODO before submit: add a phone screenshot of the map with red and amber pins, e.g. docs/screenshot.png -->

**In one line:** EventBridge Scheduler → Step Functions → Lambda reads tonight's forecast → 3 crop tips from published frost advisories (Amazon Bedrock only for crops outside our list) → a voice note in the farmer's language (Amazon Polly, or Sarvam AI for 8 Indian languages) → sent on WhatsApp, and shown on an Amazon Location map hosted on Amplify.

## The problem

A few nights of ground frost can undo a whole season. In January 2023 a cold spell hit north India's winter crops:

- **Haryana:** in Mahendragarh district, the agriculture department's first survey found frost losses on 87,000 of the 95,000 hectares sown with mustard ([The Tribune, 20 Jan 2023](https://www.tribuneindia.com/news/haryana/frost-damages-90-mustard-in-mahendragarh-471990)).
- **Rajasthan:** the state's joint director of agriculture (statistics) estimated that about 25% of the sown mustard was affected after a spell of rain, hail and ground frost ([Down To Earth, 30 Jan 2023](https://www.downtoearth.org.in/agriculture/rain-frost-damage-acres-of-mustard-crop-sown-this-rabi-season-87375)).
- **Punjab:** a potato farmer in Jalandhar district said his late-variety crop had turned black, with 80% damage ([Down To Earth, 20 Jan 2023](https://www.downtoearth.org.in/climate-change/frost-causes-heavy-damage-to-potato-vegetable-crops-in-north-india-87256)).

The standard frost advice is cheap: a light irrigation in the evening, covering nurseries and young plants, and smoke at the field edges. It only helps if the farmer knows in time, for their own field, in words they can simply listen to.

**Himrakshak** checks each farm's forecast every morning and evening at 6 and, when frost, heavy rain or snow, or thick fog is likely, sends the farmer a short WhatsApp voice note in their own language with what to do.

## What you can do in the app

- **See tonight's risk on a map:** every farm is a pin, red for severe frost, amber for risk and green for safe.
- **Hear the alert:** tap **▶ सुनें** on a farm to play its Hindi voice note (Amazon Polly, voice Kajal). Without a voice note, the phone reads the Hindi lines aloud.
- **Check the live forecast:** each farm shows tonight's lowest temperature from Open-Meteo, fetched in one small request and kept for 30 minutes to save data.
- **Add a farm:** tap its spot on the map and fill in three fields.
- **Run now:** start the whole pipeline on demand instead of waiting for 6 AM or 6 PM.

## On WhatsApp

A farmer without the app can sign up and get alerts on WhatsApp.

### Try it

The demo runs on **Twilio's WhatsApp Sandbox**:

1. On WhatsApp, send **`join too-bottom`** to **+1 415 523 8886**.
2. Then send **hi** and follow the voice notes: send your language's number, share your farm's location (📎 → Location), then send your crop's number.

Only phones that sent the join message can use the sandbox, and a join lasts 72 hours, after which you send it again. Like any WhatsApp business number, we can reply freely only within 24 hours of your last message, so you get the 6 AM or 6 PM alert if you wrote to us in the 24 hours before it. On a safe night you get a short note instead, in your language, saying there is no frost risk tonight and giving the forecast low, with a voice message.

**Why a sandbox:** Meta lets a WhatsApp Business account send messages only once the business behind it is verified, and two students have no registered business to verify. The code for Meta's own WhatsApp Cloud API is still here (`WhatsAppProvider=meta`), with its buttons, lists and one-tap location button. Going live would need a partner such as a Krishi Vigyan Kendra or an NGO to verify with Meta.

**What changes on Twilio:** the sandbox has no buttons or lists, so every choice has a number. The language list is numbered 1 to 10. The crop is picked in **two short steps**, so no message is crowded: first a numbered list of four crop groups (main crops, vegetables, pulses and grains, fruit), then just that group's crops, each with its fixed number (1 to 23). The main crops (wheat, potato, mustard, gram, peas, tomato and other vegetables) come as a photo grid with a big number on each photo; the other groups come as a numbered list until their photos are added. 0 means "another crop" at either step, and # goes back to the groups. Typing the crop's name or saying it in a Hindi voice note works at both steps. The numbers never change, and a number that isn't on the list gets a short "send a number from the list" in the farmer's language. Location is shared with 📎 → Location instead of a one-tap button. Twilio doesn't promise that messages arrive in the order they were sent, so now and then a voice note can land just after its text.

### How it works on WhatsApp

On Meta's WhatsApp Cloud API (the steps on Twilio are the same, with numbers in place of taps):

1. Their first message brings a **list of 10 languages**, each written in its own script (हिन्दी, English, বাংলা, मराठी, తెలుగు, தமிழ், ગુજરાતી, ಕನ್ನಡ, ਪੰਜਾਬੀ, ଓଡ଼ିଆ). One tap picks the language, and everything after it, text and voice, comes in that language. Then they get WhatsApp's own **Send location** button: one tap from the field shares the farm's location, with nothing to read or type. (If a phone can't show the button, the bot explains the 📎 → Location steps instead.)
2. They **tap the picture of their crop**: wheat, potato, mustard, gram (chana), peas, tomato and other vegetables each come as a picture with one button. A list under them adds cauliflower, cabbage, brinjal, chilli, onion, garlic, lentil and barley, and its "fruit and more" row opens a second list with banana, papaya, mango, guava, kinnow or lemon, apple, rajma and spinach. That is 23 crops, each one or two taps away, and both lists end with "another crop" for anything else. WhatsApp allows 10 rows in a list, which is why there are two. These are the winter crops the frost advisories we draw on name. The pictures are real, freely licensed photographs (public domain, CC0 or CC BY), built into the cards and grids by `backend/scripts/build_crop_pictures.py`; each photo's author, licence and source are in [`backend/assets/crop_photos/CREDITS.md`](backend/assets/crop_photos/CREDITS.md). Typing the crop still works, and so does saying it in a Hindi voice note, which Amazon Transcribe (`hi-IN`) turns into text; the recording and transcript are deleted as soon as the farm is saved.
3. The farm joins the same `Farms` table and the same 6 AM and 6 PM runs, and shows on the map like any other.
4. On a red or amber night, the farmer gets the tips for their crop as a message plus a **voice message** in their language. If that voice can't be made, they get the Hindi voice note in Kajal's voice (Polly, OGG/Opus); if that fails too, the saved MP3 is sent; if nothing works, the text still goes.

Every question in that sign-up, and the "farm saved" reply, also comes first as a short **voice message**, so a farmer who can't read can just press play. The text still goes under it, and if no voice can be made the text goes alone. Each fixed question is spoken once and uploaded to WhatsApp, then reused for a day.

**STOP** turns alerts off and **START** turns them back on. Typing **language** (or भाषा, ভাষা, மொழி and so on) brings the language list back. Any new message from a registered farmer resends tonight's alert.

### In the farmer's language

Not every farmer reads or speaks Hindi, so the WhatsApp side works in Hindi, English, Bengali, Marathi, Telugu, Tamil, Gujarati, Kannada, Punjabi and Odia. That is the most a single WhatsApp list can offer (10 rows); Malayalam and others would need a second list.

- **Text:** every question, button, list, reply, alert and crop advice line comes from a fixed translation file per language (`backend/src/i18n/<code>.json`), checked by tests to have every string, the same placeholders and button lengths WhatsApp accepts. Nothing is machine-translated when an alert is sent. **These translations have not been reviewed by native speakers yet. Before real farmers use them, a native speaker of each language (ideally one who knows farming words) should read their file.** Hindi stays exactly as before.
- **Voice:** Hindi and English are spoken by Amazon Polly (Kajal, `hi-IN` and `en-IN`). Polly has no voice for the other eight, so they are spoken by [Sarvam AI](https://www.sarvam.ai/)'s **Bulbul** text-to-speech model (`bulbul:v3`, female voice `ishita`), which covers all eight, Odia included. Sarvam returns MP3, which is sent as a WhatsApp audio message.
- **Fallback:** if the Sarvam key isn't set, or Sarvam is slow, down or out of credit, the farmer still gets the text in their language, with the Hindi voice note in place of their own.
- **Typing a crop** works in every script (for example ਕਣਕ, உருளைக்கிழங்கு, ઘઉં). **Voice notes from the farmer** are still transcribed as Hindi only (`hi-IN`), and the language list itself is spoken in Hindi.

**WhatsApp's 24-hour rule.** WhatsApp lets a business send free-form messages only within 24 hours of the farmer's last message. Outside that window Himrakshak sends nothing, unless a Meta-approved message template is set in the `WhatsAppAlertTemplate` parameter (empty by default). So today a farmer gets an alert if they wrote in the 24 hours before it. Getting a template approved, and moving from Meta's test number to a real one, are the next steps before this could serve farmers at scale.
The whole WhatsApp flow, sign-up and alerts in several languages, has been tested live on a phone through Twilio's sandbox.

## How it works

![Himrakshak architecture](docs/architecture.png)

1. Farms are added on the map (name, village, crop and location) and saved in DynamoDB.
2. At **6 AM and 6 PM IST** every day, EventBridge Scheduler starts a Step Functions workflow. **Run now** in the app starts the same workflow on demand.
3. For each farm it takes the lowest temperature from Open-Meteo, for tonight (6 PM to 8 AM IST) on the evening run and for the day and night ahead (6 AM to 8 AM next day) on the morning run, and sets the level:

   | Tonight's minimum | Level | Pin | Voice note |
   |---|---|---|---|
   | 0°C or below | severe | red | yes |
   | above 0°C, up to 2°C | risk | amber | yes |
   | above 2°C | safe | green | no |

4. For the 23 winter crops a farmer can pick on WhatsApp, the farm gets **3 crop-specific lines** taken from published ICAR and IMD frost advisories (see [Where the crop advice comes from](#where-the-crop-advice-comes-from)). For any other crop, Amazon Bedrock (Nova Lite) rewrites standard frost advice into 3 simple Hindi lines, and if Bedrock is unavailable, fixed Hindi lines are used instead.
5. On a frost night, Amazon Polly reads the alert aloud in Hindi (neural voice Kajal) and the MP3 is saved to S3 for the map. If Polly fails, the farm still gets its text alert.
6. The same forecast hours are checked for **rain or snow** (5 mm or more) and **thick fog** (fog weather code or visibility under 1 km). When either is coming, a short line with what to do is added to the alert, in the farmer's language, in the text and the voice message.
7. Farmers who signed up on WhatsApp get the alert there, in their own language with a voice message (Polly for Hindi and English, Sarvam AI for the other eight, Hindi if that fails). On a safe night they get a short note with the forecast low instead (on the morning run, only when rain or fog is coming). This goes only within 24 hours of the farmer's last message (see above).
8. The alert is saved, and the app shows each farm's pin colour, the Hindi lines and a player for the voice note.

## AWS services

| Service | What it does here |
|---|---|
| AWS Lambda (Python 3.12) | Farm API, alert API and each workflow step |
| Amazon API Gateway (HTTP API) | The JSON API the app calls |
| Amazon DynamoDB | `Farms` and `Alerts` tables, on-demand billing |
| AWS Step Functions | The alert pipeline: forecast, advice, voice, WhatsApp, save, 5 farms at a time |
| Amazon EventBridge Scheduler | Runs the pipeline at 6 AM and 6 PM IST every day |
| Amazon Bedrock (Nova Lite, APAC profile) | Simple Hindi advice for a crop outside the 23 with advisory lines |
| Amazon Polly | Hindi and English voice (MP3 for the app, OGG/Opus for WhatsApp) |
| Amazon Transcribe | Hindi speech to text for the crop and village in a WhatsApp voice note |
| AWS Systems Manager Parameter Store | The WhatsApp and Sarvam secrets, as SecureString parameters |
| Amazon S3 | Voice notes, shared through 1-hour presigned links, deleted after 30 days |
| Amazon EventBridge | Hands a finished Transcribe job to Lambda |
| Amazon Location Service | The map (Standard style, API key) |
| AWS Amplify Hosting | Hosts the React app and redeploys on every push to `main` |
| AWS SAM | All backend infrastructure as code |

Everything runs in **Asia Pacific (Mumbai), `ap-south-1`**.

## Built to keep working

- **Advice never goes missing:** Bedrock's output is checked (exactly 3 lines, mostly Devanagari, each under 15 words). If it fails the check, fixed Hindi tips are used, and the alert card says which one the farmer got.
- **No invented farming advice:** crop advice is copied from published advisories, and the model only rewrites a fixed list of standard frost practices.
- **One bad farm doesn't stop the rest:** each step retries twice, then the failure is logged and the other farms finish.
- **Safe to run twice:** alerts are keyed by farm and date, so a second run replaces that day's alert.
- **WhatsApp can't break the run:** the WhatsApp step never retries (so no farmer gets a message twice) and never stops the alert being saved. Webhook calls without Twilio's (or Meta's) signature are refused.
- **Works on a cheap phone:** the voice note falls back to the phone's own Hindi voice, then to text on screen; the live forecast is one small request cached for 30 minutes.

## Where the crop advice comes from

Each crop group gets 3 Hindi lines (`backend/src/alerts/crop_advice.py`), each under 15 words, starting with what to do this evening. Every line restates a practice these sources give for that crop or kind of crop:

| Crops | What the lines say | Sources |
|---|---|---|
| Wheat, barley | Light irrigation this evening, repeated while frost lasts; no fertiliser, don't dig the soil | CRIDA (wheat, Himachal), GKMS, IMD |
| Potato | Water in the furrows this evening; light, frequent irrigation; on severe nights thiourea 5 g in 10 L water (500 ppm) | CPRI, CRIDA (Jharkhand), IMD |
| Mustard | Light irrigation, above all at flowering; thiourea on severe nights; smoke at the field edge where rules allow | GKMS, CRIDA (Jharkhand, Jammu), IMD |
| Gram, lentil, rajma | Light irrigation; thiourea, repeated after 15 days if frost returns | GKMS, CRIDA (west UP), IMD |
| Tomato, peas, cauliflower, cabbage, brinjal, chilli, spinach, onion, garlic, other vegetables | Light evening irrigation; straw or grass mulch at the roots; cover nurseries and young plants before night | CRIDA (Punjab, Haryana, Bihar, Konkan, Himachal), GKMS |
| Banana, papaya, mango, guava, kinnow or lemon, apple | Light irrigation in the orchard; cover young plants with straw, sarkanda or sacking; cut frost-burnt twigs only at the end of February or early March; for banana, cover the bunches with perforated polythene | CRIDA (Haryana, Bihar, Vidarbha, Jharkhand, Assam), IMD |

- **CRIDA:** ICAR-CRIDA and IMD, [NAAS agromet bulletin, 13 January 2023](https://icar-crida.res.in/WDU/archives/NAAS%20Bulletin-13-January-2023.pdf) (cold wave and frost advisories by state)
- **IMD:** India Meteorological Department, [cold wave do's and don'ts for farmers](https://mausam.imd.gov.in/mumbai/mcdata/eng_cwave.pdf)
- **GKMS:** Gramin Krishi Mausam Sewa, GBPUAT Pantnagar, [agromet advisory for Udham Singh Nagar, 30 December 2025](https://www.gbpuat.ac.in/agromet/AAB-US%20Nagar_Eng_30.12.2025.pdf)
- **CPRI:** [Frosting effect on potato and its management](https://epubs.icar.org.in/index.php/IndFarm/article/view/49947), Indian Farming (ICAR), 2014

Some crops in these groups (garlic, papaya, mango, guava, kinnow, apple) are not named one by one in these sources; they get the advice the sources give for vegetables or young fruit plants in general. We have not yet found a Krishi Vigyan Kendra bulletin we could read and cite, so none is used. An agronomist should check these lines before this reaches farmers at scale.

## Repo layout

```
backend/    SAM template, Lambdas (src/farms, src/alerts, src/whatsapp, src/common), state machine, seed script, tests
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

   Later deploys keep this `AppOrigin`. If you update the stack in the CloudFormation console instead, keep **Use existing value** for `AppOrigin`.

### 4. WhatsApp through Twilio's sandbox (the default)

The stack deploys without WhatsApp set up, and the website works either way.

1. In the Twilio Console, open **Messaging → Try it out → Send a WhatsApp message** and join the sandbox from each phone that will test it.
2. Put the account's two secrets in SSM Parameter Store as SecureString. They never go in Git:

   ```bash
   read -s A && aws ssm put-parameter --region ap-south-1 --type SecureString --overwrite --name /himrakshak/twilio/account-sid --value "$A"
   read -s T && aws ssm put-parameter --region ap-south-1 --type SecureString --overwrite --name /himrakshak/twilio/auth-token --value "$T"
   unset A T
   ```

3. In the sandbox's settings, set **When a message comes in** to the stack's `WhatsAppWebhookUrl` output (it ends in `/prod/whatsapp`), method **POST**, and save. Every request Twilio sends is checked against its `X-Twilio-Signature`, which Twilio computes over that exact URL. If Twilio calls a different URL, such as a custom domain, set the `TwilioWebhookUrl` parameter to it.
4. The sender defaults to the sandbox number, `whatsapp:+14155238886` (`TwilioWhatsAppFrom` parameter). Trial accounts have a daily message limit; the Console shows it. A sign-up takes about 9 messages from us, and an alert 2.

### 4b. WhatsApp through Meta's Cloud API (once the business is verified)

Deploy with `WhatsAppProvider=meta`.

1. In Meta's developer site, create an app with the **Connect with customers through WhatsApp** use case and add the test phone numbers that may receive messages.
2. The stack's `WhatsAppPhoneNumberId` parameter defaults to our test number's ID (not a secret). For another number, set that parameter when you deploy.
3. Put the three secrets in SSM Parameter Store as SecureString. They never go in Git:

   ```bash
   read -s T && aws ssm put-parameter --region ap-south-1 --type SecureString --overwrite --name /himrakshak/whatsapp/access-token --value "$T"
   read -s S && aws ssm put-parameter --region ap-south-1 --type SecureString --overwrite --name /himrakshak/whatsapp/app-secret --value "$S"
   read -s V && aws ssm put-parameter --region ap-south-1 --type SecureString --overwrite --name /himrakshak/whatsapp/verify-token --value "$V"
   unset T S V
   ```

4. In Meta, **WhatsApp → Configuration → Webhook**: paste the stack's `WhatsAppWebhookUrl` output as the callback URL, the verify token from step 3, then subscribe to the `messages` field.

### 5. Regional-language voice with Sarvam (optional)

Without this, farmers who pick a language other than Hindi or English get the text in their language and the Hindi voice note.

1. Sign up on the Sarvam dashboard at [indus.sarvam.ai](https://indus.sarvam.ai/). New verified accounts get ₹100 of free credit; Bulbul v3 costs ₹3 per 1,000 characters, so that covers the demo many times over.
2. Open **API Keys** and create a key. Copy it straight away: the dashboard shows it only once.
3. Put it in SSM Parameter Store as SecureString. It never goes in Git:

   ```bash
   read -s K && aws ssm put-parameter --region ap-south-1 --type SecureString --overwrite --name /himrakshak/sarvam/api-key --value "$K"
   unset K
   ```

The Lambdas read it within 5 minutes; no redeploy is needed once this version of the stack is deployed. To use another path, set the `SarvamSsmPrefix` parameter.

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
| `GET /whatsapp`, `POST /whatsapp` | Meta's webhook check and messages (signed) | for Meta only |

`POST /farms` checks that `name` and `village` are 1 to 60 characters, `lat` is 6 to 37 and `lon` is 68 to 98 (India).

## Team

- **Ayaan** ([@moonylit](https://github.com/moonylit)): farms, API, WhatsApp bot, dashboard map, README and diagram
- **Rohan** ([@rohanmoholkar](https://github.com/rohanmoholkar)): alert engine, Step Functions, morning and evening schedule, Twilio setup and writeup

## AI tools used

Inside the app:

- **Crop advice:** for the 23 crops on the menu, the tips are fixed lines from published ICAR and IMD advisories, not AI. **Amazon Bedrock (Nova Lite)** is used only for a crop outside those 23, to rewrite standard frost advice into 3 simple Hindi lines.
- **Voice notes:** **Amazon Polly** (voice Kajal) speaks Hindi and English. **Sarvam AI (Bulbul)** speaks the other 8 languages; if it fails, the farmer gets the Hindi Polly voice note.
- **Farmer voice notes:** **Amazon Transcribe** turns a Hindi voice note into text to find the crop.

To build it: **Claude (Anthropic)**, through Claude Code and the Claude app, helped plan the build and write much of the code, tests and docs, made the logo and architecture diagram, and helped edit the demo video. We reviewed and merged every change.

## Credits

- Weather data by [Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0)
- Maps by Amazon Location Service, rendered with [MapLibre GL JS](https://maplibre.org/)
- Hindi font: Noto Sans Devanagari
- WhatsApp messaging through [Twilio](https://www.twilio.com/)'s WhatsApp Sandbox
- Regional-language speech by [Sarvam AI](https://www.sarvam.ai/) (Bulbul text-to-speech API)
- Fonts for the other scripts come from the farmer's own phone; the translation files are our own and still need a native speaker's review
- Crop photographs from Wikimedia Commons, by the photographers named in [`backend/assets/crop_photos/CREDITS.md`](backend/assets/crop_photos/CREDITS.md) (public domain, CC0 or CC BY)
- Crop frost advice from ICAR-CRIDA, IMD, GBPUAT Pantnagar (Gramin Krishi Mausam Sewa) and ICAR-CPRI advisories, listed in [Where the crop advice comes from](#where-the-crop-advice-comes-from)
