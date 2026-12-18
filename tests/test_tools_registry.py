"""OpenAI function-calling registry: schema/dispatch parity and safe run_tool."""

import tools_registry


def _schema_names():
    return {item["function"]["name"] for item in tools_registry.TOOLS_SCHEMA}


def test_schema_and_dispatch_match():
    schema_names = _schema_names()
    dispatch_names = set(tools_registry.DISPATCH)

    assert schema_names <= dispatch_names, f"missing in DISPATCH: {schema_names - dispatch_names}"
    assert dispatch_names <= schema_names, f"missing in TOOLS_SCHEMA: {dispatch_names - schema_names}"


def test_schema_entries_are_openai_tools():
    for item in tools_registry.TOOLS_SCHEMA:
        assert item["type"] == "function"
        function = item["function"]
        assert isinstance(function["name"], str) and function["name"]
        assert isinstance(function["description"], str) and function["description"]
        params = function["parameters"]
        assert params["type"] == "object"
        assert isinstance(params["properties"], dict)
        assert isinstance(params["required"], list)


def test_run_tool_unknown_name_returns_message():
    result = tools_registry.run_tool("no_such_tool", "{}")

    assert result == "Unknown tool: no_such_tool"


def test_run_tool_broken_json_returns_error_string():
    result = tools_registry.run_tool("recall_memory", "{not json")

    assert isinstance(result, str)
    assert result.startswith("Error:")


def test_run_tool_recall_memory_returns_string():
    result = tools_registry.run_tool("recall_memory", "{}")

    assert isinstance(result, str)


def test_dispatch_wraps_exceptions():
    def boom(**_kwargs):
        raise RuntimeError("boom")

    original = tools_registry.DISPATCH.get("recall_memory")
    tools_registry.DISPATCH["recall_memory"] = tools_registry._safe(boom)
    try:
        result = tools_registry.run_tool("recall_memory", "{}")
    finally:
        if original is not None:
            tools_registry.DISPATCH["recall_memory"] = original

    assert result == "Error: boom"
