"""Device settings tools: change scan interval, OS auto update and Windows update source
per device in organizations whose devices own their settings."""

from __future__ import annotations

import logging
import uuid as uuid_lib
from typing import Annotated, Any, Literal
from uuid import UUID

from fastmcp import FastMCP
from pydantic import BeforeValidator, Field, ValidationInfo, field_validator, model_validator

from .. import workflows
from ..client import AutomoxAPIError, AutomoxClient
from ..schemas import ForbidExtraModel
from ..utils.tooling import (
    as_tool_response,
    call_tool_workflow,
    check_idempotency,
    release_idempotency,
    store_idempotency,
)

logger = logging.getLogger(__name__)

SettingName = Literal["scan-interval", "os-auto-update", "windows-update-source"]
OsAutoUpdate = Literal["ENABLED", "DISABLED", "KEEP"]
WindowsUpdateSource = Literal["KEEP", "WINDOWS_UPDATE", "WSUS"]

_MAX_DEVICES = 500
_MAX_JOBS_LIMIT = 15
# RFC 9562 defines UUID versions 1 to 8.
_UUID_VERSIONS = range(1, 9)

_OWNERSHIP_NOTE = (
    "Only for organizations whose devices own their settings (server groups there "
    "read refresh_interval as null); otherwise the API answers ORG_NOT_DEVICE_OWNED, "
    "and the scan interval is changed with update_server_group."
)

_UNCLEAR_REPLAY_NOTE = (
    "This request_id was already sent and the create had no clear result, so it "
    "was not sent again. " + workflows.UNCLEAR_CREATE_NOTE
)
_CREATED_NOTE = (
    "The job was created, but its full answer could not be returned; poll "
    "get_device_settings_job with this jobId. Do not send the job again."
)


def _check_device_uuids(values: list[UUID], field: str) -> list[UUID]:
    if not 1 <= len(values) <= _MAX_DEVICES:
        raise ValueError(
            f"{field} must list 1 to {_MAX_DEVICES} devices; split a larger set into "
            "jobs yourself, knowing that the newest job for a setting wins on every "
            "device it shares with an earlier one"
        )
    if len(set(values)) != len(values):
        raise ValueError(f"{field} lists a device more than once")
    for value in values:
        if value.variant != uuid_lib.RFC_4122 or value.version not in _UUID_VERSIONS:
            raise ValueError(f"{field} holds {value}, which is not an RFC 9562 UUID")
    return values


def _strip(value: Any) -> Any:
    return value.strip() if isinstance(value, str) else value


def _no_bool(value: Any) -> Any:
    # A bool is an int to pydantic, so True would be sent as 1 minute.
    if isinstance(value, bool):
        raise ValueError("interval_minutes must be a number of minutes")
    return value


# On the tool signature: FastMCP turns true into 1 before any params model runs.
Minutes = Annotated[int | None, BeforeValidator(_no_bool)]


class _SettingValueFields(ForbidExtraModel):
    """One value of one setting, given as flat arguments."""

    setting: SettingName
    interval_minutes: int | None = Field(None, ge=1)
    os_auto_update: OsAutoUpdate | None = None
    windows_update_source: WindowsUpdateSource | None = None
    wsus_server_url: str | None = Field(None, min_length=1, max_length=100)

    _strip_url = field_validator("wsus_server_url", mode="before")(_strip)

    @model_validator(mode="after")
    def _check_setting_value(self) -> _SettingValueFields:
        workflows.build_setting_value(
            self.setting,
            interval_minutes=self.interval_minutes,
            os_auto_update=self.os_auto_update,
            windows_update_source=self.windows_update_source,
            wsus_server_url=self.wsus_server_url,
        )
        return self


