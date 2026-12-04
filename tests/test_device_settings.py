"""Tests for the device settings workflows and tools.

Response fixtures are sanitized payloads captured from a live organization whose
devices own their settings (ids, names and counts replaced).
"""

from __future__ import annotations

import asyncio
from typing import Any

import pytest
from conftest import FakeClient, StubClient, StubServer
from fastmcp.exceptions import ToolError

from automox_mcp import workflows
from automox_mcp.client import AutomoxAPIError
from automox_mcp.tools import device_settings_tools
from automox_mcp.workflows import device_settings as device_settings_workflows
from automox_mcp.workflows import groups as group_workflows

ORG_UUID = "ABCDEF01-2345-4678-9abc-def012345678"
BASE = "/organizations/abcdef01-2345-4678-9abc-def012345678/scan/device-settings"
DEVICE_A = "11111111-1111-4111-8111-111111111111"
DEVICE_B = "22222222-2222-4222-8222-222222222222"
JOB_ID = "33333333-3333-4333-8333-333333333333"

JOB_ACCEPTED = {
    "jobId": JOB_ID,
    "setting": "scan-interval",
    "status": "PENDING",
    "add": {"deviceCount": 1, "goneBeforeStart": 0},
    "createdAt": "2026-11-20T16:44:12.833Z",
}

REMOVE_ONLY_ACCEPTED = {
    "jobId": JOB_ID,
    "setting": "scan-interval",
    "status": "PENDING",
    "add": {"deviceCount": 0, "goneBeforeStart": 0},
    "remove": {"deviceCount": 3, "goneBeforeStart": 0},
    "createdAt": "2026-12-03T16:18:12.049Z",
}

JOB_COMPLETED = {
    "jobId": JOB_ID,
    "setting": "scan-interval",
    "status": "COMPLETED",
    "add": {
        "value": {"intervalMinutes": 1440},
        "deviceCount": 1,
        "goneBeforeStart": 0,
        "outcomes": {
            "applied": 1,
            "superseded": 0,
            "notInOrg": 0,
            "gone": 0,
            "notApplicable": 0,
            "failed": 0,
        },
    },
    "requestedBy": None,
    "createdAt": "2026-11-20T16:44:12.833Z",
    "startedAt": "2026-11-20T16:44:13.857Z",
    "completedAt": "2026-11-20T16:44:14.086Z",
}


# GET .../jobs while a 200-device job was still pending.
JOB_LIST_PAGE = {
    "jobs": [
        {
            "jobId": JOB_ID,
            "setting": "scan-interval",
            "status": "PENDING",
            "add": {
                "value": {"intervalMinutes": 1440},
                "deviceCount": 200,
                "goneBeforeStart": 0,
                "outcomes": {
                    "applied": 0,
                    "superseded": 0,
                    "notInOrg": 0,
                    "gone": 0,
                    "notApplicable": 0,
                    "failed": 0,
                },
            },
            "requestedBy": None,
            "createdAt": "2026-12-04T20:55:29.399Z",
            "startedAt": None,
            "completedAt": None,
        }
    ],
    "lastEvaluatedKey": None,
}


def _problem(status: int, title: str, detail: str, code: str) -> dict[str, Any]:
    return {
        "type": "about:blank",
        "title": title,
        "status": status,
        "detail": detail,
        "instance": f"/api{BASE}",
        "error": detail,
        "code": code,
    }


class RaisingClient(StubClient):
    """StubClient whose POST/GET/PUT raise a given AutomoxAPIError."""

    def __init__(self, exc: AutomoxAPIError) -> None:
        super().__init__()
        self.exc = exc

    async def post(self, path: str, **kwargs: Any) -> Any:
        self.calls.append(("POST", path, kwargs.get("json_data")))
        raise self.exc

    async def get(self, path: str, **kwargs: Any) -> Any:
        self.calls.append(("GET", path, kwargs.get("params")))
        raise self.exc

    async def put(self, path: str, **kwargs: Any) -> Any:
        self.calls.append(("PUT", path, kwargs.get("json_data")))
        raise self.exc


# ---------------------------------------------------------------------------
# build_setting_value
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("setting", "kwargs", "expected"),
    [
        ("scan-interval", {"interval_minutes": 720}, {"intervalMinutes": 720}),
        ("os-auto-update", {"os_auto_update": "DISABLED"}, {"state": "DISABLED"}),
        ("windows-update-source", {"windows_update_source": "KEEP"}, {"state": "KEEP"}),
        (
            "windows-update-source",
            {"windows_update_source": "WINDOWS_UPDATE"},
            {"managed": False, "serverUrl": None},
        ),
        (
            "windows-update-source",
            {"windows_update_source": "WSUS", "wsus_server_url": "https://wsus.example.com:8531"},
            {"managed": True, "serverUrl": "https://wsus.example.com:8531"},
        ),
    ],
)
def test_build_setting_value(
    setting: str, kwargs: dict[str, Any], expected: dict[str, Any]
) -> None:
    assert workflows.build_setting_value(setting, **kwargs) == expected


