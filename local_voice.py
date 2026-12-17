"""Локальный голос: Vosk (wake word и STT), faster-whisper (STT), Piper (TTS).

Модели лежат в models/ рядом с exe/скриптом, в git не попадают.
Скачивание — только после подтверждения пользователя.
"""

import json
import logging
import os
import queue
import re
import shutil
import sys
import tempfile
import threading
import time
import urllib.request
import wave
import zipfile
from array import array
from pathlib import Path
from typing import Callable, Optional

from lang import JARVIS_LANG, t

try:
    import sounddevice as sd
    HAS_SD = True
except Exception:
    sd = None
    HAS_SD = False

try:
    import numpy as np
    HAS_NP = True
except Exception:
    np = None
    HAS_NP = False

try:
    from vosk import Model as VoskModel, KaldiRecognizer, SetLogLevel
    HAS_VOSK = True
except Exception:
    VoskModel = KaldiRecognizer = None
    HAS_VOSK = False

try:
    from faster_whisper import WhisperModel
    HAS_WHISPER = True
except Exception:
    WhisperModel = None
    HAS_WHISPER = False

try:
    from piper_tts import PiperVoice
    HAS_PIPER = True
except Exception:
    try:
        from piper import PiperVoice
        HAS_PIPER = True
    except Exception:
        try:
            from piper.voice import PiperVoice
            HAS_PIPER = True
        except Exception:
            PiperVoice = None
            HAS_PIPER = False

try:
    from huggingface_hub import hf_hub_download
    HAS_HF = True
except Exception:
    hf_hub_download = None
    HAS_HF = False


BASE_DIR = (Path(sys.executable).resolve().parent
            if getattr(sys, "frozen", False)
            else Path(__file__).resolve().parent)
MODELS_DIR = BASE_DIR / "models"
WHISPER_DIR = MODELS_DIR / "whisper"
PIPER_DIR = MODELS_DIR / "piper"

VOSK_MODELS = {
    "en": {
        "name": "vosk-model-small-en-us-0.15",
        "url": "https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip",
        "size": "40 MB",
    },
    "ru": {
        "name": "vosk-model-small-ru-0.22",
        "url": "https://alphacephei.com/vosk/models/vosk-model-small-ru-0.22.zip",
        "size": "45 MB",
    },
}
_VOSK = VOSK_MODELS.get(JARVIS_LANG, VOSK_MODELS["en"])
VOSK_NAME = _VOSK["name"]
VOSK_URL = _VOSK["url"]
VOSK_SIZE = _VOSK["size"]
VOSK_DIR = MODELS_DIR / VOSK_NAME

PIPER_BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main/"
PIPER_VOICES = {
    "en_US-lessac-medium": "en/en_US/lessac/medium/en_US-lessac-medium",
    "en_US-amy-medium": "en/en_US/amy/medium/en_US-amy-medium",
    "ru_RU-dmitri-medium": "ru/ru_RU/dmitri/medium/ru_RU-dmitri-medium",
    "ru_RU-denis-medium": "ru/ru_RU/denis/medium/ru_RU-denis-medium",
    "ru_RU-irina-medium": "ru/ru_RU/irina/medium/ru_RU-irina-medium",
    "ru_RU-ruslan-medium": "ru/ru_RU/ruslan/medium/ru_RU-ruslan-medium",
}
DEFAULT_PIPER_VOICE = ("en_US-lessac-medium" if JARVIS_LANG == "en"
                       else "ru_RU-dmitri-medium")

HF_CACHE = MODELS_DIR / ".hf-cache"
HF_VOSK_REPO = "Derur/vosk-models"
HF_VOSK_PREFIX = f"stt/{JARVIS_LANG}/{VOSK_NAME}"
VOSK_FILES = (
    "am/final.mdl",
    "conf/mfcc.conf",
    "conf/model.conf",
    "graph/Gr.fst",
    "graph/HCLr.fst",
    "graph/disambig_tid.int",
    "graph/phones/word_boundary.int",
    "ivector/final.dubm",
    "ivector/final.ie",
    "ivector/final.mat",
    "ivector/global_cmvn.stats",
    "ivector/online_cmvn.conf",
    "ivector/splice.conf",
)
HF_WHISPER_REPO = "Systran/faster-whisper-small"
WHISPER_FILES = ("config.json", "model.bin", "tokenizer.json", "vocabulary.txt")