class CreateDeviceSettingsJobParams(_SettingValueFields):
    org_uuid: UUID
    add_device_uuids: list[UUID] | None = None
    remove_device_uuids: list[UUID] | None = None

    @field_validator("add_device_uuids", "remove_device_uuids")
    @classmethod
    def _check_half(cls, value: list[UUID] | None, info: ValidationInfo) -> list[UUID] | None:
        # An empty list means no such half.
        return _check_device_uuids(value, str(info.field_name)) if value else None

    @model_validator(mode="after")
    def _check_halves(self) -> CreateDeviceSettingsJobParams:
        if not self.add_device_uuids and not self.remove_device_uuids:
            raise ValueError("a job needs add_device_uuids, remove_device_uuids or both")
        if set(self.add_device_uuids or ()) & set(self.remove_device_uuids or ()):
            raise ValueError("a device is in both add_device_uuids and remove_device_uuids")
        return self


class DeviceSettingsJobParams(ForbidExtraModel):
    org_uuid: UUID
    job_id: str = Field(min_length=1, max_length=200)

    @field_validator("job_id")
    @classmethod
    def _check_job_id(cls, value: str) -> str:
        # "." and ".." would be resolved as path segments into another route.
        if not value.strip("."):
            raise ValueError("job_id must be a job's id")
        return value


class ListDeviceSettingsJobsParams(ForbidExtraModel):
    org_uuid: UUID
    setting: SettingName | None = None
    limit: int = Field(10, ge=1, le=_MAX_JOBS_LIMIT)
    cursor: str | None = Field(None, min_length=1, max_length=2000)


class AddDeviceSettingValueParams(ForbidExtraModel):
    org_uuid: UUID
    setting: Literal["scan-interval", "windows-update-source"]
    interval_minutes: int | None = Field(None, ge=240, le=1440, multiple_of=60)
    wsus_server_url: str | None = Field(None, min_length=1, max_length=100)

    _strip_url = field_validator("wsus_server_url", mode="before")(_strip)

    @model_validator(mode="after")
    def _check_value(self) -> AddDeviceSettingValueParams:
        if self.setting == "scan-interval":
            if self.interval_minutes is None or self.wsus_server_url is not None:
                raise ValueError("scan-interval takes interval_minutes only")
        elif not self.wsus_server_url or self.interval_minutes is not None:
            raise ValueError("windows-update-source takes wsus_server_url only")
        return self


