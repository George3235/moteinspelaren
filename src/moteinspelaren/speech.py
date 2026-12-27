"""Swedish speech to text: KB-Whisper run by Microsoft's ONNX Runtime.

One track goes in, timed lines come out. Silence is cut away first (Silero VAD),
because Whisper invents text when it is given silence. ONNX Runtime is used
because its files are signed, so Windows' Smart App Control lets them run.
"""

import json
import os
import wave
from collections.abc import Callable
from pathlib import Path

import numpy as np

RATE = 16000
WINDOW_S = 30  # what Whisper hears at a time
HOP, N_FFT = 160, 400
VAD_STEP = 512  # samples per speech probability
SPEECH_ON, SPEECH_OFF = 0.5, 0.35
MIN_SPEECH_S, PAD_S = 0.25, 0.2
DIP_S = 0.3  # a shorter break than this is still the same stretch of speech
SKIP_S = 5.0  # how far to jump when the model is stuck at the start of a window
MAX_GAP_S = 2.0  # a longer silence is left out
MAX_TOKENS = 224  # Whisper's limit for one window
# A full stop after these does not end a sentence.
NOT_AN_END = ("t.", "ex.", "bl.", "kl.", "dvs.", "osv.", "ca.", "nr.", "dr.", "s.k.", "m.m.")

Line = tuple[float, float, str]  # start, end (seconds), text


def read_wav(path: Path) -> np.ndarray:
    """A recorded track (16 kHz, one channel, 16 bits) as numbers from -1 to 1."""
    with wave.open(str(path), "rb") as track:
        if (track.getframerate(), track.getnchannels(), track.getsampwidth()) != (RATE, 1, 2):
            raise ValueError("not a 16 kHz mono track")
        data = track.readframes(track.getnframes())
    audio = np.frombuffer(data, np.int16).astype(np.float32)
    audio /= 32768  # in place: hours of sound take gigabytes
    return audio


# --- Where is there speech? ---------------------------------------------------


def speech_probabilities(audio: np.ndarray, session) -> np.ndarray:
    """One probability per VAD_STEP samples, from the Silero VAD model."""
    state = np.zeros((2, 1, 128), np.float32)
    rate = np.array(RATE, np.int64)
    before = np.zeros(64, np.float32)  # the model wants the end of the last step too
    result = []
    for start in range(0, len(audio), VAD_STEP):
        step = audio[start : start + VAD_STEP]
        step = np.concatenate([before, step, np.zeros(VAD_STEP - len(step), np.float32)])
        probability, state = session.run(None, {"input": step[None], "state": state, "sr": rate})
        before = step[-64:]
        result.append(float(probability[0, 0]))
    return np.array(result, np.float32)


def windows(probabilities: np.ndarray, samples: int) -> list[tuple[int, int]]:
    """The parts to transcribe, as (start, end) samples of at most WINDOW_S.

    Speech close together shares a window, long silences are left out, and
    speech without a pause is cut where it is quietest.
    """
    per_second = RATE / VAD_STEP
    longest = int((WINDOW_S - 2 * PAD_S) * per_second)
    regions, start = [], None
    for i, p in enumerate(probabilities):
        if start is None and p >= SPEECH_ON:
            start = i
        elif start is not None and p < SPEECH_OFF:
            regions.append((start, i))
            start = None
    if start is not None:
        regions.append((start, len(probabilities)))
    joined: list[tuple[int, int]] = []
    for a, b in regions:
        if joined and a - joined[-1][1] < DIP_S * per_second:
            joined[-1] = (joined[-1][0], b)
        else:
            joined.append((a, b))

    short: list[tuple[int, int]] = []
    for a, b in joined:
        if b - a < MIN_SPEECH_S * per_second:
            continue
        while b - a > longest:
            search = a + longest * 3 // 4
            cut = search + int(np.argmin(probabilities[search : a + longest]))
            short.append((a, cut))
            a = cut
        short.append((a, b))

    grouped: list[tuple[int, int]] = []
    for a, b in short:
        if grouped:
            first, last = grouped[-1]
            if a - last <= MAX_GAP_S * per_second and b - first <= longest:
                grouped[-1] = (first, b)
                continue
        grouped.append((a, b))
    pad = int(PAD_S * RATE)
    result: list[tuple[int, int]] = []
    for a, b in grouped:
        start = max(0, a * VAD_STEP - pad)
        if result:  # never hear the same sound twice
            start = max(start, result[-1][1])
        result.append((start, min(samples, b * VAD_STEP + pad)))
    return result


# --- From sound to tokens -----------------------------------------------------


