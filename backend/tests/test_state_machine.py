import json
from pathlib import Path

ASL = json.loads((Path(__file__).parents[1] / "statemachine" / "himrakshak.asl.json").read_text())
MAP = ASL["States"]["ProcessFarms"]
STEPS = MAP["ItemProcessor"]["States"]


def test_top_level_flow_and_query_language():
    assert ASL["QueryLanguage"] == "JSONata" and ASL["StartAt"] == "LoadFarms"
    assert ASL["States"]["LoadFarms"]["Next"] == "ProcessFarms"
    assert MAP["End"] is True


def test_map_concurrency_and_item_flow():
    assert MAP["Type"] == "Map" and MAP["MaxConcurrency"] == 5
    assert MAP["ItemProcessor"]["StartAt"] == "Forecast"
    order, state = [], "Forecast"
    while state:
        order.append(state)
        state = STEPS[state].get("Next")
    assert order == ["Forecast", "Advice", "Voice", "NotifyWhatsApp", "SaveAlert"]


def test_every_processing_task_retries_twice_with_backoff_and_catches():
    for name in ("Forecast", "Advice", "Voice", "SaveAlert"):
        step = STEPS[name]
        retry = step["Retry"][0]
        assert retry["MaxAttempts"] == 2 and retry["BackoffRate"] > 1 and "States.ALL" in retry["ErrorEquals"]
        catch = step["Catch"][0]
        assert "States.ALL" in catch["ErrorEquals"]
        expected = "NotifyWhatsApp" if name == "Voice" else "LogFailure"
        assert catch["Next"] == expected
    assert STEPS["LogFailure"]["End"] is True and STEPS["SaveAlert"]["End"] is True


def test_all_next_targets_exist_and_placeholders_are_known():
    for state in STEPS.values():
        targets = [state.get("Next")] + [c["Next"] for c in state.get("Catch", [])]
        assert all(t in STEPS for t in targets if t)
    placeholders = set(__import__("re").findall(r"\$\{(\w+)\}", json.dumps(ASL)))
    assert placeholders == {"LoadFarmsFunctionArn", "ForecastFunctionArn", "AdviceFunctionArn",
                            "VoiceFunctionArn", "SaveAlertFunctionArn", "LogFailureFunctionArn",
                            "NotifyWhatsAppFunctionArn"}


def test_voice_failure_keeps_the_text_alert_without_audio():
    catch = STEPS["Voice"]["Catch"][0]
    assert "$states.input" in catch["Output"] and "'audioKey': ''" in catch["Output"]
    assert "'voiceError': $states.errorOutput.Error" in catch["Output"]  # visible in the run history


def test_whatsapp_step_never_retries_and_never_blocks_save():
    step = STEPS["NotifyWhatsApp"]
    # Only a throttled invoke is retried: the function never ran, so no double message.
    assert [r["ErrorEquals"] for r in step["Retry"]] == [["Lambda.TooManyRequestsException"]]
    catch = step["Catch"][0]
    assert catch["Next"] == "SaveAlert" and catch["Output"] == "{% $states.input %}"
    assert step["Next"] == "SaveAlert"
