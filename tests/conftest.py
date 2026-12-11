import json

import anthropic
import httpx2
import pytest

from invoice_agents import claude


@pytest.fixture(autouse=True)
def no_real_claude(monkeypatch):
    """Stop any test from using a real key, even if .env has one."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "your-key-here")


def reply(content, stop_reason="end_turn"):
    if isinstance(content, str):
        content = [{"type": "text", "text": content}]
    return {
        "id": "msg_fake", "type": "message", "role": "assistant", "model": "claude-opus-5-6",
        "content": content, "stop_reason": stop_reason, "stop_sequence": None,
        "usage": {"input_tokens": 100, "output_tokens": 20},
    }


@pytest.fixture
def fake_claude():
    """The real SDK with a pretend network. Give it replies, then look at .sent."""

    def make(*replies):
        waiting, sent = list(replies), []

        def answer(request):
            sent.append(json.loads(request.content))
            status, body = waiting.pop(0)
            return httpx2.Response(status, json=body)

        client = anthropic.Anthropic(
            api_key="fake", max_retries=0, http_client=httpx2.Client(transport=httpx2.MockTransport(answer))
        )
        client.sent = sent
        return client

    return make
