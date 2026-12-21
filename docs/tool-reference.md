# Tool Reference

Complete reference for all 144 tools, 6 workflow prompts, MCP resources, parameters, and enterprise features exposed by the Automox MCP server.

## At a Glance

| Capability | Scope |
|---|---|
| **Tools** | **144** — 92 read, 52 write — across **20 domains** |
| **API coverage** | **100%** of the published Automox Console API and Webhooks API, and all of the Device Settings API ([coverage map](api-coverage.md)), with one deliberate exception: secret-exposing endpoints are never wrapped |
| **Interactive MCP Apps** | **5** inline UI surfaces — compliance triage, patch-approval review, policy blast-radius review, remediation apply, RBAC access certification |
| **MCP resources** | **14** — 9 reference datasets and schemas, plus the 5 App UIs |
| **Workflow prompts** | **6** guided multi-step admin workflows |
| **Safety** | MCP tool annotations on every tool; idempotency `request_id` on all 52 write tools; destructive operations tiered behind **5 opt-in env gates** |
| **Output ergonomics** | Markdown-table mode on 65 read tools; canonical pagination block; compound tools with token-budget caps and follow-up hints |
| **Enterprise** | OAuth 2.1/JWT or static-key endpoint auth, correlation IDs, DNS-rebinding protection, security response headers, token-budget estimation |

> **Tip:** You don't need to memorize this. Call `discover_capabilities` from your AI assistant to get a live summary of available tools organized by domain.

## Table of Contents

