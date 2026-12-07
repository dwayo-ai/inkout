from __future__ import annotations

import copy
import json

from inkout import Scrubber

S = Scrubber(regions=("US", "IN"), plugins=False)


def test_openai_messages_with_tool_calls_and_json_arguments() -> None:
    messages = [
        {"role": "system", "content": "You help support. Escalate to ops@example.com if stuck."},
        {
            "role": "user",
            "content": [
                {"type": "text", "text": "My SSN is 123-45-6789"},
                {"type": "image_url", "image_url": {"url": "https://example.com/a.png"}},
            ],
        },
        {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": "call_1",
                    "type": "function",
                    "function": {
                        "name": "lookup",
                        "arguments": json.dumps(
                            {
                                "ssn": "123-45-6789",
                                "card": 4111111111111111,
                                "nested": {"mail": "a@example.com"},
                            }
                        ),
                    },
                }
            ],
        },
        {"role": "tool", "tool_call_id": "call_1", "content": '{"phone": "(415) 555-2671"}'},
    ]
    before = copy.deepcopy(messages)
    safe, vault = S.redact_messages(messages)
    assert messages == before  # input is not mutated
    assert safe[0]["content"] == "You help support. Escalate to <EMAIL_ADDRESS_1> if stuck."
    assert safe[1]["content"][0]["text"] == "My SSN is <US_SSN_1>"
    assert safe[1]["content"][1] == messages[1]["content"][1]
    args = json.loads(safe[2]["tool_calls"][0]["function"]["arguments"])
    assert args == {
        "ssn": "<US_SSN_1>",
        "card": "<CREDIT_CARD_1>",
        "nested": {"mail": "<EMAIL_ADDRESS_2>"},
    }
    assert safe[2]["tool_calls"][0]["id"] == "call_1"
    assert safe[2]["tool_calls"][0]["function"]["name"] == "lookup"
    assert safe[3]["content"] == '{"phone": "<US_PHONE_1>"}'
    assert vault.get("<CREDIT_CARD_1>") == "4111111111111111"


def test_unchanged_json_arguments_are_left_byte_for_byte() -> None:
    raw = '{"city":  "Pune","n":3}'
    safe, _ = S.redact_messages(
        [{"role": "assistant", "tool_calls": [{"function": {"name": "f", "arguments": raw}}]}]
    )
    assert safe[0]["tool_calls"][0]["function"]["arguments"] == raw


def test_anthropic_content_blocks() -> None:
    messages = [
        {"role": "user", "content": [{"type": "text", "text": "PAN ABCPE1234F"}]},
        {
            "role": "assistant",
            "content": [
                {"type": "text", "text": "Checking."},
                {
                    "type": "tool_use",
                    "id": "tu_1",
                    "name": "verify",
                    "input": {"name": "Priya", "email": "p@example.com"},
                },
            ],
        },
        {
            "role": "user",
            "content": [
                {
                    "type": "tool_result",
                    "tool_use_id": "tu_1",
                    "content": [{"type": "text", "text": "mobile +91 98765 43210"}],
                }
            ],
        },
    ]
    safe, _ = S.redact_messages(messages)
    assert safe[0]["content"][0]["text"] == "PAN <IN_PAN_1>"
    block = safe[1]["content"][1]
    assert block["input"] == {"name": "Priya", "email": "<EMAIL_ADDRESS_1>"}
    assert (block["id"], block["name"]) == ("tu_1", "verify")
    assert safe[2]["content"][0]["content"][0]["text"] == "mobile <IN_PHONE_1>"
    assert safe[2]["content"][0]["tool_use_id"] == "tu_1"


def test_redact_json_and_paths() -> None:
    done = S.redact_json({"user": {"ssn": "123-45-6789"}, "ids": ["a@example.com", 7]})
    assert done.value == {"user": {"ssn": "<US_SSN_1>"}, "ids": ["<EMAIL_ADDRESS_1>", 7]}
    assert {f.path for f in done.findings} == {"$.user.ssn", "$.ids[0]"}
    assert done.report.counts == {"US_SSN": 1, "EMAIL_ADDRESS": 1}


def test_same_history_gives_same_placeholders_every_turn() -> None:
    history = [
        {"role": "user", "content": "mail a@example.com"},
        {"role": "assistant", "content": "ok"},
    ]
    turn_one, _ = S.redact_messages(history)
    turn_two, _ = S.redact_messages([*history, {"role": "user", "content": "and b@example.com"}])
    assert turn_two[0] == turn_one[0]
    assert turn_two[2]["content"] == "and <EMAIL_ADDRESS_2>"
