#!/usr/bin/env python3
import html
import json
import os
import sys
import urllib.error
import urllib.request
from typing import Any, Dict, List

ANKI_CONNECT_URL = os.getenv("ANKI_CONNECT_URL", "http://localhost:8765")
DEFAULT_DECK = os.getenv("ANKI_DECK", "Japanese Reading")
DEFAULT_NOTE_TYPE = os.getenv("ANKI_NOTE_TYPE", "Basic")


def fail(message: str) -> None:
    print(f"Error: {message}", file=sys.stderr)
    sys.exit(1)


def format_html(text: str) -> str:
    return html.escape(text).replace("\n", "<br>")


def invoke(action: str, params: Dict[str, Any]) -> Any:
    payload = json.dumps({"action": action, "version": 6, "params": params}).encode("utf-8")
    request = urllib.request.Request(
        ANKI_CONNECT_URL,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            raw = response.read().decode("utf-8")
    except urllib.error.URLError as exc:
        fail(
            "Failed to connect to AnkiConnect. Make sure Anki is open and AnkiConnect is installed. "
            f"Details: {exc}"
        )

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        fail("AnkiConnect returned invalid JSON.")

    if data.get("error"):
        fail(str(data["error"]))

    return data.get("result")


def build_notes(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    original_sentence = payload.get("original_sentence")
    rewrites = payload.get("rewrites")
    scenarios_zh = payload.get("scenarios_zh")
    explanation_zh = payload.get("explanation_zh")

    if not isinstance(original_sentence, str) or not original_sentence.strip():
        fail("'original_sentence' must be a non-empty string.")
    if not isinstance(rewrites, list) or len(rewrites) != 2 or not all(isinstance(item, str) and item.strip() for item in rewrites):
        fail("'rewrites' must be an array of exactly 2 non-empty strings.")
    if not isinstance(scenarios_zh, list) or len(scenarios_zh) != 2 or not all(isinstance(item, str) and item.strip() for item in scenarios_zh):
        fail("'scenarios_zh' must be an array of exactly 2 non-empty strings.")
    if not isinstance(explanation_zh, str) or not explanation_zh.strip():
        fail("'explanation_zh' must be a non-empty string.")

    card_1_front = "<br>".join([
        "使用场景",
        f"1. {format_html(scenarios_zh[0].strip())}",
        f"2. {format_html(scenarios_zh[1].strip())}",
    ])
    card_1_back = "<br>".join([
        "自然表达",
        f"1. {format_html(rewrites[0].strip())}",
        f"2. {format_html(rewrites[1].strip())}",
    ])

    card_2_front = format_html(original_sentence.strip())
    card_2_back = "<br><br>".join([
        f"说明：{format_html(explanation_zh.strip())}",
        "<br>".join([
            "改写：",
            f"1. {format_html(rewrites[0].strip())}",
            f"2. {format_html(rewrites[1].strip())}",
        ]),
    ])

    return [
        {
            "deckName": DEFAULT_DECK,
            "modelName": DEFAULT_NOTE_TYPE,
            "fields": {"Front": card_1_front, "Back": card_1_back},
            "options": {"allowDuplicate": True},
            "tags": ["japanese", "codex", "scenario"],
        },
        {
            "deckName": DEFAULT_DECK,
            "modelName": DEFAULT_NOTE_TYPE,
            "fields": {"Front": card_2_front, "Back": card_2_back},
            "options": {"allowDuplicate": True},
            "tags": ["japanese", "codex", "rewrite"],
        },
    ]


def main() -> None:
    if len(sys.argv) != 2:
        fail("Usage: add_anki_notes.py /path/to/payload.json")

    payload_path = sys.argv[1]

    try:
        with open(payload_path, "r", encoding="utf-8") as fh:
            payload = json.load(fh)
    except OSError as exc:
        fail(f"Could not read payload file: {exc}")
    except json.JSONDecodeError as exc:
        fail(f"Payload file is not valid JSON: {exc}")

    invoke("createDeck", {"deck": DEFAULT_DECK})
    notes = build_notes(payload)
    result = invoke("addNotes", {"notes": notes})

    if not isinstance(result, list) or len(result) != 2:
        fail("Unexpected response from AnkiConnect while adding notes.")

    if any(note_id is None for note_id in result):
        fail("AnkiConnect did not add all notes successfully.")

    print(json.dumps({"note_ids": result}, ensure_ascii=False))


if __name__ == "__main__":
    main()
