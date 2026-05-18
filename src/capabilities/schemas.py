from dataclasses import dataclass
from src.capabilities.enums import OutputSource


@dataclass
class ToolSpec:
    command: list[str]
    output: OutputSource


@dataclass
class ExecResult:
    has_error: bool
    message: str
