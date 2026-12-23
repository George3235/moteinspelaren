"""Run llama.cpp's llama-server for one job and ask it for JSON.

The server listens only on 127.0.0.1, on a free port picked at random, and
needs a key made for this run, so no other program on the computer can use
it. It is stopped when the job is done, which frees the memory.
"""

import json
import logging
import os
import secrets
import socket
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

from moteinspelaren import downloads, paths

log = logging.getLogger(__name__)

CONTEXT_TOKENS = 16384
START_TIMEOUT_S = 300  # a big model on a slow disk takes a while to load
MAX_ANSWER_TOKENS = 4096  # a piece needs about 1500; more means the model is looping
ANSWER_TIMEOUT_S = 1800
RETRY_TEMPERATURES = (0, 0.5)  # one 10-minute piece on the CPU of an 8 GB computer


class LlmError(Exception):
    """A problem the user can fix, with a message in Swedish."""


def server_exe(gpu: bool) -> Path:
    folder = downloads.installed_path(f"llama-{'vulkan' if gpu else 'cpu'}").with_suffix("")
    exe = folder / "llama-server.exe"
    if not exe.exists():
        raise LlmError("llama.cpp saknas. Öppna Inställningar och tryck på Ladda ner.")
    return exe


class LlmServer:
    """Use as `with LlmServer(model, gpu) as llm: llm.ask(...)`.

    With gpu=True the Vulkan build is tried first and the CPU build takes over
    if it does not start.
    """

    def __init__(self, model: Path, gpu: bool):
        self.model, self.gpu = model, gpu
        self.process: subprocess.Popen | None = None
        self.url, self.key = "", ""

    def __enter__(self) -> "LlmServer":
        if self.gpu:
            try:
                if self._start(server_exe(True), gpu_layers=999):
                    return self
            except LlmError:  # the Vulkan build isn't installed
                pass
            log.warning("llama-server (Vulkan) did not start; falling back to CPU")
        if not self._start(server_exe(False), gpu_layers=0):
            raise LlmError("Språkmodellen kunde inte starta. Ljudet finns kvar, försök igen.")
        return self

    def __exit__(self, *exc) -> None:
        self._stop()

    def _start(self, exe: Path, gpu_layers: int) -> bool:
        port, self.key = _free_port(), secrets.token_urlsafe(24)
        self.url = f"http://127.0.0.1:{port}"
        root = paths.data_dir()
        args = [str(exe), "-m", os.path.relpath(self.model, root)]  # see transcribe.run_whisper
        args += ["--host", "127.0.0.1", "--port", str(port)]
        args += ["-c", str(CONTEXT_TOKENS), "-ngl", str(gpu_layers), "-np", "1"]
        args += ["-t", str(min(os.cpu_count() or 4, 8)), "--no-webui", "--offline"]
        # Its output can contain the prompt, which is transcript text; never kept.
        self.process = subprocess.Popen(
            args,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
            cwd=root,
            # In the environment, not argv: other programs can read the process list.
            env=os.environ | {"LLAMA_API_KEY": self.key},
        )
        deadline = time.monotonic() + START_TIMEOUT_S
        while time.monotonic() < deadline and self.process.poll() is None:
            if self._healthy():
                return True
            time.sleep(0.5)
        log.warning("llama-server exited or timed out (code %s)", self.process.poll())
        self._stop()
        return False

    def _healthy(self) -> bool:
        try:
            with urllib.request.urlopen(f"{self.url}/health", timeout=2) as response:
                return response.status == 200
        except (urllib.error.URLError, OSError):
            return False

    def _stop(self) -> None:
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        self.process = None

    def ask(self, system: str, user: str, schema: dict) -> dict:
        """One chat turn whose answer must follow the JSON schema.

        Without randomness the same transcript gives the same documents. But then
        a model can get stuck writing spaces inside the JSON until the length
        cap; a second try with a little randomness gets it out.
        """
        for temperature in RETRY_TEMPERATURES:
            answer = self._ask_once(system, user, schema, temperature)
            if answer is not None:
                return answer
            log.warning("llama-server answer cut off or unreadable (temperature %s)", temperature)
        raise LlmError("Språkmodellen gav inget svar. Ljudet finns kvar, försök igen.")

    def _ask_once(self, system: str, user: str, schema: dict, temperature: float) -> dict | None:
        body = {
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "svar", "schema": schema},
            },
            "temperature": temperature,
            "max_tokens": MAX_ANSWER_TOKENS,
            # Thinking first is 2-5 times slower; the schema and our checks keep it honest (Q81).
            "chat_template_kwargs": {"enable_thinking": False},
        }
        request = urllib.request.Request(
            f"{self.url}/v1/chat/completions",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.key}"},
        )
        try:
            with urllib.request.urlopen(request, timeout=ANSWER_TIMEOUT_S) as response:
                choice = json.loads(response.read())["choices"][0]
            if choice.get("finish_reason") == "length":
                return None
            return json.loads(choice["message"]["content"])
        except (ValueError, KeyError, IndexError):
            return None  # not valid JSON; the exception text could quote it, so it isn't kept
        except (urllib.error.URLError, OSError):
            log.warning("llama-server did not answer")
            raise LlmError(
                "Språkmodellen gav inget svar. Ljudet finns kvar, försök igen."
            ) from None


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]