@pytest.mark.parametrize(
    ("setting", "kwargs", "message"),
    [
        ("scan-interval", {}, "interval_minutes is required"),
        ("scan-interval", {"interval_minutes": 720, "os_auto_update": "KEEP"}, "does not apply"),
        ("os-auto-update", {}, "os_auto_update is required"),
        ("windows-update-source", {}, "windows_update_source is required"),
        ("windows-update-source", {"windows_update_source": "WSUS"}, "wsus_server_url is required"),
        (
            "windows-update-source",
            {"windows_update_source": "KEEP", "wsus_server_url": "https://wsus.example.com"},
            "applies only when",
        ),
    ],
)
def test_build_setting_value_rejects(setting: str, kwargs: dict[str, Any], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        workflows.build_setting_value(setting, **kwargs)


# ---------------------------------------------------------------------------
# Workflows
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_create_job_posts_body_to_lowercase_org_path() -> None:
    client = StubClient(post_responses={f"{BASE}/jobs": [JOB_ACCEPTED]})
    result = await workflows.create_device_settings_job(
        client,  # type: ignore[arg-type]
        org_uuid=ORG_UUID,
        setting="scan-interval",
        interval_minutes=1440,
        add_device_uuids=[DEVICE_A],
        remove_device_uuids=[DEVICE_B],
    )
    assert client.calls == [
        (
            "POST",
            f"{BASE}/jobs",
            {
                "setting": "scan-interval",
                "value": {"intervalMinutes": 1440},
                "add": {"deviceUuids": [DEVICE_A]},
                "remove": {"deviceUuids": [DEVICE_B]},
            },
        )
    ]
    assert result["data"]["jobId"] == JOB_ID
    assert "get_device_settings_job" in result["metadata"]["next_step"]


@pytest.mark.asyncio
async def test_create_job_omits_empty_remove() -> None:
    client = StubClient(post_responses={f"{BASE}/jobs": [JOB_ACCEPTED]})
    await workflows.create_device_settings_job(
        client,  # type: ignore[arg-type]
        org_uuid=ORG_UUID,
        setting="scan-interval",
        interval_minutes=1440,
        add_device_uuids=[DEVICE_A],
    )
    assert "remove" not in client.calls[0][2]


@pytest.mark.asyncio
async def test_create_job_remove_only_sends_no_add_half() -> None:
    client = StubClient(post_responses={f"{BASE}/jobs": [REMOVE_ONLY_ACCEPTED]})
    result = await workflows.create_device_settings_job(
        client,  # type: ignore[arg-type]
        org_uuid=ORG_UUID,
        setting="scan-interval",
        interval_minutes=720,
        remove_device_uuids=[DEVICE_A, DEVICE_B],
    )
    assert client.calls[0][2] == {
        "setting": "scan-interval",
        "value": {"intervalMinutes": 720},
        "remove": {"deviceUuids": [DEVICE_A, DEVICE_B]},
    }
    assert result["data"] == REMOVE_ONLY_ACCEPTED


@pytest.mark.asyncio
async def test_create_job_without_devices_is_refused_before_sending() -> None:
    client = StubClient()
    with pytest.raises(ValueError, match="or both"):
        await workflows.create_device_settings_job(
            client,  # type: ignore[arg-type]
            org_uuid=ORG_UUID,
            setting="scan-interval",
            interval_minutes=1440,
        )
    assert client.calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [0, 200, 301, 302, 500, 502, 503, 504])
async def test_create_job_unclear_result_warns_against_blind_resend(status: int) -> None:
    client = RaisingClient(AutomoxAPIError("boom", status_code=status))
    with pytest.raises(workflows.UnclearJobCreateError, match="list_device_settings_jobs") as info:
        await workflows.create_device_settings_job(
            client,  # type: ignore[arg-type]
            org_uuid=ORG_UUID,
            setting="scan-interval",
            interval_minutes=1440,
            add_device_uuids=[DEVICE_A],
        )
    assert info.value.status_code == status
    assert len(client.calls) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "payload"),
    [
        (
            500,
            {
                "type": "about:blank",
                "title": "Internal Server Error",
                "status": 500,
                "detail": "the request could not be completed",
                "instance": f"/api{BASE}/jobs",
                "error": "the request could not be completed",
            },
        ),
        (503, {"message": "Service Unavailable"}),
    ],
)
async def test_create_job_5xx_is_unclear_whatever_its_body(
    status: int, payload: dict[str, Any]
) -> None:
    # Spec examples: a 5xx on create may have created the job.
    client = RaisingClient(AutomoxAPIError("failed", status_code=status, payload=payload))
    with pytest.raises(workflows.UnclearJobCreateError, match="list_device_settings_jobs") as info:
        await workflows.create_device_settings_job(
            client,  # type: ignore[arg-type]
            org_uuid=ORG_UUID,
            setting="scan-interval",
            interval_minutes=1440,
            add_device_uuids=[DEVICE_A],
        )
    assert info.value.payload == payload


