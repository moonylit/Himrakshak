# हिमरक्षक · Himrakshak

**Hindi voice frost alerts for farmers, built on AWS.**
WeMakeDevs × AWS Winter Hacks, December 2026 · Team: Ayaan and Rohan

- **Demo video:** **[TODO before submit: YouTube link]**
- **Live app:** **[TODO before submit: Amplify URL, or delete this line if the app is shown running locally]**
- **Code:** https://github.com/moonylit/himrakshak

## The problem

Winter in north India brings ground frost (*pala*), and a few cold nights can wipe out a season of mustard, potato, peas and vegetables. In January 2023:

- In Haryana's Mahendragarh district, the agriculture department's first survey found frost losses on 87,000 of the 95,000 hectares sown with mustard ([The Tribune, 20 Jan 2023](https://www.tribuneindia.com/news/haryana/frost-damages-90-mustard-in-mahendragarh-471990)).
- In Rajasthan, the state's agriculture department estimated about 25% of the sown mustard was affected after rain, hail and ground frost ([Down To Earth, 30 Jan 2023](https://www.downtoearth.org.in/agriculture/rain-frost-damage-acres-of-mustard-crop-sown-this-rabi-season-87375)).
- In Punjab's Jalandhar district, a potato farmer reported 80% damage to his late crop ([Down To Earth, 20 Jan 2023](https://www.downtoearth.org.in/climate-change/frost-causes-heavy-damage-to-potato-vegetable-crops-in-north-india-87256)).

The standard defence is cheap: a light irrigation in the evening, covering nurseries and young plants, and smoke at the field edge. It only works if the farmer knows **tonight**, for **their own field**, in words they can **just listen to**.

## What we built

Every evening at 6 PM IST, Himrakshak checks tonight's lowest temperature (6 PM to 8 AM IST) for every registered farm:

| Tonight's minimum | Level | Map pin | Voice note |
|---|---|---|---|
| 0 °C or below | severe | red | yes |
| above 0 °C, up to 2 °C | risk | amber | yes |
| above 2 °C | safe | green | no |

For a farm at risk, it writes three short Hindi steps for that farmer's crop and turns them into a Hindi voice note. In the web app:

- **Map of tonight's risk:** every farm is a pin, red, amber or green.
- **Listen in Hindi:** tap **▶ सुनें** to play the voice note. If there is no voice note, the phone reads the Hindi lines aloud, and if it has no Hindi voice the lines are shown on screen.
- **Live forecast line:** each farm shows tonight's low from Open-Meteo, cached for 30 minutes to save mobile data.
- **Add a farm in ten seconds:** tap the field on the map and fill in name, village and crop.
- **Run now:** start the same pipeline on demand and watch the pins update.

Farmers can also sign up on **WhatsApp**: they share a location pin and say their crop and village in a Hindi voice note, which Amazon Transcribe turns into text. On a red or amber night they get the Hindi tips and a WhatsApp voice note from Polly. WhatsApp only allows free-form messages within 24 hours of the farmer's last message, so outside that window an approved message template is needed; that is the next step.
<!-- TODO before submit: keep the WhatsApp paragraph only if it was tested live on a phone, and say so. -->

## Where AWS fits

```
EventBridge Scheduler (6 PM IST) ─┐
"Run now" → API Gateway → Lambda ─┴→ Step Functions (5 farms at a time)
   for each farm: forecast (Lambda + Open-Meteo) → advice (Bedrock) → voice (Polly → S3) → save (DynamoDB)
React app on Amplify Hosting → API Gateway + Lambda → DynamoDB and S3 presigned links; map on Amazon Location Service
```

| Service | Role |
|---|---|
| **Amazon EventBridge Scheduler** | Starts the pipeline at 6 PM IST every day |
| **AWS Step Functions** | Runs forecast → advice → voice → save for each farm, 5 in parallel, with retries and per-farm error catching |
| **AWS Lambda** (Python 3.12) | Every pipeline step and every API endpoint |
| **Amazon Bedrock** (Nova Lite, APAC profile) | Rewrites standard frost tips into 3 simple Hindi lines for the farmer's crop |
| **Amazon Polly** (neural voice *Kajal*, hi-IN) | Speaks the greeting, village, temperature and tips as an MP3, and as an OGG voice note for WhatsApp |
| **Amazon Transcribe** (hi-IN) | Turns a farmer's WhatsApp voice note into text to read the crop and village |
| **AWS Systems Manager Parameter Store** | Keeps the WhatsApp secrets out of the code |
| **Amazon S3** | Private voice notes, shared through 1-hour presigned links, deleted after 30 days |
| **Amazon DynamoDB** | `Farms` and `Alerts` tables, on-demand billing |
| **Amazon API Gateway** (HTTP API) | The JSON API the app calls |
| **Amazon Location Service** | The farm map |
| **AWS Amplify Hosting** | Hosts the React app and redeploys on every push |
| **AWS SAM** | The whole backend as code |

Everything runs in Asia Pacific (Mumbai), `ap-south-1`.

## Built to keep working

- **Advice never goes missing:** Bedrock's output is checked (exactly 3 lines, mostly Devanagari, each under 15 words). If Bedrock fails or the check fails, fixed Hindi tips are used, and the app labels which one the farmer got.
- **The model doesn't invent farming advice:** it only rewrites a fixed list of standard frost practices.
- **One bad farm doesn't stop the rest:** each step retries twice, then the failure is logged and the other farms finish.
- **Running twice is safe:** a second run on the same day replaces that day's alert.
- **Cheap to run:** serverless and on-demand only, audio expires after 30 days, and the live forecast is one small cached request.

## AI tools used

- **Amazon Bedrock, Nova Lite** (`apac.amazon.nova-lite-v1:0`): writes the Hindi advice when the app runs.
- **Amazon Polly**, neural voice *Kajal*: makes the Hindi voice notes when the app runs.
- **Claude (Anthropic), through Claude Code and the Claude app:** helped us plan the build and write much of the code, tests, docs and the architecture diagram. We reviewed and merged every change.
<!-- TODO before submit: add any other AI tools either of us used, then delete this comment. -->

## Limits and what's next

- The forecast is model data for one point, not a reading from the field, so real frost can differ.
- WhatsApp alerts reach a farmer only within 24 hours of their last message until a message template is approved, and the demo uses Meta's test number.
- Hindi only, and the advice isn't tuned to growth stage or soil yet.

Next: an approved WhatsApp template and a real number, phone-call delivery, Punjabi and other languages, agronomist-reviewed advice by crop stage, and alerts for hail and heat.

---

## Short version (for the submission form)

Himrakshak sends north Indian farmers a Hindi voice alert on nights when frost is likely. Every evening at 6 PM IST, EventBridge Scheduler starts a Step Functions workflow that checks tonight's lowest temperature for each farm (Open-Meteo), has Amazon Bedrock (Nova Lite) rewrite standard frost advice into three simple Hindi steps for that crop, and turns them into a voice note with Amazon Polly's Hindi voice Kajal. Lambda, DynamoDB and S3 run the API and store the alerts, and the React app on Amplify shows every farm on an Amazon Location map in red, amber or green with a Hindi "listen" button. If Bedrock fails, fixed Hindi tips are used, so a farmer always gets an alert. AI tools used: Amazon Bedrock and Polly inside the app, and Claude (Anthropic) as a coding assistant.
