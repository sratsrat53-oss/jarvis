"""Language consistency tests: complete key sets, English UI without Cyrillic."""

import re

import pytest

import Jarvis
import lang


CYRILLIC = re.compile(r"[А-Яа-яЁё]")

# The language picker is intentionally bilingual: it shows both options in their
# own scripts, so this is the one English string allowed to contain Cyrillic.
BILINGUAL_KEYS = {"language_prompt"}


def test_language_key_sets_match():
    assert set(lang.TEXTS["en"]) == set(lang.TEXTS["ru"])


@pytest.mark.parametrize("key", sorted(lang.TEXTS["en"]))
def test_english_text_is_non_empty_and_not_cyrillic(monkeypatch, key):
    monkeypatch.setattr(lang, "JARVIS_LANG", "en")
    value = lang.t(key)

    assert isinstance(value, str) and value.strip(), f"{key} is empty"

    if key in BILINGUAL_KEYS:
        assert "English" in value and "Русский" in value
        return

    assert not CYRILLIC.search(value), f"{key} contains Cyrillic: {value!r}"


def test_english_system_prompt_is_english(monkeypatch):
    monkeypatch.setattr(Jarvis, "JARVIS_LANG", "en")
    monkeypatch.setattr(Jarvis, "MEMORY_FACTS", [])
    monkeypatch.setattr(Jarvis.memory, "get_all_facts", lambda: [])

    prompt = Jarvis._build_system_prompt()

    assert "'sir'" in prompt
    assert not CYRILLIC.search(prompt), "English prompt contains Russian text"


def test_russian_system_prompt_is_russian(monkeypatch):
    monkeypatch.setattr(Jarvis, "JARVIS_LANG", "ru")
    monkeypatch.setattr(Jarvis, "MEMORY_FACTS", [])
    monkeypatch.setattr(Jarvis.memory, "get_all_facts", lambda: [])

    prompt = Jarvis._build_system_prompt()

    assert "Ты — Джарвис" in prompt
    assert "сэр" in prompt
    assert "You are Jarvis" not in prompt