def _mel_filters(n_mels: int) -> np.ndarray:
    """The mel filter bank Whisper was trained with (Slaney's scale)."""
    step = np.log(6.4) / 27

    def to_hz(mel):
        return np.where(mel < 15, mel * 200 / 3, 1000 * np.exp(step * (mel - 15)))

    frequencies = np.linspace(0, RATE / 2, N_FFT // 2 + 1)
    top = 15 + np.log(RATE / 2 / 1000) / step
    edges = to_hz(np.linspace(0, top, n_mels + 2))
    slopes = edges[:, None] - frequencies[None, :]
    widths = np.diff(edges)
    rising = -slopes[:-2] / widths[:-1, None]
    falling = slopes[2:] / widths[1:, None]
    triangles = np.maximum(0, np.minimum(rising, falling))
    return (triangles * (2 / (edges[2:] - edges[:-2]))[:, None]).astype(np.float32)


def features(audio: np.ndarray, n_mels: int) -> np.ndarray:
    """The log-mel picture of one window, the way Whisper wants it."""
    audio = np.pad(audio[: WINDOW_S * RATE], (0, max(0, WINDOW_S * RATE - len(audio))))
    padded = np.pad(audio, N_FFT // 2, mode="reflect")
    frames = np.lib.stride_tricks.sliding_window_view(padded, N_FFT)[::HOP][: WINDOW_S * 100]
    hann = np.hanning(N_FFT + 1)[:-1].astype(np.float32)
    power = np.abs(np.fft.rfft(frames * hann, axis=1)) ** 2
    log = np.log10(np.maximum(_mel_filters(n_mels) @ power.T, 1e-10))
    log = np.maximum(log, log.max() - 8)
    return ((log + 4) / 4).astype(np.float32)[None]


def is_looping(tokens: list[int]) -> bool:
    """True when the model has got stuck saying the same few words over and over."""
    return any(
        len(tokens) >= 6 * size and tokens[-6 * size :] == tokens[-size:] * 6
        for size in range(1, 9)
    )


class Recognizer:
    """KB-Whisper, loaded from a folder with the two ONNX files and the word list.

    With gpu=True the listening half (the encoder) runs on the graphics card. The
    writing half always runs on the processor: on DirectML it wrote nonsense.
    """

    def __init__(self, folder: Path, detector: Path, gpu: bool, session: Callable | None = None):
        def read(name: str):
            return json.loads((folder / name).read_text("utf-8"))

        config, generation = read("config.json"), read("generation_config.json")
        vocabulary = {**read("vocab.json"), **read("added_tokens.json")}
        self.words = {number: word for word, number in vocabulary.items()}
        self.n_mels, self.heads = config["num_mel_bins"], config["decoder_attention_heads"]
        self.head_size = config["d_model"] // self.heads
        self.end = config["eos_token_id"]
        self.prompt = [vocabulary[f"<|{t}|>"] for t in ("startoftranscript", "sv", "transcribe")]
        self.no_times = vocabulary["<|notimestamps|>"]
        self.first_time = self.no_times + 1  # <|0.00|>, then one token per 0.02 s
        self.never = [*generation.get("suppress_tokens", []), self.no_times]
        self.not_first = generation.get("begin_suppress_tokens", [])

        session = session or _session
        self.encoder = session(folder / "encoder_model_q4.onnx", gpu)
        self.decoder = session(folder / "decoder_model_merged_q4.onnx", False)
        self.detector = session(detector, False)

    def transcribe(self, wav: Path, progress=lambda percent: None) -> list[Line]:
        """The timed lines of one recorded track."""
        audio = read_wav(wav)
        parts = windows(speech_probabilities(audio, self.detector), len(audio))
        lines = self.lines(audio, parts, progress)
        progress(100)
        return lines

    def lines(
        self, audio: np.ndarray, parts: list[tuple[int, int]], progress=lambda percent: None
    ) -> list[Line]:
        """Transcribe the given (start, end) sample ranges of one track."""
        result: list[Line] = []
        for start, end in parts:
            position = start
            while end - position > RATE // 10:
                tokens = self._decode(audio[position:end])
                length_s = (end - position) / RATE
                if is_looping(tokens) or len(tokens) >= MAX_TOKENS:
                    found, used_s = self._cut_off(tokens, length_s)
                else:
                    found, used_s = self._split(tokens, length_s)
                offset = position / RATE
                result += [(offset + a, offset + b, text) for a, b, text in found]
                position += max(int(used_s * RATE), RATE)  # always forward
            progress(int(100 * end / len(audio)))
        return result

    def _decode(self, audio: np.ndarray) -> list[int]:
        name = self.encoder.get_inputs()[0].name
        heard = self.encoder.run(None, {name: features(audio, self.n_mels)})[0]
        names = [i.name for i in self.decoder.get_inputs() if i.name.startswith("past_key_values")]
        outputs = [o.name for o in self.decoder.get_outputs()]
        empty = np.zeros((1, self.heads, 0, self.head_size), np.float32)
        past = dict.fromkeys(names, empty)
        tokens, ids, cached = [], self.prompt, False
        while len(tokens) < MAX_TOKENS and not is_looping(tokens):
            feed = {
                "input_ids": np.array([ids], np.int64),
                "encoder_hidden_states": heard,
                "use_cache_branch": np.array([cached]),
                **past,
            }
            out = dict(zip(outputs, self.decoder.run(None, feed), strict=True))
            scores = np.array(out["logits"][0, -1])
            scores[self.never] = -np.inf
            if not tokens:  # a window starts with a time
                scores[self.not_first] = -np.inf
                scores[: self.first_time] = -np.inf
            self._after_a_sentence_comes_a_time(scores, tokens)
            token = int(scores.argmax())
            if token == self.end:
                break
            tokens.append(token)
            for name in names:
                # What was heard is cached once; the cached branch returns it empty.
                if not cached or ".decoder." in name:
                    past[name] = out[name.replace("past_key_values", "present")]
            cached, ids = True, [token]
        return tokens

    def _after_a_sentence_comes_a_time(self, scores: np.ndarray, tokens: list[int]) -> None:
        """The large model may write half a minute as one line. A line per sentence
        is needed to tell who said what, so a full stop must be followed by a time."""
        if not tokens or tokens[-1] >= self.first_time:
            return
        written = self.text(tokens[-4:]).lower()
        if written.endswith((".", "?", "!")) and not written.endswith(NOT_AN_END):
            end = scores[self.end]
            scores[: self.first_time] = -np.inf
            scores[self.end] = end

    def _split(self, tokens: list[int], length_s: float) -> tuple[list[Line], float]:
        """Cut the tokens into lines at the time tokens.

        Also says how much of the window is done: if it ends in the middle of a
        line, the next window starts where the last whole line ended.
        """
        lines: list[Line] = []
        words: list[int] = []
        begun, ended = 0.0, 0.0
        for token in tokens:
            if token < self.first_time:
                words.append(token)
                continue
            # Never earlier than the time before: a line can't end before it began.
            at = max(begun, min((token - self.first_time) * 0.02, length_s))
            if words:
                lines.append((begun, at, self.text(words)))
                words, ended = [], at
            begun = at
        if not words:
            return [x for x in lines if x[2]], length_s
        if ended:
            return [x for x in lines if x[2]], ended
        lines.append((begun, length_s, self.text(words)))
        return [x for x in lines if x[2]], length_s

    def _cut_off(self, tokens: list[int], length_s: float) -> tuple[list[Line], float]:
        """The model got stuck or ran out of room, so the rest of the window is unheard.

        Keep the whole lines and go on from where they ended, or a little further on
        if there were none.
        """
        for size in range(1, 9):
            while len(tokens) >= 2 * size and tokens[-size:] == tokens[-2 * size : -size]:
                tokens = tokens[:-size]
        times = [i for i, t in enumerate(tokens) if t >= self.first_time]
        lines, used_s = self._split(tokens[: times[-1] + 1] if times else [], length_s)
        ended = lines[-1][1] if lines else 0.0
        if ended >= 1:
            return lines, ended
        if not lines:
            words = [t for t in tokens if t < self.first_time]
            lines = [(0.0, min(SKIP_S, length_s), self.text(words))] if words else []
        return lines, min(SKIP_S, length_s)

    def text(self, tokens: list[int]) -> str:
        """Tokens back to text. The word list writes each byte as one character."""
        raw = bytes(_BYTES[c] for t in tokens for c in self.words.get(t, ""))
        return raw.decode("utf-8", errors="replace").strip()


def _byte_characters() -> dict[str, int]:
    plain = [*range(33, 127), *range(161, 173), *range(174, 256)]
    table = {chr(b): b for b in plain}
    others = [b for b in range(256) if b not in plain]
    table |= {chr(256 + i): b for i, b in enumerate(others)}
    return table


_BYTES = _byte_characters()


def _session(model: Path, gpu: bool):
    import onnxruntime  # here: it is big, and only transcribing needs it

    # Microsoft's Windows build reports usage by default. The app sends nothing.
    onnxruntime.disable_telemetry_events()
    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = min(os.cpu_count() or 4, 8)
    options.log_severity_level = 4  # its messages are not for our log
    providers = ["CPUExecutionProvider"]
    if gpu:  # DirectML needs these two settings
        providers.insert(0, "DmlExecutionProvider")
        options.enable_mem_pattern = False
        options.execution_mode = onnxruntime.ExecutionMode.ORT_SEQUENTIAL
    return onnxruntime.InferenceSession(str(model), options, providers=providers)
