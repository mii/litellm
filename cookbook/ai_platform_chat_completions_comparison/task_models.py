from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Task(BaseModel):
    model_config = ConfigDict(frozen=True)

    title: str = Field(description="タスク名 (40 文字以内)")
    description: str = Field(description="タスクの内容と完了条件")
    assignee: str = Field(description="担当者。不明な場合は 未定")
    due_date: str = Field(description="期限 (YYYY-MM-DD)。不明な場合は 未定")
    priority: Literal["P1", "P2", "P3"]
    priority_reason: str = Field(description="用語集のどの定義に当てはまるかを含めた優先度の根拠")
    glossary_terms: list[str] = Field(description="根拠に使った用語集の用語")


class TaskPlan(BaseModel):
    model_config = ConfigDict(frozen=True)

    tasks: list[Task]
