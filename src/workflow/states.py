from dataclasses import dataclass, field
from typing import Literal

from src.workflow.schemas import ErrorMessage, SubTask


@dataclass
class CodingState:
    task_descritption: str | None = None
    script_input: str | None = None
    current_code: str | None = None

    raw_errors: list[ErrorMessage] = field(default_factory=list)
    fix_instructions: str | None = None
    global_fix_instructions: str | None = None
    is_whole_code_validation: bool = False

    number_of_retries: int = 0
    max_retries: int = 3

    hitl: HumanInTheLoopState | None = None
    decomposed_task: DecomposedState | None = None
    case_example: CaseExampleState | None = None


@dataclass
class HumanInTheLoopState:
    reason: Literal["AmbiguousRequest", "ExceededNumbersOfRetries"]
    original_prompt: str
    clarifying_question: str


@dataclass
class DecomposedState:
    tasks: list[SubTask] = field(default_factory=list)
    index: int = 0
    accumulated_code: str | None = None


@dataclass
class CaseExampleState:
    prompt: str
    output: str
