"""Device settings workflows (scan interval, OS auto update, Windows update source).

These settings live on each device in an organization whose devices own their
settings, where server-group saves cannot change them. Changes go through
asynchronous apply jobs under ``/organizations/{orgUuid}/scan/device-settings``.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, NoReturn
from urllib.parse import quote

from ..client import AutomoxAPIError, AutomoxClient
from ..utils.response import build_pagination_metadata

_BASE = "/organizations/{org_uuid}/scan/device-settings"

# Error code -> (retry class, what the caller should do).
_ERROR_GUIDANCE: dict[str, tuple[str, str]] = {
    "INVALID_SELECTION": (
        "no",
        "Fix the device lists: send add, remove or both, each 1 to 500 distinct device UUIDs.",
    ),
    "SELECTION_OVERLAP": ("no", "A device is in both add and remove; list it in one only."),
    "INVALID_VALUE": (
        "no",
        "The value does not fit the setting, or, for a job with only remove devices, "
        "is not one of the organization's values.",
    ),
    "INVALID_QUERY": ("no", "Fix the setting, limit or cursor argument."),
    "JOB_NOT_FOUND": ("no", "No job with this id in the organization."),
    "SETTING_HAS_NO_VALUES": ("no", "os-auto-update has a fixed set of values; nothing to add."),
    "VALUE_EXISTS": ("no", "The organization already has this value; it can be used in a job."),
    "ORG_NOT_DEVICE_OWNED": (
        "action",
        "This organization's settings are managed on server groups: set the scan "
        "interval with update_server_group (refresh_interval); OS auto update and "
        "WSUS on a server group are changed in the Automox console.",
    ),
    "ORG_OUT_OF_SCOPE": (
        "action",
        "The organization is deleted or locked. Ask an Automox administrator or "
        "support which; send again once a locked organization is unlocked.",
    ),
    "ORG_NOT_OPEN": (
        "yes",
        "The organization is not ready for changes yet; retry later, and contact "
        "Automox support if it persists.",
    ),
}

UNCLEAR_CREATE_NOTE = (
    "The job create returned no clear result, so a job may already have been "
    "created; look for it with list_device_settings_jobs, which lists only jobs "
    "still in progress, so a job that already finished is not there. Sending the same job "
    "again is safe: both apply the same value and the newer one wins. If a later "
    "job for the same setting has been sent since, a resend undoes that job on "
    "every device the two share, so leave those devices out. Resend with a new "
    "request_id."
)


class UnclearJobCreateError(AutomoxAPIError):
    """A job create whose outcome is unknown: the job may exist."""


def _base(org_uuid: str) -> str:
    # The platform refuses an orgUuid that is not lowercase.
    return _BASE.format(org_uuid=quote(org_uuid.lower(), safe=""))


def _guidance(exc: AutomoxAPIError) -> tuple[str, str, str] | None:
    code = exc.payload.get("code") if isinstance(exc.payload, Mapping) else None
    guidance = _ERROR_GUIDANCE.get(code) if isinstance(code, str) else None
    return None if guidance is None else (str(code), *guidance)


def _with_guidance(exc: AutomoxAPIError) -> AutomoxAPIError:
    found = _guidance(exc)
    if found is None:
        return exc
    code, retry, hint = found
    return AutomoxAPIError(
        f"{exc} [code={code}, retry={retry}] {hint}", exc.status_code, exc.payload
    )


def _raise_with_guidance(exc: AutomoxAPIError) -> NoReturn:
    found = _with_guidance(exc)
    if found is exc:
        raise exc
    raise found from exc


def _is_unclear(exc: AutomoxAPIError) -> bool:
    # Only a 4xx other than 408 and 499 (timeouts) is a clear refusal; 0 means no response.
    status = exc.status_code
    return status in (408, 499) or not 400 <= status < 500


def build_setting_value(
    setting: str,
    *,
    interval_minutes: int | None = None,
    os_auto_update: str | None = None,
    windows_update_source: str | None = None,
    wsus_server_url: str | None = None,
) -> dict[str, Any]:
    """Build the job ``value`` for *setting* from the flat tool arguments."""
    given = {
        "interval_minutes": interval_minutes,
        "os_auto_update": os_auto_update,
        "windows_update_source": windows_update_source,
        "wsus_server_url": wsus_server_url,
    }
    allowed = {
        "scan-interval": {"interval_minutes"},
        "os-auto-update": {"os_auto_update"},
        "windows-update-source": {"windows_update_source", "wsus_server_url"},
    }[setting]
    extra = sorted(
        name for name, value in given.items() if value is not None and name not in allowed
    )
    if extra:
        raise ValueError(f"{', '.join(extra)} does not apply to setting {setting}")

    if setting == "scan-interval":
        if interval_minutes is None:
            raise ValueError("interval_minutes is required for scan-interval")
        return {"intervalMinutes": interval_minutes}
    if setting == "os-auto-update":
        if os_auto_update is None:
            raise ValueError("os_auto_update is required for os-auto-update")
        return {"state": os_auto_update}

    if windows_update_source is None:
        raise ValueError("windows_update_source is required for windows-update-source")
    if windows_update_source == "WSUS":
        if not wsus_server_url:
            raise ValueError("wsus_server_url is required when windows_update_source is WSUS")
        return {"managed": True, "serverUrl": wsus_server_url}
    if wsus_server_url is not None:
        raise ValueError("wsus_server_url applies only when windows_update_source is WSUS")
    if windows_update_source == "WINDOWS_UPDATE":
        return {"managed": False, "serverUrl": None}
    return {"state": "KEEP"}


async def create_device_settings_job(
    client: AutomoxClient,
    *,
    org_uuid: str,
    setting: str,
    add_device_uuids: list[str] | None = None,
    remove_device_uuids: list[str] | None = None,
    interval_minutes: int | None = None,
    os_auto_update: str | None = None,
    windows_update_source: str | None = None,
    wsus_server_url: str | None = None,
) -> dict[str, Any]:
    """Create an apply job: devices in ``add`` take the value, devices in ``remove``
    that hold it go back to the organization's default."""
    value = build_setting_value(
        setting,
        interval_minutes=interval_minutes,
        os_auto_update=os_auto_update,
        windows_update_source=windows_update_source,
        wsus_server_url=wsus_server_url,
    )
    if not add_device_uuids and not remove_device_uuids:
        raise ValueError("a job needs add_device_uuids, remove_device_uuids or both")
    body: dict[str, Any] = {"setting": setting, "value": value}
    if add_device_uuids:
        body["add"] = {"deviceUuids": add_device_uuids}
    if remove_device_uuids:
        body["remove"] = {"deviceUuids": remove_device_uuids}
    try:
        result = await client.post(f"{_base(org_uuid)}/jobs", json_data=body)
    except AutomoxAPIError as exc:
        # A 5xx may have created the job even when it carries an error code.
        if _is_unclear(exc):
            raise UnclearJobCreateError(
                f"{exc}. {UNCLEAR_CREATE_NOTE}", exc.status_code, exc.payload
            ) from exc
        _raise_with_guidance(exc)
    except Exception as exc:
        # The request may have reached the API before this failed.
        raise UnclearJobCreateError(
            f"The job create failed with {type(exc).__name__}. {UNCLEAR_CREATE_NOTE}", 0
        ) from exc
    if not isinstance(result, Mapping) or not result.get("jobId"):
        raise UnclearJobCreateError(
            f"The job create answered without a jobId. {UNCLEAR_CREATE_NOTE}",
            200,
            result if isinstance(result, Mapping) else None,
        )
    return {
        "data": result,
        "metadata": {
            "next_step": (
                "The job runs in the background. Poll get_device_settings_job with "
                "this jobId until status is COMPLETED, PARTIAL or FAILED; a CANCELLED "
                "job can still be finishing, and its counts are final once it leaves "
                "list_device_settings_jobs."
            ),
        },
    }


