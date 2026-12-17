# Himrakshak – Hindi voice frost alerts for farmers

## Problem

A single night of frost (*pala*) can destroy standing potato, mustard, pea and vegetable crops across North India. Forecasts exist, but warnings rarely reach farmers in time, in their own language, or in a form that works for people who prefer listening to reading. By the time frost is visible in the field, it is too late to act.

## What Himrakshak does

Every evening at 6 PM IST, Himrakshak checks tonight's minimum temperature for every registered farm and classifies the frost risk:

| Tonight's minimum | Level | Voice note |
|---|---|---|
| 0 °C or below | severe | yes |
| above 0 °C, up to 2 °C | risk | yes |
| above 2 °C | safe | no |

For farms at risk, it writes three short Hindi tips for that farmer's crop and turns them into a Hindi voice note. The farmer's location appears on a map, coloured by risk level. Tapping a farm shows the temperature, the Hindi advice and a play button for the voice note. A **Run now** button runs the same pipeline on demand.

## How it works

1. **EventBridge Scheduler** starts the pipeline at 6 PM IST daily (or the **Run now** button calls the API).
2. **Step Functions** loads the farms and processes them in parallel (up to 5 at a time). For each farm: forecast → advice → voice → save.
3. **Forecast:** the hourly forecast from Open-Meteo is read for 6 PM today to 8 AM tomorrow (IST); the lowest value sets the risk level.
4. **Advice:** Amazon Bedrock (Nova Lite) rewrites a fixed set of standard frost tips in simple Hindi for the farm's crop. The output is checked (exactly three lines, mostly Devanagari, each under 15 words). If Bedrock is unavailable or the check fails, a fixed set of Hindi tips is used instead, so an alert is always produced.
5. **Voice:** Amazon Polly (neural voice *Kajal*, Hindi) reads a greeting, the village, the expected temperature and the three tips. The MP3 is stored in a private S3 bucket.
6. **Save:** the alert is written to DynamoDB and the farm's latest status is updated. Running twice on the same day replaces that day's alert.
7. If one farm fails (after two retries), the error is logged and the remaining farms still complete.

The tips are limited to standard frost-protection practice: light irrigation in the evening, covering nurseries and young plants, smoke at field edges only where local rules allow, and avoiding spraying or fertiliser during frost. The model is told to rewrite these tips, not to invent new advice.

## Where AWS fits

| Service | Role |
|---|---|
| **AWS Lambda** | Python 3.12 functions for each pipeline step and each API endpoint |
| **Amazon API Gateway** (HTTP API) | `GET /alerts`, `POST /run`, `GET /run/status` and the farm endpoints |
| **AWS Step Functions** (Standard) | Orchestrates the per-farm pipeline with retries, error catching and bounded parallelism |
| **Amazon EventBridge Scheduler** | Triggers the pipeline daily at 6 PM IST |
| **Amazon Bedrock – Nova Lite** | Rewrites the frost tips in simple Hindi for the farm's crop |
| **Amazon Polly** | Neural Hindi text-to-speech for the voice note |
| **Amazon S3** | Private audio storage; playback through 1-hour presigned URLs; audio expires after 30 days |
| **Amazon DynamoDB** | `Farms` and `Alerts` tables, on-demand billing |
| **AWS Amplify Hosting** | Hosts the React web app |
| **Amazon Location Service** | Map of farms, coloured by frost risk |

Everything runs in Asia Pacific (Mumbai), `ap-south-1`. Weather data comes from Open-Meteo.com (CC BY 4.0).

## AI tools used

- **Amazon Bedrock – Nova Lite** (`apac.amazon.nova-lite-v1:0`): generates the Hindi recommendations at run time.
- **Amazon Polly** (neural, *Kajal*, `hi-IN`): generates the Hindi voice notes at run time.
- **Claude Code (Anthropic Claude)**: used as a coding assistant to help write and test the alert engine (Lambda functions, Step Functions definition, SAM template and the alert UI components).
<!-- Team: add any other coding assistants either of you used before submitting. -->

## Current limitations

- Forecasts are hourly model data for a single point, not field-level measurements; actual frost depends on local conditions.
- Alerts are produced once a day, in the evening, and are viewed in the web app; they are not pushed to the farmer's phone.
- Hindi only. The fixed advice is general frost guidance and is not tailored to growth stage or soil.
- Village names typed in Latin letters are read by the Hindi voice as-is; only a few demo villages have a Devanagari spelling.
- The app depends on Open-Meteo availability; if it is down, that farm's run fails (and is logged) rather than guessing.

## Future improvements

- Deliver alerts on WhatsApp and SMS, where farmers already are.
- More languages (Punjabi, Haryanvi and others).
- Crop- and growth-stage-specific advice, reviewed by agronomists.
- Combine several forecast sources and local sensor readings for better accuracy.
- Alerts for other weather risks such as heat, hail and heavy rain.
