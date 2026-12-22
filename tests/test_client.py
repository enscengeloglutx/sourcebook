"""Offline checks for llm.client: a fake API, no key, no cost."""

from types import SimpleNamespace as NS

import llm.client as client


def fake_response(thinking=None):
    details = NS(thinking_tokens=thinking) if thinking is not None else None
    return NS(
        model="claude-haiku-5-5",
        stop_reason="end_turn",
        content=[NS(type="thinking"), NS(type="text", text="42")],
        usage=NS(input_tokens=10, output_tokens=50, output_tokens_details=details),
    )


def setup_fake(monkeypatch, tmp_path, resp):
    sent = {}

    class FakeMessages:
        def create(self, **kw):
            sent.update(kw)
            return resp

    fake = NS(messages=FakeMessages())
    fake.with_options = lambda **kw: fake  # the real one returns a client with the new timeout
    monkeypatch.setattr(client, "_client", lambda: fake)
    monkeypatch.setattr(client, "LOG_PATH", tmp_path / "calls.jsonl")  # never the real log
    return sent


def test_effort_is_sent_as_output_config(monkeypatch, tmp_path):
    sent = setup_fake(monkeypatch, tmp_path, fake_response(thinking=30))
    client.ask("hi", effort="low")
    assert sent["output_config"] == {"effort": "low"}


def test_no_effort_sends_no_output_config(monkeypatch, tmp_path):
    sent = setup_fake(monkeypatch, tmp_path, fake_response())
    client.ask("hi")
    assert "output_config" not in sent


def test_thinking_tokens_reach_reply_and_log(monkeypatch, tmp_path):
    setup_fake(monkeypatch, tmp_path, fake_response(thinking=30))
    reply = client.ask("hi", effort="high")
    row = (tmp_path / "calls.jsonl").read_text()
    assert reply.thinking_tokens == 30
    assert '"thinking_tokens": 30' in row
    assert '"effort": "high"' in row


def test_missing_details_means_unknown_not_zero(monkeypatch, tmp_path):
    setup_fake(monkeypatch, tmp_path, fake_response(thinking=None))
    assert client.ask("hi").thinking_tokens is None


def test_effort_keeps_a_format_sent_beside_it(monkeypatch, tmp_path):
    sent = setup_fake(monkeypatch, tmp_path, fake_response())
    client.ask("hi", effort="medium", output_config={"format": {"type": "json_schema"}})
    assert sent["output_config"] == {"format": {"type": "json_schema"}, "effort": "medium"}


def test_send_returns_the_whole_response_and_logs_it(monkeypatch, tmp_path):
    resp = fake_response(thinking=5)
    setup_fake(monkeypatch, tmp_path, resp)
    assert client.send([{"role": "user", "content": "hi"}]) is resp
    assert (tmp_path / "calls.jsonl").read_text().count("\n") == 1


def test_text_of_skips_thinking_blocks():
    assert client.text_of(fake_response()) == "42"


def test_cost_is_tokens_times_price_or_unknown():
    assert client.cost_usd("claude-haiku-5-5", 16, 10) == client.Decimal("0.0000066")
    assert client.cost_usd("not-a-model", 16, 10) is None  # no price here: unknown, not free
    assert client.cost_usd("claude-haiku-5-5", 100_001, 10) is None  # the dearer price tier


def test_log_names_the_tools_a_reply_asked_for(monkeypatch, tmp_path):
    resp = fake_response()
    resp.content.append(NS(type="tool_use", name="lookup_company"))
    setup_fake(monkeypatch, tmp_path, resp)
    client.send([{"role": "user", "content": "hi"}])
    assert '"tools_called": ["lookup_company"]' in (tmp_path / "calls.jsonl").read_text()


def test_wait_uses_retry_after_seconds_and_survives_a_date():
    def failure(value):
        return NS(response=NS(headers={"retry-after": value}))

    assert client.wait_before_retry(failure("7"), attempt=1) == 7.0
    assert 1 <= client.wait_before_retry(failure("Wed, 21 Oct 2026 07:28:00 GMT"), attempt=1) <= 1.5


def test_server_saying_no_retry_wins_over_the_status_code():
    import anthropic
    import httpx2

    def status_error(headers):
        request = httpx2.Request("POST", "https://api.example/v1/messages")
        response = httpx2.Response(429, headers=headers, request=request)
        return anthropic.RateLimitError("rate limited", response=response, body=None)

    assert client.retryable(status_error({}))
    assert not client.retryable(status_error({"x-should-retry": "false"}))
