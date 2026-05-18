from contextlib import asynccontextmanager
import asyncio
import re
import tempfile
from typing import AsyncContextManager
from src.capabilities.enums import OutputSource
from src.capabilities.schemas import ExecResult, ToolSpec
from src.workflow.schemas import ErrorMessage
from src.workflow.states import CodingState


_JSONPATH_RE = re.compile(r"jsonpath|\$\.", re.IGNORECASE)
_DANGEROUS_LIBS_RE = re.compile(
    r"\b(os\.|io\.|require\s*\(|load\s*\(|loadstring\s*\(|dofile\s*\(|debug\.)"
)
_ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


class LuaStaticAnalyzer:
    @staticmethod
    async def _normalize(text: str) -> str:
        return "\n".join(
            line
            for raw_line in _ANSI_RE.sub("", text).splitlines()
            if (line := raw_line.strip())
        )

    # TODO: сейчас все кладется в общую папку. 2 запроса - 2 файла в одной папке и проверятся дальше будут все файлы. надо добавить доп папку которая будет разделять запросы
    @asynccontextmanager
    async def _write_to_tempfile(self, code: str) -> AsyncContextManager:
        with tempfile.NamedTemporaryFile(
            mode="w", dir="/app/lua", prefix="lua_code_", suffix=".lua"
        ) as file:
            file.write(code)
            file.seek(0)

            yield file

    # TODO: проверять что сама тулза не упала и возвращать норм данные в таком кейсе
    async def _exec_process(self, tool: ToolSpec) -> str:
        proc = await asyncio.create_subprocess_exec(
            *tool.command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        stdout, stderr = await proc.communicate()

        return ExecResult(
            has_error=proc.returncode,
            message=stderr.decode()
            if tool.output == OutputSource.STDERR
            else stdout.decode(),
        )

    async def validate_lowcode(self, state: CodingState) -> None:
        cleaned_code = re.sub(r"--.*", "", state.current_code)

        if _JSONPATH_RE.search(cleaned_code):
            state.raw_errors.append(
                ErrorMessage(
                    message="JsonPath and `$.` syntax are forbidden. Access variables directly, e.g. `wf.vars.json.IDOC",
                    source="Low Code Restrictions",
                )
            )

        if match := _DANGEROUS_LIBS_RE.search(cleaned_code):
            state.raw_errors.append(
                ErrorMessage(
                    message=f"`{match.group()}` is forbidden in the LowCode sandbox.",
                    source="Low Code Restrictions",
                )
            )

        if "wf.vars" not in cleaned_code and "wf.initVariables" not in cleaned_code:
            state.raw_errors.append(
                ErrorMessage(
                    message="Input variables are in `wf.vars` or `wf.initVariables`.",
                    source="Low Code Restrictions",
                )
            )

    async def validate_with_compiler(self, state: CodingState) -> None:
        async with self._write_to_tempfile(code=state.current_code) as file:
            result = await self._exec_process(
                tool=ToolSpec(
                    command=["luac", "-p", file.name],
                    output=OutputSource.STDERR,
                )
            )

            if result.has_error:
                state.raw_errors.append(
                    ErrorMessage(message=result.message, source="Lua Compiler")
                )

    async def validate_with_language_server(self, state: CodingState) -> None:
        async with self._write_to_tempfile(code=state.current_code):
            result = await self._exec_process(
                tool=ToolSpec(
                    command=["lua-language-server", "--check=lua/"],
                    output=OutputSource.STDOUT,
                )
            )

            if result.has_error:
                state.raw_errors.append(
                    ErrorMessage(
                        message=await self._normalize(result.message),
                        source="Lua Language Server",
                    )
                )


lua_static_analyzer = LuaStaticAnalyzer()
