import logging
from pydantic_ai.capabilities import Hooks


hooks = Hooks()


@hooks.on.before_model_request
async def log_request(ctx, request_context):
    logging.info(f"Sending this prompt to agent:\n{ctx.prompt}")
    return request_context