@pytest.mark.asyncio
async def test_create_job_org_not_open_is_a_clear_refusal() -> None:
    payload = _problem(409, "Conflict", "organization is not open", "ORG_NOT_OPEN")
    client = RaisingClient(AutomoxAPIError("conflict", status_code=409, payload=payload))
    with pytest.raises(AutomoxAPIError) as info:
        await workflows.create_device_settings_job(
            client,  # type: ignore[arg-type]
            org_uuid=ORG_UUID,
            setting="scan-interval",
            interval_minutes=1440,
            add_device_uuids=[DEVICE_A],
        )
    assert not isinstance(info.value, workflows.UnclearJobCreateError)
    assert "[code=ORG_NOT_OPEN, retry=yes]" in str(info.value)


@pytest.mark.asyncio
@pytest.mark.parametrize("code", sorted(device_settings_workflows._ERROR_GUIDANCE))
async def test_every_error_code_gets_its_retry_class(code: str) -> None:
    retry, hint = device_settings_workflows._ERROR_GUIDANCE[code]
    client = RaisingClient(AutomoxAPIError("refused", status_code=409, payload={"code": code}))
    with pytest.raises(AutomoxAPIError) as info:
        await workflows.get_device_settings_job(
            client,  # type: ignore[arg-type]
            org_uuid=ORG_UUID,
            job_id=JOB_ID,
        )
    assert f"[code={code}, retry={retry}] {hint}" in str(info.value)


@pytest.mark.asyncio
async def test_create_job_org_not_device_owned_points_to_group_tool() -> None:
    payload = _problem(
        409, "Conflict", "settings are managed on server groups", "ORG_NOT_DEVICE_OWNED"
    )
    client = RaisingClient(AutomoxAPIError("conflict", status_code=409, payload=payload))
    with pytest.raises(AutomoxAPIError) as info:
        await workflows.create_device_settings_job(
            client,  # type: ignore[arg-type]
            org_uuid=ORG_UUID,
            setting="scan-interval",
            interval_minutes=1440,
            add_device_uuids=[DEVICE_A],
        )
    message = str(info.value)
    assert "code=ORG_NOT_DEVICE_OWNED" in message
    assert "retry=action" in message
    assert "update_server_group" in message
    assert info.value.payload == payload


@pytest.mark.asyncio
async def test_get_job_returns_job() -> None:
    client = StubClient(get_responses={f"{BASE}/jobs/{JOB_ID}": [JOB_COMPLETED]})
    result = await workflows.get_device_settings_job(
        client,  # type: ignore[arg-type]
        org_uuid=ORG_UUID,
        job_id=JOB_ID,
    )
    assert result["data"] == JOB_COMPLETED


@pytest.mark.asyncio
async def test_get_missing_job_keeps_code() -> None:
    payload = _problem(404, "Not Found", "job not found", "JOB_NOT_FOUND")
    client = RaisingClient(AutomoxAPIError("not found", status_code=404, payload=payload))
    with pytest.raises(AutomoxAPIError, match="code=JOB_NOT_FOUND, retry=no"):
        await workflows.get_device_settings_job(
            client,  # type: ignore[arg-type]
            org_uuid=ORG_UUID,
            job_id="missing",
        )


@pytest.mark.asyncio
async def test_error_without_known_code_is_unchanged() -> None:
    exc = AutomoxAPIError("Forbidden", status_code=403, payload={"message": "Forbidden"})
    client = RaisingClient(exc)
    with pytest.raises(AutomoxAPIError) as info:
        await workflows.get_device_settings_job(
            client,  # type: ignore[arg-type]
            org_uuid=ORG_UUID,
            job_id=JOB_ID,
        )
    assert info.value is exc


@pytest.mark.asyncio
async def test_list_jobs_passes_filters_and_reports_cursor() -> None:
    page = {**JOB_LIST_PAGE, "lastEvaluatedKey": "next"}
    client = StubClient(get_responses={f"{BASE}/jobs": [page]})
    result = await workflows.list_device_settings_jobs(
        client,  # type: ignore[arg-type]
        org_uuid=ORG_UUID,
        setting="scan-interval",
        limit=10,
        cursor="prev",
    )
    assert client.calls == [
        ("GET", f"{BASE}/jobs", {"setting": "scan-interval", "limit": 10, "cursor": "prev"})
    ]
    assert result["data"]["jobs"] == JOB_LIST_PAGE["jobs"]
    assert result["metadata"]["pagination"] == {
        "page_size": 10,
        "has_more": True,
        "next_cursor": "next",
    }


