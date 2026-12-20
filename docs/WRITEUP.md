
# हिमरक्षक · Himrakshak

**Frost, rain and fog alerts for farmers, delivered as WhatsApp voice notes in their own language, with a monitoring dashboard for agricultural officers. Built on AWS.**

WeMakeDevs × AWS Winter Hacks, December 2026

- **Demo video:** https://youtu.be/oOSStqXU1fw
- **Live app:** https://main.d3k8ppuokojj6t.amplifyapp.com
- **Code:** https://github.com/moonylit/Himrakshak

## The problem

A few nights of ground frost can undo a whole season. In January 2023 a cold spell hit north India's winter crops:

- **Haryana:** in Mahendragarh district, the agriculture department's first survey found frost losses on 87,000 of the 95,000 hectares sown with mustard ([The Tribune, 20 Jan 2023](https://www.tribuneindia.com/news/haryana/frost-damages-90-mustard-in-mahendragarh-471990)).
- **Rajasthan:** the state's joint director of agriculture (statistics) estimated that about 25% of the sown mustard was affected after rain, hail and ground frost ([Down To Earth, 30 Jan 2023](https://www.downtoearth.org.in/agriculture/rain-frost-damage-acres-of-mustard-crop-sown-this-rabi-season-87375)).
- **Punjab:** a potato farmer in Jalandhar district said his late-variety crop had turned black, with 80% damage ([Down To Earth, 20 Jan 2023](https://www.downtoearth.org.in/climate-change/frost-causes-heavy-damage-to-potato-vegetable-crops-in-north-india-87256)).

The standard defence is cheap: light irrigation in the evening, covering young plants and other preventive measures. It only works if the farmer knows in time, for their own field, in words they can just listen to.

Agricultural officers also need visibility into which farms are facing immediate weather risks, allowing them to prioritize attention and coordinate preventive assistance.

Himrakshak connects these needs through multilingual WhatsApp alerts and a centralized farm monitoring dashboard.

## How it works

1. **Sign up on WhatsApp.** The farmer sends "hi", picks one of 10 languages (Hindi, English, Bengali, Marathi, Telugu, Tamil, Gujarati, Kannada, Punjabi, Odia) and shares their farm's location. Registration questions also come as voice messages.

2. **Pick the crop.** Numbered menus cover 23 winter crops, with real photographs for the main crop group. Typing the crop, or saying it in a Hindi voice note, also works.

3. **Check twice a day.** At 6 AM and 6 PM IST, the forecast for each farm is checked for frost (0 °C or below is severe, above 0 °C up to 2 °C is a risk), rain or snow of 5 mm or more, and thick fog.

4. **Send what to do.** The farmer gets 3 short tips for their crop, plus a rain or fog line when needed, as a WhatsApp message and a voice note in their language. On a safe night, they get a short "no frost tonight" note.

5. **Officer dashboard.** Agricultural officers can monitor registered farms on a red, amber and green map, identify vulnerable farms, view forecasts and crop-specific advice, register additional farms, play Hindi voice alerts and use **Run now** to initiate an immediate weather assessment.

The tips for the 23 crops come from published ICAR and IMD frost advisories and other agricultural research sources, with references in the [README](../README.md#where-the-crop-advice-comes-from).

## AWS services

| Service | What it does |
|---|---|
| **EventBridge Scheduler** | Starts the alert run at 6 AM and 6 PM IST |
| **Step Functions** | Runs forecast → advice → voice → WhatsApp → save for each farm, 5 at a time, with farm-level failure handling |
| **Lambda** (Python 3.12) | Every workflow step, the API and the WhatsApp webhook |
| **API Gateway** (HTTP API) | The API for the dashboard and Twilio's webhook |
| **DynamoDB** | Farms, alerts and WhatsApp users |
| **S3** | Voice notes, shared through 1-hour links, deleted after 30 days |
| **Polly** | Hindi and English voice notes (voice Kajal) |
| **Bedrock** (Nova Lite) | Hindi tips for crops outside the 23 predefined crops |
| **Transcribe** | Converts a farmer's Hindi voice note to text |
| **Systems Manager Parameter Store** | Twilio and Sarvam keys, kept out of the code |
| **Location Service** | The agricultural officer dashboard map |
| **Amplify Hosting** | Hosts the React dashboard |
| **SAM** | Manages the backend infrastructure as code |

The AWS infrastructure runs in Mumbai (`ap-south-1`). Outside AWS, the project uses Open-Meteo for weather forecasts, Twilio's WhatsApp Sandbox for messaging, and Sarvam AI for voice generation in eight Indian languages.

## Built to keep working

- **Graceful fallbacks.** If regional voice generation fails, the system attempts Hindi audio delivery. If audio generation fails, text remains available. If Bedrock fails, fixed Hindi tips are used.
- **Source-based agricultural advice.** The 23 predefined crops use fixed advisory lines. Bedrock is instructed to rewrite existing frost recommendations for other crops.
- **Reliable alert processing.** Individual farm failures are handled separately. WhatsApp delivery is not retried after message-processing failures, reducing duplicate delivery risk. Repeated runs update the stored daily alert.
- **Cost-efficient architecture.** Serverless and on-demand infrastructure minimizes idle resource usage.

## AI tools used

- **In the app:** Amazon Bedrock (Nova Lite) for tips on crops outside the 23 predefined crops; Amazon Polly for Hindi and English voice; Sarvam AI (Bulbul) for voice in the other eight languages; Amazon Transcribe for Hindi voice notes from farmers.
- **To build it:** Claude (Anthropic), through Claude Code and the Claude app, helped plan the build and write much of the code, tests and documentation, make the logo and architecture diagram, and edit the demo video. We reviewed and merged every change.

## Limits and what's next

- WhatsApp only lets us send free-form messages to a farmer within 24 hours of their last message, and the demo uses Twilio's Sandbox. Going live needs a verified business number and approved message templates, which a partner such as a Krishi Vigyan Kendra could help provide.
- The translations and crop tips should be checked by native speakers and an agronomist before real farmers rely on them.
- The forecast is model data for one location, so real conditions in a field can differ.
- The current dashboard is a hackathon prototype. Production deployment would require secure officer authentication and appropriate access controls.
- Future development includes additional languages, regional-language voice recognition, and partnerships with agricultural institutions.

## Team

- **Ayaan** ([@moonylit](https://github.com/moonylit)): Farm API, officer dashboard and map, multilingual WhatsApp integration, crop-specific advisories, rain and fog detection, morning scheduling, README and architecture diagram.
- **Rohan** ([@rohanmoholkar](https://github.com/rohanmoholkar)): Core frost alert engine, Bedrock and Polly integration, Step Functions, evening scheduling, alert API, UI improvements, WhatsApp setup and writeup.


