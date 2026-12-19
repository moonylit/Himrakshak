"""EventBridge target: an Amazon Transcribe job for a farmer's voice note finished.

Reads the Hindi text, finishes sign-up (crop and village), then deletes the
voice note, the transcript and the job, so no recording is kept.
"""
import json
import logging
import os

import boto3

from whatsapp import config, flow, i18n, users

logger = logging.getLogger()
logger.setLevel(logging.INFO)

_s3 = None
_transcribe = None


def _s3_client():
    global _s3
    if _s3 is None:
        _s3 = boto3.client("s3")
    return _s3


def _transcribe_client():
    global _transcribe
    if _transcribe is None:
        _transcribe = boto3.client("transcribe")
    return _transcribe


def read_transcript(bucket, key):
    data = json.loads(_s3_client().get_object(Bucket=bucket, Key=key)["Body"].read())
    parts = (data.get("results") or {}).get("transcripts") or []
    return " ".join(p.get("transcript", "") for p in parts).strip()


def _cleanup(bucket, job):
    s3 = _s3_client()
    listed = s3.list_objects_v2(Bucket=bucket, Prefix=f"whatsapp-in/{job}.").get("Contents", [])
    keys = [o["Key"] for o in listed] + [f"transcripts/{job}.json"]
    for key in keys:
        try:
            s3.delete_object(Bucket=bucket, Key=key)
        except Exception:  # noqa: BLE001 - the 30-day lifecycle rule is the backstop
            logger.warning("could not delete %s", key)
    try:
        _transcribe_client().delete_transcription_job(TranscriptionJobName=job)
    except Exception:  # noqa: BLE001
        logger.warning("could not delete transcription job %s", job)


def handler(event, context=None):
    detail = (event or {}).get("detail") or {}
    job = detail.get("TranscriptionJobName", "")
    wa_id = flow.wa_id_from_job(job)
    if not wa_id:
        return {"status": "ignored"}  # not one of ours
    bucket = os.environ["AUDIO_BUCKET"]
    user = users.get(wa_id) or {}
    if user.get("pendingJob") != job:
        _cleanup(bucket, job)
        return {"status": "stale"}
    if not config.enabled():
        return {"status": "not_configured"}

    outcome = "voice_failed"
    if detail.get("TranscriptionJobStatus") == "COMPLETED":
        try:
            said = read_transcript(bucket, f"transcripts/{job}.json")
            logger.info("transcript job=%s chars=%d", job, len(said))
            outcome = flow.complete(wa_id, said)
        except Exception:  # noqa: BLE001
            logger.exception("could not finish sign-up from transcript")
            flow.reply(wa_id, i18n.t(i18n.lang_of(user), "voice_failed"))
    else:
        logger.warning("transcription failed job=%s reason=%s", job, detail.get("FailureReason"))
        flow.reply(wa_id, i18n.t(i18n.lang_of(user), "voice_failed"))
    users.update(wa_id, pendingJob="")
    _cleanup(bucket, job)
    return {"status": outcome}
