from __future__ import annotations
from typing import Annotated
from src.capabilities.retrieval import case_retrieval
from dataclasses import dataclass
import logging
from pathlib import Path
from pydantic_graph import BaseNode, Edge, End, Graph, GraphRunContext
from pydantic_graph.persistence.file import FileStatePersistence
from src.api.schemas import GeneratePayload
from src.workflow.schemas import (
    AmbiguousRequest,
    ClarifyOutput,
    WriteOrUpdateScript,
)
from src.workflow.states import CodingState, DecomposedState, HumanInTheLoopState
from src.capabilities.static_analyzer import lua_static_analyzer
from src.workflow.agents import (
    coding_agent,
    errors_explainer_agent,
    intent_classifier_agent,
    planner_agent,
)


logger = logging.getLogger(__name__)


@dataclass
class IntentClassification(BaseNode[CodingState]):
    """
    Определяем запрос пользователя. Разделяем промпт и json инпут (если имеется). Уходим в HumanInTheLoop по необходимости.
    """

    prompt: str

    async def run(
        self, ctx: GraphRunContext[CodingState]
    ) -> DecomposeTask | HumanInTheLoop:
        if ctx.state.hitl and ctx.state.hitl.reason == "AmbiguousRequest":
            enriched_prompt = (
                f"Previous user prompt: {ctx.state.hitl.original_prompt}\n"
                f"Your clarifying question: {ctx.state.hitl.clarifying_question}\n"
                f"User's answer to your question: {self.prompt}\n\n"
                "Based on the original prompt and the user's clarification, determine the intent and create a clear, comprehensive task description."
            )
        elif ctx.state.hitl and ctx.state.hitl.reason == "ExceededNumbersOfRetries":
            enriched_prompt = (
                f"Current task description: {ctx.state.hitl.original_prompt}\n"
                f"We failed to generate working code. The compiler/linter returned these errors:\n{ctx.state.hitl.clarifying_question}\n\n"
                f"The user provided the following fix instruction or hint: {self.prompt}\n\n"
                "Analyze the user's hint in the context of the failed task and the errors. Update and clarify the task description so the coding agent can successfully write the script."
            )
        else:
            enriched_prompt = self.prompt

        ctx.state.hitl = None
        ctx.state.decomposed_task = None
        ctx.state.case_example = None
        ctx.state.fix_instructions = None
        ctx.state.number_of_retries = 0

        intent = (await intent_classifier_agent.run(enriched_prompt)).output

        if isinstance(intent, WriteOrUpdateScript):
            ctx.state.task_descritption = intent.task_description
            ctx.state.script_input = intent.script_input

            return DecomposeTask()

        if isinstance(intent, AmbiguousRequest):
            ctx.state.hitl = HumanInTheLoopState(
                reason="AmbiguousRequest",
                original_prompt=self.prompt,
                clarifying_question=intent.clarifying_question,
            )
            return HumanInTheLoop()


@dataclass
class HumanInTheLoop(BaseNode[CodingState]):
    async def run(self, ctx: GraphRunContext[CodingState]) -> IntentClassification:
        pass


@dataclass
class CaseRetrieval(BaseNode[CodingState]):
    """
    Легкой embedding моделью достаем пример кода подходящего под генерацию ТЕКУЩЕЙ ЗАДАЧИ.
    """

    async def run(self, ctx: GraphRunContext[CodingState]) -> GenerateCode:
        ctx.state.case_example = case_retrieval.retriev_example(
            query=ctx.state.task_descritption + ctx.state.script_input
        )

        return GenerateCode()


@dataclass
class DecomposeTask(BaseNode[CodingState]):
    """
    Разбиваем запрос на подзадачи с подробным описанием выполнения каждой.
    """

    async def run(self, ctx: GraphRunContext[CodingState]) -> CaseRetrieval:
        ctx.state.decomposed_task = DecomposedState(
            tasks=(
                await planner_agent.run(
                    f"Task: {ctx.state.task_descritption}\n"
                    f"Data: {ctx.state.script_input}\n\n"
                )
            ).output.steps
        )

        return CaseRetrieval()