@pytest.mark.asyncio
async def test_list_jobs_last_page_is_complete() -> None:
    client = StubClient(get_responses={f"{BASE}/jobs": [{"jobs": [], "lastEvaluatedKey": None}]})
    result = await workflows.list_device_settings_jobs(
        client,  # type: ignore[arg-type]
        org_uuid=ORG_UUID,
    )
    assert client.calls == [("GET", f"{BASE}/jobs", None)]
    assert result["data"]["jobs"] == []
    assert result["metadata"]["pagination"] == {"has_more": False}


@pytest.mark.asyncio
async def test_cancel_job_reports_cancelled() -> None:
    cancelled = {**JOB_COMPLETED, "status": "CANCELLED"}
    client = StubClient(post_responses={f"{BASE}/jobs/{JOB_ID}/cancel": [cancelled]})
    result = await workflows.cancel_device_settings_job(
        client,  # type: ignore[arg-type]
        org_uuid=ORG_UUID,
        job_id=JOB_ID,
    )
    assert result["data"]["status"] == "CANCELLED"
    assert result["metadata"]["cancelled"] is True
    assert "already cancelled and this call changed nothing" in result["metadata"]["note"]


@pytest.mark.asyncio
@pytest.mark.parametrize("answer", [{}, {**JOB_COMPLETED, "status": "RUNNING"}])
async def test_cancel_without_cancelled_job_says_unknown(answer: dict[str, Any]) -> None:
    # Answers the spec rules out, so no captured or spec example exists.
    client = StubClient(post_responses={f"{BASE}/jobs/{JOB_ID}/cancel": [answer]})
    result = await workflows.cancel_device_settings_job(
        client,  # type: ignore[arg-type]
        org_uuid=ORG_UUID,
        job_id=JOB_ID,
    )
    assert result["metadata"]["cancelled"] is None
    assert "get_device_settings_job" in result["metadata"]["note"]


@pytest.mark.asyncio
async def test_create_answer_fallback_survives_a_second_build_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = StubClient(post_responses={f"{BASE}/jobs": [JOB_ACCEPTED]})

    def broken_response(result: Any) -> Any:
        raise RuntimeError("response build failed")

    monkeypatch.setattr("automox_mcp.utils.tooling.as_tool_response", broken_response)
    monkeypatch.setattr(device_settings_tools, "as_tool_response", broken_response)
    tool = _register_with(client).tools["create_device_settings_job"]
    first = await tool(**_CREATE_ARGS, request_id="answered-create-2")
    again = await tool(**_CREATE_ARGS, request_id="answered-create-2")
    assert [c[0] for c in client.calls] == ["POST"]
    assert first["data"] == {"jobId": JOB_ID}
    assert again == first


@pytest.mark.asyncio
async def test_cancel_finished_job_returns_job_not_error() -> None:
    refused = {k: v for k, v in JOB_COMPLETED.items()}
    client = RaisingClient(AutomoxAPIError("conflict", status_code=409, payload=refused))
    result = await workflows.cancel_device_settings_job(
        client,  # type: ignore[arg-type]
        org_uuid=ORG_UUID,
        job_id=JOB_ID,
    )
    assert result["data"]["status"] == "COMPLETED"
    assert result["metadata"]["cancelled"] is False
    assert "COMPLETED" in result["metadata"]["note"]


@pytest.mark.asyncio
async def test_cancel_conflict_with_code_raises() -> None:
    payload = _problem(409, "Conflict", "organization is locked", "ORG_OUT_OF_SCOPE")
    client = RaisingClient(AutomoxAPIError("conflict", status_code=409, payload=payload))
    with pytest.raises(AutomoxAPIError, match="code=ORG_OUT_OF_SCOPE"):
        await workflows.cancel_device_settings_job(
            client,  # type: ignore[arg-type]
            org_uuid=ORG_UUID,
            job_id=JOB_ID,
        )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("setting", "kwargs", "body"),
    [
        ("scan-interval", {"interval_minutes": 480}, {"intervalMinutes": 480}),
        (
            "windows-update-source",
            {"wsus_server_url": "https://wsus.example.com"},
            {"managed": True, "serverUrl": "https://wsus.example.com"},
        ),
    ],
)
async def test_add_value_posts_body(setting: str, kwargs: dict[str, Any], body: Any) -> None:
    client = StubClient(
        post_responses={f"{BASE}/values/{setting}": [{"setting": setting, "value": body}]}
    )
    result = await workflows.add_device_setting_value(
        client,  # type: ignore[arg-type]
        org_uuid=ORG_UUID,
        setting=setting,
        **kwargs,
    )
    assert client.calls == [("POST", f"{BASE}/values/{setting}", body)]
    assert result["data"] == {"setting": setting, "value": body}