def register(server: FastMCP, *, read_only: bool = False, client: AutomoxClient) -> None:
    """Register device settings tools."""

    @server.tool(
        name="list_device_settings_jobs",
        description=(
            "List the organization's device settings apply jobs that are still in "
            "progress (PENDING, RUNNING, or CANCELLED and still finishing), newest "
            "first, including jobs created in the Automox console. A finished job is "
            "not listed: read it with get_device_settings_job. limit is 1 to 15 "
            "(default 10). Page with metadata.pagination.next_cursor until "
            "metadata.pagination.has_more is false; if metadata.truncated is true, read "
            "the same cursor again with a smaller limit."
        ),
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": True,
        },
    )
    async def list_device_settings_jobs(
        setting: SettingName | None = None,
        limit: int = 10,
        cursor: str | None = None,
        org_uuid: str | None = None,
    ) -> dict[str, Any]:
        params = {"org_uuid": org_uuid, "setting": setting, "limit": limit, "cursor": cursor}
        return await call_tool_workflow(
            client,
            workflows.list_device_settings_jobs,
            params,
            params_model=ListDeviceSettingsJobsParams,
            org_uuid_field="org_uuid",
            dump_mode="json",
        )

    @server.tool(
        name="get_device_settings_job",
        description=(
            "Read one device settings apply job: status (PENDING, RUNNING, COMPLETED, "
            "PARTIAL, FAILED, CANCELLED) and, per half (add, remove), the value, the "
            "device count and outcome counts (applied, superseded, notInOrg, gone, "
            "notApplicable, failed). COMPLETED means no device failed, not that every "
            "device changed. The job reports counts, not which devices."
        ),
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": True,
        },
    )
    async def get_device_settings_job(
        job_id: str,
        org_uuid: str | None = None,
    ) -> dict[str, Any]:
        return await call_tool_workflow(
            client,
            workflows.get_device_settings_job,
            {"org_uuid": org_uuid, "job_id": job_id},
            params_model=DeviceSettingsJobParams,
            org_uuid_field="org_uuid",
            dump_mode="json",
        )

    if read_only:
        return

    @server.tool(
        name="create_device_settings_job",
        description=(
            "Change one device setting on devices, as a background job. "
            "setting=scan-interval takes interval_minutes (whole hours, 240 to 1440, "
            "for a value the organization does not have yet); os-auto-update takes "
            "os_auto_update ENABLED, DISABLED or KEEP (leave the device's own "
            "setting); windows-update-source takes windows_update_source KEEP, "
            "WINDOWS_UPDATE or WSUS (with wsus_server_url, at most 100 characters). "
            "Devices in add_device_uuids get the value; devices in remove_device_uuids "
            "that hold the value go back to the organization's default, and the others "
            "are left as they are. Send either list or both: 1 to 500 device uuids each "
            "(the uuid field of list_devices), no device in both. A job with only "
            "remove_device_uuids must name a value the organization already has. With "
            "add_device_uuids, a scan interval or WSUS server the organization does not "
            "have yet is added to its values for good (values cannot be removed through "
            "the API), so check a WSUS URL before sending it. The newest job for a "
            "setting wins on every device it shares with an earlier job. A job does not "
            "keep the devices' earlier values, so undo it with another job: the earlier "
            "value in add_device_uuids, or this value in remove_device_uuids to send the "
            "devices back to the default. Returns a jobId: poll get_device_settings_job. "
            "If the call fails with no clear result, a job may exist: follow the "
            "error's checks, then send it with a new request_id. Use a new request_id "
            "for every job: a call that reuses one within 5 minutes is not sent and "
            "gets the first call's answer (its job, unclear: true, or duplicate: true "
            "while the first call still runs). " + _OWNERSHIP_NOTE
        ),
        annotations={
            "readOnlyHint": False,
            "destructiveHint": True,
            "idempotentHint": False,
            "openWorldHint": True,
        },
    )
    async def create_device_settings_job(
        setting: SettingName,
        add_device_uuids: list[str] | None = None,
        interval_minutes: Minutes = None,
        os_auto_update: OsAutoUpdate | None = None,
        windows_update_source: WindowsUpdateSource | None = None,
        wsus_server_url: str | None = None,
        remove_device_uuids: list[str] | None = None,
        org_uuid: str | None = None,
        request_id: str | None = None,
    ) -> dict[str, Any]:
        cached = await check_idempotency(request_id, "create_device_settings_job")
        if cached is not None:
            return cached
        params = {
            "org_uuid": org_uuid,
            "setting": setting,
            "interval_minutes": interval_minutes,
            "os_auto_update": os_auto_update,
            "windows_update_source": windows_update_source,
            "wsus_server_url": wsus_server_url,
            "add_device_uuids": add_device_uuids,
            "remove_device_uuids": remove_device_uuids,
        }
        job_may_exist = False
        job_id: str | None = None

        async def create(client: AutomoxClient, **payload: Any) -> dict[str, Any]:
            nonlocal job_may_exist, job_id
            try:
                job = await workflows.create_device_settings_job(client, **payload)
            except workflows.UnclearJobCreateError:
                job_may_exist = True
                raise
            except AutomoxAPIError:
                raise  # a clear refusal: no job was created
            except BaseException:
                job_may_exist = True
                raise
            job_may_exist = True
            job_id = (job.get("data") or {}).get("jobId")
            return job

        try:
            result = await call_tool_workflow(
                client,
                create,
                params,
                params_model=CreateDeviceSettingsJobParams,
                org_uuid_field="org_uuid",
                dump_mode="json",
            )
        except BaseException as exc:
            if job_id is not None:
                # The job exists; only building its answer failed.
                logger.exception("Building the answer failed after job %s was created", job_id)
                created = {"data": {"jobId": job_id}, "metadata": {"note": _CREATED_NOTE}}
                try:
                    result = as_tool_response(created)
                except Exception:
                    result = created
                await store_idempotency(request_id, "create_device_settings_job", result)
                if isinstance(exc, Exception):
                    return result
                raise
            # The job may exist: answer a resend with this request_id by saying so
            # (for the cache's lifetime in this process) instead of sending it again.
            if job_may_exist:
                replay = as_tool_response(
                    {
                        "data": {"jobId": None, "unclear": True},
                        "metadata": {"note": _UNCLEAR_REPLAY_NOTE},
                    }
                )
                await store_idempotency(request_id, "create_device_settings_job", replay)
            else:
                await release_idempotency(request_id, "create_device_settings_job")
            raise
        await store_idempotency(request_id, "create_device_settings_job", result)
        return result

    @server.tool(
        name="cancel_device_settings_job",
        description=(
            "Cancel a device settings apply job. Devices it has not reached are not "
            "changed; devices it already changed keep the new value (a cancel does "
            "not undo them), and devices it had started may still change. A job that "
            "already finished is returned unchanged with metadata.cancelled false; "
            "metadata.cancelled true means the job is cancelled, by this call or an "
            "earlier one; null means the answer held no CANCELLED job, so read it."
        ),
        annotations={
            "readOnlyHint": False,
            "destructiveHint": True,
            "idempotentHint": True,
            "openWorldHint": True,
        },
    )
    async def cancel_device_settings_job(
        job_id: str,
        org_uuid: str | None = None,
        request_id: str | None = None,
    ) -> dict[str, Any]:
        cached = await check_idempotency(request_id, "cancel_device_settings_job")
        if cached is not None:
            return cached
        try:
            result = await call_tool_workflow(
                client,
                workflows.cancel_device_settings_job,
                {"org_uuid": org_uuid, "job_id": job_id},
                params_model=DeviceSettingsJobParams,
                org_uuid_field="org_uuid",
                dump_mode="json",
            )
        except BaseException:
            await release_idempotency(request_id, "cancel_device_settings_job")
            raise
        await store_idempotency(request_id, "cancel_device_settings_job", result)
        return result

    @server.tool(
        name="add_device_setting_value",
        description=(
            "Add a scan interval (interval_minutes: 240 to 1440, a multiple of 60) or "
            "a WSUS server (setting=windows-update-source, wsus_server_url) to the "
            "organization's list of values, without applying it to any device. Not "
            "needed before create_device_settings_job, which adds a new value "
            "itself. Values cannot be removed through the API. An existing value "
            "returns VALUE_EXISTS. " + _OWNERSHIP_NOTE
        ),
        annotations={
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": True,
        },
    )
    async def add_device_setting_value(
        setting: Literal["scan-interval", "windows-update-source"],
        interval_minutes: Minutes = None,
        wsus_server_url: str | None = None,
        org_uuid: str | None = None,
        request_id: str | None = None,
    ) -> dict[str, Any]:
        cached = await check_idempotency(request_id, "add_device_setting_value")
        if cached is not None:
            return cached
        params = {
            "org_uuid": org_uuid,
            "setting": setting,
            "interval_minutes": interval_minutes,
            "wsus_server_url": wsus_server_url,
        }
        try:
            result = await call_tool_workflow(
                client,
                workflows.add_device_setting_value,
                params,
                params_model=AddDeviceSettingValueParams,
                org_uuid_field="org_uuid",
                dump_mode="json",
            )
        except BaseException:
            await release_idempotency(request_id, "add_device_setting_value")
            raise
        await store_idempotency(request_id, "add_device_setting_value", result)
        return result
