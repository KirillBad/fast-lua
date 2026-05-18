from contextlib import asynccontextmanager
import logging
from typing import AsyncContextManager
from pathlib import Path

from fastapi import FastAPI, HTTPException, status
from starlette.responses import FileResponse

from src.api.logging import setup_logging
from src.workflow.graph import run_graph
from src.api.schemas import (
    GeneratePayload,
)
from src.workflow.schemas import ClarifyOutput
from src.capabilities.retrieval import case_retrieval


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncContextManager:
    setup_logging()
    case_retrieval.load_embeddings()
    yield


app = FastAPI(lifespan=lifespan)

logger = logging.getLogger(__name__)


@app.post(
    "/generate",
    summary="Сгенерировать код по тексту задачи",
    operation_id="generate",
)
async def generate(payload: GeneratePayload) -> str | ClarifyOutput:
    return await run_graph(payload=payload)


@app.get(
    "/history/{request_id}",
    summary="Получить историю выполнения",
    operation_id="get_history",
)
async def get_history(request_id: str) -> FileResponse:
    file = Path(f"history_{request_id}.json")

    if not file.exists():
        raise HTTPException(status_code=404, detail="History not found")

    return FileResponse(path=file, media_type="application/json")


@app.delete(
    "/history/{request_id}",
    summary="Удалить историю",
    operation_id="clear_history",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def clear_history(request_id: str) -> None:
    file = Path(f"history_{request_id}.json")

    if not file.exists():
        raise HTTPException(status_code=404, detail="History not found")

    file.unlink()
