from typing import Final

from strands import Agent
from strands.models.openai import OpenAIModel
from task_models import TaskPlan
from task_prompt import API_KEY, BASE_URL, MAX_TOKENS, MODEL, SYSTEM_PROMPT, build_user_prompt, render_tasks


def main() -> None:
    model: Final = OpenAIModel(
        client_args={"base_url": BASE_URL, "api_key": API_KEY, "timeout": 120, "max_retries": 2},
        model_id=MODEL,
        params={"max_tokens": MAX_TOKENS},
    )
    agent: Final = Agent(model=model, system_prompt=SYSTEM_PROMPT, callback_handler=None)
    result: Final = agent(build_user_prompt(), structured_output_model=TaskPlan)

    plan: Final = result.structured_output
    assert isinstance(plan, TaskPlan)
    print(render_tasks([task.model_dump() for task in plan.tasks]))
    print(f"\nusage: {result.metrics.accumulated_usage}")


if __name__ == "__main__":
    main()