async def get_device_settings_job(
    client: AutomoxClient, *, org_uuid: str, job_id: str
) -> dict[str, Any]:
    """Read one apply job with its per-half outcome counts."""
    try:
        result = await client.get(f"{_base(org_uuid)}/jobs/{quote(job_id, safe='')}")
    except AutomoxAPIError as exc:
        _raise_with_guidance(exc)
    return {"data": result, "metadata": {}}


async def list_device_settings_jobs(
    client: AutomoxClient,
    *,
    org_uuid: str,
    setting: str | None = None,
    limit: int | None = None,
    cursor: str | None = None,
) -> dict[str, Any]:
    """List the organization's apply jobs that are still in progress."""
    params: dict[str, Any] = {}
    if setting is not None:
        params["setting"] = setting
    if limit is not None:
        params["limit"] = limit
    if cursor is not None:
        params["cursor"] = cursor
    try:
        result = await client.get(f"{_base(org_uuid)}/jobs", params=params or None)
    except AutomoxAPIError as exc:
        _raise_with_guidance(exc)
    jobs = result.get("jobs", []) if isinstance(result, Mapping) else []
    next_cursor = result.get("lastEvaluatedKey") if isinstance(result, Mapping) else None
    return {
        "data": {"jobs": jobs},
        "metadata": {
            "pagination": build_pagination_metadata(
                page_size=limit, has_more=next_cursor is not None, next_cursor=next_cursor
            ),
            "note": (
                "Only jobs in progress are listed; read a finished job by its jobId. "
                "A page can be empty and still have a next_cursor."
            ),
        },
    }


