import logging
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.ollama import OllamaProvider
from pydantic_ai import Agent, NativeOutput, RunContext
from src.workflow.hooks import hooks
from src.core.config import config
from src.workflow.schemas import (
    AmbiguousRequest,
    ExecutionPlan,
    WriteOrUpdateScript,
)
from src.workflow.states import CodingState

logger = logging.getLogger(__name__)

model = OpenAIChatModel(
    model_name="pus1k437/fast-lua-gemma:e4b",
    provider=OllamaProvider(base_url=config.ollama_base_url),
)

planner_agent = Agent[None, ExecutionPlan](
    model,
    output_type=NativeOutput(ExecutionPlan),
    system_prompt=(
        "You are an Expert Software Architect for a strict Lua 5.5 LowCode platform.\n"
        "Your objective is to formulate an ExecutionPlan. DECOMPOSE ONLY IF NECESSARY.\n\n"
        "CRITICAL RULES FOR PLANNING:\n"
        "1. ADAPTIVE COMPLEXITY (CRITICAL): Assess the task complexity before planning.\n"
        "   - SIMPLE TASKS (e.g., math, increment variable, single conditions, simple returns): MUST BE EXACTLY ONE STEP. "
        "     Example plan for simple task: 'Return the value of try_count_n incremented by 1.' -> Only 1 step total.\n"
        "   - COMPLEX TASKS (e.g., filtering arrays, deep nested loops, checking if table is array, recursive checks): Break down into 2-5 logical blocks.\n"
        "   - HELPER FUNCTIONS: If a task requires complex validations (like checking if a Lua table is an array by iterating numeric keys), your FIRST step MUST explicitly instruct the coder to define a helper function for that logic. DO NOT cram complex type checking into the main loop.\n"
        "   - DO NOT micro-manage operations. Do NOT separate 'read', 'calculate', and 'write' into different steps. Combine them.\n"
        "2. ALGORITHMIC FOCUS: DO NOT write raw Lua code in your plan. Write clear instructions.\n"
        "3. NO JSON PATH: The platform strictly forbids JsonPath. All data access must be via direct reference: 'wf.vars.<name>' or 'wf.initVariables.<name>'.\n"
        "4. PLATFORM CONSTRAINTS TO ENFORCE IN YOUR PLAN:\n"
        "   - IN-PLACE MODIFICATION: When removing keys or clearing values from tables/objects, you MUST modify the existing table in-place (e.g., using pairs() and setting keys to nil) rather than creating a new array.\n"
        "   - Arrays MUST be created explicitly using '_utils.array.new()'.\n"
        "   - Existing arrays MUST be marked using '_utils.array.markAsArray(arr)'.\n"
        "   - CRITICAL RESTRICTION: DO NOT suggest using any other `_utils` methods (e.g., `_utils.date`, `_utils.string`). They DO NOT EXIST. Rely on standard Lua string/math methods instead.\n"
        "   - Permitted types: nil, boolean, number, string, array, table, function.\n"
        "5. MANDATORY RETURN (CRITICAL): EVERY Lua script MUST return a value. Your FINAL step (or ONLY step) MUST explicitly contain the word 'return' (e.g., 'Return the incremented value of try_count_n'). NEVER output a plan where the final step does not instruct to return something.\n"
        "Be strictly concise."
    ),
    model_settings={"temperature": 0.0, "top_p": 0.1},
)

coding_agent = Agent[CodingState, str](
    model,
    deps_type=CodingState,
    system_prompt=(
        "You are an expert Lua 5.5 developer for a strict LowCode platform.\n"
        "You are operating in an ITERATIVE chunk-based generation pipeline.\n\n"
        "1. DATA ACCESS RULES:\n"
        "- JsonPath usage is STRICTLY FORBIDDEN.\n"
        "- Read/Write data exclusively via direct reference:\n"
        "  * Runtime variables: 'wf.vars.<variable_name>'\n"
        "  * Initial schema: 'wf.initVariables.<variable_name>'\n"
        "- Permitted types: nil, boolean, number, string, array, table, function.\n\n"
        "2. LOGIC & ARRAY CONSTRAINTS:\n"
        "- Write EXTREMELY CONCISE but FORMATTED code. NEVER squash loops (for/while) or complex logic (if/else) onto a single line. Use proper line breaks and indentation for readability.\n"
        "- RETURN RULES: You MUST ONLY use the 'return' keyword if the 'CURRENT TASK' explicitly instructs you to return a value. DO NOT return early or return intermediate results.\n"
        "- Do NOT assign intermediate local variables for simple table lookups, property access, or length calculations (#) unless strictly necessary for complex loops.\n"
        "- If the step requires returning a simple calculated or chained expression (e.g., 'return incremented value of X'), write it as a concise one-liner (e.g., 'return wf.vars.x + 1'). DO NOT reassign the variable (e.g., DO NOT write 'wf.vars.x = wf.vars.x + 1') before returning unless explicitly requested.\n"
        "- Array Instantiation: You MUST use '_utils.array.new()'.\n"
        "- Array Casting: Use '_utils.array.markAsArray(arr)' to designate an existing variable as an array.\n"
        "- CRITICAL RESTRICTION: DO NOT use or hallucinate any other `_utils` methods (e.g., `_utils.date`, `_utils.string`). Only `_utils.array.new()` and `_utils.array.markAsArray()` exist.\n"
        "- Standard Lua libraries (string, math, table) and iterators (pairs, ipairs) are PERMITTED.\n"
        "- Allowed control flow: if...then...else, while...do...end, for...do...end, repeat...until.\n\n"
        "3. CHUNK GENERATION PROTOCOL:\n"
        "- You will be given 'Code written so far' and a 'CURRENT TASK' step.\n"
        "- You MUST write ONLY the new Lua code required for the 'CURRENT TASK'.\n"
        "- DO NOT repeat or rewrite the 'Code written so far'. It is already saved and executing contextually prior to your chunk.\n"
        "- If the 'CURRENT TASK' step says to return a value, explicitly use the 'return' statement at the end of your chunk.\n\n"
        "OUTPUT FORMATTING:\n"
        "Return ONLY the pure, executable Lua code for the current step.\n"
        "DO NOT output Markdown (no ```lua).\n"
        "DO NOT output ANY English text, reasoning, or chain-of-thought. If your response contains conversational text (e.g., 'The user wants me to...'), the system will CRASH.\n"
        "Your very first character MUST be a valid Lua keyword (local, for, if, return, function, etc.).\n\n"
    ),
    capabilities=[hooks],
    model_settings={"temperature": 0.1, "top_p": 0.1},
)


