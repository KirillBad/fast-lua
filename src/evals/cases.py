from textwrap import dedent

from pydantic_evals import Case

from src.evals.schemas import CaseInput


email_case = Case(
    name="last_email_from_array",
    inputs=CaseInput(
        prompt="Из полученного списка email получи последний.",
        script_input=dedent(
            """\
            {
                "wf": {
                "vars": {
                    "emails": [
                    "user1@example.com",
                    "user2@example.com",
                    "user3@example.com"
                    ]
                }
                }
            }"""
        ),
    ),
    expected_output="return wf.vars.emails[#wf.vars.emails]",
)

try_counter = Case(
    name="increment_try_count",
    inputs=CaseInput(
        prompt="Увеличивай значение переменной try_count_n на каждой итерации",
        script_input=dedent(
            """\
            {
                "wf": {
                "vars": {
                    "try_count_n": 3
                }
                }
            }"""
        ),
    ),
    expected_output="return wf.vars.try_count_n + 1",
)

variables_clearing = Case(
    name="keep_only_id_entity_id_call",
    inputs=CaseInput(
        prompt="Отфильтруй массив результатов: сохрани исключительно ключи ID, ENTITY_ID и CALL, остальное удали.",
        script_input=dedent(
            """\
            {
            "wf": {
            "vars": {
                "RESTbody": {
                "result": [
                    {
                    "ID": 123,
                    "ENTITY_ID": 456,
                    "CALL": "example_call_1",
                    "OTHER_KEY_1": "value1",
                    "OTHER_KEY_2": "value2"
                    },
                    {
                    "ID": 789,
                    "ENTITY_ID": 101,
                    "CALL": "example_call_2",
                    "EXTRA_KEY_1": "value3",
                    "EXTRA_KEY_2": "value4"
                    }
                ]
                }
            }
            }
        }"""
        ),
    ),
    expected_output=dedent(
        """\
            result = wf.vars.RESTbody.result
            for _, filteredEntry in pairs(result) do
            for key, value in pairs(filteredEntry) do
            if key ~= "ID" and key ~= "ENTITY_ID" and key ~= "CALL" then
            filteredEntry[key] = nil
            end
            end
            end
            return result"""
    ),
)

iso_8601 = Case(
    name="convert_datum_time_to_iso8601",
    inputs=CaseInput(
        prompt="Преобразуй время из формата 'YYYYMMDD' и 'HHMMSS' в строку в формате ISO 8601 с использованием Lua.",
        script_input=dedent(
            """\
        {
            "wf": {
            "vars": {
                "json": {
                "IDOC": {
                    "ZCDF_HEAD": {
                    "DELIVERY": "123456789",
                    "SUBJECT": "Order Confirmation",
                    "DATUM": "20231015",
                    "TIME": "153000",
                    "STATUS": "Confirmed",
                    "ROUTE": "Route 66",
                    "ROUTE_TXT": "Main Distribution Route",
                    "ZCDF_PACKAGES": [
                        {
                        "id": "PKG001",
                        "number": "EXIDV001",
                        "weight": "10",
                        "volume": "50",
                        "length": "100",
                        "width": "50",
                        "height": "30",
                        "items": [
                            {
                            "sku": "SKU001",
                            "externalId": "MAT001",
                            "quantity": "5",
                            "weight": "2"
                            },
                            {
                            "sku": "SKU002",
                            "externalId": "MAT002",
                            "quantity": "3",
                            "weight": "1"
                            }
                        ]
                        },
                        {
                        "id": "PKG002",
                        "number": "EXIDV002",
                        "weight": "20",
                        "volume": "60",
                        "length": "120",
                        "width": "60",
                        "height": "40",
                        "items": [
                            {
                            "sku": "SKU003",
                            "externalId": "MAT003",
                            "quantity": "10",
                            "weight": "2"
                            }
                        ]
                        }
                    ]
                    }
                }
                }
            }
            }
        }"""
        ),
    ),
    expected_output=dedent(
        """\
        DATUM = wf.vars.json.IDOC.ZCDF_HEAD.DATUM
        TIME = wf.vars.json.IDOC.ZCDF_HEAD.TIME
        local function safe_sub(str, start, finish)
        local s = string.sub(str, start, math.min(finish, #str))
        return s ~= "" and s or "00"
        end
        year = safe_sub(DATUM, 1, 4)
        month = safe_sub(DATUM, 5, 6)
        day = safe_sub(DATUM, 7, 8)
        hour = safe_sub(TIME, 1, 2)
        minute = safe_sub(TIME, 3, 4)
        second = safe_sub(TIME, 5, 6)
        iso_date = string.format(
        '%s-%s-%sT%s:%s:%s.00000Z',
        year, month, day,
        hour, minute, second
        )
        return iso_date"""
    ),
)