WAKE_PATTERN = re.compile(r"\b(?:джарвис\w*|жарвис\w*|jarvis)\b", re.IGNORECASE)

SAMPLE_RATE = 16000
BLOCK_FRAMES = 1600  # 0.1 с

_vosk_model = None
_vosk_lock = threading.Lock()
_whisper_model = None
_whisper_lock = threading.Lock()
_piper_voices = {}
_piper_lock = threading.Lock()


# --- Скачивание моделей ---


def _confirm(confirm: Optional[Callable[[str], bool]], question: str) -> bool:
    if confirm is None:
        return False
    try:
        return bool(confirm(question))
    except Exception:
        return False


def _download(url: str, dest: Path, label: str, timeout: int = 60) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".part")
    logging.info(f"Downloading {label}: {url}")
    req = urllib.request.Request(url, headers={"User-Agent": "Jarvis/alpha"})

    with urllib.request.urlopen(req, timeout=timeout) as resp, open(tmp, "wb") as f:
        total = int(resp.headers.get("Content-Length") or 0)
        done = 0
        mark = 0

        while True:
            chunk = resp.read(1024 * 1024)

            if not chunk:
                break

            f.write(chunk)
            done += len(chunk)

            if total and done >= mark:
                logging.info(f"  {label}: {min(100, done * 100 // total)}%")
                mark = done + max(total // 10, 1)

    os.replace(tmp, dest)


def _hf_download(repo: str, filename: str, dest: Path, label: str) -> None:
    if not HAS_HF:
        raise RuntimeError("huggingface_hub is not installed")

    dest.parent.mkdir(parents=True, exist_ok=True)
    last_error = None

    for attempt in range(3):
        try:
            cached = hf_hub_download(
                repo_id=repo, filename=filename, cache_dir=str(HF_CACHE))
            dest.unlink(missing_ok=True)

            try:
                os.link(cached, dest)
            except Exception:
                shutil.copyfile(cached, dest)

            return
        except Exception as e:
            last_error = e
            logging.info(f"  {label}: attempt {attempt + 1} failed: {e}")
            time.sleep(2)

    raise RuntimeError(f"failed to download {label}: {last_error}")


def vosk_model_path() -> Optional[Path]:
    if (VOSK_DIR / "am" / "final.mdl").exists():
        return VOSK_DIR

    for path in sorted(MODELS_DIR.glob(f"vosk-model-*-{JARVIS_LANG}-*")):
        if (path / "am" / "final.mdl").exists():
            return path

    return None


def ensure_vosk_model(confirm=None) -> Optional[Path]:
    path = vosk_model_path()

    if path is not None:
        return path

    if not HAS_VOSK:
        logging.info("Vosk is not installed: python -m pip install vosk")
        return None

    if not _confirm(confirm, t("dl_vosk").format(name=VOSK_NAME, size=VOSK_SIZE)):
        return None

    zip_path = MODELS_DIR / f"{VOSK_NAME}.zip"

    try:
        _download(VOSK_URL, zip_path, f"Vosk {VOSK_NAME}", timeout=20)

        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(MODELS_DIR)

        zip_path.unlink(missing_ok=True)
        return vosk_model_path()
    except Exception as e:
        logging.info(f"Official Vosk server unavailable ({e}), trying the HuggingFace mirror.")
        zip_path.unlink(missing_ok=True)

    if not HAS_HF:
        return None

    try:
        for rel in VOSK_FILES:
            _hf_download(HF_VOSK_REPO, f"{HF_VOSK_PREFIX}/{rel}",
                         VOSK_DIR / rel, f"Vosk {rel}")

        return vosk_model_path()
    except Exception as e:
        logging.info(f"Failed to download the Vosk model from the mirror: {e}")
        return None


def get_vosk_model(path: Optional[Path] = None):
    global _vosk_model

    if not HAS_VOSK:
        return None

    with _vosk_lock:
        if _vosk_model is not None:
            return _vosk_model

        path = path or vosk_model_path()

        if path is None:
            return None

        try:
            SetLogLevel(-1)
            _vosk_model = VoskModel(str(path))
            return _vosk_model
        except Exception as e:
            logging.info(f"Failed to load the Vosk model: {e}")
            return None


def whisper_ready() -> bool:
    return WHISPER_DIR.exists() and any(WHISPER_DIR.rglob("model.bin"))


def ensure_whisper_model(confirm=None) -> bool:
    if whisper_ready():
        return True

    if not HAS_WHISPER:
        logging.info("faster-whisper is not installed: python -m pip install faster-whisper")
        return False

    if not _confirm(confirm, t("dl_whisper")):
        return False

    try:
        if HAS_HF:
            for fname in WHISPER_FILES:
                _hf_download(HF_WHISPER_REPO, fname,
                             WHISPER_DIR / fname, "whisper " + fname)
        else:
            WhisperModel("small", device="cpu", compute_type="int8",
                         download_root=str(WHISPER_DIR))
    except Exception as e:
        logging.info(f"Failed to download faster-whisper: {e}")
        return False

    return whisper_ready()


def get_whisper_model(confirm=None):
    global _whisper_model

    if not HAS_WHISPER:
        logging.info("faster-whisper is not installed: python -m pip install faster-whisper")
        return None

    if not ensure_whisper_model(confirm):
        return None

    with _whisper_lock:
        if _whisper_model is not None:
            return _whisper_model

        try:
            logging.info("Loading faster-whisper small int8...")

            if (WHISPER_DIR / "model.bin").exists():
                _whisper_model = WhisperModel(
                    str(WHISPER_DIR), device="cpu", compute_type="int8",
                    local_files_only=True)
            else:
                _whisper_model = WhisperModel(
                    "small", device="cpu", compute_type="int8",
                    download_root=str(WHISPER_DIR), local_files_only=True)

            return _whisper_model
        except Exception as e:
            logging.info(f"Failed to load faster-whisper: {e}")
            return None


def piper_voice_path(name: str) -> Optional[Path]:
    path = PIPER_DIR / f"{name}.onnx"
    cfg = PIPER_DIR / f"{name}.onnx.json"

    if path.exists() and cfg.exists():
        return path

    return None


def ensure_piper_voice(name: Optional[str] = None, confirm=None) -> Optional[Path]:
    name = name or DEFAULT_PIPER_VOICE
    path = piper_voice_path(name)

    if path is not None:
        return path

    if not HAS_PIPER:
        logging.info("piper-tts is not installed: python -m pip install piper-tts")
        return None

    sub = PIPER_VOICES.get(name)

    if sub is None:
        logging.info(f"Unknown Piper voice: {name}")
        return None

    if not _confirm(confirm, t("dl_piper").format(name=name)):
        return None

    try:
        for suffix in (".onnx", ".onnx.json"):
            dest = PIPER_DIR / f"{name}{suffix}"
            label = name + (" (config)" if suffix.endswith("json") else "")

            try:
                _hf_download("rhasspy/piper-voices", sub + suffix, dest, label)
            except Exception:
                _download(PIPER_BASE + sub + suffix, dest, label)

        return piper_voice_path(name)
    except Exception as e:
        logging.info(f"Failed to download Piper voice {name}: {e}")
        return None


def _get_piper_voice(name: str):
    with _piper_lock:
        voice = _piper_voices.get(name)

        if voice is not None:
            return voice

        path = piper_voice_path(name)

        if path is None:
            raise RuntimeError(f"Piper voice {name} is not downloaded")

        kwargs = {}

        if getattr(sys, "frozen", False):
            espeak = Path(sys._MEIPASS) / "piper_tts" / "espeak-ng-data"

            if espeak.exists():
                kwargs["espeak_data_dir"] = str(espeak)

        voice = PiperVoice.load(str(path), **kwargs)
        _piper_voices[name] = voice
        return voice


def synthesize_piper(text: str, name: str, out_path: str) -> None:
    voice = _get_piper_voice(name)

    with wave.open(out_path, "wb") as wav:
        if hasattr(voice, "synthesize_wav"):
            voice.synthesize_wav(text, wav)
        else:
            voice.synthesize(text, wav)


# --- Потоковый TTS и barge-in ---


def _read_wav_pcm(path: str):
    with wave.open(path, "rb") as wav:
        rate = wav.getframerate()
        pcm = wav.readframes(wav.getnframes())

    return np.frombuffer(pcm, dtype=np.int16).copy(), rate


def _drain(q: "queue.Queue") -> None:
    while True:
        try:
            q.get_nowait()
        except queue.Empty:
            return
        q.task_done()


class StreamingTTS:
    """Режет текст на предложения и играет их очередью, пока синтез идёт.

    Пока звук играет, микрофон слушается: если RMS выше тишины на 30%,
    воспроизведение обрывается через sd.stop(), очередь чистится.
    """

    def __init__(self, voice: str, synthesize: Optional[Callable] = None):
        self.voice = voice
        self.threshold: Optional[float] = None
        self._synthesize = synthesize or synthesize_piper
        self._text_q: "queue.Queue" = queue.Queue()
        self._audio_q: "queue.Queue" = queue.Queue()
        self._stop_evt = threading.Event()
        self._barge_stop = threading.Event()
        self._barged = threading.Event()
        threading.Thread(target=self._synth_loop, daemon=True).start()
        threading.Thread(target=self._play_loop, daemon=True).start()

    def say(self, text: str) -> bool:
        parts = [p.strip() for p in re.split(r'(?<=[.!?])\s+', str(text)) if p.strip()]

        if not parts:
            return False

        self._stop_evt.clear()
        self._barged.clear()

        for part in parts:
            self._text_q.put(part)

        self._text_q.join()
        self._audio_q.join()
        return True

    def barge_in(self) -> bool:
        return self._barged.is_set()

    def stop(self) -> None:
        self._stop_evt.set()
        self._barge_stop.set()

        try:
            sd.stop()
        except Exception:
            pass

        _drain(self._text_q)
        _drain(self._audio_q)

    def _trigger_barge(self) -> None:
        if self._barged.is_set():
            return

        self._barged.set()
        self.stop()

    def _synth_loop(self) -> None:
        while True:
            text = self._text_q.get()

            try:
                if self._stop_evt.is_set():
                    continue

                fd, path = tempfile.mkstemp(suffix=".wav")
                os.close(fd)

                try:
                    self._synthesize(text, self.voice, path)
                    pcm, rate = _read_wav_pcm(path)
                finally:
                    try:
                        os.remove(path)
                    except Exception:
                        pass

                if not self._stop_evt.is_set():
                    self._audio_q.put((pcm, rate))
            except Exception as e:
                logging.info(f"[TTS synth: {e}]")
            finally:
                self._text_q.task_done()

    def _play_loop(self) -> None:
        while True:
            pcm, rate = self._audio_q.get()

            try:
                if self._stop_evt.is_set():
                    continue

                self._barge_stop.clear()
                threading.Thread(target=self._barge_loop, args=(self._calibrate(),),
                                 daemon=True).start()

                try:
                    sd.play(pcm, rate)
                    sd.wait()
                finally:
                    self._barge_stop.set()

                if self._barged.is_set():
                    _drain(self._audio_q)
            except Exception as e:
                logging.info(f"[TTS playback: {e}]")
            finally:
                self._audio_q.task_done()

    def _calibrate(self) -> float:
        if self.threshold is not None:
            return self.threshold

        ambient = []

        try:
            with sd.RawInputStream(samplerate=SAMPLE_RATE, blocksize=BLOCK_FRAMES,
                                   dtype="int16", channels=1) as stream:
                for _ in range(3):
                    data, _ = stream.read(BLOCK_FRAMES)
                    ambient.append(_rms(data))
        except Exception:
            ambient = [0.0]

        self.threshold = max(200.0, sorted(ambient)[len(ambient) // 2] * 1.3)
        return self.threshold

    def _barge_loop(self, threshold: float) -> None:
        hits = 0

        try:
            with sd.RawInputStream(samplerate=SAMPLE_RATE, blocksize=BLOCK_FRAMES,
                                   dtype="int16", channels=1) as stream:
                while not self._barge_stop.is_set():
                    data, _ = stream.read(BLOCK_FRAMES)

                    if self._barge_stop.is_set():
                        return

                    if _rms(data) > threshold:
                        hits += 1

                        if hits >= 2:
                            self._trigger_barge()
                            return
                    else:
                        hits = 0
        except Exception as e:
            logging.info(f"[barge-in: {e}]")


_stream_tts = None
_stream_lock = threading.Lock()


def stream_speak(text: str, voice: str) -> bool:
    """Озвучивает текст по предложениям с перебиванием. False — стриминг недоступен."""
    global _stream_tts

    if not (HAS_SD and HAS_PIPER and HAS_NP) or piper_voice_path(voice) is None:
        return False

    with _stream_lock:
        if _stream_tts is None or _stream_tts.voice != voice:
            _stream_tts = StreamingTTS(voice)

        return _stream_tts.say(text)


def stop_speaking() -> None:
    with _stream_lock:
        if _stream_tts is not None:
            _stream_tts.stop()


# --- Микрофон и распознавание ---


def check_microphone() -> None:
    if not HAS_SD:
        raise RuntimeError("sounddevice is not installed")

    with sd.RawInputStream(samplerate=SAMPLE_RATE, blocksize=BLOCK_FRAMES,
                           dtype="int16", channels=1):
        pass


def _rms(data) -> float:
    samples = array("h")
    samples.frombytes(bytes(data))

    if not samples:
        return 0.0

    return (sum(s * s for s in samples) / len(samples)) ** 0.5


def _record_utterance(timeout=10.0, phrase_limit=15.0, silence=0.8) -> bytes:
    if not HAS_SD:
        raise RuntimeError("sounddevice is not installed")

    from collections import deque

    pre_roll = deque(maxlen=5)
    voiced = []
    ambient = []

    with sd.RawInputStream(samplerate=SAMPLE_RATE, blocksize=BLOCK_FRAMES,
                           dtype="int16", channels=1) as stream:
        for _ in range(3):
            data, _ = stream.read(BLOCK_FRAMES)
            ambient.append(_rms(data))

        threshold = max(250.0, sorted(ambient)[1] * 2.5)
        started = False
        last_voice = time.monotonic()
        t_start = last_voice
        t_speech = last_voice

        while True:
            data, _ = stream.read(BLOCK_FRAMES)
            now = time.monotonic()
            rms = _rms(data)

            if not started:
                pre_roll.append(data)

                if rms > threshold:
                    started = True
                    t_speech = now
                    last_voice = now
                    voiced.extend(pre_roll)
                    pre_roll.clear()
                elif now - t_start >= timeout:
                    return b""
                continue

            voiced.append(data)

            if rms > threshold:
                last_voice = now

            if now - last_voice >= silence or now - t_speech >= phrase_limit:
                break

    return b"".join(bytes(chunk) for chunk in voiced)


def _write_wav(path: str, pcm: bytes) -> None:
    with wave.open(path, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(pcm)


def _vosk_transcribe(pcm: bytes, model) -> str:
    rec = KaldiRecognizer(model, SAMPLE_RATE)

    for i in range(0, len(pcm), 8000):
        rec.AcceptWaveform(pcm[i:i + 8000])

    return json.loads(rec.FinalResult()).get("text", "").strip()


def _whisper_transcribe(pcm: bytes, model) -> str:
    fd, path = tempfile.mkstemp(suffix=".wav")
    os.close(fd)

    try:
        _write_wav(path, pcm)
        segments, _ = model.transcribe(
            path, language=JARVIS_LANG, beam_size=1, vad_filter=True,
            condition_on_previous_text=False, without_timestamps=True,
        )
        return " ".join(s.text.strip() for s in segments).strip()
    finally:
        try:
            os.remove(path)
        except Exception:
            pass


def listen_command(prefer="auto", timeout=10.0, phrase_limit=15.0):
    """Записывает фразу и возвращает текст.

    None — локальные движки недоступны, "" — тишина/не разобрал.
    """
    if not HAS_SD:
        return None

    want_whisper = prefer in ("auto", "whisper") and HAS_WHISPER
    want_vosk = prefer in ("auto", "vosk") and HAS_VOSK

    whisper = get_whisper_model() if want_whisper and whisper_ready() else None
    vosk = get_vosk_model() if want_vosk else None

    if whisper is None and vosk is None:
        return None

    try:
        pcm = _record_utterance(timeout=timeout, phrase_limit=phrase_limit)
    except Exception as e:
        logging.info(f"[microphone: {e}]")
        return None

    if not pcm:
        return ""

    if whisper is not None:
        try:
            return _whisper_transcribe(pcm, whisper) or ""
        except Exception as e:
            logging.info(f"[faster-whisper error: {e}]")

    if vosk is not None:
        try:
            return _vosk_transcribe(pcm, vosk) or ""
        except Exception as e:
            logging.info(f"[Vosk error: {e}]")

    return ""