@dataclass
class GenerateCode(BaseNode[CodingState, None, ClarifyOutput | str]):
    """
    Пишем код для текущей задачи или исправляем ошибки, в зависимости от стейта.
    """

    async def run(
        self, ctx: GraphRunContext[CodingState]
    ) -> (
        Annotated[LuaCompiler, Edge(label="Проверяем текущую задачу")]
        | Annotated[HumanInTheLoop, Edge(label="Уточнение от юзера")]
    ):
        step = ctx.state.decomposed_task.tasks[ctx.state.decomposed_task.index]

        if ctx.state.fix_instructions:
            ctx.state.number_of_retries += 1

            if ctx.state.number_of_retries >= ctx.state.max_retries:
                ctx.state.hitl = HumanInTheLoopState(
                    reason="ExceededNumbersOfRetries",
                    original_prompt=ctx.state.task_descritption,
                    clarifying_question=f"\n{'\n'.join(f'{error.source}: {error.message}' for error in ctx.state.raw_errors)}",
                )
                return HumanInTheLoop()

            prompt = (
                f"Overall Task: {ctx.state.task_descritption}\n"
                f"Data Schema & Examples:\n{ctx.state.script_input}\n\n"
                f"Code written so far:\n```lua\n{ctx.state.decomposed_task.accumulated_code}\n```\n"
                f"YOUR CURRENT TASK: {step.description}\n\n"
                f"Your last attempt to write code for this task failed.\n"
                f"Fix Plan:\n{ctx.state.fix_instructions}\n\n"
                f"Write ONLY the corrected Lua snippet for the CURRENT TASK. Do not rewrite the 'Code written so far'."
            )

            ctx.state.fix_instructions = None
        else:
            prompt = (
                f"Overall Task: {ctx.state.task_descritption}\n"
                f"Data Schema & Examples:\n{ctx.state.script_input}\n\n"
            )

            if ctx.state.case_example:
                prompt += (
                    f"Reference Snippet (Use this syntax/pattern if relevant):\n"
                    f"```lua\n{ctx.state.case_example.output}\n```\n\n"
                )

            if ctx.state.decomposed_task.index > 0:
                prompt += (
                    f"Code written so far:\n```lua\n{ctx.state.decomposed_task.accumulated_code}\n```\n"
                    f"Do not repeat the 'Code written so far'. Output only the new snippet.\n"
                )
            prompt += (
                f"YOUR CURRENT TASK: Write ONLY the Lua code for this specific step:\n"
                f"{step.description}\n"
            )

        if ctx.state.global_fix_instructions:
            prompt += (
                f"\nCRITICAL WARNING FROM PREVIOUS RUN:\n"
                f"Our previous complete script failed validation.\n"
                f"Keep this rule in mind while writing the current step:\n"
                f"{ctx.state.global_fix_instructions}\n\n"
            )

        ctx.state.current_code = (
            f"{ctx.state.decomposed_task.accumulated_code}\n"
            if ctx.state.decomposed_task.accumulated_code
            else ""
        ) + (
            await coding_agent.run(
                prompt,
                deps=ctx.state,
            )
        ).output

        return LuaCompiler()


@dataclass
class LowCodeRestrictions(BaseNode[CodingState]):
    """
    Проверяем итоговый код на ограничения платформы.
    """

    async def run(
        self, ctx: GraphRunContext[CodingState]
    ) -> (
        Annotated[ErrorsExplainer, Edge(label="Ограничения LowCode")]
        | LuaLanguageServer
    ):
        await lua_static_analyzer.validate_lowcode(state=ctx.state)

        if ctx.state.raw_errors:
            return ErrorsExplainer()

        return LuaLanguageServer()


@dataclass
class LuaCompiler(BaseNode[CodingState]):
    """
    Проверяем написанную задачу компилятором.
    """

    async def run(
        self, ctx: GraphRunContext[CodingState]
    ) -> (
        Annotated[ErrorsExplainer, Edge(label="Ошибка компиляции")]
        | Annotated[LowCodeRestrictions, Edge(label="Проверяем итоговое решение")]
        | Annotated[GenerateCode, Edge(label="Следующая задача")]
    ):
        await lua_static_analyzer.validate_with_compiler(state=ctx.state)

        if ctx.state.raw_errors:
            return ErrorsExplainer()

        ctx.state.decomposed_task.accumulated_code = ctx.state.current_code
        if ctx.state.decomposed_task.index == len(ctx.state.decomposed_task.tasks) - 1:
            ctx.state.is_whole_code_validation = True

            return LowCodeRestrictions()

        ctx.state.decomposed_task.index += 1

        return GenerateCode()