@pytest.mark.asyncio
async def test_add_existing_value_keeps_code() -> None:
    payload = _problem(409, "Conflict", "this scan interval is already configured", "VALUE_EXISTS")
    client = RaisingClient(AutomoxAPIError("conflict", status_code=409, payload=payload))
    with pytest.raises(AutomoxAPIError, match="code=VALUE_EXISTS"):
        await workflows.add_device_setting_value(
            client,  # type: ignore[arg-type]
            org_uuid=ORG_UUID,
            setting="scan-interval",
            interval_minutes=1440,
        )


# ---------------------------------------------------------------------------
# Group tools point device-owned refusals at the new tool
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_group_create_device_owned_refusal_points_to_job_tool() -> None:
    payload = {"code": "DEVICE_OWNED_SETTINGS", "errors": ["refresh_interval is device-owned"]}
    client = RaisingClient(AutomoxAPIError("unprocessable", status_code=422, payload=payload))
    with pytest.raises(AutomoxAPIError, match="create_device_settings_job") as info:
        await group_workflows.create_server_group(
            client,  # type: ignore[arg-type]
            org_id=42,
            name="g",
            refresh_interval=720,
            parent_server_group_id=1,
        )
    assert info.value.status_code == 422
    assert info.value.payload == payload


class _PutRaisingClient(StubClient):
    def __init__(self, group: dict[str, Any], exc: AutomoxAPIError) -> None:
        super().__init__(get_responses={f"/servergroups/{group['id']}": [group]})
        self.exc = exc

    async def put(self, path: str, **kwargs: Any) -> Any:
        self.calls.append(("PUT", path, kwargs.get("json_data")))
        raise self.exc


@pytest.mark.asyncio
async def test_group_update_device_owned_refusal_points_to_job_tool() -> None:
    group = {
        "id": 5,
        "name": "g",
        "refresh_interval": None,
        "parent_server_group_id": 1,
        "ui_color": "#059F1D",
        "notes": "",
        "policies": [],
        "server_count": 0,
    }
    payload = {"code": "DEVICE_OWNED_SETTINGS", "errors": ["refresh_interval is device-owned"]}
    client = _PutRaisingClient(
        group, AutomoxAPIError("unprocessable", status_code=422, payload=payload)
    )
    with pytest.raises(AutomoxAPIError, match="create_device_settings_job") as info:
        await group_workflows.update_server_group(
            client,  # type: ignore[arg-type]
            org_id=42,
            group_id=5,
            name="g",
            refresh_interval=720,
        )
    assert info.value.status_code == 422
    assert client.calls[-1][0] == "PUT"


@pytest.mark.asyncio
async def test_group_create_other_error_unchanged() -> None:
    exc = AutomoxAPIError("bad", status_code=400, payload={"errors": ["name required"]})
    client = RaisingClient(exc)
    with pytest.raises(AutomoxAPIError) as info:
        await group_workflows.create_server_group(
            client,  # type: ignore[arg-type]
            org_id=42,
            name="g",
            refresh_interval=720,
            parent_server_group_id=1,
        )
    assert info.value is exc


# ---------------------------------------------------------------------------
# Tools: registration and parameter validation
# ---------------------------------------------------------------------------

_READ_TOOLS = {
    "list_device_settings_jobs",
    "get_device_settings_job",
}
_WRITE_TOOLS = {
    "create_device_settings_job",
    "cancel_device_settings_job",
    "add_device_setting_value",
}


def _register(read_only: bool = False) -> StubServer:
    server = StubServer()
    device_settings_tools.register(server, read_only=read_only, client=FakeClient())  # type: ignore[arg-type]
    return server


def test_read_only_registers_only_read_tools() -> None:
    assert set(_register(read_only=True).tools) == _READ_TOOLS
    assert set(_register().tools) == _READ_TOOLS | _WRITE_TOOLS


