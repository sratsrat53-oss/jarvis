"""Фоновое прослушивание кодового слова «Джарвис» через Vosk (потоково)."""

import json
import logging
import threading

import local_voice

WAKE_WORD = "джарвис"
WAKE_ONLY = "__WAKE_ONLY__"
WAKE_PATTERN = local_voice.WAKE_PATTERN
HAS_SD = local_voice.HAS_SD
HAS_VOSK = local_voice.HAS_VOSK


class WakeWordListener(threading.Thread):
    def __init__(self, voice_queue, language="ru-RU", energy_threshold=None,
                 pause_threshold=0.6, phrase_time_limit=8):
        super().__init__(daemon=True, name="WakeWordListener")
        self.voice_queue = voice_queue
        self.language = language
        self.available = HAS_SD and HAS_VOSK
        self._stop_event = threading.Event()
        self._armed = False

    def _emit(self, text: str) -> None:
        text = (text or "").strip()

        if not text:
            return

        match = WAKE_PATTERN.search(text.lower())

        if not match:
            return

        rest = WAKE_PATTERN.sub(" ", text).strip(" ,.!?-—\u2013")
        self.voice_queue.put(rest if rest else WAKE_ONLY)

    def _on_final(self, final_text: str, partial_text: str) -> None:
        text = final_text.strip() or partial_text.strip()
        match = WAKE_PATTERN.search(text.lower())

        if match:
            self._emit(text)
        elif self._armed and partial_text:
            self._emit(partial_text)

        self._armed = False

    def run(self):
        if not self.available:
            logging.info("Фоновое прослушивание недоступно: нет sounddevice или Vosk.")
            return

        model = local_voice.get_vosk_model()

        if model is None:
            logging.info("Фоновое прослушивание недоступно: модель Vosk не найдена.")
            return

        rec = local_voice.KaldiRecognizer(model, local_voice.SAMPLE_RATE)
        partial_text = ""

        try:
            with local_voice.sd.RawInputStream(
                samplerate=local_voice.SAMPLE_RATE,
                blocksize=4000, dtype="int16", channels=1,
            ) as stream:
                while not self._stop_event.is_set():
                    data, _ = stream.read(4000)

                    if rec.AcceptWaveform(bytes(data)):
                        final_text = json.loads(rec.Result()).get("text", "")
                        self._on_final(final_text, partial_text)
                        partial_text = ""
                        continue

                    partial = json.loads(rec.PartialResult()).get("partial", "")

                    if partial != partial_text:
                        partial_text = partial

                        if WAKE_PATTERN.search(partial.lower()):
                            self._armed = True
        except Exception as e:
            logging.info(f"Фоновое прослушивание остановлено: {e}")

    def stop(self):
        self._stop_event.set()