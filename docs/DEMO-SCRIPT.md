# Himrakshak demo video script (about 2 minutes)

**Before recording**
- Run the pipeline once (Run now) so pins have colours. If tonight is warm everywhere, say so honestly in the video: green pins are a real result, and the Kullu farm in the high valley is the most likely to show frost.
- Phone volume up. Record the phone screen (or Chrome's phone view at 360 px wide) plus the AWS console in a laptop browser.
- Keep the Step Functions graph of a finished run open in a tab, and the S3 audio folder in another.
- Every number said in the video is from a cited source (see the README) or from the app itself.

| Time | Screen | Voiceover |
|---|---|---|
| 0:00 to 0:15 | Title card: हिमरक्षक · Himrakshak. Then a still of a frost-hit field, or the README problem section. | "In January 2023, a few nights of frost hit north India. In one Haryana district, frost damaged mustard on 87,000 of 95,000 hectares. Himrakshak turns tonight's forecast into a Hindi voice note a farmer can just listen to." |
| 0:15 to 0:30 | The app on a phone: map with coloured pins, the farm list with "आज रात … °C · लाइव". | "Himrakshak watches every farm's forecast. Each pin is tonight's risk: red is severe frost, amber is risk, green is safe. The live line is tonight's low from Open-Meteo." |
| 0:30 to 0:50 | Tap the map, fill in a farm (name, village, crop), tap खेत जोड़ें. The new grey pin appears. | "Adding a farm takes ten seconds: tap the field on the map, add a name, village and crop." |
| 0:50 to 1:05 | Tap **Run now**. Spinner, then Done. Pins change colour. | "Every evening at 6 PM the pipeline runs by itself. Run now starts it on demand." |
| 1:05 to 1:25 | Tap **▶ सुनें** on a red or amber farm. Let 8 to 10 seconds of the Hindi voice note play. Show the alert card with the 3 Hindi lines. | (Let the voice play.) "The farmer gets three simple steps for tonight, in Hindi, as a voice note." |
| 1:25 to 1:50 | Architecture diagram, then the Step Functions graph of the finished run, then the S3 audio files. | "Under the hood: EventBridge Scheduler starts Step Functions. For each farm, Lambda reads the forecast, Amazon Bedrock writes the Hindi advice, Amazon Polly speaks it, and S3 and DynamoDB keep it. The app runs on Amplify with an Amazon Location map." |
| 1:50 to 2:00 | Back to the map with red pins. Team names. | "Next: WhatsApp and phone-call alerts, and more languages. Himrakshak: frost alerts a farmer can hear." |

**After recording**
- Check the video is under 3:00 (the limit) and the audio is clear.
- Upload to YouTube (unlisted is fine) and add the link to the README.