@pytest.fixture
def recorded(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    calls: dict[str, Any] = {}

    def fake(name: str):
        async def _fake(client: Any, **kwargs: Any) -> dict[str, Any]:
            calls[name] = kwargs
            return {"data": {}, "metadata": {}}

        return _fake

    for name in (
        "create_device_settings_job",
        "get_device_settings_job",
        "list_device_settings_jobs",
        "cancel_device_settings_job",
        "add_device_setting_value",
    ):
        monkeypatch.setattr(device_settings_tools.workflows, name, fake(name))
    return calls


@pytest.mark.asyncio
async def test_create_tool_builds_value_and_uses_client_org(recorded: dict[str, Any]) -> None:
    server = _register()
    await server.tools["create_device_settings_job"](
        setting="windows-update-source",
        windows_update_source="WSUS",
        wsus_server_url="https://wsus.example.com",
        add_device_uuids=[DEVICE_A],
        remove_device_uuids=[DEVICE_B],
    )
    assert recorded["create_device_settings_job"] == {
        "org_uuid": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
        "setting": "windows-update-source",
        "windows_update_source": "WSUS",
        "wsus_server_url": "https://wsus.example.com",
        "add_device_uuids": [DEVICE_A],
        "remove_device_uuids": [DEVICE_B],
    }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"add_device_uuids": []}, "add_device_uuids, remove_device_uuids or both"),
        ({}, "add_device_uuids, remove_device_uuids or both"),
        ({"remove_device_uuids": [DEVICE_A, DEVICE_A]}, "more than once"),
        (
            {"add_device_uuids": [f"{i:08x}-0000-4000-8000-000000000000" for i in range(501)]},
            "1 to 500",
        ),
        ({"add_device_uuids": [DEVICE_A, DEVICE_A.upper()]}, "more than once"),
        ({"add_device_uuids": ["11111111-1111-1111-1111-111111111111"]}, "RFC 9562"),
        ({"add_device_uuids": [DEVICE_A], "remove_device_uuids": [DEVICE_A]}, "both"),
        ({"add_device_uuids": [DEVICE_A], "os_auto_update": "KEEP"}, "does not apply"),
        ({"add_device_uuids": ["not-a-uuid"]}, "uuid"),
    ],
)
async def test_create_tool_rejects_bad_input(
    recorded: dict[str, Any], kwargs: dict[str, Any], message: str
) -> None:
    server = _register()
    with pytest.raises(ToolError, match=message):
        await server.tools["create_device_settings_job"](
            setting="scan-interval", interval_minutes=720, **kwargs
        )
    assert "create_device_settings_job" not in recorded


@pytest.mark.asyncio
async def test_list_tool_rejects_limit_over_15(recorded: dict[str, Any]) -> None:
    with pytest.raises(ToolError):
        await _register().tools["list_device_settings_jobs"](limit=16)
    assert "list_device_settings_jobs" not in recorded


@pytest.mark.asyncio
async def test_read_and_cancel_tools_dispatch(recorded: dict[str, Any]) -> None:
    server = _register()
    await server.tools["list_device_settings_jobs"](setting="os-auto-update", limit=5)
    await server.tools["get_device_settings_job"](job_id=JOB_ID)
    await server.tools["cancel_device_settings_job"](job_id=JOB_ID)
    org = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
    assert recorded["list_device_settings_jobs"] == {
        "org_uuid": org,
        "setting": "os-auto-update",
        "limit": 5,
    }
    assert recorded["get_device_settings_job"] == {"org_uuid": org, "job_id": JOB_ID}
    assert recorded["cancel_device_settings_job"] == {"org_uuid": org, "job_id": JOB_ID}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("kwargs", "ok"),
    [
        ({"setting": "scan-interval", "interval_minutes": 480}, True),
        ({"setting": "scan-interval", "interval_minutes": 500}, False),
        ({"setting": "scan-interval", "interval_minutes": 180}, False),
        ({"setting": "scan-interval"}, False),
        ({"setting": "windows-update-source", "wsus_server_url": "https://w.example.com"}, True),
        ({"setting": "windows-update-source", "wsus_server_url": "x" * 101}, False),
        ({"setting": "os-auto-update", "interval_minutes": 480}, False),
    ],
)
async def test_add_value_tool_validation(
    recorded: dict[str, Any], kwargs: dict[str, Any], ok: bool
) -> None:
    server = _register()
    if ok:
        await server.tools["add_device_setting_value"](**kwargs)
        assert "add_device_setting_value" in recorded
    else:
        with pytest.raises(ToolError):
            await server.tools["add_device_setting_value"](**kwargs)
        assert "add_device_setting_value" not in recorded


@pytest.mark.asyncio
async def test_create_tool_accepts_remove_only(recorded: dict[str, Any]) -> None:
    await _register().tools["create_device_settings_job"](
        setting="windows-update-source",
        windows_update_source="WINDOWS_UPDATE",
        add_device_uuids=[],
        remove_device_uuids=[DEVICE_B],
    )
    sent = recorded["create_device_settings_job"]
    assert "add_device_uuids" not in sent
    assert sent["remove_device_uuids"] == [DEVICE_B]