async def cancel_device_settings_job(
    client: AutomoxClient, *, org_uuid: str, job_id: str
) -> dict[str, Any]:
    """Cancel an apply job; devices it already changed keep the new value."""
    try:
        result = await client.post(f"{_base(org_uuid)}/jobs/{quote(job_id, safe='')}/cancel")
    except AutomoxAPIError as exc:
        if _guidance(exc) is None and _is_unclear(exc):
            raise AutomoxAPIError(
                f"{exc}. The cancel may have gone through; sending it again is safe and "
                "answers with the job's status.",
                exc.status_code,
                exc.payload,
            ) from exc
        payload = exc.payload if isinstance(exc.payload, Mapping) else {}
        # A refused cancel is a 409 whose body is the job itself, with no code.
        if exc.status_code == 409 and "code" not in payload and "jobId" in payload:
            return {
                "data": dict(payload),
                "metadata": {
                    "cancelled": False,
                    "note": (
                        f"The job already finished as {payload.get('status')}, so it "
                        "cannot be cancelled and this call did not change it."
                    ),
                },
            }
        _raise_with_guidance(exc)
    if not isinstance(result, Mapping) or result.get("status") != "CANCELLED":
        return {
            "data": result,
            "metadata": {
                "cancelled": None,
                "note": (
                    "The cancel answered without a CANCELLED job, so whether it took "
                    "effect is unknown; read the job with get_device_settings_job."
                ),
            },
        }
    return {
        "data": result,
        "metadata": {
            "cancelled": True,
            "note": (
                "The job is CANCELLED: this call stopped it, or it was already "
                "cancelled and this call changed nothing. Devices already changed keep "
                "the new value, and devices already started may still change; counts "
                "are final once the job leaves list_device_settings_jobs."
            ),
        },
    }


async def add_device_setting_value(
    client: AutomoxClient,
    *,
    org_uuid: str,
    setting: str,
    interval_minutes: int | None = None,
    wsus_server_url: str | None = None,
) -> dict[str, Any]:
    """Add a scan interval or WSUS server to the organization's list of values."""
    body = (
        build_setting_value(setting, interval_minutes=interval_minutes)
        if setting == "scan-interval"
        else build_setting_value(
            setting, windows_update_source="WSUS", wsus_server_url=wsus_server_url
        )
    )
    try:
        result = await client.post(
            f"{_base(org_uuid)}/values/{quote(setting, safe='')}", json_data=body
        )
    except AutomoxAPIError as exc:
        _raise_with_guidance(exc)
    return {"data": result, "metadata": {}}


__all__ = [
    "UNCLEAR_CREATE_NOTE",
    "UnclearJobCreateError",
    "add_device_setting_value",
    "build_setting_value",
    "cancel_device_settings_job",
    "create_device_settings_job",
    "get_device_settings_job",
    "list_device_settings_jobs",
]
