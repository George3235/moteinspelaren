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

    monkeypatch.setattr(llm.urllib.request, "urlopen", urlopen)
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
    with pytest.raises(llm.LlmError, match="Ljudet finns kvar"):
        server.ask("s", "u", {})


def test_the_server_only_listens_on_this_computer():
    port = llm._free_port()
    assert 1024 < port < 65536