@pytest.mark.asyncio
async def test_create_tool_treats_empty_remove_as_absent(recorded: dict[str, Any]) -> None:
    await _register().tools["create_device_settings_job"](
        setting="scan-interval",
        interval_minutes=720,
        add_device_uuids=[DEVICE_A],
        remove_device_uuids=[],
    )
    assert "remove_device_uuids" not in recorded["create_device_settings_job"]


def _register_with(client: Any) -> StubServer:
    server = StubServer()
    device_settings_tools.register(server, client=client)
    return server


_CREATE_ARGS: dict[str, Any] = {
    "org_uuid": ORG_UUID,
    "setting": "scan-interval",
    "interval_minutes": 720,
    "add_device_uuids": [DEVICE_A],
}


@pytest.mark.asyncio
async def test_unclear_create_answers_resend_without_sending() -> None:
    client = RaisingClient(AutomoxAPIError("network error", status_code=0))
    tool = _register_with(client).tools["create_device_settings_job"]
    with pytest.raises(ToolError, match="no clear result"):
        await tool(**_CREATE_ARGS, request_id="unclear-create-1")
    again = await tool(**_CREATE_ARGS, request_id="unclear-create-1")
    assert len(client.calls) == 1
    assert again["data"] == {"jobId": None, "unclear": True}
    assert "list_device_settings_jobs" in again["metadata"]["note"]


@pytest.mark.asyncio
async def test_unclear_create_replay_is_a_tool_response_per_call() -> None:
    from automox_mcp.middleware import _correlation_id_var

    client = RaisingClient(AutomoxAPIError("network error", status_code=0))
    tool = _register_with(client).tools["create_device_settings_job"]
    replays = []
    for request_id in ("unclear-replay-1", "unclear-replay-2"):
        token = _correlation_id_var.set(f"corr-{request_id}")
        try:
            with pytest.raises(ToolError):
                await tool(**_CREATE_ARGS, request_id=request_id)
            replays.append(await tool(**_CREATE_ARGS, request_id=request_id))
        finally:
            _correlation_id_var.reset(token)
    assert [r["metadata"]["correlation_id"] for r in replays] == [
        "corr-unclear-replay-1",
        "corr-unclear-replay-2",
    ]
    assert replays[0] is not replays[1]


@pytest.mark.asyncio
async def test_cancelled_create_answers_resend_without_sending() -> None:
    class CancellingClient(StubClient):
        async def post(self, path: str, **kwargs: Any) -> Any:
            self.calls.append(("POST", path, kwargs.get("json_data")))
            raise asyncio.CancelledError

    client = CancellingClient()
    tool = _register_with(client).tools["create_device_settings_job"]
    with pytest.raises(asyncio.CancelledError):
        await tool(**_CREATE_ARGS, request_id="cancelled-create-1")
    again = await tool(**_CREATE_ARGS, request_id="cancelled-create-1")
    assert len(client.calls) == 1
    assert again["data"]["unclear"] is True


@pytest.mark.asyncio
async def test_refused_create_frees_request_id() -> None:
    payload = _problem(400, "Bad Request", "bad value", "INVALID_VALUE")
    client = RaisingClient(AutomoxAPIError("bad", status_code=400, payload=payload))
    tool = _register_with(client).tools["create_device_settings_job"]
    for _ in range(2):
        with pytest.raises(ToolError, match="INVALID_VALUE"):
            await tool(**_CREATE_ARGS, request_id="refused-create-1")
    assert len(client.calls) == 2


