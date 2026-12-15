import sys
from typing import Final

import openai
from openai import OpenAI
from task_models import TaskPlan
from task_prompt import API_KEY, BASE_URL, MAX_TOKENS, MODEL, build_messages, render_tasks


def main() -> None:
    client: Final = OpenAI(base_url=BASE_URL, api_key=API_KEY, timeout=120, max_retries=2)
    try:
        completion = client.chat.completions.parse(
            model=MODEL,
            messages=build_messages(),
            max_tokens=MAX_TOKENS,
            response_format=TaskPlan,
        )
    except openai.APIStatusError as error:
        sys.exit(f"HTTP {error.status_code}: {error.message}")

    plan: Final = completion.choices[0].message.parsed
    if plan is None:
        sys.exit(f"構造化出力を取得できませんでした: {completion.choices[0].message.refusal}")
    print(render_tasks([task.model_dump() for task in plan.tasks]))
    print(f"\nusage: {completion.usage}")


if __name__ == "__main__":
    main()
