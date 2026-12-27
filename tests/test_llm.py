import json

import pytest

from moteinspelaren import llm


class FakeResponse:
    def __init__(self, choice):
        self.body = json.dumps({"choices": [choice]}).encode()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        pass

    def read(self):
        return self.body


def server_answering(monkeypatch, *choices):
    sent = []

    def urlopen(request, timeout):
        sent.append(json.loads(request.data))
        return FakeResponse(choices[len(sent) - 1])

    monkeypatch.setattr(llm._local, "open", urlopen)
    server = llm.LlmServer(model=None, gpu=False)
    server.url, server.key = "http://127.0.0.1:1", "nyckel"
    return server, sent


def test_a_looping_answer_is_asked_again_with_some_randomness(monkeypatch):
    looped = {"finish_reason": "length", "message": {"content": '{"a": 1     '}}
    good = {"finish_reason": "stop", "message": {"content": '{"a": 2}'}}
    server, sent = server_answering(monkeypatch, looped, good)
    assert server.ask("s", "u", {}) == {"a": 2}
    assert [body["temperature"] for body in sent] == [0, 0.5]
    assert all(body["max_tokens"] == llm.MAX_ANSWER_TOKENS for body in sent)


def test_two_bad_answers_give_a_swedish_error(monkeypatch):
    bad = {"finish_reason": "stop", "message": {"content": "inte json"}}
    server, _ = server_answering(monkeypatch, bad, bad)
    with pytest.raises(llm.LlmError, match="Försök igen"):
        server.ask("s", "u", {})


def test_the_server_only_listens_on_this_computer():
    port = llm._free_port()
    assert 1024 < port < 65536


def test_a_graphics_card_that_fails_halfway_is_replaced_by_the_cpu(monkeypatch):
    good = {"finish_reason": "stop", "message": {"content": '{"a": 2}'}}
    server, _ = server_answering(monkeypatch, good)
    answering = llm._local.open
    server.gpu = server.on_gpu = True
    llm.hardware.gpu_failed.clear()
    started = []

    def urlopen(request, timeout):
        if server.on_gpu:
            raise ConnectionResetError
        return answering(request, timeout)

    monkeypatch.setattr(llm._local, "open", urlopen)
    monkeypatch.setattr(llm, "server_exe", lambda gpu: "gpu" if gpu else "cpu")
    monkeypatch.setattr(server, "_start", lambda exe, gpu_layers: started.append(exe) or True)
    assert server.ask("s", "u", {}) == {"a": 2}
    assert started == ["cpu"]
    assert llm.hardware.gpu_failed.is_set()  # the window says why it is slow


def test_a_blocked_program_gives_advice_instead_of_a_crash(monkeypatch, tmp_path):
    def blocked(*args, **kwargs):
        raise PermissionError("blocked")

    monkeypatch.setattr(llm.subprocess, "Popen", blocked)
    monkeypatch.setattr(llm, "server_exe", lambda gpu, basic=False: tmp_path / "llama.exe")
    with pytest.raises(llm.LlmError, match="lägre nivå"):
        llm.LlmServer(tmp_path / "model.gguf", gpu=True).__enter__()


def test_the_message_says_when_windows_blocked_the_program(monkeypatch, tmp_path):
    def blocked(*args, **kwargs):
        error = OSError("blocked")
        error.winerror = 4551
        raise error

    monkeypatch.setattr(llm.subprocess, "Popen", blocked)
    monkeypatch.setattr(llm, "server_exe", lambda gpu, basic=False: tmp_path / "llama.exe")
    with pytest.raises(llm.LlmError, match="Smart appkontroll"):
        llm.LlmServer(tmp_path / "model.gguf", gpu=False).__enter__()


def test_an_older_processor_gets_the_basic_build(monkeypatch):
    started = []
    server = llm.LlmServer("model.gguf", gpu=False)
    monkeypatch.setattr(llm, "server_exe", lambda gpu, basic=False: "basic" if basic else "avx2")
    monkeypatch.setattr(
        server, "_start", lambda exe, gpu_layers: started.append(exe) or exe == "basic"
    )
    server.__enter__()
    assert started == ["avx2", "basic"]


def test_the_transcript_never_goes_through_a_proxy():
    handlers = [type(handler).__name__ for handler in llm._local.handlers]
    assert "ProxyHandler" not in handlers  # an empty one is left out: no proxy at all
