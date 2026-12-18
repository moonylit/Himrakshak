# Himrakshak demo video script (target 2:30, hard limit 3:00)

The judges only see this video, and a feature that isn't in it doesn't count. So it has to show three things clearly: **what it does, who it is for, and where AWS fits**.

## Before recording

- [ ] Backend deployed, demo farms seeded, app open on Amplify (or locally with `VITE_API_URL` set to the live API).
- [ ] Press **Run now** once, so pins have colours and there is a fresh Step Functions run to show.
- [ ] If tonight is warm everywhere, keep it honest: green pins are a real result. Kullu (high valley) is the farm most likely to show frost. Do **not** edit data to fake a red pin.
- [ ] Phone volume up. Record the phone screen, or Chrome's device view at 360 px wide, so it looks like a farmer's phone.
- [ ] Open these AWS console tabs in Mumbai (`ap-south-1`): Step Functions (the finished run's graph view), EventBridge Scheduler (the 6 PM schedule), S3 (the voice notes folder), DynamoDB (`Alerts` items).
- [ ] Close other tabs and hide bookmarks. Don't show account IDs, keys or email addresses on screen.

## Script

| Time | Screen | Voiceover |
|---|---|---|
| 0:00 to 0:12 | Title card: **हिमरक्षक · Himrakshak**, "Frost alerts a farmer can hear". | "In January 2023, a few nights of ground frost hit north India. In one Haryana district, frost damaged mustard on 87,000 of 95,000 hectares." |
| 0:12 to 0:25 | README problem section, then the app on the phone. | "The fix is cheap, a light irrigation in the evening and covering young plants, but only if the farmer knows tonight. Himrakshak tells them, in Hindi, as a voice note." |
| 0:25 to 0:45 | Map with coloured pins, then the farm list with "आज रात … °C · लाइव". | "Every farm is a pin. Red is severe frost, amber is risk, green is safe. This line is tonight's low from the live forecast." |
| 0:45 to 1:00 | Tap the map, fill in name, village and crop, tap खेत जोड़ें. The new pin appears. | "Adding a farm takes ten seconds: tap the field, add a name, village and crop." |
| 1:00 to 1:15 | Tap **Run now**. Spinner, then done. Pins change colour. | "Every evening at 6 PM this runs by itself. Run now starts it on demand." |
| 1:15 to 1:40 | Tap a red or amber farm, then **▶ सुनें**. Let 8 to 10 seconds of the Hindi voice play. Zoom on the three Hindi lines and the label "Written by Amazon Bedrock". | (Let the voice play.) "Three simple steps for tonight, for this farmer's crop, read out in Hindi." |
| 1:40 to 2:15 | Architecture diagram (5 s). Then the console tabs, about 6 s each: EventBridge schedule at 6 PM IST → Step Functions graph with every step green → S3 voice notes → DynamoDB alert item. | "Here's the AWS side. EventBridge Scheduler starts a Step Functions workflow every evening. For each farm, Lambda reads the forecast, Amazon Bedrock writes the Hindi advice, Amazon Polly speaks it, and S3 and DynamoDB keep it. If Bedrock fails, fixed Hindi tips go out instead, so a farmer is never left without an alert. The app runs on Amplify with an Amazon Location map, all in the Mumbai region." |
| 2:15 to 2:30 | Back to the map. Team names: Ayaan and Rohan. | "Next: WhatsApp and phone-call alerts and more languages. Himrakshak: frost alerts a farmer can hear." |

## If something isn't working on recording day

- **Bedrock still blocked on the account:** the card will say "Standard advice (fallback)". Show it as it is and say "Bedrock writes the advice; right now this account is using the built-in fallback." Don't claim Bedrock wrote it.
- **No voice note on a farm:** the phone's own Hindi voice reads the lines. Say "this phone is reading the lines" rather than calling it Polly.
- **WhatsApp:** show the sign-up and the alert on a phone only if it worked live that day. If it didn't, leave it out of the video and keep "WhatsApp alerts" in the closing line as next.
- **Every pin is green:** say so. Then open an older alert or Kullu, if it has one, to show the voice note.

## After recording

- [ ] Length under 3:00 and the voice note audible.
- [ ] Upload to YouTube as **public or unlisted**, then open the link in a signed-out (incognito) window to check it plays.
- [ ] Put the link in the README table and in docs/WRITEUP.md, and remove every `TODO before submit` line.
