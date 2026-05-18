import asyncio
from src.api.schemas import GeneratePayload
from src.capabilities.retrieval import case_retrieval
import logging
from pydantic_evals import Dataset
from src.api.logging import setup_logging
from src.core.config import config
from pydantic_ai.models.google import GoogleModel
from pydantic_ai.providers.google import GoogleProvider
from src.evals.cases import (
    email_case,
    try_counter,
    variables_clearing,
    iso_8601,
    datatype_check,
    array_sort,
    to_square,
    time_convertion,
)
from pydantic_evals.evaluators import LLMJudge

from src.evals.schemas import CaseInput
from src.workflow.graph import run_graph

dataset = Dataset(
    name="code quality",
    cases=[
        email_case,
        try_counter,
        variables_clearing,
        iso_8601,
        datatype_check,
        array_sort,
        to_square,
        time_convertion,
    ],
    evaluators=[
        LLMJudge(
            rubric=(
                "Evaluate if the ACTUAL OUTPUT achieves the same functional goal as the EXPECTED OUTPUT. Different approaches (e.g., creating a new filtered array vs. mutating the existing one in-place) are ACCEPTABLE as long as the returned data structure"
                "matches the expected shape. Do not penalize the use of platform-specific methods like _utils.array.new() if they are used correctly."
                "CRITERIA: "
                "1. Functional Equivalence: The logic must produce the exact same outcome. "
                "2. Constraints: The code MUST use the same specific variable references "
                "(e.g., wf.vars) as the expected output. "
                "3. Formatting tolerance: Ignore minor differences in whitespace or variable "
                "naming ONLY IF it does not change the Lua execution logic. "
                "4. STRICT FAIL: Fail the test if the actual output contains markdown blocks (```lua), "
                "comments, or hallucinated methods not present in the expected output."
            ),
            include_input=True,
            include_expected_output=True,
            model=GoogleModel(
                "gemma-4-31b-it",
                provider=GoogleProvider(
                    api_key=config.GOOGLE_API_KEY.get_secret_value()
                ),
            ),
        ),
    ],
)


async def prepare_graph_run(case_input: CaseInput):
    return await run_graph(
        GeneratePayload(prompt=case_input.prompt + case_input.script_input)
    )


async def main():
    case_retrieval.load_embeddings()
    setup_logging(level=logging.ERROR)
    evaluate_results = await dataset.evaluate(prepare_graph_run)
    print(evaluate_results)


if __name__ == "__main__":
    asyncio.run(main())
