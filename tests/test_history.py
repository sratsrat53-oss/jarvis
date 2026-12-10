import Jarvis


def _tool_call(tc_id):
    return {
        "role": "assistant",
        "content": "",
        "tool_calls": [{
            "id": tc_id,
            "type": "function",
            "function": {"name": "execute_powershell", "arguments": "{}"},
        }],
    }


def test_short_history_untouched():
    msgs = [{"role": "system", "content": "s"}, {"role": "user", "content": "1"}]
    assert Jarvis.trim_history(msgs, limit=10) == msgs


def test_trim_keeps_system_and_starts_with_user():
    msgs = [{"role": "system", "content": "s"}]
    for i in range(40):
        msgs.append({"role": "user", "content": f"u{i}"})
        msgs.append({"role": "assistant", "content": f"a{i}"})

    trimmed = Jarvis.trim_history(msgs, limit=20)

    assert trimmed[0]["role"] == "system"
    assert trimmed[1]["role"] == "user"
    assert len(trimmed) <= 21


def test_trim_drops_leading_orphan_tool_results():
    msgs = [
        {"role": "system", "content": "s"},
        {"role": "user", "content": "u1"},
        _tool_call("t1"),
        {"role": "tool", "tool_call_id": "t1", "content": "ok"},
        {"role": "assistant", "content": "готово"},
        {"role": "user", "content": "u2"},
        {"role": "assistant", "content": "ответ"},
    ]

    # limit=4 оставляет хвост, начинающийся с tool-сообщения
    trimmed = Jarvis.trim_history(msgs, limit=4)

    assert trimmed[0]["role"] == "system"
    assert trimmed[1] == {"role": "user", "content": "u2"}
    assert all(m.get("role") != "tool" for m in trimmed)


def test_trim_keeps_tool_calls_paired_with_results():
    msgs = [{"role": "system", "content": "s"}]
    for i in range(6):
        msgs.append({"role": "user", "content": f"u{i}"})
        msgs.append(_tool_call(f"t{i}"))
        msgs.append({"role": "tool", "tool_call_id": f"t{i}", "content": "r"})
        msgs.append({"role": "assistant", "content": f"a{i}"})

    trimmed = Jarvis.trim_history(msgs, limit=7)

    seen_ids = set()
    for msg in trimmed[1:]:
        if msg.get("role") == "assistant":
            for tc in msg.get("tool_calls") or []:
                seen_ids.add(tc["id"])
        if msg.get("role") == "tool":
            assert msg["tool_call_id"] in seen_ids