@pytest.mark.asyncio
@pytest.mark.parametrize("answer", [{}, {"status": "PENDING"}])
async def test_create_without_job_id_is_unclear(answer: dict[str, Any]) -> None:
    client = StubClient(post_responses={f"{BASE}/jobs": [answer]})
    with pytest.raises(workflows.UnclearJobCreateError, match="without a jobId"):
        await workflows.create_device_settings_job(
            client,  # type: ignore[arg-type]
            org_uuid=ORG_UUID,
            setting="scan-interval",
            interval_minutes=720,
            add_device_uuids=[DEVICE_A],
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("job_id", [".", "..", "..."])
async def test_job_tools_reject_dot_ids(recorded: dict[str, Any], job_id: str) -> None:
    server = _register()
    for name in ("get_device_settings_job", "cancel_device_settings_job"):
        with pytest.raises(ToolError):
            await server.tools[name](job_id=job_id)
    assert "get_device_settings_job" not in recorded
    assert "cancel_device_settings_job" not in recorded


@pytest.mark.asyncio
async def test_list_jobs_tool_sends_default_limit(recorded: dict[str, Any]) -> None:
    await _register().tools["list_device_settings_jobs"]()
    assert recorded["list_device_settings_jobs"]["limit"] == 10


@pytest.mark.asyncio
async def test_create_that_fails_after_the_job_answers_keeps_request_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = StubClient(post_responses={f"{BASE}/jobs": [JOB_ACCEPTED]})

    def broken_response(result: Any) -> Any:
        raise RuntimeError("response build failed")

    monkeypatch.setattr("automox_mcp.utils.tooling.as_tool_response", broken_response)
    tool = _register_with(client).tools["create_device_settings_job"]
    first = await tool(**_CREATE_ARGS, request_id="answered-create-1")
    monkeypatch.undo()
    again = await tool(**_CREATE_ARGS, request_id="answered-create-1")
    assert [c[0] for c in client.calls] == ["POST"]
    assert first["data"] == {"jobId": JOB_ID}
    assert "get_device_settings_job" in first["metadata"]["note"]
    assert again == first


@pytest.mark.asyncio
async def test_create_tool_strips_and_caps_wsus_server(recorded: dict[str, Any]) -> None:
    server = _register()
    await server.tools["create_device_settings_job"](
        setting="windows-update-source",
        windows_update_source="WSUS",
        wsus_server_url=" https://wsus.example.com ",
        add_device_uuids=[DEVICE_A],
    )
    assert recorded["create_device_settings_job"]["wsus_server_url"] == "https://wsus.example.com"
    with pytest.raises(ToolError):
        await server.tools["create_device_settings_job"](
            setting="windows-update-source",
            windows_update_source="WSUS",
            wsus_server_url="https://" + "w" * 100,
            add_device_uuids=[DEVICE_A],
        )


@pytest.mark.asyncio
async def test_unexpected_error_during_create_keeps_request_id() -> None:
    class UndecodableClient(StubClient):
        async def post(self, path: str, **kwargs: Any) -> Any:
            self.calls.append(("POST", path, kwargs.get("json_data")))
            raise UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte")

    client = UndecodableClient()
    tool = _register_with(client).tools["create_device_settings_job"]
    with pytest.raises(ToolError, match="no clear result"):
        await tool(**_CREATE_ARGS, request_id="undecodable-create-1")
    again = await tool(**_CREATE_ARGS, request_id="undecodable-create-1")
    assert len(client.calls) == 1
    assert again["data"]["unclear"] is True


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [408, 499])
async def test_gateway_timeout_on_create_is_unclear(status: int) -> None:
    client = RaisingClient(AutomoxAPIError("timeout", status_code=status))
    with pytest.raises(workflows.UnclearJobCreateError):
        await workflows.create_device_settings_job(
            client,  # type: ignore[arg-type]
            org_uuid=ORG_UUID,
            setting="scan-interval",
            interval_minutes=720,
            add_device_uuids=[DEVICE_A],
        )


@pytest.mark.asyncio
async def test_add_value_tool_strips_wsus_server(recorded: dict[str, Any]) -> None:
    await _register().tools["add_device_setting_value"](
        setting="windows-update-source", wsus_server_url=" https://wsus.example.com "
    )
    assert recorded["add_device_setting_value"]["wsus_server_url"] == "https://wsus.example.com"


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [0, 503])
async def test_unclear_cancel_says_resending_is_safe(status: int) -> None:
    client = RaisingClient(AutomoxAPIError("network error", status_code=status))
    with pytest.raises(AutomoxAPIError, match="sending it again is safe"):
        await workflows.cancel_device_settings_job(
            client,  # type: ignore[arg-type]
            org_uuid=ORG_UUID,
            job_id=JOB_ID,
        )


@pytest.mark.asyncio
async def test_error_without_guidance_keeps_its_own_cause() -> None:
    root = OSError("connection reset")
    exc = AutomoxAPIError("network error", status_code=0)
    exc.__cause__ = root
    with pytest.raises(AutomoxAPIError) as info:
        await workflows.get_device_settings_job(
            RaisingClient(exc),  # type: ignore[arg-type]
            org_uuid=ORG_UUID,
            job_id=JOB_ID,
        )
    assert info.value is exc
    assert info.value.__cause__ is root


@pytest.mark.asyncio
@pytest.mark.parametrize("tool", ["create_device_settings_job", "add_device_setting_value"])
async def test_tools_reject_boolean_interval(recorded: dict[str, Any], tool: str) -> None:
    # Through FastMCP's own argument handling, which turns true into 1.
    from fastmcp import Client, FastMCP

    server = FastMCP("device-settings-test")
    device_settings_tools.register(server, client=FakeClient())  # type: ignore[arg-type]
    args: dict[str, Any] = {"setting": "scan-interval", "interval_minutes": True}
    if tool == "create_device_settings_job":
        args["add_device_uuids"] = [DEVICE_A]
    async with Client(server) as mcp:
        with pytest.raises(ToolError, match="number of minutes"):
            await mcp.call_tool(tool, args)
    assert tool not in recorded