datatype_check = Case(
    name="ensure_items_are_arrays",
    inputs=CaseInput(
        prompt="Как преобразовать структуру данных так, чтобы все элементы items в ZCDF_PACKAGES всегда были представлены в виде массивов, даже если они изначально не являются массивами",
        script_input=dedent(
            """\
            {
                "wf": {
                "vars": {
                    "json": {
                    "IDOC": {
                        "ZCDF_HEAD": {
                        "ZCDF_PACKAGES": [
                            { "items": [{"sku": "A"}, {"sku": "B"}] },
                            { "items": {"sku": "C"} }
                        ]
                        }
                    }
                    }
                }
                }
            }"""
        ),
    ),
    expected_output=dedent(
        """\
            function ensureArray(t)
            if type(t) ~= "table" then
            return {t}
            end
            local isArray = true
            for k, v in pairs(t) do
            if type(k) ~= "number" or math.floor(k) ~= k then
            isArray = false
            break
            end
            end
            return isArray and t or {t}
            end
            function ensureAllItemsAreArrays(objectsArray)
            if type(objectsArray) ~= "table" then
            return objectsArray
            end
            for _, obj in ipairs(objectsArray) do
            if type(obj) == "table" and obj.items then
            obj.items = ensureArray(obj.items)
            end
            end
            return objectsArray
            end
            return ensureAllItemsAreArrays(wf.vars.json.IDOC.ZCDF_HEAD.ZCDF_PACKAGES)"""
    ),
)


array_sort = Case(
    name="filter_rows_with_discount_or_markdown",
    inputs=CaseInput(
        prompt="Отфильтруй элементы из массива, чтобы включить только те, у которых есть значения в полях Discount или Markdown.",
        script_input=dedent(
            """\
            {
                "wf": {
                "vars": {
                    "parsedCsv": [
                    { "SKU": "A001", "Discount": "10%", "Markdown": "" },
                    { "SKU": "A002", "Discount": "", "Markdown": "5%" },
                    { "SKU": "A003", "Discount": null, "Markdown": null },
                    { "SKU": "A004", "Discount": "", "Markdown": "" }
                    ]
                }
                }
            }"""
        ),
    ),
    expected_output=dedent(
        """\
            local result = _utils.array.new()
            local items = wf.vars.parsedCsv
            for _, item in ipairs(items) do
            if (item.Discount ~= "" and item.Discount ~= nil) or (item.Markdown ~= "" and item.Markdown ~= nil) then
            table.insert(result, item)
            end
            end
            return result"""
    ),
)


to_square = Case(
    name="extend_existing_code_with_square",
    inputs=CaseInput(
        prompt="Добавь переменную с квадратом числа",
        script_input=dedent(
            """\
            {"num": "lua{return tonumber('5')}lua"}"""
        ),
    ),
    expected_output=dedent(
        """\
            local n = tonumber('5')
            return n * n"""
    ),
)


time_convertion = Case(
    name="convert_recall_time_to_unix",
    inputs=CaseInput(
        prompt="Конвертируй время в переменной recallTime в unix-формат.",
        script_input=dedent(
            """\
        {
            "wf": {
            "initVariables": {
                "recallTime": "2023-10-15T15:30:00+00:00"
            }
            }
        }"""
        ),
    ),
    expected_output=dedent(
        """\
        local iso_time = wf.initVariables.recallTime
        local days_in_month = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31}
        if not iso_time or not iso_time:match("^%d%d%d%d%-%d%d%-%d%dT") then
        return nil
        end
        local function is_leap_year(year)
        return (year % 4 == 0 and year % 100 ~= 0) or (year % 400 == 0)
        end
        local function days_since_epoch(year, month, day)
        local days = 0
        for y = 1970, year - 1 do
        days = days + (is_leap_year(y) and 366 or 365)
        end
        for m = 1, month - 1 do
        days = days + days_in_month[m]
        if m == 2 and is_leap_year(year) then
        days = days + 1
        end
        end
        days = days + (day - 1)
        return days
        end
        local function parse_iso8601_to_epoch(iso_str)
        if not iso_str then
        error("Дата не задана (nil)")
        end
        local year, month, day, hour, min, sec, ms, offset_sign, offset_hour, offset_min =
        iso_str:match("(%d+)-(%d+)-(%d+)T(%d+):(%d+):(%d+)%.(%d+)([+-])(%d+):(%d+)")
        if not year then
        year, month, day, hour, min, sec, offset_sign, offset_hour, offset_min =
        iso_str:match("(%d+)-(%d+)-(%d+)T(%d+):(%d+):(%d+)([+-])(%d+):(%d+)")
        ms = 0
        end
        if not year then
        error("Невозможно разобрать дату: " .. tostring(iso_str))
        end
        year = tonumber(year)
        month = tonumber(month)
        day = tonumber(day)
        hour = tonumber(hour)
        min = tonumber(min)
        sec = tonumber(sec)
        ms = tonumber(ms) or 0
        offset_hour = tonumber(offset_hour)
        offset_min = tonumber(offset_min)
        local total_days = days_since_epoch(year, month, day)
        local total_seconds = total_days * 86400 + hour * 3600 + min * 60 + sec
        local offset_seconds = offset_hour * 3600 + offset_min * 60
        if offset_sign == "-" then
        offset_seconds = -offset_seconds
        end
        return total_seconds - offset_seconds
        end
        local epoch_seconds = parse_iso8601_to_epoch(iso_time)
        return epoch_seconds"""
    ),
)
