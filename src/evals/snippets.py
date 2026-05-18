from textwrap import dedent

from pydantic_evals import Case
from src.evals.schemas import CaseInput

get_last_element = Case(
    name="get_last_array_element",
    inputs=CaseInput(
        prompt="Получи последний элемент из массива",
        script_input="wf.vars.array: Array<any>",
    ),
    expected_output="return wf.vars.array[#wf.vars.array]",
)

delete_keys = Case(
    name="delete_keys_from_table",
    inputs=CaseInput(
        prompt="Удали определенные ключи (например, ID и CALL) из таблицы/объекта",
        script_input="wf.vars.obj: Record<string, any>",
    ),
    expected_output=dedent(
        """\
        for key, _ in pairs(wf.vars.obj) do
        if key == "ID" or key == "CALL" then
        wf.vars.obj[key] = nil
        end
        end
        return wf.vars.obj"""
    ),
)

filter_array = Case(
    name="filter_array_condition",
    inputs=CaseInput(
        prompt="Отфильтруй массив и верни только элементы, подходящие под условие (например, status == 'active')",
        script_input="wf.vars.items: Array<{status: string}>",
    ),
    expected_output=dedent(
        """\
        local result = _utils.array.new()
        for _, item in ipairs(wf.vars.items) do
        if item.status == "active" then
        table.insert(result, item)
        end
        end
        return result"""
    ),
)

safe_substring = Case(
    name="safe_substring",
    inputs=CaseInput(
        prompt="Сделай безопасную обрезку строки с проверкой границ, чтобы не выйти за пределы",
        script_input="wf.vars.text: string",
    ),
    expected_output=dedent(
        """\
        local str = wf.vars.text
        local start, finish = 1, 4
        local s = string.sub(str, start, math.min(finish, #str))
        return s ~= "" and s or "00\""""
    ),
)

format_iso_date = Case(
    name="format_iso_date",
    inputs=CaseInput(
        prompt="Сформируй строку даты в формате ISO 8601 из отдельных компонентов",
        script_input="wf.vars.year: string, wf.vars.month: string, wf.vars.day: string",
    ),
    expected_output=dedent(
        """\
        return string.format(
        '%s-%s-%sT00:00:00.00000Z',
        wf.vars.year, wf.vars.month, wf.vars.day
        )"""
    ),
)

ensure_array = Case(
    name="ensure_array_type",
    inputs=CaseInput(
        prompt="Проверь, является ли переменная массивом (числовые ключи), и если нет, оберни ее в массив",
        script_input="wf.vars.data: any",
    ),
    expected_output=dedent(
        """\
        local t = wf.vars.data
        if type(t) ~= "table" then
        return {t}
        end
        local isArray = true
        for k, _ in pairs(t) do
        if type(k) ~= "number" or math.floor(k) ~= k then
        isArray = false
        break
        end
        end
        return isArray and t or {t}"""
    ),
)

match_iso_date = Case(
    name="match_iso_date",
    inputs=CaseInput(
        prompt="Распарси строку даты с помощью регулярного выражения (match) и извлеки компоненты года, месяца, дня",
        script_input="wf.vars.iso_str: string",
    ),
    expected_output=dedent(
        """\
        local iso_str = wf.vars.iso_str
        local year, month, day, hour, min, sec = iso_str:match("^(%d%d%d%d)%-(%d%d)%-(%d%d)T(%d%d):(%d%d):(%d%d)")
        if not year then
        return nil
        end
        return {year=tonumber(year), month=tonumber(month), day=tonumber(day)}"""
    ),
)

leap_year = Case(
    name="leap_year_check",
    inputs=CaseInput(
        prompt="Проверь год на високосность математически",
        script_input="wf.vars.year: number",
    ),
    expected_output=dedent(
        """\
        local year = wf.vars.year
        return (year % 4 == 0 and year % 100 ~= 0) or (year % 400 == 0)"""
    ),
)

array_instantiation = Case(
    name="array_instantiation",
    inputs=CaseInput(
        prompt="Создай новый пустой массив",
        script_input="",
    ),
    expected_output="return _utils.array.new()",
)

string_to_number_math = Case(
    name="string_to_number_math",
    inputs=CaseInput(
        prompt="Преобразуй строку в число (tonumber) и выполни математическую операцию (возведи в квадрат)",
        script_input="wf.vars.num_str: string",
    ),
    expected_output=dedent(
        """\
        local n = tonumber(wf.vars.num_str)
        return n * n"""
    ),
)

snippets_list = [
    get_last_element,
    delete_keys,
    filter_array,
    safe_substring,
    format_iso_date,
    ensure_array,
    match_iso_date,
    leap_year,
    array_instantiation,
    string_to_number_math,
]
