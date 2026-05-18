from dataclasses import dataclass
from typing import Literal
from pydantic import BaseModel, Field


@dataclass
class ErrorMessage:
    message: str
    source: Literal["Low Code Restrictions", "Lua Compiler", "Lua Language Server"]


class SubTask(BaseModel):
    description: str = Field(
        description=(
            "A detailed, logical block of the algorithm. DO NOT write Lua code here. "
            "Describe the logic clearly. Do NOT separate read, calculate, and write into different steps. "
            "Example: 'Iterate over wf.vars.users. If the user is active, append to a new array created via _utils.array.new()'."
        )
    )
    variables_to_create_or_modify: list[str] = Field(
        description="A list of variable paths (e.g., 'wf.vars.result', 'wf.initVariables.status') that this step will read, modify, or create."
    )


class ExecutionPlan(BaseModel):
    steps: list[SubTask] = Field(
        description=(
            "An ordered, sequential list of algorithmic steps to solve the user's task. "
            "For simple tasks (e.g., 'get last element', 'increment variable', 'math operation'), MUST BE EXACTLY 1 step total. "
            "For complex tasks (filtering, loops, multiple conditions), break it down into 2-5 logical phases. "
            "CRITICAL: The final step (or the only step for simple tasks) MUST explicitly contain the word 'return' instructing the coder to return the result."
        )
    )


class WriteOrUpdateScript(BaseModel):
    """
    DEFAULT ACTION: Triggered for ANY actionable request, business logic, data operation, or code modification.
    """

    task_description: str = Field(
        description=(
            "The full context of what the script needs to achieve, extracted from the user's prompt. "
            "Keep it clear and actionable."
        )
    )
    script_input: str | None = Field(
        default=None,
        description=(
            "A programmatic schema representation of the input data (e.g., dot-notation or TypeScript-like types). "
            "CRITICAL: DO NOT copy the full JSON payload. Collapse arrays to a single element type. "
            "For primitive fields (strings, numbers), you MUST include an example value from the user's JSON to show the data format. "
            "Example: 'wf.vars.RESTbody.result: Array<{ID: number, ENTITY_ID: number, CALL: string (e.g., \"example_call\")}>'."
        ),
    )


class AmbiguousRequest(BaseModel):
    """
    FALLBACK ACTION: Triggered ONLY for completely empty requests, pure greetings, or meaningless gibberish.
    """

    clarifying_question: str = Field(
        description="A prompt asking the user what script they want to build."
    )


@dataclass
class ClarifyOutput:
    reason: str
    question: str
