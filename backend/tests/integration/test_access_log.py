from datetime import datetime, timedelta

import pytest

FIELDS = {
    "timestamp",
    "level",
    "request_id",
    "method",
    "path",
    "status_code",
    "duration_ms",
    "client_ip",
}


def access_lines(logs):
    return [line for line in logs if "status_code" in line]


async def test_request_emits_one_json_access_line_with_agreed_fields(make_client, read_logs):
    async with make_client() as client:
        response = await client.post("/api/health")  # 405: still exactly one line

    lines = access_lines(read_logs())
    assert len(lines) == 1
    line = lines[0]
    assert FIELDS <= line.keys()
    assert line["method"] == "POST"
    assert line["path"] == "/api/health"
    assert line["status_code"] == response.status_code == 405
    assert line["request_id"] == response.headers["X-Request-ID"]
    assert isinstance(line["duration_ms"], int | float) and line["duration_ms"] >= 0
    assert line["client_ip"]


async def test_timestamp_is_iso_8601_utc(make_client, read_logs):
    async with make_client() as client:
        await client.get("/ok")

    line = access_lines(read_logs())[0]
    assert line["timestamp"].endswith("Z")
    parsed = datetime.fromisoformat(line["timestamp"])
    assert parsed.utcoffset() == timedelta(0)


@pytest.mark.parametrize(
    ("path", "status", "level"),
    [("/ok", 200, "INFO"), ("/moved", 307, "INFO"), ("/missing", 404, "WARNING")],
)
async def test_level_follows_status_class(make_client, read_logs, path, status, level):
    from fastapi.responses import RedirectResponse

    async def ok():
        return {"ok": True}

    async def moved():
        return RedirectResponse("/ok")

    async with make_client(ok=ok, moved=moved) as client:
        response = await client.get(path)

    assert response.status_code == status
    assert access_lines(read_logs())[0]["level"] == level


async def test_unhandled_exception_logs_error_with_stack_trace_and_still_returns_request_id(
    make_client, read_logs
):
    async def boom():
        raise RuntimeError("kaboom")

    async with make_client(boom=boom) as client:
        response = await client.get("/boom")

    assert response.status_code == 500
    line = access_lines(read_logs())[0]
    assert line["level"] == "ERROR"
    assert line["status_code"] == 500
    assert "RuntimeError" in line["exception"]
    assert response.headers["X-Request-ID"] == line["request_id"]


async def test_health_is_logged_at_debug_only(make_client, read_logs):
    async with make_client(log_level="INFO") as client:
        await client.get("/api/health")
    assert access_lines(read_logs()) == []

    async with make_client(log_level="DEBUG") as client:
        await client.get("/api/health")
    lines = access_lines(read_logs())
    assert [line["level"] for line in lines] == ["DEBUG"]


async def test_query_string_and_body_are_never_logged(make_client, capsys):
    async def echo(payload: dict):
        return payload

    async with make_client(post_echo=echo) as client:
        await client.post("/echo?token=s3cret-token", json={"password": "hunter2-body"})

    raw = capsys.readouterr().out
    assert "s3cret-token" not in raw
    assert "hunter2-body" not in raw
    assert "token=" not in raw


async def test_duration_excludes_background_tasks_started_by_the_request(make_client, read_logs):
    import asyncio

    from fastapi import BackgroundTasks

    async def slow_task():
        await asyncio.sleep(0.4)

    async def start(background: BackgroundTasks):
        background.add_task(slow_task)
        return {"ok": True}

    async with make_client(post_start=start) as client:
        await client.post("/start")

    (line,) = access_lines(read_logs())
    assert line["status_code"] == 200
    assert line["duration_ms"] < 300  # the response, not the 400 ms background task