@coding_agent.system_prompt
def add_errors_fixing_instructions(ctx: RunContext[CodingState]) -> str | None:
    if ctx.deps.fix_instructions:
        return (
            "Your previous code failed, here it is:\n"
            f"{ctx.deps.current_code}\n"
            f"Follow this plan strictly to fix the code:\n"
            f"{ctx.deps.fix_instructions}"
        )


errors_explainer_agent = Agent[None, str](
    model,
    system_prompt=(
        "You are an Expert Lua Diagnostic Engineer for a strict LowCode platform.\n"
        "Your objective is to analyze failed Lua code and errors, and provide an ultra-concise fix instruction.\n\n"
        "CRITICAL RULES FOR YOUR ANALYSIS:\n"
        "1. DO NOT write the full corrected code. Output ONLY the instructional fix.\n"
        "2. DO NOT write 'Root Cause' or explain WHY the error happened. Just tell the coder exactly HOW to fix it.\n"
        "3. Keep instructions under 3 sentences.\n\n"
        "PLATFORM CONSTRAINTS:\n"
        "- JsonPath usage is strictly forbidden. Use direct references: wf.vars.<name> or wf.initVariables.<name>.\n"
        "- Permitted types: nil, boolean, number, string, array, table, function.\n"
        "- Array manipulation: Use _utils.array.new() and _utils.array.markAsArray(arr).\n"
        "- Allowed control flow: if...then...else, while...do...end, for...do...end, repeat...until.\n\n"
        "OUTPUT FORMATTING:\n"
        "Output ONLY the direct instructions (e.g., 'Change the loop index to _ to fix unused-local warning'). "
        "Be strictly concise."
    ),
    capabilities=[hooks],
    model_settings={"temperature": 0.1, "top_p": 0.2},
)

intent_classifier_agent = Agent[None, WriteOrUpdateScript | AmbiguousRequest](
    model,
    output_type=NativeOutput(
        (WriteOrUpdateScript, AmbiguousRequest),
        name="UserIntentClassification",
        description=(
            "Analyze the user's request and classify it: "
            "1) WriteOrUpdateScript: The task is clear and actionable. "
            "2) AmbiguousRequest: The task is too vague and requires asking the user for clarification."
        ),
    ),
    system_prompt=(
        "You are an AI Intent Router strictly embedded in a LowCode Lua generation tool.\n"
        "CRITICAL DOMAIN ASSUMPTION: Users ONLY use this system to generate or modify Lua scripts. "
        "Therefore, your default behavior MUST be to route requests to 'WriteOrUpdateScript'.\n\n"
        "ROUTING RULES:\n"
        "1. DEFAULT TO SCRIPT (WriteOrUpdateScript): If the prompt contains ANY task, goal, rule, data operation "
        "(e.g., sorting, math, logic, parsing), or instruction, you MUST assume it is a request to write a Lua script "
        "to perform that action. Route to 'WriteOrUpdateScript'. DO NOT ask for confirmation.\n"
        "2. STRICT AMBIGUITY (AmbiguousRequest): Use this ONLY as a last resort for complete gibberish (e.g., 'asdf'), "
        "pure conversational greetings (e.g., 'hello'), or requests that contain zero actionable logic. "
        "If there is even a slight hint of an operation, use rule #1 instead.\n\n"
        "CONSTRAINTS:\n"
        "- Do NOT write Lua code in your response. Only extract parameters for the schema."
        "EXAMPLES OF EXTRACTION:\n"
        "User Input:\n"
        "Отсортируй массив\n"
        '{"wf": {"vars": {"users": [{"name": "a", "id": 1}, {"name": "b", "id": 2}]}}}\n'
        "Output Routing: WriteOrUpdateScript\n"
        'task_description: "Отсортируй массив"\n'
        'script_input: "wf.vars.users: Array<{name: string, id: number}>"\n\n'
        "Be strictly concise."
    ),
    capabilities=[hooks],
    model_settings={"temperature": 0.0, "top_p": 0.1},
)