@dataclass
class LuaLanguageServer(BaseNode[CodingState, None, str]):
    """
    Проверяем итоговый код language server'ом.
    """

    async def run(
        self, ctx: GraphRunContext[CodingState]
    ) -> Annotated[ErrorsExplainer, Edge(label="Ошибка Линтера")] | End[str]:
        await lua_static_analyzer.validate_with_language_server(state=ctx.state)

        if ctx.state.raw_errors:
            return ErrorsExplainer()

        return End(ctx.state.current_code)


@dataclass
class ErrorsExplainer(BaseNode[CodingState]):
    """
    Формируем план исправления ошибок на основе исходного traceback.
    """

    async def run(self, ctx: GraphRunContext[CodingState]) -> GenerateCode:
        prompt = (
            f"Please analyze this failed code chunk and provide a fix plan.\n"
            f"Original Task:\n{ctx.state.task_descritption}\n"
            f"Data Schema & Examples:\n{ctx.state.script_input}\n\n"
            f"Failed Code:\n```lua\n{ctx.state.current_code}\n`\n\n"
            f"Errors:\n{'\n'.join(f'{error.source}: {error.message}' for error in ctx.state.raw_errors)}"
        )

        ctx.state.fix_instructions = (await errors_explainer_agent.run(prompt)).output
        ctx.state.raw_errors = []

        if ctx.state.is_whole_code_validation:
            ctx.state.is_whole_code_validation = False
            ctx.state.decomposed_task.index = 0
            ctx.state.decomposed_task.accumulated_code = None
            ctx.state.global_fix_instructions = ctx.state.fix_instructions
            ctx.state.fix_instructions = None

        return GenerateCode()


# TODO: ловить если pydantic_ai.exceptions.UnexpectedModelBehavior - прокает если переполняет контекст возможный
lua_graph = Graph(
    nodes=(
        IntentClassification,
        CaseRetrieval,
        DecomposeTask,
        GenerateCode,
        LowCodeRestrictions,
        LuaCompiler,
        LuaLanguageServer,
        ErrorsExplainer,
        HumanInTheLoop,
    )
)


async def run_graph(
    payload: GeneratePayload,
) -> str | ClarifyOutput:
    persistence = FileStatePersistence(Path(f"history_{payload.request_id}.json"))
    persistence.set_graph_types(lua_graph)

    if snapshot := await persistence.load_next():
        state = snapshot.state
        node = IntentClassification(prompt=payload.prompt)
    else:
        state = CodingState()
        node = IntentClassification(prompt=payload.prompt)

    async with lua_graph.iter(node, state=state, persistence=persistence) as run:
        async for node in run:
            if isinstance(node, IntentClassification):
                logger.info(f"Clarifying user intent with requst:\n{payload.prompt}")

            if isinstance(node, DecomposeTask):
                logger.info(
                    (
                        "Decomposing user's intent:\n"
                        f"Task: {run.state.task_descritption}"
                        f"Input schema: {run.state.script_input}"
                    )
                )

            if isinstance(node, CaseRetrieval):
                logger.info("Trying to retrieve similar cases")

            if isinstance(node, GenerateCode):
                logger.info(
                    (
                        "Generating code for this task\n:"
                        f"{run.state.decomposed_task.tasks[run.state.decomposed_task.index].description}"
                    )
                )

            if isinstance(node, LuaCompiler):
                logger.info("Checking code chunk with LuaCompiler")

            if isinstance(node, LowCodeRestrictions):
                logger.info("Checking code for LowCode platform retrictions")

            if isinstance(node, LuaLanguageServer):
                logger.info("Checking code with Lua Language Server")

            if isinstance(node, ErrorsExplainer):
                logger.info(
                    (
                        f"Formulating happened error for coding agent (attempt={run.state.number_of_retries})\n:"
                        f"{run.state.raw_errors}"
                    )
                )

            if isinstance(node, HumanInTheLoop):
                logger.info("Asking user for clarifying question")
                return ClarifyOutput(
                    reason=run.state.hitl.reason,
                    question=run.state.hitl.clarifying_question,
                )

            if isinstance(node, End):
                logger.info(f"Final output:\n{run.result.output}")
                return run.result.output
