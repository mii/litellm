import json
import sys
import urllib.error
import urllib.request
from typing import Final

from task_prompt import API_KEY, BASE_URL, MAX_TOKENS, MODEL, build_messages, render_tasks

TASK_PLAN_SCHEMA: Final = {
    "type": "object",
    "additionalProperties": False,
    "required": ["tasks"],
    "properties": {
        "tasks": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "title",
                    "description",
                    "assignee",
                    "due_date",
                    "priority",
                    "priority_reason",
                    "glossary_terms",
                ],
                "properties": {
                    "title": {"type": "string", "description": "タスク名 (40 文字以内)"},
                    "description": {"type": "string", "description": "タスクの内容と完了条件"},
                    "assignee": {"type": "string", "description": "担当者。不明な場合は 未定"},
                    "due_date": {"type": "string", "description": "期限 (YYYY-MM-DD)。不明な場合は 未定"},
                    "priority": {"type": "string", "enum": ["P1", "P2", "P3"]},
                    "priority_reason": {
                        "type": "string",
                        "description": "用語集のどの定義に当てはまるかを含めた優先度の根拠",
                    },
                    "glossary_terms": {"type": "array", "items": {"type": "string"}},
                },
            },
        }
    },
}


def main() -> None:
    body: Final = {
        "model": MODEL,
        "messages": build_messages(),
        "max_tokens": MAX_TOKENS,
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "task_plan", "strict": True, "schema": TASK_PLAN_SCHEMA},
        },
    }
    request: Final = urllib.request.Request(
        f"{BASE_URL}/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            payload = json.load(response)
    except urllib.error.HTTPError as error:
        sys.exit(f"HTTP {error.code}: {error.read().decode('utf-8')}")

    message: Final = payload["choices"][0]["message"]
    plan: Final = json.loads(message["content"])
    print(render_tasks(plan["tasks"]))
    print(f"\nusage: {payload['usage']}")


if __name__ == "__main__":
    main()