- [Device Management (11 tools)](#device-management-11-tools)
- [Advanced Device Search (18 tools)](#advanced-device-search-18-tools)
- [Policy Management (15 tools)](#policy-management-15-tools)
- [Policy History v2 (7 tools)](#policy-history-v2-7-tools)
- [Package Management (2 tools)](#package-management-2-tools)
- [Group Management (5 tools)](#group-management-5-tools)
- [Device Settings (5 tools)](#device-settings-5-tools)
- [Webhook Management (9 tools)](#webhook-management-9-tools)
- [Worklet Catalog (2 tools)](#worklet-catalog-2-tools)
- [Data Extracts (3 tools)](#data-extracts-3-tools)
- [Vulnerability Sync (9 tools)](#vulnerability-sync-9-tools)
- [Vulnerability Findings (5 tools)](#vulnerability-findings-5-tools)
- [Compound Workflows (3 tools)](#compound-workflows-3-tools)
- [Events (1 tool)](#events-1-tool)
- [Reports (2 tools)](#reports-2-tools)
- [Account Management (24 tools)](#account-management-24-tools)
- [Audit Trail (2 tools)](#audit-trail-2-tools)
- [Policy Windows (9 tools)](#policy-windows-9-tools)
- [Splashtop Remote Control (10 tools)](#splashtop-remote-control-10-tools)
- [Capability Discovery (1 tool)](#capability-discovery-1-tool)
- [Workflow Prompts (6 prompts)](#workflow-prompts-6-prompts)
- [MCP Resources](#mcp-resources)
- [Tool Safety Annotations](#tool-safety-annotations)
- [Pagination](#pagination)
- [Tool Parameters](#tool-parameters)
- [Enterprise Features](#enterprise-features)

---

## Device Management (11 tools)

- **`list_devices`** - Summarize device inventory and policy status across the organization. Returns each device's `uuid` (needed by policy windows tools). Includes unmanaged devices by default and supports `policy_status`/`managed` filters so you can zero in on, for example, non-compliant managed endpoints.
- **`device_detail`** - Return curated device context (recent policy status, assignments, queued commands, key facts). Per-policy status codes are translated (`up_to_date` / `pending` / `needs_remediation`) — in both the compliance rollup and the `policy_assignments.status_breakdown` — and a `compliance` rollup names the policies needing remediation, only those make a device non-compliant. `software_preview` entries carry real per-package signals (`installed`, `ignored`, `severity`, `agent_severity`, `cve_score`, `cves`, `requires_reboot`); `pending_commands` carry `command_type` and `scheduled_time` (the queued `exec_time`). `uptime_minutes` is sampled at the device's last full scan, so it can lag the current boot session. Pass `include_raw_details=true` only when you explicitly need a sanitized slice of the raw Automox payload.
- **`devices_needing_attention`** - Surface Automox devices flagged for immediate action. Each `failing_policies` entry carries the per-policy `severity`, failure `reason`, and `policy_create_time` from the needs-attention report.
- **`search_devices`** - Search Automox devices by hostname, IP, tag, status, or severity of missing patches. Supports multi-severity filtering (e.g., `["critical", "high"]`); the requested severities are echoed in `metadata.filters.severity` and scope the result set, but a returned device is not guaranteed to currently have an outstanding patch at that severity (live, ~41% of `critical` results report zero outstanding patches — already remediated or reassessed since the index built). Per-device `pending_patches` is the device's total outstanding-patch count, not the severity-filtered subset.
- **`device_health_metrics`** - Aggregate device health metrics for the organization. Compliance follows the platform rule (non-compliant only when a policy needs remediation; pending tracked separately as `devices_with_pending_policies`, full split under `compliance_breakdown`). Supply `limit` to sample fewer devices (default 500) and `max_stale_devices` to cap the stale-device list for token-friendly responses.
- **`get_device_inventory`** - Retrieve detailed device inventory data (hardware, network, security, services, system, users) via the Console API device-details endpoint. Optionally filter by category.
- **`get_device_inventory_categories`** - List available inventory categories for a device. Categories are dynamic per device.
- **`execute_device_command`** - Issue an immediate command to a device (scan, patch_all, patch_specific, reboot).
- **`batch_update_devices`** *(write)* - Apply bulk attribute actions to up to 500 devices at once (currently tag apply/remove, e.g. `{"attribute": "tags", "action": "apply", "value": ["env:prod"]}`).
- **`update_device`** *(write)* - Update a single device's mutable attributes (`custom_name`, `server_group_id`, `exception`, `tags`, `ip_addrs`); supply at least one. Fills the single-device gap that `batch_update_devices` (tags-only, bulk) does not cover — e.g. renaming a device or moving it to a server group.
- **`delete_device`** *(write, gated)* - Permanently delete a device record and its history via `DELETE /servers/{id}`. Irreversible and not reconstructable through the MCP (no create-device counterpart — agents self-register). **Registered only when `AUTOMOX_MCP_ALLOW_DELETE_DEVICE=true`** and write mode is enabled (see [API Coverage & Omissions](api-coverage.md), category B).

## Advanced Device Search (18 tools)

Uses the Server Groups API v2 for structured device queries, saved searches, and UUID-based lookups. Read-only tools are always registered; write tools (create/update/delete/assign) are gated by `read_only=False`.

- **`list_saved_searches`** - List saved device searches with names, queries, and metadata.
- **`advanced_device_search`** - Execute an advanced device search using structured query language. Enables complex queries like "find all Windows devices not seen in 30 days" using field-based filtering. Tag search uses scope `TAGS` (field `tag`). Use an org-scoped API key — global/account keys are unreliable on the search family and often return HTTP 403 (see `docs/api-coverage.md`).
- **`device_search_typeahead`** - Get typeahead suggestions for device search fields. Useful for discovering valid values when building queries.
- **`get_device_metadata_fields`** - Get available fields for device queries. Returns field names and types supported by the advanced search API.
- **`get_device_assignments`** - Get device-to-policy and device-to-group assignments.
- **`get_device_by_uuid`** - Get the near-raw device payload by UUID via the canonical `/servers` endpoint. Integer policy codes carry a `status_label` sibling, `uptime` is replaced by `uptime_minutes` (sampled at last full scan), and a `compliance` rollup names the policies needing remediation.
- **`get_saved_search`** - Retrieve a single saved search by ID with its name, description, query, and metadata.
- **`get_saved_search_results`** - Execute a saved search and return its current device result set (supports pagination).
- **`get_cached_search_results`** - Retrieve cached server-side results for a previously-executed device search, keyed by search execution ID.
- **`get_search_scopes`** - List available device-search scope options (org-independent metadata).
- **`get_searchable_fields`** - List searchable device fields grouped by scope, with per-field type metadata. Richer than `get_device_metadata_fields` (a flat field-name array) — use it to construct typed queries.
- **`list_searches_for_device`** - List the saved searches whose result set currently contains a given device (by UUID). Optional saved-search type filter.
- **`run_saved_search`** - Execute a saved search by UUID and return device results, with paging (`page`/`size`) and an optional `fields` projection. Lighter-weight than `get_saved_search_results`.
- **`create_saved_search`** *(write)* - Create a new saved device search from a name + structured query.
- **`update_saved_search`** *(write)* - Update an existing saved search (partial update: name, query, and/or description).
- **`delete_saved_search`** *(write)* - Permanently delete a saved device search by ID.
- **`assign_policies_to_saved_search`** *(write)* - Bulk-assign one or more policies to the result set of a saved search.
- **`refresh_saved_search_cache`** *(write)* - Force a re-cache of a saved search's results when they may be stale.

## Policy Management (15 tools)

- **`policy_health_overview`** - Summarize recent Automox policy activity. `status_breakdown` counts runs; the `no_success_or_failure` bucket means every device was pending/not_included/remediation_not_applicable (a benign no-op or in progress). Omit `org_uuid` to let the server resolve it from `AUTOMOX_ORG_ID` / `AUTOMOX_ORG_UUID`.
- **`policy_execution_timeline`** - Review recent executions for a policy. Each execution's `device_outcomes` are device counts per outcome (not run statuses); a run with no successes or failures but pending/not_included/remediation_not_applicable is a benign no-op or still in progress, not a failure.
- **`policy_run_results`** - Fetch per-device results (stdout, stderr, exit codes) for a specific execution token returned by `policy_execution_timeline`. `exit_code` is the raw process exit code (0 = success; negative on Windows = NTSTATUS as signed 32-bit ints, e.g. -1073741502 = 0xC0000142); `result_status` is the lowercase per-device outcome string.
- **`policy_catalog`** - List Automox policies with type and status summaries. `schedule_days` bitmasks carry a `schedule_days_decoded` sibling; `schedule_time` is a bare HH:MM string with no timezone marker. Supports `page` (0-indexed) and `limit` pagination — each user page maps 1:1 to the upstream `/policies` page so cursors are stable. Inspect `metadata.pagination.has_more`, read `metadata.notes`, and follow the optional `metadata.suggested_next_call` hint to continue paginating. Per-policy compliance stats are **opt-in** via `include_stats=true` (default off): the stats payload is large and was previously truncating the `policies` array. Use `policy_compliance_stats` for a focused breakdown.
- **`policy_detail`** - Retrieve configuration and recent history for a policy.
- **`policy_compliance_stats`** - Retrieve per-policy compliance statistics. `compliance_rate_percent` is computed over evaluated devices (compliant + noncompliant; null when none evaluated); pending devices do not count against compliance and are reported separately via `pending_devices`/`pending_rate_percent` over all targeted devices.
- **`apply_policy_changes`** - Preview or submit structured policy create/update operations. Automatically normalizes helper fields (`filter_name`, `filter_names`) and friendly schedule blocks into Automox's expected payloads, ensuring required fields (e.g., `schedule_days`, `schedule_time`) are present before submission.
- **`preview_policy_device_filters`** - Dry-run: preview which devices a policy's targeting would resolve to, before creating or updating the policy. Read-only — nothing is created or changed. `server_groups` is required when `device_filters` is provided (the upstream preview cannot evaluate a filter-only target): pass the groups the policy will be assigned to, and the `device_filters` clauses (`{field, op, value}`) are applied within that scope.
- **`list_devices_for_policies`** - List the devices currently targeted by one or more policies (by policy UUID) — blast-radius assessment before executing or changing a policy. Read-only.
- **`patch_approvals_summary`** - Summarize patch approvals awaiting decision. Each approval covers one software package (`title` from `software.display_name`, plus version/OS and CVE ids) for a specific policy; `manual_approval` is true = approved, false = rejected, null = awaiting decision. The upstream record carries no severity field — `severity_breakdown` buckets those as `unspecified`; judge urgency from the CVE ids.
- **`decide_patch_approval`** - Approve or reject an Automox patch approval request.
- **`execute_policy_now`** - Execute a policy immediately for remediation (all devices or specific device).
- **`upload_policy_file`** *(write, gated, local-only)* - Upload an installer file from the local filesystem to a Required Software policy (`POST /policies/{id}/files`, up to 10 GB). The path must resolve inside an `AUTOMOX_MCP_UPLOAD_ALLOWED_DIRS` directory; bytes stream straight to Automox and never pass through the model. **Registered only when `AUTOMOX_MCP_ALLOW_UPLOAD_POLICY_FILE=true`, a directory allowlist is set, write mode is on, and the transport is stdio (local).** See [API Coverage & Omissions](api-coverage.md).
- **`clone_policy`** - Clone an existing policy. By default an in-org copy with optional name and server-group overrides (all policy types). Pass `target_zone_ids` to clone a **patch** policy into one or more zones/orgs in a single server-side call (`POST /policies/{id}/clone`); mutually exclusive with name/server_groups.
- **`delete_policy`** - Permanently delete a policy by ID.

## Policy History v2 (7 tools)

Richer policy execution reporting via the `/policy-history` API with UUID-based queries, time-range filtering, and aggregate views.

- **`policy_runs_v2`** - List policy runs with time-range filtering, policy name/type filters, and result status filtering. Filters (`policy_name`, `policy_uuid`, `policy_type`, `start_time`, `end_time`, `result_status`) are applied **client-side** because the upstream policy-report-api silently ignores them; `policy_name` matches as a case-insensitive substring, and `result_status` is treated as "include runs where the named counter is non-zero" (success/failed/pending/not_included/remediation_not_applicable/blocked) — i.e. any-device-with-this-outcome: a run matches when at least one device had that outcome, not when every device did, so the same run can match multiple `result_status` values (live-verified). Each run's `device_outcomes` are device counts per outcome, not run statuses. When a filter is active, `metadata.filter_strategy="client_side"`, `metadata.filters_applied`, and `metadata.pagination` (with `total_count` / `has_more`) describe the local pagination state.
- **`policy_run_count`** - Get aggregate policy execution counts. Optionally filter by number of days to look back.
- **`policy_runs_by_policy`** - Get policy runs grouped by policy for cross-policy comparison.
- **`policy_history_detail`** - Get policy history details by UUID, including run history and status. Each run's `device_outcomes` are device counts per outcome, not run statuses.
- **`policy_runs_for_policy`** - Get execution runs for a specific policy by UUID with optional day range and sort order. Set `summary_only=true` to project each run to `{policy_uuid, run_time, execution_token, run_count}` and drop `banner_stats` — a token-efficient way to enumerate execution tokens for a policy with many runs.
- **`policy_run_detail_v2`** - Get detailed per-device results for a specific policy run. Supports device name filtering and pagination. `exit_code` is the raw process exit code (0 = success; negative values on Windows are NTSTATUS as signed 32-bit ints) and `result_status` the lowercase per-device outcome — a `metadata.field_notes` legend rides along.
- **`policy_execution_counts`** - List fleet-wide policy execution counts over a time window: one row per policy with its run count, in a single round-trip. Answers "which policies ran most last quarter?" without per-policy calls. Distinct from `policy_run_count` (single aggregate) and `policy_runs_for_policy` (per-run records for one policy).

## Package Management (2 tools)

- **`list_device_packages`** - List software packages on a specific device. Returns name, version, install state (`installed`), `severity`, `repo`, and `is_managed` (no patch-status field is returned).
- **`search_org_packages`** - Search packages across the organization. Filter by managed status or packages awaiting installation (`awaiting` is a request filter, not a response field). Returns name, version, `severity`, `is_managed`.

## Group Management (5 tools)

- **`list_server_groups`** - List all server groups with device counts, assigned policies, and group `uuid` (needed by policy windows tools). `refresh_interval` is the agent check-in/scan cadence in minutes (live-verified; spec range 240-1440).
- **`get_server_group`** - Get detailed information about a specific server group.
- **`create_server_group`** - Create a new server group with name, parent group, refresh interval, and optional policies and notes. The refresh interval is required unless the organization's devices own their settings; omit it there, and change it per device with `create_device_settings_job`.
- **`update_server_group`** - Update an existing server group. Fields left unset keep the group's current values (parent, refresh interval, color, notes, policies, OS auto update, WSUS) instead of being cleared. If a kept color or notes value fails the update rules (`#RRGGBB`, notes at most 500 characters, less than create allows), the error names the field, the stored notes length, and what to pass instead (an empty string clears either). Pass `ui_color` `""` to clear the color. WSUS is kept unless it is on with a blank stored server, or the stored server is longer than the 100 characters an update accepts; then it is reset (or the server dropped), with a warning in the result. In an organization whose devices own their settings, omit `refresh_interval`; the API rejects a save that changes it (`DEVICE_OWNED_SETTINGS`); change it per device with `create_device_settings_job`.
- **`delete_server_group`** - Delete a server group permanently.

## Device Settings (5 tools)

In an organization whose devices own their settings, the scan interval, OS auto update and Windows update source are set per device, not on server groups (server groups there read `refresh_interval` as null, and a group save that changes these settings is refused with `DEVICE_OWNED_SETTINGS`). These tools change them through apply jobs and read the jobs' progress. Devices are named by the `uuid` that `list_devices` returns. In an organization whose settings are managed on server groups, the job create and the value add return `ORG_NOT_DEVICE_OWNED`, while reading and cancelling jobs work in every organization; set the scan interval there with `update_server_group`. Errors with a known `code` say whether retrying can help.

- **`list_device_settings_jobs`** - List the apply jobs still in progress (pending, running, or cancelled and still finishing), newest first, including jobs created in the console. Finished jobs are not listed; read them by id. `limit` is 1 to 15 (default 10). Page with `metadata.pagination.next_cursor` until `has_more` is false; a page cut to fit the response size is read again with the same cursor and a smaller `limit`.
- **`get_device_settings_job`** - Read one job: status, and per half (`add`, `remove`) the value, the device count and the outcome counts (`applied`, `superseded`, `notInOrg`, `gone`, `notApplicable`, `failed`).
- **`create_device_settings_job`** - Set one setting on devices: `scan-interval` (`interval_minutes`), `os-auto-update` (`ENABLED`, `DISABLED` or `KEEP`) or `windows-update-source` (`KEEP`, `WINDOWS_UPDATE`, or `WSUS` with `wsus_server_url`). Devices in `add_device_uuids` take the value; devices in `remove_device_uuids` that hold it go back to the organization's default. Send either list or both, each 1 to 500 device UUIDs, with no device in both. A job with only `remove_device_uuids` must name a value the organization already has. With `add_device_uuids`, a scan interval or WSUS server the organization does not have yet is added to its values, and values cannot be removed through the API. The newest job for a setting wins on every device it shares with an earlier one. A job does not keep the devices' earlier values; undo it with another job (the earlier value in `add_device_uuids`, or this value in `remove_device_uuids` to go back to the default). A create that fails with no clear result (no response, any 5xx or 3xx even with an error code, a 408 or 499 timeout, a reply that cannot be read or has no `jobId`, or a cancelled call) may still have created its job: look for it in the job list (which shows only jobs still in progress), then send it with a new `request_id`, leaving out devices a later job for the same setting has changed since; a resend with the same `request_id` within the idempotency window is answered with `unclear: true` and not sent.
- **`cancel_device_settings_job`** - Cancel a job. Devices already changed keep the new value, and devices it had started may still change. A job that already finished is returned unchanged with `metadata.cancelled` false. `metadata.cancelled` true means the job is cancelled, by this call or an earlier one. `metadata.cancelled` null means the answer held no `CANCELLED` job; read the job to see where it stands.
- **`add_device_setting_value`** - Add a scan interval (240 to 1440 minutes, a multiple of 60) or a WSUS server to the organization's list of values without applying it. Values cannot be removed through the API.

## Webhook Management (9 tools)

- **`list_webhook_event_types`** - List all available webhook event types with descriptions. Use this to discover which events can trigger webhook deliveries.
- **`list_webhooks`** - List all webhook subscriptions for the organization. Supports cursor-based pagination.
- **`get_webhook`** - Retrieve details for a specific webhook subscription.
- **`list_webhook_deliveries`** - List recent delivery attempts (status, latency, error) for a webhook -- delivery troubleshooting. Newest-first, cursor-paginated; optional `start_date`/`end_date` filters.
- **`create_webhook`** - Create a new webhook subscription. The response includes a signing secret that is **only shown once** -- save it immediately. Max 5 webhooks per organization; URL must be HTTPS.
- **`update_webhook`** - Update an existing webhook (partial update). Can change name, URL, enabled status, or event types.
- **`delete_webhook`** - Delete a webhook subscription permanently.
- **`test_webhook`** - Send a test delivery to a webhook endpoint. Returns success status, HTTP status code, and response time.
- **`rotate_webhook_secret`** - Rotate the signing secret for a webhook. The old secret is immediately invalidated. Save the new secret -- it is only shown once.

## Worklet Catalog (2 tools)

- **`search_worklet_catalog`** - Search the Automox community worklet catalog. Returns worklet names, descriptions, categories, OS compatibility, and trust/availability signals (`verified`, `access` tier, `license_required`, `language`, `version`). Catalog items have no status field.
- **`get_worklet_detail`** - Get detailed information for a specific community worklet, including evaluation code, remediation code, requirements, and the same trust/availability signals as the catalog search.

## Data Extracts (3 tools)

- **`list_data_extracts`** - List data extract jobs for the organization. Returns each job's id, type, status, the `is_completed` readiness boolean, and whether a download link is available (`has_download_url`).
- **`get_data_extract`** - Get details for a data extract job. Returns status (spec enum `queued|running|complete|failed|canceled|expired`) and `is_completed` (the readiness signal), plus `download_expires_at` and `has_download_url` (true means the CSV is currently downloadable; the presigned URL itself is not returned).
- **`create_data_extract`** - Request a new data extract for bulk reporting. Returns the extract ID and initial status.

## Vulnerability Sync (9 tools)

Manage vulnerability remediation workflows via the Vuln Sync API. Supports CSV-based import from vulnerability scanners (Qualys, Tenable, etc.).

- **`list_remediation_action_sets`** - List vulnerability remediation action sets for the organization.
- **`get_action_set_detail`** - Get details for a specific vulnerability remediation action set. The `status` lifecycle string is observed live as active/ready/building (spec defines no enum; terminal value unconfirmed) — see metadata.field_notes.
- **`get_action_set_issues`** - Get vulnerability issues (CVEs) associated with an action set.
- **`get_action_set_solutions`** - Get solutions for an action set. Shows recommended patches or configurations. Per-vulnerability `severity` and per-device `status` are coded strings with no API-enumerated value set (severity scale/ceiling spec-derived and unverified live; device status observed live as `not-started`) — see metadata.field_notes.
- **`get_upload_formats`** - Get supported CSV upload formats for vulnerability remediation action sets.
- **`upload_action_set`** *(write)* - Upload a CSV-based vulnerability remediation action set. Pass the CSV as text in `csv_content`; `source` picks the format (`generic`/`qualys`/`tenable`/`crowd-strike`/`rapid7`) and `filename` becomes the action set's display name. Sent as real `multipart/form-data`; returns the created action set (`status` usually `building` — processing is async). Call `get_upload_formats` first for the required columns.
- **`delete_action_set`** *(write)* - Delete a single remediation action set by ID. Console metadata, reconstructable via re-upload.
- **`delete_action_sets_bulk`** *(write)* - Delete multiple action sets by ID (up to 100) in one atomic call. Console metadata, reconstructable via re-upload.
- **`apply_remediation_actions`** *(write, gated)* - Execute remediations now (`patch-now` / `patch-with-worklet`) on explicit devices for an action set. Immediately changes endpoint state (async, returns 202). **Registered only when `AUTOMOX_MCP_ALLOW_APPLY_REMEDIATION_ACTIONS=true`** and write mode is enabled.

## Vulnerability Findings (6 tools)

Read what a Tenable (or Rapid7) vuln-sync connection imported, and patch the patchable findings, through the Vulnerability Sync API.

- **`list_vuln_sync_configs`** - List the organization's vuln-sync configs: `id`, `vendor`, `name` and `status` (`active` or `disabled`). An organization with no vendor connected returns an empty list.
- **`get_vulnerability_view_summary`** - Row counts (one row per solution) for the four default views of the config's latest sync, in order: `patchable`, `awaitingRescan`, `outsideCoverage`, `unmatched` (the `view` values `awaiting_rescan` and `outside_coverage` in `list_vulnerability_view`), plus `sync_finished_at`. The counts are the console's view badge numbers: rolled-up rows, and one row can be in several views, so they do not sum to the findings. `config_id` is optional when the organization has one config. Before the first sync, `view_counts` is null and `message` says so.
- **`list_vulnerability_view`** - One page of a default view's rows, one row per solution, in the API's lean shape without `devices`: `deviceCount` counts the devices that have the finding, and `get_vulnerability_solution` lists them. A row can hold thousands of devices, more than any response budget. `plugins` and `coveringPolicies` are at most 3 each, as `id` and `name`, with `pluginCount` and `coveringPolicyCount` as the totals. For `patchable`, a solution is an Automox patch or update; for the other three views, one vendor plugin. `view="patchable"` holds the findings Automox can patch. `awaiting_rescan` (fixed on the device, waiting for the next vulnerability scan), `outside_coverage` (no Automox patch path) and `unmatched` (anything else) hold the ones it cannot patch now; their rows add `reasons`, why the row's devices are not patchable: `reason` (slug; null only when the device's `unsupportedReason` label has no customer reason, today only "Plugin targets another OS"), `label`, `category`, `categoryLabel` and `deviceCount`, most devices first. A device whose reason the API does not state is in no entry, so the counts can sum to less than the row's `deviceCount`. These rows have no `plugins`: each is one plugin, linked by `ref`. `awaiting_rescan` rows can carry `policyCoverage` and `coveringPolicies`, with `policyCoverageScope: "awaiting_rescan"` (absent when coverage is unknown). There, `Covered` means a policy keeps the installed package patched, not that Automox will deploy anything. The other two views have neither field. `isKev` is absent when the KEV status is unknown, never read it as false. `otherReasons`, present only when a device has any, counts the further reasons that also hold (`supersededReasons`) in the same form; the `category` filter matches those too. Filters: `severity`, `os_family`, `is_kev`, `search` (several terms match any), and `category` for `view="unmatched"` only (`automox_working_on_it`, `needs_setup_or_cleanup`, `tenable_data_gap`, `under_investigation`). `is_kev=false` means confirmed not KEV: rows whose KEV status is unknown (an older snapshot, or a failed KEV lookup) match neither `true` nor `false`. `limit` defaults to 10 (about 160 to 230 tokens a row on real data, so 10 fit the default token budget), max 20: the budget halves a cut page once, so a cut page of 20 fits. Returns `data.solutions` and `metadata.total` (rows across all pages). `metadata.total` can be lower than `get_vulnerability_view_summary`'s count for the view: the list drops a row once every device on it was deleted after the sync, and the summary's counts are fixed at sync time. Before the first sync the list is empty with `total` 0, the same as a config with nothing in the view; `get_vulnerability_view_summary` tells the two apart. A page can hold fewer rows than `limit` and still have more: keep paging while `metadata.pagination.next_cursor` is set, with the same view and filters. If `metadata.total` changes between pages, a row left the view (every device on it was deleted) and the rows after it moved up one: restart without cursor. If the response budget cuts rows (`metadata.truncated`), `next_cursor` is withheld: call again with the same cursor (none on the first page) and a smaller limit. If a newer sync finishes mid-paging, the call fails with a message to restart from the first page. If `solutions/vocabulary` cannot be read, the page is still served: each reason's `label` is its slug, `category` is absent, and `metadata.labels` says so.
- **`get_vulnerability_solution`** - One solution of a default view and one page of the devices it affects. Pass a `list_vulnerability_view` row's `solutionKey` as `solution_key`, with the same `view`. `config_id` is optional when the organization has one config. Returns `data.solution`: the row's fields, with `cveIds`, `plugins` and `coveringPolicies` at most 10 each (`cveCount`, `pluginCount` and `coveringPolicyCount` are the totals; plugins and policies as `id` and `name`). Returns `data.devices`: `deviceUuid`, `customName`, `hostname`, `osFamily`, `serverGroup`, `patchStatus`, `fixedAt`, `daysExposed`, `covered`, `lastExecution` (patchable only), and for the three unmatched views `detectionConfidence`, `potentialReasons` and the reason fields `customerReason`, `unsupportedReason`, `supersededReasons`, `upgradeOptions`, `versionLineEnded` and `versionCeiling`. `device_limit` (default 15, max 50) devices per page, in a fixed order: by `deviceUuid`, with the requested view's devices first on the unmatched views. 15 devices with execution history fit the default token budget. `metadata.pagination.total_elements` counts all the devices. Keep paging while `metadata.pagination.next_cursor` is set, passing it as `device_cursor` with the same `view` and `solution_key`. The cursor holds a hash of the ordered device list: if the devices changed since the first page (a sync finished), the call fails with a message to restart without `device_cursor`, so no device is skipped or repeated; drop the dispatch items collected so far. If the response budget cuts devices (`metadata.truncated`), `next_cursor` and `dispatch` are withheld: call again with the same `device_cursor` (none on the first page) and a smaller `device_limit`. For `awaiting_rescan`, `outside_coverage` and `unmatched`, the devices cover all of the solution's unmatched devices, also ones in another of those views or in no view, so the total and `deviceCount` can be higher than the list row's. Devices that the reason fields place in the requested view come first: a `customerReason` places a device in its vocabulary view; an `unsupportedReason` places it in `outside_coverage`, unless it is "OS build no longer serviced", which is in no finding view. If `solutions/vocabulary` cannot be read, devices are ordered by `deviceUuid` only and `metadata.device_order` says so. On those views, `covered`, `policyCoverage` and `coveringPolicies` come from the solution's awaiting-rescan devices and mean a policy keeps the installed package patched, not that Automox will deploy anything; `covered` is absent, not false, on other unmatched devices. `isKev` is absent when the KEV status is unknown. `view="patchable"` adds `data.dispatch`: `solutionId` and the `deviceIds` of the page's devices, one `items` entry for `remediate_vulnerabilities`, which sends it to bulk-dispatch (`POST .../patches/bulk-dispatch`). To dispatch every device, page through them and pass one item per page. The other three views have no `dispatch`: their `solutionKey` is the vendor plugin ID, which bulk-dispatch refuses. A reply without `solutionKey`, with a device without `deviceUuid`, or with a reason field of the wrong type, is an unexpected-shape error, so `dispatch` never holds a null ID. An unknown `solution_key` returns a not-found error.
- **`remediate_vulnerabilities`** *(write, gated)* - Patch vulnerability findings on devices now through bulk-dispatch (`POST .../patches/bulk-dispatch`). `items` takes the `dispatch` objects of `get_vulnerability_solution` (`view="patchable"`): `[{solutionId, deviceIds}]`, one item per page of devices; the same `solutionId` can repeat across items. Solutions in the other three views cannot be dispatched. The tool checks the API's limits before the call: 1 to 100 items, 1 to 500 device IDs per item, 1,000 device IDs per call. `reboot` restarts each device after a successful install; `override_exclusion_windows` asks to patch inside exclusion windows (the API ignores it for service tokens). Both default to `false`. `config_id` is optional when the organization has one config. Returns `config_id`, `outcome: "accepted"`, `batch_id`, `batch_started_at`, `total_devices` (0 means nothing was sent and `batch_id` names no stored batch), `status_counts` (only the statuses present: `dispatched`: sent; `queued`: accepted, sent next; `skipped`: not sent) and `skipped`: the not-sent (solution, device) pairs by `reason`, each a list of `{solutionId, deviceIds, detail?}` items (`device_busy` items can be sent again later). `outcome: "unknown"` means the request failed after it was sent (a timeout, a network failure, a 5xx or an unreadable reply): some patches may be running, so check the devices' `lastExecution` with `get_vulnerability_solution` before you send any of them again. With a `request_id`, a retry within 300 seconds returns this result again; while the first call is still running, a retry gets `outcome: "in_progress"` and sends nothing (retry later with the same `request_id`, never a new one). An unknown `solutionId` fails the whole call before anything is sent. Patching runs after the call returns: when `total_devices` is above 0, `get_remediation_batch_status` reports the batch's progress. **Registered only when `AUTOMOX_MCP_ALLOW_REMEDIATE_VULNERABILITIES=true`** and write mode is enabled (see [API Coverage & Omissions](api-coverage.md), category A).
- **`get_remediation_batch_status`** - The progress of a patch batch that `remediate_vulnerabilities` started (`GET .../patch-batches/{batch_id}`). Pass its `batch_id`, and its `config_id` unless the organization has one config. Each call reads every device's run upstream, so poll at most once a minute. Returns `aggregate_status` (`IN_PROGRESS` until every device reports, then `COMPLETED`, `PARTIAL_SUCCESS`, `FAILED` or `EXPIRED`), `device_counts` (`total`, `done`, `success`, `failure`, `expired`, `blocked`; `blocked` means the install succeeded but an exclusion window refused the reboot), `run_states` (the devices' runs counted by `vulnState`: `INSTALL.QUEUED` waiting to be sent, which only the asynchronous dispatch path writes; `INSTALL.PENDING` waiting to be sent again; `INSTALL.IN_PROGRESS` installing; `RESTART.PENDING` or `RESTART.IN_PROGRESS` rebooting; or by `status` for a run without a `vulnState`), `failed_devices` (`total`: the runs that ended `VENDOR_FAILED`, `TIMED_OUT` or `ERRORED`, and `devices`: up to 25 of them with `deviceUuid`, `status`, `vulnState` and `lastError`, cut to 200 characters; a mapping, so the token budget never cuts it), and `batch_started_at`, `hard_expires_at` and `remaining_ttl_seconds` (an estimate: each run is timed from its own start, and a run with a reboot gets 30 minutes more, so a run can time out later). A `failed_devices` entry whose `vulnState` starts with `RESTART.` installed the patch; only the reboot did not happen. `ERRORED` runs are in `failed_devices` but in no `device_counts` field. Every run is on the batch before bulk-dispatch answers, so `run_states` summing to less than `total` is permanent: usually a device whose synchronous dispatch failed (skipped as `kafka_publish_failed` or `no_patch_resolved`), which gets no run. The API never counts such a device, or an `ERRORED` run, as done, so the batch stays `IN_PROGRESS`; once no run is still active, `message` says so and that polling again will not change it. An unknown `batch_id`, or one from another config, returns a not-found error; so does the `batch_id` of a dispatch with `total_devices: 0`, which stores no batch. Registered in read-only mode too.

## Compound Workflows (3 tools)

- **`get_patch_tuesday_readiness`** - Combined view of pre-patch report, pending approvals, and patch policy schedules. Answers "Are we ready for Patch Tuesday?" in a single call. Includes per-device severity classification computed from CVE data (vocabulary: critical/high/medium/low/none/no_known_cves/unknown — the projection emits the string `unknown` for absent/undetermined severity, never JSON null); policy `schedule_days` bitmasks carry a `schedule_days_decoded` sibling. Each inner list is capped at `detail_limit` (default 10); see the **Compound tools** section under [Pagination](#pagination) for the `metadata.section_summaries` shape and how to fetch the full data via the linked detail tools.
- **`get_compliance_snapshot`** - Combined view of non-compliant devices, fleet health metrics, and policy statistics. Answers "What is our compliance posture?" in a single call. Includes compliance rate, device health breakdown, and stale device detection. Inner lists capped at `detail_limit` (default 10) per the compound-tool contract.
- **`get_device_full_profile`** - Complete device profile combining device detail, inventory summary, packages, and policy assignments in a single call. Inventory is summarized server-side with key values per category (its raw payload is dict-shaped, not a flat list). The `packages.packages` list is capped at `detail_limit` (default falls back to legacy `max_packages=25`); `metadata.section_summaries.packages.packages` surfaces the truncation and points at `list_device_packages` for full data.

## Events (1 tool)

- **`list_events`** - List organization events with optional filters by policy, device, user, event name, or date range. For policy/patch events, `data.status` is the raw process exit code (string or int; '0' = success, negative = Windows NTSTATUS).

## Reports (2 tools)

- **`prepatch_report`** - Retrieve the pre-patch readiness report showing devices with pending patches before the next scheduled patch window. Per-device `highest_severity` distinguishes `no_known_cves` (no associated CVE — benign) from `unknown` (severity undetermined); `compliant` follows the platform rule (pending work alone does not count against compliance).
- **`noncompliant_report`** - Retrieve the non-compliant devices report showing devices that need attention due to policy failures or missing patches. Each failing policy now carries `reason_for_fail` (upstream failure text, truncated when long), `severity`, and `type`.

## Account Management (24 tools)

- **`invite_user_to_account`** *(write)* - Invite a user to the Automox account with optional zone assignments.
- **`remove_user_from_account`** *(write)* - Remove a user from the Automox account by UUID.
- **`list_org_api_keys`** - List API keys for the organization. Returns key metadata (name, enabled, expiry) only — secrets are never exposed.
- **`list_organizations`** - List organizations visible to the API key, with device count, device limit, parent org, and trial end time. Useful for MSP/multi-org navigation, capacity posture, and trial warnings. A `tier` slug may be present per spec but has no defined feature ordering and is absent on some tenants — do not infer a paid-plan or capability ranking from it.
- **`list_users`** - List users in the organization with name, email, and RBAC roles (lean projection). Secrets such as `intercom_hmac` are never surfaced.
- **`get_user`** - Get a single user by numeric ID, including org/server-group membership and RBAC roles. Secrets are never surfaced.
- **`get_account`** - Get account detail (id, name, type, timestamps).
- **`list_account_rbac_roles`** - List the RBAC roles available in the account.
- **`get_account_user`** - Get an account-scoped user record by UUID: status, account RBAC role, verification, and 2FA type. `two_factor_authentication` carries the literal string `"disabled"` when 2FA is OFF (do not read it as a configured type); a null/absent value is ambiguous (may mean disabled or not-reported); see `metadata.field_notes`.
- **`list_zones_for_user`** - List the zones (organizations) a given user belongs to.
- **`list_zones`** - List the zones (organizations) in the account (paginated).
- **`get_zone`** - Get a single zone by UUID. The zone `access_key` is never surfaced.
- **`list_zone_users`** - List the users assigned to a given zone (by zone UUID).
- **`list_user_api_keys`** - List a user's API keys by user ID. Returns key metadata (name, enabled, expiry) only — secrets are never exposed.
- **`get_user_api_key`** - Get one user API key by user ID and key ID (metadata only).
- **`create_zone`** *(write)* - Create a new zone (organization) in the account. The zone `access_key` is never surfaced.
- **`update_user`** *(write)* - Update a user's profile fields (firstname, lastname, email, tfa_type) by user ID. **Passwords cannot be set through this tool** (account-takeover guard).
- **`create_user_api_key`** *(write)* - Create an API key for a user. Returns metadata only — the key secret is never surfaced and cannot be retrieved via MCP.
- **`update_user_api_key`** *(write)* - Enable or disable a user API key by user ID and key ID.
- **`delete_user_api_key`** *(write)* - Permanently delete a user API key by user ID and key ID.
- **`list_global_api_keys`** - List global (account-scoped) API keys. Returns key metadata (name, enabled, expiry) only — secrets are never exposed.
- **`create_global_api_key`** *(write)* - Create a global (account-scoped) API key. Returns metadata only — the key secret is never surfaced and cannot be retrieved via MCP.
- **`update_global_api_key`** *(write)* - Enable or disable a global API key by ID.
- **`delete_global_api_key`** *(write)* - Permanently delete a global API key by ID.

## Audit Trail (2 tools)

- **`audit_trail_user_activity`** - Retrieve Automox audit trail events performed by a specific user on a given date, with optional pagination cursor support. Set `include_raw_events=true` to include sanitized event payloads when deeper investigation is required. Pass either the full email address or provide `actor_name`/partial email hints and the tool will resolve the matching Automox user automatically.
- **`audit_events_ocsf`** - Query OCSF-formatted audit events from the Audit Service v2. Filter by date (required) and event type name. The `category_name` filter is applied client-side against the event `type_name` prefix because the upstream events carry no `category_name` field, only an integer `category_uid` that maps 1:N across categories (authentication/entity_management/web_resource_activity are live-verified prefixes; account_change/user_access are spec-derived, unverified live). An unmappable category token leaves results unfiltered and sets `metadata.applied_filters.category_name_matched=false`, and `metadata.events_before_filter` reports the unfiltered count so an empty result is never mistaken for "no activity". `category_uid`/`type_uid`/`class_uid`/`activity_id` are raw OCSF taxonomy integers with no decode table upstream — prefer `type_name`/`activity`. Uses cursor-based pagination for large result sets. Event `time` is converted to an ISO 8601 UTC string (the upstream sends epoch seconds), and `severity`/`status` labels are filled from the OCSF integer enums when the upstream omits the strings.

## Policy Windows (9 tools)

Manage maintenance/exclusion windows that prevent policy execution during scheduled periods. Uses the Policy Windows API with org UUID-based endpoints and validator-constrained RRULE scheduling (`FREQ=DAILY;UNTIL=…` for once; `FREQ=YEARLY`+`BYMONTH`+`BYDAY` for recurring — not generic RFC 5545).

- **`search_policy_windows`** - Search and list maintenance/exclusion windows with optional filtering by group UUIDs, status (`active`/`inactive`), and recurrence type (`recurring`/`once`). The recurrences filter is case-insensitive — tokens are coerced to the spec's UPPERCASE enum (`ONCE`/`RECURRING`) before sending. Supports pagination via `page`/`size`.
- **`get_policy_window`** - Retrieve details for a specific maintenance window by UUID, including RRULE schedule, duration, assigned groups, and status.
- **`check_group_exclusion_status`** - Check whether one or more server groups are currently within an active exclusion window. Returns a per-group boolean — useful before triggering manual policy runs.
- **`check_window_active`** - Check whether a specific maintenance window is currently active. A window is active when its status is "active", it has at least one group, and the current time falls within an exclusion period.
- **`get_group_scheduled_windows`** - Get upcoming scheduled maintenance periods for a server group with derived occurrence start/end times and window types (the window stores `dtstart`+`duration_minutes`+`rrule`, not start/end). Optionally provide a future date limit (`YYYY-MM-DDTHH:mm:ss`; trailing `Z` is accepted and stripped automatically).
- **`get_device_scheduled_windows`** - Get upcoming scheduled maintenance periods for a specific device with derived occurrence start/end times and window types (the window stores `dtstart`+`duration_minutes`+`rrule`, not start/end). Optionally provide a future date limit (`YYYY-MM-DDTHH:mm:ss`; trailing `Z` is accepted and stripped automatically).
- **`create_policy_window`** - Create a new maintenance/exclusion window. The `rrule` is validator-constrained, not generic RFC 5545: one-time windows use `FREQ=DAILY;UNTIL=YYYYMMDDTHHMMSSZ`; recurring windows use `FREQ=YEARLY;BYMONTH=<1-12>;BYDAY=<+N weekday>` only (`FREQ=WEEKLY` is rejected with a 400) — see the tool description for the exact grammar. All fields required.
- **`update_policy_window`** - Update an existing maintenance window. Only `dtstart` is required; all other fields are optional for partial updates.
- **`delete_policy_window`** - Delete a maintenance/exclusion window permanently.

## Splashtop Remote Control (10 tools)

Wraps the ten `/remotecontrol-st/...` endpoints Automox shipped on 2026-01-14 (Splashtop partnership GA). Read-only tools (`splashtop_device_status`, `splashtop_session_status`, `splashtop_get_attended_access`) are always registered; write tools are gated by `read_only=False` and carry `destructiveHint: true`. The fleet-scale `splashtop_bulk_install_uninstall` is additionally gated behind `AUTOMOX_MCP_ALLOW_SPLASHTOP_BULK_INSTALL_UNINSTALL` (see [API Coverage & Omissions](api-coverage.md)).

Tenants without an active Remote Control subscription (Core bundled with Automate Enterprise, or Resolve as a paid add-on) will receive 4XX errors from the upstream — tools surface these as standard `AutomoxApiError`. Module loads only when `splashtop` is included in `AUTOMOX_MCP_MODULES` (or no module filter is set).

- **`splashtop_device_status`** - Installation and registration status for a device (install_time, installation_status, registration_status, install error if any). Per spec (not live-verified) the two booleans are independent: a device can be installed but not yet registered.
- **`splashtop_session_status`** - Active session count, max sessions, and whether a new session can be started. `can_start_new_session` reflects capacity only (true when current < max); attended-access consent is a separate precondition.
- **`splashtop_get_attended_access`** - Returns whether end-user consent is required before remote sessions can start.
- **`splashtop_install`** *(write)* - Install the Splashtop RMM client on a device (asynchronous). `request_permission` controls install-time consent (`not_needed` or `ask_reject_on_timeout`), distinct from per-session attended access.
- **`splashtop_bulk_install_uninstall`** *(write, gated)* - Bulk install or uninstall across a server group. Returns 200 when queued, not when complete. Fleet-scale, so **registered only when `AUTOMOX_MCP_ALLOW_SPLASHTOP_BULK_INSTALL_UNINSTALL=true`** and write mode is enabled.
- **`splashtop_initiate_connection`** *(write)* - Generate a `splashtop-sos://...` deeplink for an operator. The API does NOT start the session — the operator opens the URL in their local Splashtop RMM App, and end-user consent still applies when attended access is enabled.
- **`splashtop_force_disconnect`** *(write)* - Force-disconnect all active Splashtop sessions on a device. Interrupts any in-progress operator work.
- **`splashtop_set_attended_access`** *(write)* - Enable or disable the end-user-consent requirement for a device. Setting to `false` allows unattended sessions — review your organization's policy.
- **`splashtop_set_bulk_attended_access`** *(write)* - Bulk-set the attended-access requirement across many devices in one call.
- **`splashtop_uninstall`** *(write)* - Uninstall the Splashtop RMM client and delete the device's registration + attended-access setting. Permanent.

## Capability Discovery (1 tool)

- **`discover_capabilities`** - Canonical inventory of the server's tools, organized by domain (devices, device_search, policies, policy_history, patches, groups, device_settings, events, reports, audit, webhooks, worklets, data_extracts, vuln_sync, vulnerability_findings, account, compound, policy_windows, splashtop). Always loaded regardless of `AUTOMOX_MCP_MODULES`. Output is annotated with live per-session availability introspected from the registry at call time: each tool entry carries `available` (false when hidden by an opt-in env gate, read-only mode, or module filtering), gated tools always name their `gated_by` env var, cross-listed entries are flagged `cross_listed`, and `compound` is marked `alias_domain`. The no-arg call returns self-check totals (`unique_tool_count`, `registered_tool_count`, per-domain counts, any `unavailable_tools`); pass `list_all_tools=true` for a flat deduplicated tool list. The directory excludes `discover_capabilities` itself.

## Workflow Prompts (6 prompts)

Pre-built guided templates for common admin workflows. These MCP prompts provide step-by-step instructions that structure multi-step operations and reduce hallucination risk.

- **`investigate_noncompliant_device`** - Guided workflow to investigate why a device is non-compliant and remediate it. Walks through device detail, inventory, packages, policy status, execution history, root cause analysis, and remediation.
- **`prepare_patch_tuesday`** - Guided workflow to assess readiness and prepare for Patch Tuesday. Covers readiness checks, pending approvals, policy schedules, at-risk devices, and approval actions.
- **`audit_policy_execution`** - Guided workflow to audit a policy's execution history and identify issues. Includes timeline review, failure analysis, compliance stats, and trend reporting.
- **`onboard_device_group`** - Guided workflow to create and configure a new device group with policies. Covers group creation, policy assignment, worklet discovery, and verification.
- **`triage_failed_policy_run`** - Guided workflow to triage and remediate a failed policy execution. Categorizes failures, investigates top issues, and recommends remediation steps.
- **`review_security_posture`** - Guided workflow to review the organization's fleet security posture. Covers compliance, patches, vulnerabilities, policy health, and recommended actions.

---

## MCP Resources

The server exposes 14 MCP resources that provide reference data and schemas:

| Resource URI | Description |
|---|---|
| `resource://policies/quick-start` | Copy-paste policy creation templates (recommended starting point) |
| `resource://policies/schema` | Full policy schema for create/update operations |
| `resource://policies/schedule-syntax` | Schedule bitmask syntax reference |
| `resource://servergroups/list` | Live server group ID-to-name mapping |
| `resource://webhooks/event-types` | All 39 webhook event types with categories, descriptions, and delivery limits |
| `resource://filters/syntax` | Device filtering reference (search_devices params, policy device_filters, list_devices filters) |
| `resource://patches/categories` | Severity levels, patch_rule options, package fields, and filter pattern syntax |
| `resource://platform/supported-os` | Supported OS matrix (Windows, Mac, Linux) with versions, architectures, shell types, and Linux distros |
| `resource://api/rate-limits` | MCP server rate limiter config, Automox API throttling guidance, and efficiency tips |
| `ui://automox/triage.html` | MCP App UI (`text/html;profile=mcp-app`) — read-only compliance triage surface rendered inline by Apps-capable hosts for `get_compliance_snapshot` |
| `ui://automox/patch-approval.html` | MCP App UI (`text/html;profile=mcp-app`) — patch-approval **review** surface for `patch_approvals_summary`; the operator approves/rejects inline, which drives the existing `decide_patch_approval` write tool |
| `ui://automox/policy-blast-radius.html` | MCP App UI (`text/html;profile=mcp-app`) — policy-change **blast-radius review** surface for `apply_policy_changes` (preview mode); shows each change's affected-device scope (optionally resolving the device set) before re-invoking the tool to apply |
| `ui://automox/remediation-apply.html` | MCP App UI (`text/html;profile=mcp-app`) — remediation-apply **review** surface for `get_action_set_solutions`; presents each solution's vulnerabilities and target devices, then drives the **gated** `apply_remediation_actions` (patch-now) |
| `ui://automox/access-certification.html` | MCP App UI (`text/html;profile=mcp-app`) — read-first RBAC **access-certification** surface for `list_users`; review users, roles, and 2FA status and certify/flag access inline (certification writes nothing) |

### MCP Apps

Tools may attach an interactive MCP App (the `io.modelcontextprotocol/ui` extension): a `ui://` HTML resource that Apps-capable hosts render inline, feeding it the tool's structured output. Non-Apps hosts ignore the App link and receive the structured payload unchanged (graceful degradation). All App UIs are fully self-contained (inline JS/CSS, no external/CDN imports), so they run under the host's default deny-all CSP with no additional domains.

- **Read-only** Apps surface data for review: the **compliance triage** surface on `get_compliance_snapshot` (`ui://automox/triage.html`), and the **access-certification (RBAC)** surface on `list_users` (`ui://automox/access-certification.html`) — review users/roles/2FA and certify or flag access in-session (certification writes nothing; acting on a finding is read-first by **deliberate scope choice**, not an API limit — API-key revocation is a wireable fast-follow ([#192](https://github.com/AutomoxCommunity/automox-mcp/issues/192)), role change has no API tool, and membership revoke is blocked on the account-user UUID gap ([#193](https://github.com/AutomoxCommunity/automox-mcp/issues/193))).
- **Write-flow** Apps are interactive review surfaces over an existing, already destructive-gated write tool: the UI calls that tool by name through the host `CallTool` bridge, and the host's confirmation dialog remains the gate. Examples: the **patch-approval review** on `patch_approvals_summary` (`ui://automox/patch-approval.html`) drives the Tier-1 `decide_patch_approval`; the **policy blast-radius review** on `apply_policy_changes` (`ui://automox/policy-blast-radius.html`) previews a change's affected-device scope, then re-invokes `apply_policy_changes` with `preview=false` to apply; the **remediation-apply review** on `get_action_set_solutions` (`ui://automox/remediation-apply.html`) presents each solution and its target devices, then drives the **Tier-2 env-gated** `apply_remediation_actions` (patch-now only — `patch-with-worklet` is intentionally not offered in the UI). No write-flow App introduces a new tool or a new gate; a gated tool's App is inert until the tool is enabled.

---

## Tool Safety Annotations

Every tool includes [MCP Tool Annotations](https://modelcontextprotocol.io/specification/2025-11-25/server/tools#annotations) that declare its behavior to MCP clients. Clients can use these hints for confirmation dialogs, UI indicators, and safety guardrails.

| Hint | Description | Read-only tools (85) | Write tools (48) |
|---|---|---|---|
| `readOnlyHint` | Tool does not modify any state | `true` | `false` |
| `destructiveHint` | Tool may perform destructive operations | `false` | `true` |
| `idempotentHint` | Repeated calls with the same args produce the same result | `true` | varies |
| `openWorldHint` | Tool interacts with external systems | `true` | `true` |

**Idempotency for write tools:** Update and delete operations are marked `idempotentHint: true` (same end state on retry). Create, execute, and rotate operations are marked `idempotentHint: false` (each call produces a new side effect). The `discover_capabilities` meta-tool is the only tool with `openWorldHint: false` since it answers from the in-process tool catalog (annotated with live availability) without calling the Automox API.

Per the Anthropic MCP Directory Policy, every tool has at least one of `readOnlyHint: true` or `destructiveHint: true`.

---

## Pagination

Every tool that returns multiple records exposes pagination state under a single canonical key:

```json
{
  "metadata": {
    "pagination": {
      "page": 0,
      "page_size": 25,
      "total_elements": 100,
      "total_pages": 4,
      "has_more": true,
      "next_cursor": "..."
    }
  }
}
```

Fields are emitted only when applicable to the tool's pagination style:

- **Offset pagination** (`policy_catalog`, `policy_runs_v2` filtered path, `search_policy_windows`, `get_device_assignments`, `policy_run_results`): `page`, `page_size`, `total_elements`, `total_pages`, `has_more`.
- **Cursor pagination** (`audit_trail_user_activity`, `audit_events_ocsf`, `list_webhooks`): `page_size`, `has_more`, `next_cursor`.

A generic pagination loop can therefore read `metadata.pagination.has_more` and either increment `page` or pass `metadata.pagination.next_cursor` to the next call without per-tool special-cases.

**Legacy aliases retained for backwards-compat:** Some tools also still emit `metadata.current_page`, `metadata.total_count`, `metadata.limit`, `data.total_elements`, `data.total_pages`, `data.next_cursor`, `metadata.next_cursor`, and `metadata.last_event_cursor` at their pre-#52 locations. These are aliases; prefer the canonical `metadata.pagination` block in new code.

### Compound tools

Compound tools (`get_patch_tuesday_readiness`, `get_compliance_snapshot`, `get_device_full_profile`) fold several upstream calls into a single response. Each inner list is capped at a `detail_limit` parameter (default 10) so the response fits the token budget on tenants of any size. Counts and aggregates are always returned in full.

| Compound tool | Capped sections | Follow-up detail tools |
|---|---|---|
| `get_patch_tuesday_readiness` | `prepatch_report.devices`, `patch_approvals.approvals`, `patch_policy_schedules` | `prepatch_report`, `patch_approvals_summary`, `policy_catalog` |
| `get_compliance_snapshot` | `noncompliant_report.devices`, `device_health.stale_devices` | `noncompliant_report`, `device_health_metrics` |
| `get_device_full_profile` | `packages.packages` (inventory is server-side summarized) | `list_device_packages` |

When a section is truncated, the response surfaces a per-section entry under `metadata.section_summaries`:

```json
{
  "metadata": {
    "detail_limit": 10,
    "section_summaries": {
      "prepatch_report.devices": {
        "total": 230,
        "returned": 10,
        "has_more": true,
        "follow_up_tool": "prepatch_report",
        "follow_up_args_hint": {"group_id": 42}
      }
    },
    "notes": [
      "prepatch_report.devices capped at 10 of 230 — call `prepatch_report` for the full set."
    ]
  }
}
```

`detail_limit=0` returns counts only (pure-summary mode); the previews are empty and `section_summaries` describes everything that was omitted. To pull the full data for a specific section, call the `follow_up_tool` named in its entry — those tools paginate normally via the canonical `metadata.pagination` block.

---

## Tool Parameters

Most tools accept optional parameters for filtering and pagination:

- **Device tools**: `group_id`, `limit`, `include_unmanaged`, `device_id`, `category`
- **Policy tools**: `org_uuid` (optional; auto-resolved from configured Automox org), `window_days`, `report_days`, `policy_id`
- **Search tools**: `hostname_contains`, `ip_address`, `tag`, `patch_status`, `severity` (string or list)
- **Package tools**: `device_id`, `include_unmanaged`, `awaiting`, `page`, `limit`
- **Group tools**: `group_id`, `name`, `refresh_interval`, `parent_server_group_id`, `policies`, `page`, `limit`
- **Webhook tools**: `org_uuid` (optional; auto-resolved), `webhook_id`, `name`, `url`, `event_types`, `enabled`, `cursor`, `limit`, `start_date`, `end_date`
- **Event tools**: `policy_id`, `server_id`, `user_id`, `event_name`, `start_date`, `end_date`, `page`, `limit`
- **Report tools**: `group_id`, `limit`, `offset`
- **Compound tools**: `group_id`, `device_id`, `max_packages`
- **Audit tools**: `date`, `actor_email`, `actor_uuid`, `cursor`, `limit`, `include_raw_events`, `org_uuid` (optional)

### Special Parameters

- **Write tools** (all 52): accept an optional `request_id` parameter (UUID string) for idempotency. Supplying the same `request_id` on a repeat call returns the cached response without re-executing the operation (TTL: 300 seconds). Write tools are also identifiable by their `annotations` metadata (`readOnlyHint: false`, `destructiveHint: true`).
- **List tools** (65 tools): accept an optional `output_format` parameter. Use `"json"` (default) for the standard structured response or `"markdown"` for a compact table suited to quick scanning.

### Execution Tools

- `execute_policy_now`: `policy_id` (required), `action` (remediateAll or remediateServer), `device_id` (optional, required for remediateServer)
- `execute_device_command`: `device_id` (required), `command_type` (scan, get_os, refresh, patch, patch_all, patch_specific, reboot), `patch_names` (optional, required for patch_specific)
- `apply_policy_changes`: accepts one or more `operations` where each entry contains `action` (`create`/`update`) and a policy payload. The helper accepts convenient shorthands (`filter_name`, `filter_names`), converts friendly `schedule` blocks, and enforces Automox-friendly defaults (e.g., inclusion of `id` during updates).
- `policy_run_results`: `policy_uuid`, `exec_token`, and optional filters (`org_uuid`, `result_status`, `device_name`, pagination arguments).

---

## Enterprise Features

The following features are built into the server and require no additional configuration unless noted.

### Correlation IDs

Every tool call is automatically assigned a UUID4 correlation ID via FastMCP middleware. The ID flows through to the response `metadata` field and is forwarded to the Automox API as the `X-Correlation-ID` request header. The middleware also logs the tool name, final status, and wall-clock latency at `INFO` level.

No configuration required. Correlation IDs appear in response metadata automatically.

### Token Budget Estimation

The server warns when a response is estimated to exceed 4000 tokens and automatically truncates list data to keep responses within budget. The threshold is configurable:

```bash
AUTOMOX_MCP_TOKEN_BUDGET=4000   # default; set higher to allow larger responses
```

### Idempotency Keys

All 52 write tools accept an optional `request_id` parameter (any UUID string). Submitting the same `request_id` within 300 seconds returns the cached response without re-executing the underlying API call. The cache holds up to 1000 entries and is stored in-memory (cleared on server restart).

```
# Example: safe to retry -- second call returns the cached result
execute_device_command(device_id=123, command_type="reboot", request_id="550e8400-e29b-41d4-a716-446655440000")
```

### Markdown Table Output

Sixty-four list tools accept an optional `output_format` parameter:
- `"json"` (default) -- standard structured JSON response
- `"markdown"` -- compact Markdown table suitable for quick scanning in chat interfaces

```
list_devices(output_format="markdown")
```

In `"markdown"` mode the tool returns a FastMCP `ToolResult` that carries **both** the rendered table (as text content, for human-facing hosts) **and** the full structured `{data, metadata}` object (as `structuredContent`, for schema-aware hosts and MCP Apps). The structured object is never replaced by a markdown string, so a tool can advertise an `outputSchema` and still offer markdown.

### Capability Discovery

The `discover_capabilities` meta-tool returns the server's tools organized by domain, annotated with live per-session availability — env gates, read-only mode, and module filtering are reflected at call time, so unavailable tools carry `available: false` and gated tools name their `gated_by` env var. The no-arg call includes self-check totals (`unique_tool_count`, `registered_tool_count`) and cross-listing/alias metadata so a client can reconcile its enumeration; `list_all_tools=true` returns a flat deduplicated list. It is always loaded regardless of `AUTOMOX_MCP_MODULES` and is the canonical inventory of what the server can do.

### Endpoint Authentication

For HTTP/SSE deployments, the server supports two authentication strategies (first match wins):

**Option 1: Static API Keys** — Simple bearer tokens for trusted clients:

```bash
# Generate a key
automox-mcp --generate-key

# Configure via env var (comma-separated, optional label prefix)
AUTOMOX_MCP_API_KEYS="alice:amx_mcp_abc123,bob:amx_mcp_def456"

# Or via key file (one per line, supports # comments and label:key format)
AUTOMOX_MCP_API_KEY_FILE=/etc/automox-mcp/keys.txt
```

**Option 2: OAuth 2.1 / JWT** — Validate JWTs from an external IdP (Keycloak, Auth0, Azure AD, Okta):

```bash
AUTOMOX_MCP_OAUTH_ISSUER="https://auth.example.com/realms/main"
AUTOMOX_MCP_OAUTH_JWKS_URI="https://auth.example.com/realms/main/protocol/openid-connect/certs"
AUTOMOX_MCP_OAUTH_AUDIENCE="https://mcp.example.com"
AUTOMOX_MCP_OAUTH_SERVER_URL="https://mcp.example.com"
AUTOMOX_MCP_OAUTH_SCOPES="mcp:tools"          # optional
AUTOMOX_MCP_OAUTH_ALGORITHM="RS256"            # optional, default RS256
```

When `AUTOMOX_MCP_OAUTH_SERVER_URL` is set, the server exposes [RFC 9728](https://datatracker.ietf.org/doc/html/rfc9728) Protected Resource Metadata at `/.well-known/oauth-protected-resource/<path>` and returns proper `WWW-Authenticate` headers on 401/403 responses, enabling MCP clients to discover the authorization server automatically.

Both options are independent of the Automox API key (`AUTOMOX_API_KEY`) and have no effect on stdio transport. See [Deployment Security Guide](deployment-security.md) for full details.

### DNS Rebinding Protection

The server validates `Host` and `Origin` headers on all HTTP/SSE connections to prevent [DNS rebinding attacks](https://en.wikipedia.org/wiki/DNS_rebinding), as required by the MCP transport specification. Enabled by default — the server automatically allows the bound host:port and loopback aliases.

```bash
# Add additional allowed origins (e.g., your web dashboard)
AUTOMOX_MCP_ALLOWED_ORIGINS="https://app.example.com,https://dashboard.example.com"

# Add additional allowed hosts
AUTOMOX_MCP_ALLOWED_HOSTS="proxy.internal:443"

# Disable (NOT recommended for production)
AUTOMOX_MCP_DNS_REBINDING_PROTECTION=false
```

### Security Response Headers

All HTTP responses automatically include security headers: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'`, `Cache-Control: no-store`, `Referrer-Policy: strict-origin-when-cross-origin`, and `Permissions-Policy`. Always enabled with no opt-out.
