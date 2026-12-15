import os
from collections.abc import Mapping, Sequence
from typing import Final

BASE_URL: Final = os.environ.get("AI_PLATFORM_BASE_URL", "http://localhost:4000/v1").rstrip("/")
API_KEY: Final = os.environ.get("AI_PLATFORM_API_KEY", "")
MODEL: Final = os.environ.get("AI_PLATFORM_MODEL", "claude-haiku-5-5")
MAX_TOKENS: Final = 4000

GLOSSARY: Final = """\
- 本番切替: 旧基幹システムから新基幹システムへ本番環境を切り替える作業。実施日は 2027-02-13 (土)。
- UAT: 業務部門が実施する受入テスト。UAT 完了が本番切替の前提条件。
- 凍結期間: 本番切替の 2 週間前 (2027-01-30) 以降。この期間はプログラム変更を原則禁止する。
- データ移行リハーサル: 本番と同じ手順で旧システムのデータを新システムに移す予行演習。
- P1: 本番切替の判定 (Go/No-Go) に影響する、または凍結期間までに終わらないと手戻りが大きい作業。
- P2: 本番切替までに必要だが、遅れても判定には影響しない作業。
- P3: 本番切替後でもよい作業、または改善提案。
"""

SOURCE_DATA: Final = """\
# 基幹システム移行プロジェクト 定例会議メモ (2026-12-14)
参加者: 佐藤 (PM), 鈴木 (開発), 高橋 (インフラ), 田中 (業務部門)

- 田中: UAT で請求書の消費税端数処理が旧システムと 1 円ずれる不具合が 3 件出ている。経理部としては直らないと受け入れられない。
- 鈴木: 端数処理の修正は 3 日ほどで対応できる。ただし修正後に UAT の再テストが必要。
- 高橋: 2 回目のデータ移行リハーサルで所要時間が 14 時間かかった。切替の作業枠は 10 時間なので短縮が必要。
- 高橋: 新システムの監視アラートの通知先がまだ開発チームの個人アドレスのままになっている。
- 佐藤: 切替当日の連絡体制表がまだない。来週中に作りたい。
- 田中: 帳票のレイアウトを少し見やすくしたいという要望が営業部から来ている。急ぎではない。
- 鈴木: 旧システムの停止後のログ保管方針が決まっていない。監査部門に確認が必要。
"""

SYSTEM_PROMPT: Final = """\
あなたはシステム移行プロジェクトの PMO アシスタントです。
与えられた会議メモから実施すべきタスクを漏れなく抽出し、用語集の定義に従って優先度 (P1, P2, P3) を付けてください。
担当者や期限がメモから読み取れない場合は "未定" としてください。期限は YYYY-MM-DD 形式で書いてください。
"""


def build_user_prompt() -> str:
    return f"## 用語集\n{GLOSSARY}\n## 会議メモ\n{SOURCE_DATA}"


def build_messages() -> list[dict[str, str]]:
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": build_user_prompt()},
    ]


def render_tasks(tasks: Sequence[Mapping[str, object]]) -> str:
    ordered: Final = sorted(tasks, key=lambda task: str(task["priority"]))
    return "\n".join(
        f"[{task['priority']}] {task['title']} (担当: {task['assignee']}, 期限: {task['due_date']})\n"
        f"    理由: {task['priority_reason']}"
        for task in ordered
    )
