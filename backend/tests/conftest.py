import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

# Fake credentials/region so boto3 never touches a real account in unit tests.
os.environ.update({
    "AWS_ACCESS_KEY_ID": "testing",
    "AWS_SECRET_ACCESS_KEY": "testing",
    "AWS_SESSION_TOKEN": "testing",
    "AWS_DEFAULT_REGION": "ap-south-1",
    "AWS_REGION": "ap-south-1",
    "FARMS_TABLE": "Farms",
    "ALERTS_TABLE": "Alerts",
    "AUDIO_BUCKET": "himrakshak-audio-123456789012",
    "STATE_MACHINE_ARN": "arn:aws:states:ap-south-1:123456789012:stateMachine:himrakshak",
    "WHATSAPP_USERS_TABLE": "WhatsAppUsers",
})
