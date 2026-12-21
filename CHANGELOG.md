# Changelog

All notable changes to the Automox MCP Server will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [2.3.0] - 2026-12-18

### Added

- **`list_vuln_sync_configs` lists the organization's vulnerability-sync configs** (Tenable or Rapid7 connections) with their `id`, `vendor`, `name` and `status`. It is the first tool of the new `vulnerability_findings` module. An organization with no vendor connected gets an empty list.
- **`get_vulnerability_view_summary` counts the solutions in each default vulnerability view** (patchable, awaiting rescan, outside coverage, unmatched) for a config's latest sync, matching the console's view badges, with the sync's finish time. `config_id` is optional when the organization has one config. Before the first sync it returns a message, not an error.
- **`list_vulnerability_view` lists the patchable findings by solution**, one page at a time, in the API's lean shape, with `severity`, `os_family`, `is_kev` and `search` filters and cursor paging (`limit` 10 by default, up to 20; `cursor` at most 2,000 characters). Rows carry `deviceCount` but not the device list, which can hold thousands of devices; `get_vulnerability_solution` pages them. `plugins` and `coveringPolicies` are at most 3 each, as `id` and `name`, with `pluginCount` and `coveringPolicyCount`. When the response budget cuts rows from a page, the tool withholds `next_cursor` and says to read the page again with a smaller limit. If a newer sync finishes while paging, the tool says to restart from the first page, and if `metadata.total` changes between pages (a row left the view because its devices were deleted), it says to restart too. If the reason labels cannot be read, the page is still served with each reason's slug as its label.
- **`list_vulnerability_view` also lists the awaiting rescan, outside coverage and unmatched views**, the findings Automox cannot patch now, with the same filters and paging plus a `category` filter for the unmatched view. Each of their rows adds `reasons`: why its devices are not patchable, with the reason's label, category and category label and the number of devices, most devices first. `otherReasons` counts the further reasons that also hold, which the `category` filter matches too.
- **`get_vulnerability_solution` returns one solution and the devices it affects**, for any default view, a page of devices at a time (`device_limit` 15 by default, up to 50, and `device_cursor`, at most 2,000 characters), with up to 10 each of CVE IDs, plugins and covering policies and their totals, and each device's ID, names, OS, patch and policy state, last execution (patchable only) and, for the three unmatched views, detection confidence and reason. Devices come in a fixed order, and in the unmatched views the devices in the requested view come first. If the devices change between pages, the tool says to restart rather than skip or repeat one. A patchable solution also returns `dispatch`, the `solutionId` and the page's `deviceIds` that the bulk-dispatch call takes. When the response budget cuts a page, the tool withholds the next cursor and `dispatch` and says to retry with a smaller `device_limit`. An unknown key returns a not-found error. The tool count is now 142 (91 read, 51 write) across 20 domains.
- **`remediate_vulnerabilities` patches vulnerability findings on devices**, behind a default-off flag. It sends the `dispatch` items of `get_vulnerability_solution` (one per page of devices) to bulk-dispatch, the call behind the console's Patch and Patch & Restart buttons, with optional `reboot` and `override_exclusion_windows` (both off by default). It checks the API's limits (1 to 100 items, 1 to 500 device IDs per item, 1,000 device IDs per call) before the call and returns the batch, the counts by status and the skipped (solution, device) pairs grouped by reason. A failure after the request was sent (a timeout, a network failure, a 5xx or an unreadable reply) returns an `unknown` outcome rather than an error, so a retry with the same `request_id` does not patch twice. A retry while the first call is still running returns an `in_progress` outcome and sends nothing. One call can patch 1,000 device IDs, so the tool registers only when `AUTOMOX_MCP_ALLOW_REMEDIATE_VULNERABILITIES` is set, and never in read-only mode. It has its own flag so that it does not also enable `apply_remediation_actions`. The tool count is now 143 (91 read, 52 write) across 20 domains.
- **`get_remediation_batch_status` reports the progress of a patch batch** that `remediate_vulnerabilities` started: the batch's status (in progress, completed, partial success, failed or expired), its device counts, the devices' runs counted by state, and up to 25 runs that ended without success, with their last error. When the batch can no longer finish (a device's dispatch failed, which the API never counts as done), it says so, so the agent stops polling. It is read-only and registers in read-only mode too. An unknown batch returns a not-found error. The tool count is now 144 (92 read, 52 write).

### Changed

- **Vulnerability findings text is vendor-neutral and names no internal services.** The awaiting rescan view now waits for "the next vulnerability scan" (Tenable or Rapid7), and the stuck-batch message of `get_remediation_batch_status` says Automox never counts the devices as done. The README module list now includes `vulnerability_findings` and `splashtop`, and the `discover_capabilities` domain list in the tool reference includes `vulnerability_findings`.

## [2.2.11] - 2026-12-07

### Added

- **Device settings tools for organizations whose devices own their settings.** There, the scan interval, OS auto update and Windows update source are set per device, and a server-group save that changes them is refused (`DEVICE_OWNED_SETTINGS`). Five tools cover the Device Settings API: `create_device_settings_job` sets one setting as a background job, on the devices in `add_device_uuids` (which take the value), in `remove_device_uuids` (which leave it for the organization's default), or both, each 1 to 500 devices; `get_device_settings_job` and `list_device_settings_jobs` read job status and outcome counts; `cancel_device_settings_job` stops a job; and `add_device_setting_value` adds a scan interval or WSUS server to the organization's list. Device lists are checked locally the way the API checks them and are never split into several jobs. A job create that ends with no clear result is not retried, keeps its `request_id` taken, and the error says what to check before sending it again. Errors with a known `code` say whether retrying can help; in an organization whose settings are managed on server groups the job create and the value add answer `ORG_NOT_DEVICE_OWNED` and point to `update_server_group` for the scan interval. The tool count is now 138 (87 read, 51 write) across 19 domains.

### Changed

- **`create_server_group` and `update_server_group` point a `DEVICE_OWNED_SETTINGS` refusal at `create_device_settings_job`.** The error and the tool descriptions now say to leave these settings out of the group save and change them per device.

### Security

- **Bumped `filelock` to 4.3.3 in the lockfile** (from 4.2.11) for CVE-2026-144333 through CVE-2026-144405 (all fixed by 4.3.0). Dev tooling only (pulled in by `pre-commit` through `virtualenv`); it is not a dependency of the published package. The `[tool.uv]` constraint floor moves to `>=4.3.0`.
- **The published package now declares floors for `mcp` (`>=1.30.0`, excluding 2.0 and 2.1), `authlib` (`>=1.9.1`) and `pyjwt` (`>=2.15.0`).** All three were already installed through `fastmcp-slim[server]`, and the server imports `mcp` directly. fastmcp-slim 3.x still accepts the vulnerable versions, so an environment that stays on it (for example an upgrade without `--upgrade-strategy eager`) could keep them; declaring the floors in `[project].dependencies` makes installs of this package pull the fixed versions, not only re-locks of this repo.

## [2.2.10] - 2026-11-19

### Changed

- **`refresh_interval` is now optional on `create_server_group` and `update_server_group`.** When it is not set, the tools no longer send it. In an organization whose devices own their settings, the API rejects a group save that changes a device-owned setting, on create anything but the 1440 default (HTTP 422, code `DEVICE_OWNED_SETTINGS`), so a rename, policy change or create there must omit it; a create without it gets the 1440-minute default. In other organizations `create_server_group` still needs it.
- **`parent_server_group_id` is now optional on `update_server_group`.** Left out, the group keeps its current parent, so a rename no longer needs it (for a default group the API only accepts the group's own id). If the group has no stored parent, the tool asks for one instead of sending an update the API rejects.
- **The package now depends on `fastmcp-slim[server]` instead of the `fastmcp` metapackage.** `fastmcp` ships no code; its only dependency is `fastmcp-slim[client,server]`, so installs drop one package and the unused client extra. The floor is unchanged (`>=3.4.2`) and the `fastmcp` module is the same code.
- **The README covers the hosted server.** New sections: what's new in 3.0, self-hosted vs. hosted, migrating to the hosted server (including how to remove the Claude Desktop extension or a config-file entry), troubleshooting and an FAQ.

### Fixed

- **`update_server_group` no longer clears group settings the caller did not set.** The API overwrites each group setting with what the update carries, so a call that left out the color, notes, OS auto update or WSUS settings cleared them. The tool now reads the group just before the write and sends its current value for every field the caller leaves unset, including `refresh_interval`, the parent group and the assigned policies (the API keeps policies left out of an update, but then checks the caller's rights on every assigned policy and records a policy change); a change made by someone else between that read and the write is overwritten, and policy assignments changed in that window are reverted. If the group cannot be read, nothing is sent. When a kept `ui_color` or `notes` value would fail the update rules (color `#RRGGBB`, notes at most 500 characters, which is less than create allows), the tool asks the caller to pass that field instead of failing the update on a field the caller never set, and says how long the stored notes are. WSUS is kept unless it is on with a blank stored server, or the stored server is longer than the 100 characters an update accepts; then it is reset (or the server dropped) and the result carries a warning. Pass `ui_color: ""` to clear the color. The result reports the group's name, parent, color, notes, policies and refresh interval as saved (a refresh interval the organization's devices own reads null); the API answers an update with no body.
- **Account and zone tools now resolve `account_id` from the client the server was built with before the environment.** They read the client's `account_uuid` first and fall back to `AUTOMOX_ACCOUNT_UUID`. Plain stdio use is unchanged, since the client reads that same variable; a server embedded with a client that carries a per-request identity no longer falls back to the process environment.

### Security

- **Bumped dependencies flagged by `pip-audit`** over the exported lockfile. Runtime: `authlib` 1.7.2 → 1.9.8, `mcp` 1.28.1 → 1.30.0, `pyjwt` 2.13.0 → 2.15.1, `joserfc` 1.7.1 → 1.8.0, `urllib3` 2.7.0 → 2.8.0, `anyio` 4.13.0 → 4.16.0 (with `typing-extensions` 4.15.0 → 4.16.0, so one `anyio` version serves every Python), `dnspython` 2.8.0 → 2.9.2, `certifi` 2026.2.25 → 2026.10.23, `opentelemetry-api` 1.40.0 → 1.45.2. Dev tooling only: `filelock` 3.29.0 → 4.2.11, `virtualenv` 21.4.1 → 21.15.8 (with `distlib`, `packaging` and `python-discovery` moving alongside). The fixed versions are now floors in `[tool.uv] constraint-dependencies`, so re-locking this repo cannot regress into the vulnerable ranges; for installs of the published package only the direct `joserfc` floor changes, raised to `>=1.7.6`. `pip-audit` over the regenerated lock reports no known vulnerabilities.
- **Bumped the resolved `cryptography` to 50.0.0** in the lockfile (from 49.0.0). Lockfile only; no declared floor changes.
- **Bumped the resolved `fastmcp-slim` to 3.4.11** in the lockfile (from 3.4.2) for GHSA-7xgj-8392-5q4r (component authorization skipped on direct calls after a transform; fixed in 3.4.10). The `[tool.uv]` constraint floor moves to `>=3.4.10`; the published dependency floor is unchanged. `pip-audit` does not report this advisory, it came from the GitHub advisory database.

## [2.2.9] - 2026-07-21

### Changed

- **The MCPB bundle's support link now points to `https://docs.automox.com/`.** The previous target (`https://help.automox.com`) sits behind bot protection that can return HTTP 403 to automated reachability checks and to users behind similar network filtering; the documentation site resolves cleanly without an interstitial.
- **Bumped the resolved `mcp` runtime to 1.28.1** in the lockfile. The declared floor (`mcp>=1.27.2`) is unchanged; this is a lockfile-only refresh of the transitive resolution.

### Fixed

- **The `.mcpb` Desktop Extension bundle now ships `LICENSE`, `README.md`, `SECURITY.md`, and `PRIVACY.md`.** The manifest declared an MIT license, but the packaged bundle previously carried none of these files — so the shipped artifact did not include the license it declares and could not be evaluated offline. The release workflow now stages the four documents from the repo root into the pack root immediately before `mcpb pack`, and a new verification step fails the release if any required file is absent from the built archive.

## [2.2.8] - 2026-07-13

### Changed

- **Privacy policy now points at the hosted canonical URL.** The `privacy_policies` array in `mcpb/manifest.json` and the README "full privacy policy" link now reference the published [Automox MCP Server Privacy Policy](https://www.automox.com/legal/automox-mcp-server-privacy-policy) instead of the GitHub-hosted `PRIVACY.md` blob. `PRIVACY.md` is retained as an in-repo mirror and now names the hosted page as canonical. Content is unchanged (same 2026-05-29 revision).

### Fixed

- **`create_webhook`, `get_webhook`, and `update_webhook` now read fields from the response `data` envelope.** The webhooks API returns single-object responses wrapped as `{"data": {...}}`, but these three tools read the fields at the top level and returned `null` for every field — including the one-time signing secret from `create_webhook`, which is shown only on creation and cannot be retrieved afterward. They now unwrap the `data` envelope before reading fields (with a safe fallback for un-enveloped responses). The `list` and `rotate` webhook tools already handled their responses correctly and are unchanged.

### Security

- **Floored `click>=8.3.3`** to force the fix for PYSEC-2026-2132 (a command-injection in `click.edit()`). `click` is a transitive dependency (via `typer`/`fastmcp`); the floor pulls in the patched version.

## [2.2.7] - 2026-06-27

### Fixed

- **List and report tools now report honest counts and real pagination.** Across the tool surface a single page's length was reported under a grand-total name (e.g. `total_users`, `total_organizations`, `total_groups`, `total_webhooks`, `total_assignments`, `total_runs`, `total_windows`, `total_approvals_considered`, the action-set / OCSF-events / data-extract counts), with no way to fetch the rest. Each tool now reports a per-page `*_returned` count, surfaces a real grand total **only** when the upstream API provides one (a Spring `Page` `totalElements` or an envelope `size`), and emits a `metadata.pagination` block plus a `suggested_next_call` to advance the page. **Note:** where a count field was renamed, the old name is retained as a deprecated alias (marked as a per-page count, not a grand total) for backward compatibility — prefer the `*_returned` fields and `metadata.pagination`.
- **`policy_catalog` totals no longer overcount.** The pagination totals were derived from a different (unfiltered) population than the returned page, so `has_more`/`total_pages` could claim more pages than the filtered result actually holds. Totals are now derived from the returned set itself.
- **Truncated and capped responses no longer claim to be complete.** `list_devices_needing_attention` now paginates fully (and reports a continuation if a page cap is hit); `summarize_device_health` flags `response_truncated` only when data is actually dropped and treats its `limit` as a device-sample cap matching the documented contract; `list_device_packages` and `get_device_full_profile` no longer silently cap the package set at a small page size; and `search_org_packages` no longer reports `has_more=true` for a complete short page.
- **`policy_history_detail`** now reports the returned slice vs. the total available (with a continuation when truncated), and `recent_runs_limit=0` correctly omits the run list (it previously returned all runs).

## [2.2.6] - 2026-06-26

### Security

- **The per-IP authentication rate limiter no longer blocks clients over a transport-layer rejection.** An invalid-`Origin` / DNS-rebinding `403` was being counted as an authentication failure, so a misconfigured client (or a shared-IP reverse proxy) was IP-blocked for 5 minutes after 10 such requests, and an unauthenticated caller could trip the limiter cheaply. The DNS-rebinding/Origin check now sits outside the rate limiter, so transport-security rejections are no longer counted — while genuine authentication failures still are.
- **Floored the transitive `joserfc` dependency to `>=1.6.7`** to pick up the fix for a JWS payload-size-limit bypass (CVE-2026-48990), where an oversized RFC 7797 `b64=false` payload could deserialize past the configured size limit.

### Fixed

- **The `AUTOMOX_MCP_OAUTH_ALGORITHM` setting is now case-insensitive.** A lowercase/mixed-case value (e.g. `rs256`) cleared the wrapper's validation but then crashed the server at startup inside the JWT verifier; the value is normalized so the server starts.
- **Setting both `AUTOMOX_MCP_OAUTH_JWKS_URI` and `AUTOMOX_MCP_OAUTH_PUBLIC_KEY` now fails fast with a clear error** naming the conflict, instead of crashing at startup with an opaque library error.
- **`EdDSA` is no longer advertised as a supported OAuth algorithm** — it was enumerated but always rejected (and unsupported downstream); configuring it now returns a clear "not a recognized algorithm" error.
- **The auto-derived `Origin` allowlist now matches a same-host client over HTTPS.** Under TLS, a same-host browser client's `https://{host}` Origin (default port) previously failed validation unless `AUTOMOX_MCP_ALLOWED_ORIGINS` was set manually.

## [2.2.5] - 2026-06-26

### Fixed

- **`list_events` no longer reports a per-page count as the organization-wide total.** The endpoint returns a bare list with no upstream total, so a normal (non-count) response now reports `events_returned` (the number of events on this page) plus a `metadata.pagination` block and a `suggested_next_call`, instead of a `total_events` that under-reported by a page on any limited query. Count mode (`count_only=true`) still returns the real `total_events` from the upstream `size`. **Note:** `total_events` is no longer present on normal `list_events` responses — read `events_returned` and `metadata.pagination`.
- **`list_saved_searches` now returns usable saved searches.** The endpoint returns a Spring `Page` envelope that was being collapsed into a single empty record, so every saved search came back as `{}` with no id/name/query. The envelope is now unwrapped, each saved search retains its `id`/`name`/`search`, and pagination is surfaced via `metadata.pagination`.
- **Write tools no longer block a corrected retry after a failed first attempt.** `apply_policy_changes`, `create`/`update`/`delete_policy_window`, `invite_user_to_account`, `remove_user_from_account`, `create`/`update`/`delete_server_group`, and `upload_action_set` reserved an idempotency key but did not release it when the call failed (e.g. a validation error), so a retry with the same `request_id` — even after correcting the payload — silently returned a duplicate no-op for the full key TTL. They now release the reservation on failure, so a corrected retry executes.
- **Several read tools and one resource no longer crash on unexpected upstream shapes.** `resource://servergroups/list` no longer raises when a server group's `policies` is `null`; `describe_policy` tolerates a non-numeric `schedule_days` (degrading instead of raising); and `summarize_policy_activity`, `summarize_policy_execution_history`, `list_device_packages`, `search_devices`, and `device_health_metrics` skip non-object elements in a `/servers` (or run) list instead of raising.

## [2.2.4] - 2026-06-24

### Security

- **Zone listings no longer leak `access_key` secrets or `created_by` user PII.** `list_zones` and `list_zones_for_user` returned each zone DTO verbatim from the envelope, surfacing every zone's `access_key` credential and the nested `created_by` blob (email, names, two-factor status, RBAC role) to the model — the single-zone `get_zone` already redacted through an allowlist, but the two list paths bypassed it. All zone read/create paths now share one `_project_zone` projector that drops `access_key` and reduces `created_by` to a non-PII id/name reference.
- **The access-certification review App now reports 2FA-disabled accounts correctly.** The App classified the `tfa_type` field by raw JavaScript truthiness, so an account with 2FA OFF — the API sends the literal string `"disabled"`, not null — rendered green as "2FA: enabled", inverting the signal in an access-review surface where an operator could certify an unprotected account as protected. It now classifies `disabled`/`none`/empty as OFF, null/absent as an explicit unknown state, and shows green only for genuinely-enabled values.

### Fixed

- **The Splashtop install, initiate-connection, and bulk attended-access tools no longer crash.** Their `device_uuid`/`device_uuids` parameters are typed as `UUID`; the values were serialized as Python objects into the JSON request body and crashed httpx (`TypeError`), leaving all three tools dead on every call. They now dump in JSON mode so the UUIDs serialize as strings, matching the existing `policy_windows` pattern.
- **Splashtop install / uninstall / force-disconnect no longer report success as failure.** These endpoints return HTTP 200 with a bare, unquoted string body (`Command executed successfully`) under an `application/json` content-type; the client treated any non-JSON 2xx body as a parse failure and raised `invalid JSON response`. The client gained a per-call `allow_text_response` opt-in — used only by these three Splashtop writes — that surfaces the text as `{"message": ...}`; the strict-JSON guard is unchanged for every other endpoint.
- **`policy_run_results` no longer crashes on non-numeric upstream pagination metadata.** A non-coercible upstream `metadata.limit`/`total_count` raised a pydantic `ValidationError` outside the tool's error-handling boundary — crashing the call and echoing the raw upstream value instead of returning a sanitized error. The reserved pagination keys are now coerced defensively (non-coercible → null) and the source forwards are int-guarded.
- **Markdown output no longer crashes on tools that return string lists.** `list_searches_for_device` and `device_search_typeahead` return bare arrays of strings; rendering them with `output_format="markdown"` raised `AttributeError`. The table renderer now handles scalar rows (single-column table) instead of assuming every row is a mapping.
- **Token-budget truncation no longer misreports a truncated response as complete.** When an over-budget response was shrunk, it could still carry `has_more=false`/`last=true` and sibling count fields (e.g. `total_devices`, `events_returned`) that overstated the surviving list. Truncation now forces `has_more=true`, clears the completeness flag, and reconciles each count down to the length of the specific list it names.
- **`list_devices_for_policies` now reports the real blast-radius device count.** It counted the `{"servers": [...]}` envelope as a single record, so `total_devices` was always 1 regardless of how many devices a policy actually targeted — a dangerously misleading pre-flight count. It now unwraps the `servers` envelope, mirroring `preview_policy_device_filters`.
- **`policy_runs_v2` time filtering no longer drops a whole day.** `start_time`/`end_time` were compared lexicographically as strings, so a bare-date `end_time` (e.g. `2026-06-18`) excluded every run on that day, and mixed `Z`/`+00:00` forms sorted wrong. Bounds and run times are now parsed to timezone-aware datetimes, with bare-date start/end-of-day normalization for inclusive day ranges.
- **`audit_trail_user_activity` no longer returns the whole-org event stream mislabeled as one actor.** When `actor_name` could not be resolved to an email/uuid, no filter was applied yet `applied_filters.actor_name` still echoed the requested name, so every actor's events came back labeled as that actor's activity. It now returns zero events with an honest `metadata.filter_ineffective` signal and never asserts the filter as applied when it wasn't.

## [2.2.3] - 2026-06-23

### Added

- **The Desktop Extension now lists its tools and prompts in Claude Desktop's details view.** `mcpb/manifest.json` gains the spec's `tools[]` (all 133, name + description) and `prompts[]` (all 6 workflow prompts, with arguments) arrays, and the `tools_generated`/`prompts_generated` flags flip to `false` — previously the manifest declared runtime generation with no listing, so Desktop showed no "Tools" section. The arrays are **generated, not hand-written** (`scripts/generate_mcpb_catalog.py`): names come from the registered server (all gates on) and descriptions from the `discover_capabilities` domain catalog, so the listing matches the model-facing discovery surface, including each gated tool's enabling env var. CI-guarded by `tests/test_doc_tool_counts.py` (manifest arrays vs. registered tools/prompts), so a tool change without a regeneration now fails CI. The listing is the advertised surface; per-session availability (gates, read-only mode) remains the job of `discover_capabilities`.

### Fixed

- **`list_events` `count_only` now actually returns a count.** The parameter was sent as snake_case `count_only=true` — an unknown query param the `/events` API silently ignores — so a "count only" call returned a normal limit-capped page (up to 500 event bodies) and `total_events` reported the page size, not the real total. The API's count switch is camelCase `countOnly` with the **integer** `1` (its upstream validator is a Laravel boolean rule that accepts `1`/`0` but 400s on the strings `"true"`/`"false"` with a misleading "must be true or false" message); it responds `{"size": <total>, "results": []}` and honors every other filter (`event_name`, date range, etc.). The workflow now sends `countOnly=1` and reads `size`, so `count_only=True` returns the true matching-event total with an empty `events` list — a single cheap call instead of paginating. The response parser was corrected to the **real** shapes (a bare list for a normal query; `{size, results}` in count mode) — it previously looked for a `{"data": [...], "total": N}` shape the endpoint never returns — and the unit test was rebased onto a captured count payload (it had asserted that same fabricated shape, so it passed while the feature did nothing). Verified against a live tenant (`tests/probe_events_count.py`).

### Security

- **Bumped three dependencies flagged by the scheduled dependency audit** (`pip-audit` over the exported lockfile). `cryptography` 48.0.0 → 49.0.0 (GHSA-537c-gmf6-5ccf — the OpenSSL statically linked into PyPI wheels before 48.0.1 was vulnerable), `pydantic-settings` 2.13.1 → 2.14.2 (GHSA-4xgf-cpjx-pc3j — `NestedSecretsSettingsSource` followed symlinks resolving outside `secrets_dir` and bypassed the `secrets_dir_max_size` cap), and `starlette` 1.2.1 → 1.3.1 (CVE-2026-54283 — `max_fields`/`max_part_size` were silently ignored for `application/x-www-form-urlencoded`, a DoS; CVE-2026-54282 — an unvalidated request path could cross into the URL authority and poison `request.url.hostname`). Security floors were added/raised in `[tool.uv] constraint-dependencies` (`pydantic-settings>=2.14.2` added; `starlette` `>=1.0.1` → `>=1.3.1`; `cryptography` `>=46.0.6` → `>=48.0.1`) and the direct `cryptography` floor in `[project].dependencies` was raised to `>=48.0.1`, so a fresh resolve cannot regress into the vulnerable ranges. `pip-audit` over the regenerated lock reports no known vulnerabilities.

## [2.2.2] - 2026-06-10

### Added

- **`discover_capabilities` is now runtime-aware and self-checking** ([#217](https://github.com/AutomoxCommunity/automox-mcp/issues/217)). Discovery previously answered from a static catalog that could diverge from the callable registry three ways: env-gated tools were listed while unregistered, read-only mode hid all 48 write tools but discovery still listed them, and `AUTOMOX_MCP_MODULES`-filtered domains stayed listed. Each tool entry now carries `available` (introspected from the live registry at call time, tool-prefix aware); the four opt-in gated tools always name their `gated_by` env var so clients can filter to actually-callable tools or surface how to enable a capability. Cross-listed entries are flagged `cross_listed` and `compound` is marked `alias_domain` (per-domain `tool_count` values were never summable — the naive sum double-counts four tools). The no-arg call now returns self-check totals (`unique_tool_count`, `registered_tool_count`, per-domain counts, any `unavailable_tools`) plus a note documenting that the directory excludes `discover_capabilities` itself; `list_all_tools=true` returns a flat deduplicated tool list. Field-motivated: a deliberate full enumeration from a client silently missed a domain because nothing in the response made the omission detectable. Guarded by new tests asserting discovery output matches the registered set under full / gated-off / read-only / module-filtered / prefixed configurations, and the smoke suite now reconciles discovery totals against the live session's advertised tool surface.

### Fixed

- **`docs/tool-reference.md` — stale counts corrected in un-CI-guarded sections, plus a new "At a Glance" capability summary.** The Tool Safety Annotations table still carried the pre-2.0.0 split ("58 read / 22 write" → **85 / 48**), the Special Parameters and Idempotency Keys sections claimed `request_id` on "all 22" / "21 idempotent" write tools (→ all **48** write tools, verified by registered-server introspection), and the markdown `output_format` parameter was documented on "13 list tools" (→ **64** read tools). Added the missing Tool Safety Annotations / Pagination entries to the table of contents and an At-a-Glance table up top (tools, API coverage, Apps, resources, prompts, safety, enterprise features). The headline counts these sections drifted from were already CI-guarded; these prose spots were not.

## [2.2.1] - 2026-06-09

### Added

- **Create "Patch by Severity" policies via `apply_policy_changes`.** A patch policy with `configuration.patch_rule='filter'` + `filter_type='severity'` + a `severity_filter` list (e.g. `['critical']`) is now constructed correctly — previously the builder required a name-pattern `filters` and rejected any severity-only policy. `severity_filter` values are normalized (lowercased, de-duplicated) and validated against the API enum (`no_known_cves`, `none`, `unknown`, `low`, `medium`, `high`, `critical`); an unknown value is rejected with the allowed set rather than an opaque API error. Verified end-to-end against a live tenant (create→read-back→delete; the API persisted all seven severity values). Replaces the prior limitation that pointed severity policies to `clone_policy`/the console.
- **`docs/release-notes.md` — customer-facing feature highlights.** A curated list of notable features and capabilities, primarily to inform customers and secondarily as source material for go-to-market content. It is intentionally not comprehensive — `CHANGELOG.md` remains the authoritative, complete record of every change — and links here for full detail. Authoring scope and conventions are documented in `CLAUDE.md`.

### Fixed

- **Worklet/policy code fields are no longer corrupted on read-back.** The response sanitizer rewrote markdown-link syntax `[text](url)` → `text`, stripped `<…>` as HTML, and removed fenced code blocks — mangling legitimate PowerShell/shell syntax in `evaluation_code`/`remediation_code`/`installation_code` (e.g. `[bool](Get-…)` and other `[type](…)` casts shown as the bare word, `[xml]`/here-string/heredoc content containing `<`, and embedded code fences in notes). Code-bearing fields are now exempt from the structural mutators and instruction-prefix stripping, retaining only the syntax-neutral defenses (Unicode NFKC normalization + invisible/zero-width-character stripping). This is a display-only fix — outbound request bodies were never sanitized, so the code stored in Automox was always intact. The canonical "fields that carry code" set is now defined once (`utils.sanitize.CODE_BEARING_FIELDS`) and shared with the device-payload trimmer so the two definitions can't drift.
- **"Patch all" (and manual/advanced) patch policies can now be created via `apply_policy_changes`.** Normalization stripped `configuration.filter_type` and the payload builder only re-added it for `patch_rule='filter'`, so a non-filter patch policy was sent without `filter_type` and the API rejected it (`400 — "filter_type field is required"`). `filter_type` is now preserved through normalization and defaults to `'all'` for non-filter rules (`all`/`manual`/`advanced`), honoring a caller-supplied value when present — matching the live API contract.
- **`apply_policy_changes` now returns the new policy's id after a create.** `POST /policies` responds `201` with an empty body (no id), so the wrapper previously returned `policy_id: null` and could not echo back the created policy. It now resolves the id by listing the org's policies and matching the new policy's name (newest match), then fetches and returns the stored policy. (Surfaced by the new `#206` live create→delete smoke round-trip, which depends on this to self-clean.)
- **The `schedule` helper block is no longer dropped by `apply_policy_changes`.** The tool's request model declared only the expanded `schedule_days`/`schedule_time` bitmask fields and silently discarded the documented `schedule: {days, time}` helper (it accepted `extra="ignore"`), so a create using the helper failed local validation with "missing required fields: schedule_days, schedule_time." The model now accepts `schedule` and expands it server-side.
- **Corrected the patch-policy resource documentation.** The `patch_rule` enum advertised values that do not exist in the API (`severity`, `custom`) and omitted the real ones (`manual`, `advanced`). "Patch by Severity" is `patch_rule='filter'` + `filter_type='severity'` + a `severity_filter` list — not a `patch_rule='severity'`. The build templates and configuration reference now match the spec; `filter_type` is documented as required (auto-set to `'include'` for `filter`, `'all'` for non-filter rules). (Constructing severity-filtered policies through `apply_policy_changes` is now implemented — see the Added entry above.)
- **Corrected a stale tool count in the 2.1.0 entry** (130 → 133). 2.1.0 changed no tools, so its count matches 2.0.0's **133** (85 read / 48 write); 130 was the pre-2.0.0 base, before `delete_device`, `upload_policy_file`, and `list_webhook_deliveries` landed in 2.0.0. Consistent with the 2.0.0 and 2.2.0 entries and the CI-guarded registered count (`test_doc_tool_counts.py`).

## [2.2.0] - 2026-06-08

**The MCP Apps release.** Ships five interactive `ui://` **MCP App** surfaces (the `io.modelcontextprotocol/ui` extension) on a new structured-output (`outputSchema`) foundation: a read-only compliance-triage pilot, plus patch-approval, policy blast-radius, remediation-apply, and RBAC access-certification review flows. Write-flow Apps drive the **existing gated tools** through the host's `CallTool` confirmation — no new tools and no new gates — and degrade gracefully to structured output on non-Apps hosts; every App UI is self-contained (inline JS/CSS, no external/CDN loads) under the host's deny-all CSP. The model-facing tool set is unchanged (133 tools / 85 read / 48 write); MCP resources grow 9 → 14. Also in this release: `outputSchema` on the compound and report tools (FastMCP validates returns at runtime, so the models are deliberately permissive), a demand-driven schema policy (`CLAUDE.md`), `maybe_format_markdown` now returns a `ToolResult` so markdown output and an object schema can coexist, and a `list_zone_users` secret-redaction hardening (V-182).

### Added

- **Read-first MCP App: access certification (RBAC) review.** `list_users` now attaches an `AppConfig` → new `ui://automox/access-certification.html` resource and advertises an `outputSchema`. Apps-capable hosts render an inline review of account users with their RBAC roles and 2FA status; the operator can **certify** or **flag** each user in-session (a review acknowledgment — it writes nothing). The App is intentionally read-first by **deliberate scope choice** — not because the API can't write. Acting on a finding splits three ways: **API-key revocation** is fully wireable today (numeric-keyed `list_user_api_keys` → `update_user_api_key`/`delete_user_api_key`) and is the fast-follow ([#192](https://github.com/AutomoxCommunity/automox-mcp/issues/192)); **role change** has no API tool (`update_user` is profile-only; role is set only at invite); **membership revoke** exists but is blocked on the account-user UUID gap ([#193](https://github.com/AutomoxCommunity/automox-mcp/issues/193)). MCP resource count 13 → 14.

- **Write-flow MCP App: remediation-apply review** (the gated operation — most design care). `get_action_set_solutions` now attaches an `AppConfig` → new `ui://automox/remediation-apply.html` resource and advertises an `outputSchema`. Apps-capable hosts render an inline review of each remediation solution — its vulnerabilities and the devices it targets — expandable to the per-device names, OS, and status ("what will be applied, where") — with a per-solution **patch-now** apply that drives the existing **Tier-2 env-gated** `apply_remediation_actions` through the host `CallTool` bridge. The review UI *is* the gate's required mitigation. Patch-now is offered **only for solutions whose remediation is a direct patch**; worklet-based (and other non-patch) solutions are shown for review with a note but no apply button — `patch-with-worklet` (arbitrary model-authored code — the trigger the env gate exists for) is deliberately **not** offered in the UI. The apply is inert until `AUTOMOX_MCP_ALLOW_APPLY_REMEDIATION_ACTIONS` is set (the tool is otherwise unregistered); the review stays usable. MCP resource count 12 → 13.
- **Write-flow MCP App: policy change + blast-radius review.** `apply_policy_changes` (which has a `preview` flag) now attaches an `AppConfig` → new `ui://automox/policy-blast-radius.html` resource and advertises an `outputSchema`. On a `preview=true` call, Apps-capable hosts render an inline review of each proposed operation and its **affected-device scope** (server groups + device filters), with an optional on-demand resolution of the concrete affected devices (via `preview_policy_device_filters`) shown as an expandable list of device names + OS, and server-group **names** resolved (via `list_server_groups`) rather than bare ids; **Apply** re-invokes `apply_policy_changes` with `preview=false`. Reuses the existing Tier-1 gate (host-confirmed; unregistered in read-only) — no new write tool, no new gate. Extends the shared host bridge with `onInput` (captures the entry tool's arguments to re-issue the write). MCP resource count 11 → 12.
- **Write-flow MCP App: patch-approval review** (flagship interactive flow). `patch_approvals_summary` now attaches an `AppConfig` pointing at a new `ui://automox/patch-approval.html` resource and advertises an `outputSchema`; Apps-capable hosts render an inline review surface where the operator approves/rejects each pending patch approval. Each decision drives the **existing** Tier-1 `decide_patch_approval` write tool through the host `CallTool` bridge — no new write tool and no new gate: the host's confirmation dialog remains the gate, and in read-only mode the write tool is unregistered so the App degrades to view-only. Introduces a shared, self-contained host bridge (`resources/_app_bridge.py`, `window.AutomoxApp`) reused by future write-flow Apps. MCP resource count 10 → 11.
- **Structured `outputSchema` on the report tools** (`prepatch_report`, `noncompliant_report`). Both now advertise a JSON Schema for their `{"data", "metadata"}` envelope, derived from permissive Pydantic models in `schemas.py` (phase 2 of the structured-output work; see the compound tools above). The schema validates in both JSON and markdown modes.
- **Read-only MCP App: compliance triage UI** (the `io.modelcontextprotocol/ui` Apps extension). `get_compliance_snapshot` now attaches an `AppConfig` pointing at a new `ui://automox/triage.html` resource (MIME `text/html;profile=mcp-app`); Apps-capable hosts render an interactive non-compliant-triage surface (compliance posture, non-compliant devices, stale devices, policy summary) inline, fed by the tool's structured output. The UI is fully self-contained (inline JS/CSS, no CDN imports) and embeds the shared `window.AutomoxApp` host bridge (`resources/_app_bridge.py`) — consistent with the write-flow Apps — degrading gracefully on non-Apps hosts (they ignore the App link and receive the structured snapshot unchanged). The device tables get the same **name-surfacing** treatment as the policy blast-radius App: a non-compliant device's `server_group_id` resolves to a group **name** via the read tool `list_server_groups` (the table re-renders when it returns), and both tables read the **live** snapshot row shape (`server_name`/`display_name` for the device, `platform`/`os_family` for OS, `needs_reboot`/`connected` for state) — fixing four columns (device, OS, group, reboot flag) that previously rendered blank against an invented shape. The only tool this read-only UI drives is that one read; no new model-facing tool. MCP resource count 9 → 10 (resource-count guard added later in this release — see Changed).
- **Structured `outputSchema` on the three compound tools** (`get_compliance_snapshot`, `get_patch_tuesday_readiness`, `get_device_full_profile`). Each now advertises a JSON Schema (derived from a Pydantic model in `schemas.py`) for its `{"data", "metadata"}` envelope, so schema-aware MCP hosts can validate results and render them richly. The runtime return value is unchanged. The output models are deliberately permissive (all-optional fields, `dict[str, Any]` for variable sub-objects, never `extra="forbid"`) because FastMCP validates returned structured content against the schema at runtime — a too-strict schema would reject the legitimately-mutated envelope (token-budget truncation, section summaries, correlation id). Tool count unchanged.

### Changed

- **`maybe_format_markdown` now returns a FastMCP `ToolResult` in markdown mode** instead of replacing `data` with a markdown string. The `ToolResult` carries the rendered table as text content (for human-facing hosts) *and* the full, unchanged `{data, metadata}` object as `structuredContent` (for schema-aware hosts and MCP Apps). This unblocks advertising an object `outputSchema` on read tools while still offering markdown output — previously the markdown string could not satisfy an object schema. The return type of the ~66 markdown-capable read tools was widened accordingly (`ToolResult | dict`); their JSON-mode behavior is unchanged.
- **MCP resource counts are now CI-guarded.** `tests/test_doc_tool_counts.py` asserts the **"N MCP resources"** strings in `docs/tool-reference.md` and `mcpb/manifest.json` against the actually-registered resource set (real-FastMCP introspection, mirroring the tool guard) — closing the previously-silent resource-count drift now that `ui://` MCP App resources exist. (The resource-table row and the `### MCP Apps` note remain manual — not derivable from a count.)
- **fastmcp 3.4 `AppConfig` migration.** The `fastmcp` 3.4.2 bump renamed the `AppConfig` constructor argument `resourceUri` → `resource_uri` (snake_case); the five MCP-App entry tools were updated accordingly. The serialized `ui` tool-meta still emits the camelCase `resourceUri` wire alias, so the App wire contract is unchanged (covered by the existing App tests).
- **Maintenance dependency refresh (currency only — no open vuln above the prior lock).** cryptography 46.0.7 → 48.0.0, pydantic 2.12.5 → 2.13.4, starlette 1.1.0 → 1.2.1, requests 2.33.1 → 2.34.2, idna 3.16 → 3.18, authlib 1.7.1 → 1.7.2, uvicorn 0.42.0 → 0.49.0, python-multipart 0.0.27 → 0.0.32, plus sse-starlette and watchfiles. Each was checked against its changelog and the GitHub Advisory DB: every relevant CVE floor was already satisfied by the prior lock, so these carry no security fix above it.
- **Dev tooling.** mypy 1.20.0 → 2.1.0 (whole-repo type-check passes clean under 2.x) and ruff 0.15.8 → 0.15.16 (no format or lint changes). Synced the `.pre-commit-config.yaml` hook pins to the lock — ruff `v0.14.1` → `v0.15.16`, bandit `1.8.3` → `1.9.4` — closing a commit-stage-hook vs. project-venv version skew.

### Security

- **`list_zone_users` no longer forwards the raw user DTO** (V-182). It now projects each zone-member user through a secret-stripping allowlist (identity + RBAC roles + membership key, plus a `uuid` if present), so the `intercom_hmac` chat-auth secret the User DTO carries is never surfaced to the model — matching the redaction every other user listing (`list_users`/`get_user`) already applied. The previous raw `_envelope` forward had no projection, and `intercom_hmac` is not covered by the error-payload-only field redaction. (Live exploitability depends on whether the upstream zone-users endpoint populates the field; the fix restores the documented "excluded from every projection" invariant as defense-in-depth regardless.)
- **Dependency security bumps (durably floored).** `mcp` 1.26.0 → **1.27.2** closes two high-severity advisories the prior lock was in-range for: **GHSA-jpw9-pfvf-9f58** (CVSS 7.1 — HTTP transport sessions not bound to the authenticated principal) and **GHSA-hvrp-rf83-w775** (CVSS 7.6 — experimental task handlers reachable across sessions). `fastmcp` 3.2.0 → **3.4.2** picks up first-party OAuth-proxy / response-cache / inbound-header-forwarding hardening landed in 3.2.4 and 3.3.0. Both floors were raised in `pyproject.toml` (`mcp>=1.27.2`, `fastmcp>=3.4.2`) so the fix survives a fresh resolve rather than living only in the lock.

## [2.1.0] - 2026-06-06

**The projection-audit release.** Every model-facing tool output went through a 12-domain audit (54 adversarially-verified findings), an independent re-audit that live-verified each fix against the production API and caught 23 further defects, and a live verification campaign that upgraded dozens of field legends from spec-assumed to live-verified provenance — 24 PRs in total. The tool set is unchanged (133 tools); the theme is **self-describing output**: raw values are preserved for fidelity, with decoded siblings and `metadata.field_notes` legends stating verified units, vocabularies, and semantics, so a model no longer has to guess what an integer status, a unit-less number, or a bare enum string means. No tool signatures were removed or narrowed; some output shapes changed (phantom keys that never carried data were dropped, misdocumented fields renamed, flat counts regrouped) — each is detailed below. Where the audit found the *upstream* spec or API at fault, the affected legend says so explicitly rather than papering over it.

### Added

- **`device_detail` now emits a device-level `compliance` rollup.** Counts per policy state plus the named policies in `needs_remediation`, and a note encoding the rule (verified live across ~20 devices): a device is non-compliant when at least one policy needs remediation — pending policies alone do not count against compliance. Previously the model had to derive all of this from raw per-policy entries.

### Fixed

- **Approvals decision-axis and remediation-status legends corrected/upgraded from a device-bearing test-org verification (issue #165; live-verified 2026-06-06).** Legend/description text plus one tiny projection fallback — no tool-count changes. (1) **Approvals decision axis.** On a 12-row device-bearing approvals queue, `status` on a DECIDED row carries the decision OUTCOME, not an execution status: `manual_approval=true` co-occurred 1:1 with `status='approved'` (8/8) and `false` with `status='rejected'` (4/4), and `manual_approval_time` is a `'YYYY-MM-DD HH:MM:SS'` string. The earlier claim that an awaiting row carries `status='active'` is removed from the `get_patch_tuesday_readiness` comment, the `patch_approvals_summary` legend, and the test fixtures — an awaiting row could not be generated in the verification cycle, so status-while-awaiting stays unobserved and is no longer asserted; the pending count remains keyed on `manual_approval is None`, which is now better supported (status is the decision word, so keying pending on status would be wrong regardless). The record has no top-level `severity` (12/12) and the envelope is `{results, size}`. (2) **`patch_approvals_summary` nested-severity fallback.** The live record carries a nested `software.severity` key (null on every observed row, but present in the shape); `summarize_patch_approvals` read only the absent top-level severity, so a populated nested value would be missed. It now falls back to `software.severity` before bucketing to `unspecified`. (3) **Remediation status vocabulary.** A full gated patch-now execution observed `devices[].status` transition `not-started -> in_progress` (per-device and execution-scoped — an untargeted sibling device stayed `not-started`), with `in_progress` emitted within seconds of the 202; the legend now calls out the SEPARATOR INCONSISTENCY (`not-started` hyphenated, `in_progress` underscored), notes the spec's `pending` example was not seen live, and keeps the terminal value open (the device held `in_progress` for a ~24-minute poll without a captured terminal string). `solutions[].status` is confirmed null/absent on automox-patch across the lifecycle (status lives on `devices[]`), and patch-now does NOT create a persistent policy — it dispatches a direct `InstallUpdate` device command (`policy_id=0`).
- **Policy-window and action-set status legend provenance upgraded from live re-verifications (issue #165; live-verified 2026-06-06).** Legend/description text only — no projection logic or tool-count changes. (1) **`use_local_tz` / `dtstart`.** The prior "use_local_tz=true semantics are per spec, unverified live (the probe used false)" framing is replaced with the live facts: the upstream REJECTS `use_local_tz=true` with HTTP 400 (`invalidFields.useLocalTz="use_local_tz cannot be set to true"`, unconditional of recurrence on this tenant — possibly tenant/plan-conditional, not asserted universal), so `false` is the only persistable value here; `dtstart` is echoed verbatim with no normalization; and the entity carries no timezone-resolution field, so the true-case "same wall-clock in each device's local timezone" meaning is spec-only AND device-side — structurally unprovable from the API entity even where the flag is allowed. (2) **`duration_minutes`.** New note: it may be recomputed upstream for `recurrence=once` windows — live, sent 30 but create AND get echoed 389494 (≈ the dtstart→UNTIL span); the wrapper passes the value verbatim, so callers must read back the echoed value rather than trusting their input. (3) **`get_action_set_detail.status`.** A full upload-to-completion poll observed the lifecycle `building -> ready` settling in ~2s; `'building'` is emitted by the API itself in the 201 create response (not a wrapper default), `'ready'` is the confirmed terminal value, and `'active'` was NEVER observed live (spec example only) — replacing the earlier claim that mixed the spec example with live values.
- **`get_data_extract` now accepts an integer `extract_id` (re-audit release blocker; live-verified 2026-06-05).** Live extract ids are integers (`list_data_extracts` returns e.g. `479737`), so a model relaying an id from the list call passed an int and the tool rejected it at the parameter boundary with a pydantic `string_type` error before any request was made. The tool parameter is widened to `int | str` and coerced to a string for the URL path; `GetDataExtractParams.extract_id` gains a before-validator that coerces an int to str (the path-safety regex still applies; a bool is not treated as an int). Verified end-to-end through the FastMCP tool boundary: an int id now returns the correct record. The `list_data_extracts` smoke check was upgraded from `resp is not None` to an envelope-unwrap reconciliation — `total_extracts` must be the integer envelope `size`, every returned row must be an unwrapped extract dict carrying an `id` (never the leaked `{results,size}` envelope), and `total_extracts >= page_row_count` (size is the cross-page grand total) — so a regressed unwrap that left the whole envelope as one bogus row would now fail instead of passing on a 200.
- **Device-surface compliance and severity legends reconciled with the authoritative signals (re-audit cluster device-surfaces; live-verified 2026-06-05).** (N2) The legacy device-level policy-status string (e.g. `"non-compliant"`) can contradict the authoritative `compliant` boolean: live, a device with `compliant=true` and 13 pending policies still reports the string `"non-compliant"`, and fleet-wide the legacy axis read 175 non-compliant while the authoritative axis read 129. The raw strings are kept (no rename/drop), but each contradicting surface now carries a reconciling `metadata.field_notes` entry pointing to the authoritative rollup/boolean: `device_detail.core.status` → `compliance.device_compliant`; `list_devices.devices[].policy_status` → `device_detail`/`device_health_metrics`; `device_health_metrics.policy_execution_breakdown` → `compliance_breakdown`. (N10) `device_detail`'s two per-policy breakdowns — `compliance.policy_status_counts` (from `policy_status[]`) and `policy_assignments.status_breakdown` (from `server_policies[]`) — are computed from different upstream arrays and can differ by a policy or two (live: 31 vs 30); the `status_breakdown` legend now explains the two source arrays so the model knows which to cite. (N4) `search_devices`'s description and `docs/tool-reference.md` dropped the false guarantee that "every returned device has at least one missing patch at that severity" (false on ~41% of live `critical` results) while keeping the correct `pending_patches`-scoping disclaimer. (N5) ADS/saved-search device results (`advanced_device_search`, `get_saved_search_results`, `get_cached_search_results`, `run_saved_search`) now carry a `metadata.field_notes.outstanding_patch_severity` legend (and `advanced_device_search`'s description states it) distinguishing the string `'none'` (assessed, no outstanding patches — clean) from JSON null/absent (device not yet assessed — unknown, NOT clean); live distribution confirmed both states present. All legend-only — raw values pass through unchanged; no tool counts change.
- **Policy-domain projection re-audit fixes (audit; live-verified or spec-attributed 2026-06-05).** Seven items from the re-audit final list. (1) **banner_stats unit legend** — `policy_history_detail` and `policy_runs_for_policy` now attach a `metadata.field_notes` legend stating that `banner_stats.policy_success_rate` is a percentage in the 0–100 range, NOT a 0–1 fraction (live-verified; observed values `0.0`/`60.0`/`100.0`), and that `total_policies_applied`/`total_successful_devices` are plain counts — so the model stops reading the rate as a fraction or a count (baseline finding 22). (2) **`get_patch_tuesday_readiness` pending-approval count** — the count keyed on `status in ('pending','Pending')`, but the decision axis is `manual_approval` (per #154: True=approved, False=rejected, null=awaiting decision); the count is re-keyed on `manual_approval is None`, and the compound test fixtures that encoded the wrong `status:'pending'` assumption (the #132 trap) were corrected (baseline finding 51). The exact `status` value an awaiting row carries remains unobserved live — the later issue-#165 verification (see above) found `status` holds the decision outcome `approved`/`rejected` on decided rows and withdrew any specific awaiting-value claim. (3) **`policy_catalog` phantom `next_run`** — the projection read `next_run`, a key the `/policies` list endpoint never returns (confirmed absent live), emitting a confident `next_run:null` that read as "nothing scheduled"; it is removed and replaced by the spec-defined `next_remediation`, surfaced only when present, with a legend warning that absence does not mean unscheduled (per spec, not observed live on this tenant) (finding N8). (4) **`policy_runs_v2.result_status` semantics** — the description now states the filter is any-device-with-this-outcome (live-verified: `result_status='failed'` returns runs with 1 failed device alongside 200+ not-failed, and a run can match multiple statuses) (finding N7). (5) **`search_policy_windows(recurrences=)` case** — the spec declares an UPPERCASE enum; tokens are now coerced to uppercase before sending (case-insensitive accept) so a lowercase token can no longer silently match zero windows (spec-attributed, not live-verified — tenant had 0 windows) (finding N11). (6) **`create_policy_window` dtstart description** — the `use_local_tz=true` case is now qualified as per spec/unverified-live (the controlled-object probe used `use_local_tz=false`), matching the workflow legend's provenance discipline. (7) **policy-history test fixture** — the `_POLICY_RUNS` fixture gained the `device_count` field the projection surfaces and the legend depends on (captured shape: per-outcome device counts sum to `device_count`, live-verified across 8 runs), with an assertion exercising the sum.
- **Re-audit legend/projection corrections across packages, worklets, audit-v2, vuln-sync, and the patch-readiness compound (re-audit 2026-06-05; all read-side items live-re-verified).** (1) **Package `severity` legend.** `low` was reclassified from `spec_only_unverified` to `observed_live` in the shared `_SEVERITY_FIELD_NOTE` and both package tool descriptions — a fresh org-package probe returned `low` in the live severity distribution (spec-only set is now `none`/`unknown`). (2) **`search_org_packages` page-scoped count.** The endpoint returns a bare list with no total, so the prior `total_packages` (which fell back to the page length, e.g. 500, while >1000 packages exist) was relabeled `returned_package_count` and accompanied by `metadata.pagination` (`page`/`page_size`/`upstream_total`/`has_more`) and a field-note — a full page now signals more pages instead of masquerading as a fleet-wide total. (3) **Worklet detail safety flag.** `user_interaction_required` (a live-present unattended-execution safety flag, observed on 10/60 worklets) was added to the `get_worklet_detail` projection allowlist; it had been silently dropped. (4) **`audit_events_ocsf` event identifier.** The projection read a non-existent top-level `uid` (always null); it now surfaces the real `_id` plus `metadata.uid`. (5) **`investigate_noncompliant_device` prompt.** Rewrote the step that told the model to filter packages on the phantom `patch_status` field (removed by the #159 projection fix) to use the real `installed` boolean and `severity`. (6) **`get_patch_tuesday_readiness` severity legend.** Aligned the compound description to the full value set the prepatch projection emits (`critical/high/medium/low/none/no_known_cves/unknown`) and corrected the false "null when unrated" claim — the projection emits the string `unknown`, never JSON null. (7) **`get_action_set_detail` status provenance.** The legend had claimed `active`/`ready`/`building` were all "observed live"; only `ready` was observed on this tenant (`active` is the spec example, `building` is the wrapper's upload default) — provenance is now stated honestly per value. (8) **`user_access` audit-category provenance.** Corrected the comment/legend that lumped `account_change` and `user_access` together as "spec-example derived": `account_change` has a spec example, `user_access` does not (it is an inference) — labeled accordingly. Unit fixtures corrected to captured live shapes (worklet `device_type` is a list `['SERVER','WORKSTATION']`, not the scalar `"endpoint"`; OCSF event identifier is `_id`+`metadata.uid`, not top-level `uid`); smoke upgraded to assert the page-scoped count and truncation signal on `search_org_packages`.
- **`device_detail` and `get_device_full_profile` stopped surfacing phantom keys; `devices_needing_attention` and `search_devices` got real triage signal (audit; live-verified 2026-06-05).** (1) `software_preview` dropped an always-null `status` field (no such key exists on `/servers/{id}/packages` items) and now projects the real per-package signals — `installed`, `ignored`, `severity`, `agent_severity`, `cve_score`, `cves`, `requires_reboot`, `deferred_until`. Observed severity vocab: `critical`/`high`/`no_known_cves`/null; `agent_severity` is surfaced raw (per spec it may be a text severity or a numeric CVSS score). (2) `pending_commands` was reading three keys that don't exist on the queue item (`command`/`scheduled_time`/`status` — every queued command came back null); it now maps the live Command fields (`command_type` from `command_type_name`, `scheduled_time` from `exec_time`, plus `policy_id`/`args`/`response`). The command vocabulary is non-exhaustive (kept raw). (3) `policy_assignments.status_breakdown` was emitting raw integer codes (`{"1": 17, "2": 13}`) with no legend; a per-policy crosstab confirmed `server_policies[].status` is the same `0 needs_remediation` / `1 up_to_date` / `2 pending` enum as `policy_status[].status` (all three values observed live), so it now decodes to labels. Server groups were a list of integer IDs that the projection tried to read as `.name` objects (always empty); they now surface as `server_group_ids`. (4) `devices_needing_attention` now carries the per-policy `severity`, failure `reason`, and `policy_create_time` the report DTO exposes (present on every live entry; observed severities unknown/critical/high) so triage no longer loses the priority signal. (5) `search_devices` documents that per-device `pending_patches` is the all-severity outstanding total, not the severity-filtered subset. The compound `get_device_full_profile` forwards the corrected `pending_commands`/`policy_assignments` verbatim, so it is fixed by the same projection change. Unit fixtures rewritten from the live (sanitized) shapes (integer policy status, integer group IDs, no package `status` key, `command_type_name`/`exec_time` queue items).
- **Reports tools distinguish patch severity states and explain compliance (audit cluster reports).** Live-verified 2026-06-05. (1) `prepatch_report` no longer collapses `no_known_cves` (patches carry no associated CVE — benign) into `unknown` (severity undetermined): the per-device `highest_severity` keeps them as separate values, and the wrapper's recomputed `summary` now has a distinct `no_known_cves` bucket (the raw upstream summary already carried separate `no_known_cves`/`unknown` counters and is still passed through verbatim under `api_summary` — only the per-device projection and the recomputed summary had been folding them). A `metadata.field_notes` legend plus the tool description state the vocabulary. (2) `prepatch_report` documents that its `compliant` boolean follows the platform rule (a device is non-compliant only when a policy needs remediation; pending work alone does not count against compliance, consistent with #149/#155) — the boolean is the upstream device value, passed through raw, so the model no longer treats a `compliant:true` device with pending patches as a contradiction. (3) `noncompliant_report` now surfaces each failing policy's `reason_for_fail` (upstream failure text, truncated past 2000 chars), `severity`, `type`, and a `package_count` instead of only id+name, so the model can state why a device is non-compliant and prioritize (live-verified these fields are populated upstream). (4) Clarified that `prepatch_report.total_pending_patches` is an upstream-reported relabel whose unit the spec does not state and whose per-severity buckets are not guaranteed to sum to it.
- **Policy-execution timeline and per-device run results are now self-describing (audit clusters; live-verified 2026-06-05).** (1) `policy_execution_timeline` previously labeled any run with no successes and no failures as status `unknown`/null and dropped the `remediation_not_applicable` (and `blocked`) device counts entirely — so a run that completed as an all-not-applicable no-op gave the model zero signal and read as ambiguous or failed. Each execution now groups its `pending`/`success`/`failed`/`not_included`/`remediation_not_applicable`/`blocked` values under `device_outcomes` (device counts per outcome, not run statuses — they sum to `device_count`), and a `metadata.field_notes` legend plus the tool description state that a run with no successes or failures but nonzero pending/not-included/not-applicable is a benign no-op or still in progress, not an error. (2) `policy_health_overview`'s run-level `status_breakdown` catch-all bucket is renamed from the opaque `unknown` to `no_success_or_failure` and legended for the same reason. (3) `policy_run_results` now carries the same `metadata.field_notes` exit-code legend already shipped for `policy_run_detail_v2`: `exit_code` is the raw process exit code (0 = success; negative values on Windows are NTSTATUS codes as signed 32-bit ints, e.g. `-1073741502` = 0xC0000142 STATUS_DLL_INIT_FAILED; when null it falls back to the Automox internal `error_code`, a different namespace), and `result_status` is a lowercase per-device outcome string. Raw values are preserved for fidelity; no tool counts change.
- **Package tools no longer advertise or emit phantom fields, and `severity` now carries a vocabulary legend (audit cluster: packages).** Live re-probe 2026-06-05 confirmed, per endpoint, that the `/servers/{id}/packages` and `/orgs/{id}/packages` responses each lack `status`/`patch_status` and `awaiting` (checked across 800+ org packages and the device inventory). `list_device_packages` was forwarding `pkg.get("status") or pkg.get("patch_status")` — a falsy-drop chain over fields that never exist — and its description claimed it "Returns ... patch status"; `search_org_packages` projected a nonexistent `awaiting` output key. Both phantom projections are removed: install state is conveyed by the real `installed` boolean, and `awaiting` remains a correct request-only filter (per spec: `awaiting=1` = available-but-not-installed, `awaiting=0` = installed). The same probe also showed `device_count` is absent from the live org Packages DTO (the org endpoint returns the same per-package shape as the device endpoint, not an aggregated rollup), so the dead `device_count` projection on `search_org_packages` was removed as well. Both tools now attach a `metadata.field_notes.severity` legend and the descriptions state the verified vocabulary: critical/high/medium/no_known_cves and JSON null observed live, with low/none/unknown present in the spec enum but unobserved on the probed tenant — JSON null means no severity assessment was recorded (not a safety claim) and no_known_cves means scanned with no known CVEs, so the model stops guessing the difference. Unit fixtures rewritten from invented shapes to captured (sanitized) live DTOs.
- **Vuln-sync remediation tools now label the coded status/severity strings the model previously received bare (audit findings 35–37).** `get_action_set_solutions` gains a `metadata.field_notes` legend for the three coded fields the API types as bare strings with no enum. Per-vulnerability `severity`: `critical` was observed live, consistent with the lowercase patch-severity scale topping at `critical` (not the capitalized OCSF Low/High/Critical/Fatal scale), but the full value set and ceiling were not confirmed, so the scale stays spec-derived/unverified-live and the model is told to treat severity as the source-reported rating and cross-check CVSS rather than assert a ceiling. Per-device `status`: observed live as `not-started` (the spec's only example, `pending`, was not seen live); the legend reports the observed value and flags the value space as open rather than inventing siblings. Solution-level `status` (defined in the spec for the rapid7/unmatched sub-types) was not present on the live rapid7 solutions, so the legend marks it spec-defined/not-observed-live. `get_action_set_detail` gains a `status` legend stating the lifecycle vocabulary observed live (active/ready/building) while flagging that the spec defines no enum and the terminal value is unconfirmed. Tool descriptions updated to point at the legends; the prior invented `_SOLUTIONS` unit-test fixture is replaced with a sanitized live capture (rapid7-solution shape) plus a spec-derived automox-patch entry for sub-type coverage. Raw values pass through verbatim — legend-only, no projection mutation.
- **Policy-window projections now label verified vocabularies and units instead of forwarding ambiguous raw values (audit clusters 10–11).** `create_policy_window`/`update_policy_window` no longer claim generic "RFC 5545 RRULE" — the descriptions and the `rrule` parameter now state the validator-enforced grammar (recurrence=once requires `FREQ=DAILY;UNTIL=YYYYMMDDTHHMMSSZ`; recurrence=recurring requires `FREQ=YEARLY`+`BYMONTH`+`BYDAY` only; `FREQ=WEEKLY` is rejected with a 400), preventing the model from generating rrules the upstream refuses. `get_policy_window`/`search_policy_windows` now emit a `metadata.field_notes` legend documenting that `status` is lowercase `active`/`inactive` and `recurrence` is UPPERCASE `ONCE`/`RECURRING` on read (while create/update accept lowercase), and that `dtstart`'s trailing `Z` is literal UTC only when `use_local_tz=false` — when `use_local_tz=true` the same wall-clock is applied in each device's local timezone, so the model no longer misreads the `Z` as UTC. The scheduled-windows tools now note that `start`/`end` are derived occurrence times (the window stores `dtstart`+`duration_minutes`+`rrule`, with no stored start/end). `search_policy_windows` pagination metadata now preserves a genuine zero count (`total_elements`/`total_pages`, and `has_more` when `page`/`size` are supplied) instead of dropping it on an empty result set via a falsy-`0` `or`-chain. All vocab/unit claims live-verified 2026-06-05 via an authorized controlled-object oracle; the `use_local_tz=true` timezone semantics are labeled spec-only/unverified.
- **Data-extract tools surfaced fictional or undefined fields and mis-read the API's response shape (audit).** `list_data_extracts` now unwraps the `{"results": […], "size": N}` envelope the API actually returns (live-verified 2026-06-05, same class as the #154 approvals fix) — previously the whole envelope was wrapped as one bogus row, so every list returned a single junk entry — and drops the phantom `name`/`file_size` keys that never existed on the record. `get_data_extract` now reads the real `download_expires_at` key (it was reading a non-existent `expires_at`, so link-expiry never populated) and drops phantom `file_size`/`row_count`. Both now surface the `is_completed` boolean as the reliable readiness oracle and label `status` against the spec enum (`queued|running|complete|failed|canceled|expired`). `create_data_extract` no longer invents the out-of-enum status `"pending"` and handles the array response the spec documents (per spec; the POST is a write so this path is unverified live, with a single-mapping fallback retained). A `metadata.field_notes` legend records that `has_download_url` (not a set `download_expires_at`) is the reliable can-download signal — on the expired records observed live the download link was gone (`download_url` null) regardless of the expiry timestamp. Fixtures replaced with the sanitized live shape (integer ids, the envelope, real keys).
- **Splashtop status tools now document their booleans (audit).** `splashtop_device_status` states that `installation_status` and `registration_status` are independent (a device can be installed but not yet registered) — attributed to the spec `DeviceStatusResponseDto` since installing Splashtop to verify the derivations would be a write, and added as a `metadata.field_notes` legend beside the verbatim payload. `splashtop_session_status` states `can_start_new_session` reflects capacity only (true when `current_sessions < max_sessions`, per the spec examples) and that attended-access consent is a separate precondition — so the field alone does not mean a session can begin.
- **Compliance semantics corrected in two aggregate views (audit; semantics confirmed with maintainer).** (1) `device_health_metrics` counted any device with `pending: true` as non-compliant — contradicting the platform rule verified in the 2.0.x compliance work (a device is non-compliant only when at least one policy needs remediation). It now trusts the upstream `compliant` boolean, exposes the full split as `compliance_breakdown`, and tracks pending work separately as `devices_with_pending_policies`. (2) `policy_compliance_stats` dropped the `pending` count that `/policystats` returns (live-verified 2026-06-05), so a policy with 2 compliant / 0 noncompliant / 166 pending read as "100% compliant over 2 devices". Pending now rides along per policy and overall (`pending_devices`, `pending_rate_percent` over all targeted devices); `compliance_rate_percent` stays computed over evaluated devices but is **null** (not a misleading 0%) when nothing has been evaluated, and `metadata.rate_semantics` states the rule. `policy_type` surfaced per row. Fixture updated to the live key shape (`noncompliant`, `pending`).
- **`patch_approvals_summary` no longer silently reports zero approvals — every approval was being dropped by an envelope mismatch.** `/approvals` returns a `{"size": N, "results": [...]}` wrapper (per `components/schemas/Approvals`; envelope confirmed live 2026-06-05), but the workflow required a bare Sequence, so a conforming response always became `[]` — the tool (and `get_patch_tuesday_readiness`, which consumes it) reported an empty approvals queue regardless of reality. Same class as the #132 envelope bugs, hidden by a fixture invented in the code's own image. Also fixed in the same pass: the per-approval projection read five keys that don't exist on the documented record (`title`/`severity`/`device_count`/`created_at`/`deadline` — every value was null); it now projects the real shape (`title` from `software.display_name`, `software.version`/`os_family`, CVE ids, the policy block, and `manual_approval`: true = approved / false = rejected / null = awaiting decision). The upstream record has no severity field, so `severity_breakdown` buckets those as `unspecified` instead of conflating them with a literal "unknown". Fixtures rewritten to the spec envelope shape.
- **Schedule bitmasks decoded in catalog views; worklet catalog projects its real fields (audit clusters 5 + 8).** (1) `policy_catalog` and `get_patch_tuesday_readiness` rows now carry `schedule_days_decoded` next to the raw `schedule_days` bitmask (reusing the decoder `describe_policy` already had), and both tool descriptions note that `schedule_time` is a bare HH:MM string with no timezone marker. (2) The worklet catalog projection read a `category` key that does not exist on live `/wis/search` items (verified 2026-06-05 — items carry plural `categories`), so every catalog row showed a null category; it now projects `categories` (with legacy-singular fallback) plus the trust/availability signals the projection silently dropped (`verified`, `access` tier, `license_required`, `language`, `version`, `device_type`). Worklet fixtures updated to the captured live shape.
- **Policy-run outcome counts and exit codes are now self-describing (audit clusters 3–4).** Live-verified 2026-06-05: (1) the v2 run records' `pending`/`success`/`failed`/`not_included`/`remediation_not_applicable`/`blocked` fields are **device counts per outcome**, not run statuses — bare keys like `success: 13` invited misreading, so `policy_runs_v2`/`policy_runs_for_policy`/`policy_history_detail` now group them under `device_outcomes` (and surface the previously-dropped `device_count` total). (2) `policy_run_detail_v2`'s per-device `exit_code` is the raw process exit code from the policy script — 0 = success, negative values on Windows are NTSTATUS as signed 32-bit ints (observed live: `-1073741502` = 0xC0000142 STATUS_DLL_INIT_FAILED) — now explained by a `metadata.field_notes` legend and the tool description. (3) `list_events` documents that `data.status` on policy/patch events is the same raw exit code, arriving as string **or** int.
- **`list_org_api_keys` no longer reports zero keys when the org has them, and `get_user`/`get_account_user` close two account-security projection gaps (re-audit cluster account-security; live-verified 2026-06-05).** (1) `list_org_api_keys` assumed `GET /orgs/{id}/api_keys` returns a bare list, but the endpoint returns a `{"results": [...], "size": N}` envelope (live-verified: `size=21`, 21 results) — the same envelope class as the #154 (`/approvals`) and #163 (`/data-extracts`) fixes — so a conforming response always collapsed to zero keys. The workflow now unwraps the envelope, projects the real per-key fields (`is_enabled` — the live DTO key, NOT the previously-read phantom `enabled` — plus `id`/`name`/`created_at`/`expires_at`), drops the embedded `user` contact blob to stay lean, and surfaces the envelope `size` as `metadata.total_size` for count reconciliation. The invented bare-list unit fixture (the #132 trap) is replaced with a captured sanitized `{results,size}` payload, and the smoke assertion was upgraded from `resp is not None` to envelope reconciliation (`total_keys == size`). (2) `get_user` re-projects each nested `orgs[]` object through an allowlist (`_USER_ORG_FIELDS`, mirroring `_ZONE_FIELDS`) so a populated per-org `access_key` (and `saml`/`metadata` config blobs) is never forwarded into model context; `plan` is kept so the existing `orgs[].plan` legend stays meaningful. (The `/users` endpoint is scope-gated on the audit key, so the no-`access_key` guarantee is implemented defensively rather than live-confirmed.) (3) The `get_account_user` `two_factor_authentication` field note and tool description were rewritten: the field returns the literal string `"disabled"` when 2FA is OFF (re-audit-observed live), so the prior framing ("a string value means 2FA of that type is configured") would have a model read `"disabled"` as a configured 2FA type — the opposite of the truth. The legend now enumerates `"disabled"` = off (live-verified), other strings (e.g. `email`/`google`, per spec) = configured type, and keeps the null/absent ambiguity note.
- **`audit_events_ocsf` no longer forces the model to decode raw OCSF plumbing (audit finding cluster 2).** Three changes, all live-verified 2026-06-05: (1) event `time` arrives from the upstream as **epoch seconds** (a float — despite the OCSF standard specifying milliseconds); the projection now converts it to an ISO 8601 UTC string, with a defensive milliseconds branch for values too large to be seconds. (2) `severity`/`status` string labels are filled in from the `severity_id`/`status_id` integer enums (spec `x-enumDescriptions`) when the upstream omits the strings — live events sometimes carry only the ids, and these OCSF integers mean something entirely different from the `/servers` policy-status enum (OCSF: 1=success, 2=failure). (3) The tool description documents both scales. Test fixture updated from invented ISO-string times to the captured live shape.
- **`get_device_by_uuid` no longer returns the raw `/servers/{id}` payload unexplained — it was the unfixed twin of the `device_detail` defects below.** The tool returned the same ServerWithPolicies DTO as `device_detail` but verbatim: integer policy codes with no legend, the unit-less (and spec-misdocumented) `uptime`, and no compliance projection. Found by a 12-domain projection audit; all three findings adversarially verified. The raw dict now passes through a shared enrichment (`enrich_raw_device_payload`): each integer policy code gains a `status_label` sibling (raw code kept for fidelity), `uptime` is replaced by `uptime_minutes`, and the device-level `compliance` rollup is attached. The tool description also no longer claims a "Server Groups API v2" lookup — it has used the canonical `/servers/{id}` endpoint since the #92 fix. Smoke now asserts every integer policy code carries a label and the unit-less key is absent.
- **Per-policy status codes in `device_detail` are now translated instead of passed through raw.** `GET /servers` `policy_status[].status` is an integer enum — `0 = needs_remediation`, `1 = up_to_date`, `2 = pending` (confirmed against the Console API spec and cross-checked live against the `status.policy_statuses[].compliant` booleans: code 1 is the only value paired with `compliant: true`). The summarizer previously stringified the integers verbatim (`"1"`/`"2"`), forcing the model to guess a mapping — and in observed use it guessed one that inverted compliant and non-compliant. Worse, code 0 (needs remediation — falsy) fell through a truthiness chain to absent alternate keys and surfaced as `"unknown"`, so the one state that demands action was the one reported least clearly. The mapping is applied in the policy-entry summarizer, not in the generic status normalizer, because other Automox enums reuse these integers with different meanings.
- **`uptime` renamed to `uptime_minutes` in `device_detail` — the public spec's unit is wrong.** The Console API spec describes `Server.uptime` as "measured in seconds", but live verification against known device boot times (2026-06-04) shows the value is **minutes**, sampled at the device's last full scan — so it can also lag the current boot session. The unit-less raw key invited bad inferences (an observed session read ~6.7k minutes ≈ 4.7 days as possibly "~9 months of uptime"). The projection now emits `uptime_minutes` as an integer, and the tool description carries the sampled-at-last-scan caveat.
- **Account- and server-group tools now label opaque / unit-silent fields so the model stops confabulating (audit cluster account-groups).** `list_server_groups` / `get_server_group` annotate `refresh_interval` as **minutes** via `metadata.field_notes` (live-verified 2026-06-05: console 24h/4h scan cadences read back as `1440`/`240`; spec range 240–1440), and the `create_server_group` / `update_server_group` write params now state the minute unit on the model-facing schema (previously a bare integer — an off-by-60× risk). `get_account_user` documents that a null/absent `two_factor_authentication` is **ambiguous** (per spec null means disabled, but that was not live-verifiable and the field is non-required — null/absent may mean disabled *or* not-reported) rather than implying a clean 2FA boolean. `get_user` notes that `orgs[].plan` is a spec-only billing slug (`basic`/`manage`/`tier3`, unverified live, absent on some tenants) and is a distinct vocabulary from `list_organizations`' `tier` — the model is told not to reconcile or rank them. `list_organizations` no longer advertises "feature-tier checks": its `tier` slug has no defined ordering and is absent on some tenants (live-verified: this tenant returns no `tier` field at all), so the description steers the model away from inferring a paid-plan / capability ranking. Projection values are unchanged (raw fidelity preserved); the fixes are description/legend-only.
- **`audit_events_ocsf` no longer silently returns zero events when filtered by category.** The upstream OCSF audit events carry no `category_name` field (verified live 2026-06-05 across every returned event) — only an integer `category_uid` that, live-confirmed, maps 1:N across categories (`category_uid=3` covers BOTH Authentication and Entity Management). The prior client-side `category_name` equality filter matched the absent field, so it zeroed every result and made a model conclude "no authentication/web-resource activity" on dates that had it (reproduced live: a `web_resource_activity` filter that should return 7 events returned 0). Category filtering is now applied against the event `type_name` prefix (the string the upstream actually populates: "Authentication:", "Entity Management:", "Web Resources Activity:" — colon+space boundary, live-verified; `account_change`/`user_access` prefixes are spec-derived and labeled unverified-live). An unmappable token no longer zeroes the result — it leaves events unfiltered and sets `metadata.applied_filters.category_name_matched=false`; `events_before_filter` is retained so an empty filtered result is distinguishable from no activity. The tool/parameter descriptions and a `metadata.field_notes` legend state all of this. The legend also notes that `category_uid`/`type_uid`/`class_uid`/`activity_id` are raw OCSF taxonomy integers with no decode table in the upstream spec (so `type_name`/`activity` are the reliable human-readable signals) and that the `date` parameter's timezone boundary is unspecified by the upstream. The unit fixture was rebuilt from a sanitized live capture (no invented `category_name` key; `category_uid=3` correctly shared by Authentication and Entity Management) so the test exercises the live contract rather than a fictional field.

- **`verify-publish` no longer loses the race to PyPI index propagation (CI only).** The v2.0.3 run failed despite a healthy publish, for two compounding reasons: uv caches simple-index responses, so after a too-early first attempt every retry replayed the cached "no such version" miss instead of re-checking PyPI; and the retry window (6×20s ≈ 2 min) was shorter than occasional index-propagation lag. The install check now passes `--refresh-package automox-mcp` and retries for up to ~15 minutes (30×30s; job timeout raised 10→20 min). The loop still exits on the first success, so a normal release pays nothing — the ceiling only spends free runner minutes on slow days, instead of attended minutes diagnosing and rerunning a red release.

## [2.0.3] - 2026-06-04

### Changed

- **ADS-family 403s are now self-diagnosing.** The upstream Server Groups v2 search endpoints return a bare `403` that is indistinguishable from an RBAC denial, so callers (and models) chase permissions instead of the usual fix. The search/saved-search/assignments workflows now append a hint to any 403 — global/account keys behave inconsistently on these endpoints while org-scoped keys work reliably; try an org-scoped key for the target org (zone Settings > Secrets & Keys) — at the exact failure point, with no configuration to declare or drift. The metadata endpoints (`get_searchable_fields`, `get_search_scopes`, `get_device_metadata_fields`) are deliberately excluded: they accepted either key type throughout, so a 403 there means something else. (A declared `KEY_SCOPE` env var was considered and rejected — users who don't know their key type would set it wrong, and it drifts on key rotation.)
- **README now explains the two API key types, not just which to pick.** Added an org-scoped vs global/account key comparison (scope, where each is created, tool coverage) to the credentials section, a symptom line (403 on the search family while reads work elsewhere usually means the key, not permissions), and a key-type hint in `.env.example` — so a holder of a global key can recognize it and mint the right one instead of just being told "use org-scoped."
- **Documented Advanced Device Search key behavior and the `TAGS` search scope.** Observed live (2026-06-03/04): global/account-scoped API keys behave **inconsistently** on the Server Groups API v2 search endpoints (`advanced_device_search`, `device_search_typeahead`, saved-search CRUD, `list_searches_for_device`, `get_device_assignments`) — a full-admin account key 403'd uniformly across all orgs on day one, then (untouched) worked in exactly one org a day later while still 403ing elsewhere — whereas a freshly-issued org-scoped key worked immediately and reliably. Mechanism unconfirmed upstream (an interim revision claimed the endpoints flatly "only accept org-scoped keys"; the observation matrix in `docs/api-coverage.md` replaces that overclaim). The README previously claimed "both global and org-scoped API keys work"; it now recommends an org-scoped key and lists the affected tools. The `advanced_device_search` description also now shows that tag search uses scope `TAGS` (not `DEVICE`): `{"scope": "TAGS", "field": "tag", "operator": "IN", "values": [...]}` — confirmed live against a known tag census.

## [2.0.2] - 2026-06-03

### Security

- **HTML sanitizer now suppresses the text content of elements carrying a dangerous attribute.** `_HTMLTextExtractor` detected `on*` event handlers and `javascript:`/`data:` URLs in `href`/`src`/`action` but took no action — it dropped the tag (as it does for any tag) while still emitting the element's inner text. The dangerous *value* never reached output (attributes are never emitted), so impact was limited to defence-in-depth, but the detection was effectively dead. The extractor now tracks suppression with a `(tag, skipping)` stack that correctly releases on the matching end tag, skips void elements (`<img>`, `<br>`, …) that have no end tag, tolerates unclosed inner tags, and relies on `HTMLParser` CDATA mode for `<script>`/`<style>`. (The obvious one-line `_skip_depth += 1` fix was rejected — it leaks skip state on non-`script`/`style` tags and self-closing tags, silently swallowing all trailing text.)

### Fixed

- **`preview_policy_device_filters` mis-reported every result and 500'd on filter-only targets — both fixed.** Verified live (2026-06-03): (1) The endpoint returns a `{"results": [...], "size": N}` envelope, which `extract_list` didn't recognize — it wrapped the whole envelope as a single device and reported `total_devices: 1` for *any* result set (a 14-device group and its 6-device filtered subset both came back as "1"). The wrapper now parses `results`/`size` directly, falling back to the bare-list / `data` shapes. (2) A filter-only request (`device_filters` with no `server_groups`) and an empty request both return an opaque upstream HTTP 500; the wrapper now pre-empts them with actionable guidance ("pass the `server_groups` this policy targets…"). Confirmed live that `device_filters` **are** applied within a `server_groups` scope — a `tag` clause narrows a group's set to exactly the tagged devices — so previewing a tag-targeted policy works when the target groups are supplied. (This corrects an earlier note that the endpoint was simply broken: it works when `server_groups` is present.)
- **Policy `device_filters` no longer silently dropped — wrong-shape clauses are rejected, and structured filters are auto-enabled on all policy types.** Three issues, all verified against the live tenant (2026-06-03): (1) The model-facing guidance resources (`resource://filters/syntax` and the policy how-to) documented filters as `{"type": "tag", "tag_name": "..."}`, but the API uses `{"field", "op", "value"}` (fields `tag`/`ip_addr`/`hostname`/`os_family`/`os_version_id`/`serial_number`/`organizational_unit`, singular; ops `in`/`not_in`/`like_any`) and **rejects the legacy shape with HTTP 400** — every real stored policy uses the `{field, op, value}` form. Both resources now document the correct shape. (2) `_normalize_device_filters` forwarded any mapping clause verbatim without validation, so a wrong-shape filter reached the API as an opaque 400; it now validates clause shape locally and rejects the legacy `{type, tag_name}` form with an actionable message. (3) `device_filters_enabled` (which the API requires for filters to take effect — all live policies carry it `True`) was only auto-set for `patch` policies; structured filters on `custom`/worklet and `required_software` policies shipped with the flag unset, so a tag filter could be present-but-disabled and the policy would target every assigned group. The flag is now auto-set for all policy types when filters are present. (Previewing the resulting targeting: see the `preview_policy_device_filters` entry above.)
- **`docs/tool-reference.md` Table of Contents counts and anchors corrected.** The TOC listed Device Management as 9 tools (header says 11) and Vulnerability Sync as 7 (header says 9); the stale counts also broke the in-page anchor links. The section headers — validated against the registered tool set by `test_doc_tool_counts.py` — were already correct.
- **`create_policy`/`update_policy` schedule-days error message no longer advertises an unsupported range.** The "Unrecognized day name" message offered numeric indexes "0-6 or 1-7", but `_normalize_schedule_days_input` accepts 0–6 only (1–7 was intentionally removed for its ambiguous Monday/Sunday mapping). Dropped the "or 1-7" clause.

### Changed

- **`preview_policy_device_filters` description and smoke coverage now reflect the verified contract.** The tool description and `docs/tool-reference.md` state that `server_groups` is required when `device_filters` is provided (pass the groups the policy targets; clauses apply within that scope). The smoke suite's preview check now asserts correctness instead of "got a response": the reported `total_devices` must match the returned device list (catches the envelope-wrapped-as-one-device regression), and a filter for a nonexistent tag must narrow the group scope to exactly 0 devices (catches a silently-ignored filter).
- **Code-quality cleanup (CodeQL + AI code-scanning findings), no behavior change.** Removed unused module-level `logger` bindings across 18 tool modules and a dead instruction-strip allowlist superseded by the preserve-list denylist; consolidated redundant/duplicate imports (`json` hoisted in `schemas.py`, `asynccontextmanager` in `server.py`, dead local re-imports in `utils/tooling.py` and `workflows/devices.py`); parenthesized two implicitly-concatenated multi-line strings inside reference list literals to make intent explicit. Added a regression test for the `list_device_packages` auto-pagination safety cap (`_MAX_PACKAGE_PAGES`) — the `metadata.complete = False` truncation signal was previously unverified.

## [2.0.1] - 2026-06-02

### Fixed

- **`advanced_device_search` was broken three ways — now filters correctly.** (1) The Server Groups v2 search endpoint requires `organizationUuids` in the request *body* (the org UUID in the path is not enough); without it every call returned `400 "organizationUuids required"`. (2) Filter criteria must sit at the body top level under `filters` — the wrapper nested them under a `query` key, which the endpoint *silently ignores*, returning the entire fleet instead of the filtered set. (3) The page-size parameter is `size`, not `limit`. The response is also a Spring `Page` envelope (`content`/`total_elements`), so `extract_list` was wrapping the whole envelope as one bogus device. All verified live (e.g. an `osFamilyName EQ Linux` filter now returns 1 device, not the unfiltered 227). The model-facing `query` dict now carries a `filters` list — see the updated tool description.
- **`create_saved_search` / `update_saved_search` returned HTTP 500 on every structured query.** Upstream expects the search spec wrapped in a `search` envelope carrying `organizationUuids`, not a top-level `query` key. `create_saved_search` now builds that envelope (caller-supplied `organizationUuids` preserved). **`update_saved_search` is now read-modify-write:** the upstream `PUT` is a *full replace* and 500s on a partial body, so a name-only or description-only update would have failed even with the envelope fix — the wrapper now fetches the existing record, overlays the provided fields, and re-`PUT`s the complete object. Verified live: create → name-only update → delete all succeed.
- **`device_search_typeahead` returned `400` on every call.** Same `organizationUuids`-in-body requirement as `advanced_device_search`, plus the field selector is `fields` (an array), not `field` (singular) — the wrapper sent neither correctly. The model-facing `field` stays singular and is wrapped into the one-element array the endpoint expects, with `organizationUuids` injected; the `content` page envelope is now parsed. Verified live (returns suggestions). Found by the hardened smoke suite below.
- **Smoke suite now asserts correctness, not just "got a response" (test hardening).** A read-only smoke pass marked a tool PASS on any non-error reply, so the contract bugs above were invisible to it. `advanced_device_search` now asserts a filter *narrows* the result vs. unfiltered (catches the silent whole-fleet return); `list_device_packages` asserts `metadata.complete` (catches truncation); a self-cleaning `create → update → delete` saved-search round-trip catches the write-path 500s — **this round-trip caught the `update_saved_search` partial-body 500, and exercising the suite caught the `device_search_typeahead` `400`.** `preview_policy_device_filters` now passes a valid `server_groups` target (an empty body 500s upstream). Account-admin tools (`list_users`, `get_account`, `list_account_rbac_roles`, `list_global_api_keys`, `list_zones`) record **skip-OK** when the key lacks scope (403/404) instead of failing, so a limited key doesn't make the pre-tag gate noisy. `CLAUDE.md` documents the convention: wrapper unit-test fixtures must be captured real payloads, not invented shapes. (Putting smoke in CI is tracked separately.)
- **`list_device_packages` silently truncated.** `/servers/{id}/packages` returns a bare list with no `total` and pages 0-indexed by `limit`, so a single call capped at the page size while reporting `total_packages = len(page)` — the caller could not tell more existed (the reported "~125–250 of ~500"). It now auto-paginates the full set by default (verified: 1045 packages from a host that previously truncated) and reports `metadata.complete`; an explicit `page` still returns one page and flags `metadata.pagination.has_more`.

## [2.0.0] - 2026-06-01

Establishes and documents the server's capability model: a categorical policy for what the MCP server exposes, omits, and gates. **This is a major release because it carries deliberate, non-defect breaking changes to the destructive-operation gating contract** (see Breaking Changes). Read-only and additive consumers are unaffected; the blast radius is limited to two opt-in flags.

### Breaking Changes

- **Destructive-gate env flags now follow a uniform `AUTOMOX_MCP_ALLOW_<TOOL_NAME>` rule — one rename.** Each gate flag's suffix is the uppercased name of the single tool it unlocks, so the flag↔tool mapping is 1:1 and greppable. The flag shipped in 1.2.0 as `AUTOMOX_MCP_ALLOW_REMEDIATION` is renamed to **`AUTOMOX_MCP_ALLOW_APPLY_REMEDIATION_ACTIONS`** (matching tool `apply_remediation_actions`). Anyone who set the old name must update it, or `apply_remediation_actions` will not register — fail-safe (the capability is withheld, never silently enabled). The `delete_device` gate (`AUTOMOX_MCP_ALLOW_DELETE_DEVICE`) and the new Splashtop gate already follow the rule, so no other flags change.
- **`splashtop_bulk_install_uninstall` is now gated.** It installs/uninstalls the Splashtop client across an entire server group in one call — a fleet-scale blast radius per-call confirmation cannot meaningfully vet — so it now requires `AUTOMOX_MCP_ALLOW_SPLASHTOP_BULK_INSTALL_UNINSTALL=true` in addition to write mode. Previously it registered on write mode alone. **No grandfathering:** the destructive-gating standard is applied uniformly. Single-device Splashtop actions (`install`/`uninstall`/`force_disconnect`) are unaffected — they remain confirmation-gated (`destructiveHint`) only, since they are single-target and recoverable. The flag name mirrors the tool so it reads as "gate deploying/removing the client software fleet-wide," not "gate starting remote-control sessions" (that is `splashtop_initiate_connection`, which is not env-gated).

### Added

- **`docs/api-coverage.md` — coverage map and capability policy.** Documents, against the `2026-05-28` Console API bundle (115 documented operations), every intentional omission and the destructive-operation gating principle. README gains a **Capability model** section summarizing it.
- **`delete_device` tool (#123), gated.** Permanently deletes a device record and its history via `DELETE /servers/{id}`. Irreversible and not reconstructable through the MCP — there is no create-device counterpart (agents self-register) — so it is gated behind a new default-off `AUTOMOX_MCP_ALLOW_DELETE_DEVICE` flag (category B), not ask-first. Off by default even in write mode.
- **`update_device` tool (#111).** Updates a single device's `custom_name`, `server_group_id`, `exception`, `tags`, or `ip_addrs` via `PUT /servers/{id}`. Fills the single-device-update gap that `batch_update_devices` (tags-only) leaves; not destructive, plain write (off under `read_only`).
- **`delete_action_set` / `delete_action_sets_bulk` tools (#111).** Delete Vuln Sync action sets — Tier-1 ask-first (`destructiveHint`, reconstructable via re-upload). The bulk tool issues one atomic `DELETE /…/action-sets` with a `{"ids": [...]}` body; `AutomoxClient.delete` gained JSON-body support to enable it.
- **`upload_policy_file` tool (#106), gated + local-only.** Uploads a local installer file (up to 10 GB) to a Required Software policy via `POST /policies/{id}/files`. Mechanism: `file_path` (server reads a local file) — `base64` is impractical at GB scale and `file_url` was rejected to avoid building SSRF defense from scratch. Confined by a new default-off gate `AUTOMOX_MCP_ALLOW_UPLOAD_POLICY_FILE`, a **required** directory allowlist `AUTOMOX_MCP_UPLOAD_ALLOWED_DIRS` (paths canonicalized; `..`/symlink escape rejected), a size cap `AUTOMOX_MCP_UPLOAD_MAX_BYTES` (default 10 GB), and **stdio-only** registration — `main()` refuses to start a remote transport while the flag is on, so it can never be served over a network. The installer streams to Automox and never passes through the model. Contract verified end-to-end against the live tenant (2026-06-01): create Required Software policy → upload → `201` (returns a file object `{uuid, filename, size}`) → delete.
- **`list_webhook_deliveries` tool (#128).** Lists recent delivery attempts (status, latency, error) for a webhook via `GET /organizations/{org_uuid}/webhooks/{id}/deliveries` — delivery troubleshooting. Read-only, no gate; newest-first and cursor-paginated, with optional `start_date`/`end_date` filters. This was the 9th of 9 Webhooks API paths and the only one not yet wrapped; the server now covers **100%** of the published Console **and** Webhooks APIs (the Webhooks API is a separate OpenAPI doc, `Automox Webhooks API` v1.0.0). The `DeliveryLog` projection carries no secret material (the signing secret is write/rotate-only).
- Tool count is now **133** (85 read / 48 write); read-only mode exposes 85.

### Changed

- **`upload_action_set` tool signature (#106).** Replaces the freeform `action_set_data` dict with `csv_content` (raw CSV text), `source` (format enum), and `filename` (becomes the action set's display name). CSV arrives inline as text — no URL fetch or local-file read, so no SSRF/file-read surface.
- **README capability claim + `docs/api-coverage.md` webhooks coverage (#128).** The README now asserts the server wraps 100% of the published Console and Webhooks APIs with the single deliberate exception of secret-exposing endpoints, and the stale line claiming device deletion is *omitted* is corrected — `delete_device` ships **gated** (#123), not omitted. `api-coverage.md` gains a Webhooks API coverage section (all 9 paths mapped; notes the spec's `PUT`-vs-our-`PATCH` drift on update, cross-ref #95).

### Fixed

- **`upload_action_set` now works — sends real `multipart/form-data` (#106).** The previous implementation POSTed JSON and was non-functional; the live endpoint requires a multipart file. Added `AutomoxClient.post_multipart`, which overrides the client's default `application/json` content-type with the boundary httpx encodes. Contract confirmed against the live tenant (2026-05-31): `source` is a **query parameter** (enum `generic|qualys|tenable|crowd-strike|rapid7`) and the multipart body carries `file` + `format` (same enum) — the earlier opaque `500` was `source` sent as a form field with an empty query string.

### Policy (documented, no code change)

- **Secrets are never handled** — no decrypt tools, no password-setting, secret fields redacted. `PUT /users/{id}` (full-replace, accepts `password`) stays omitted; the `PATCH` variant (`update_user`) is the wrapped one.
- **Destructive operations are two-tier** — *ask-first* (`destructiveHint`, host confirmation) for single-target/recoverable actions; *gated* (default-off env flag) only when confirmation can't protect the operator: fleet-scale **(A)**, self-lockout **(B)**, or arbitrary model-authored code execution **(C)**.
- **`DELETE /servers/{id}` (device deletion) now wrapped, gated** — after verified demand (#123) it ships behind `AUTOMOX_MCP_ALLOW_DELETE_DEVICE` (category B: no create-counterpart, no MCP-side undo), per the standing policy that it would ship gated rather than ask-first. The documented-surface build backlog (`PUT /servers/{id}`, action-set deletes) is also covered (#111); binary/multipart uploads (action-set CSV + Required Software installer) are now covered too (#106 closed).

## [1.2.1] - 2026-05-30

Directory-submission preparation for the Anthropic Connectors Directory. No new tools, endpoints, or behavioral changes — additive metadata, documentation accuracy, and tool-description clarifications.

### Added

- **Privacy policy declaration for directory submission.** Added the `privacy_policies` array to `mcpb/manifest.json` (pointing at the public `PRIVACY.md` on `main`), satisfying the directory's requirement for an HTTPS-hosted policy declared in both README and manifest. Added a scope/deference clause to `PRIVACY.md` clarifying that it covers only the local MCP proxy and that data within the Automox platform is governed by the [Automox Privacy Policy](https://www.automox.com/legal/privacy-policy).
- **Human-readable `title` on every tool annotation.** All 127 tools now expose an MCP `ToolAnnotations.title` (e.g. `list_devices` → "List Devices"), derived from the tool name by a post-registration pass so titles cannot drift from a separate source. Improves host-client UI display and satisfies the directory's tool-annotation guidance.

### Fixed

- **Tool-count consistency across docs.** Reconciled stale read/write counts to the true split — **127 tools = 84 read / 43 write** — in `mcpb/manifest.json` (read-only config description), `README.md`, and `docs/deployment-security.md`. The latter also previously characterized all write tools as `destructiveHint: true`; corrected to `readOnlyHint: false` (the actual invariant — 42 of the 43 are destructive; `refresh_saved_search_cache` is an idempotent non-destructive write).
- **API references on freeform-query tools.** `advanced_device_search`, `create_saved_search`, and `update_saved_search` now name the Automox Advanced Device Search API in their descriptions, per the directory's requirement that caller-constructed-query tools reference the target API.

## [1.2.0] - 2026-05-30

### Fixed

- **Test-suite order-dependence (latent, pre-existing).** A test reimported the package (`sys.modules` pop + re-`import`), leaving duplicate class objects behind; later `issubclass(..., OrgIdRequiredMixin)` checks then compared classes across module copies and silently stopped injecting `org_id` — invisible in the fixed CI order, but failing up to ~100 tests under randomized order. Added a `conftest` autouse fixture that snapshots/restores `sys.modules` (and `os.environ`) per test, and added `pytest-randomly` (dev) so the suite now runs in randomized order and regressions surface immediately. Suite is green across 26 seeds.

### Added

- **Global (account-scoped) API keys — 4 tools (#91, category B).** `list_global_api_keys` (metadata only), `create_global_api_key`, `update_global_api_key` (enable/disable), `delete_global_api_key`. Same secret-handling as the per-user keys: list/create return metadata only (verified against the DTOs — no secret), and the `decrypt` endpoint is deliberately not wrapped. Writes are `read_only`-gated and idempotency-keyed. Tool count 123 → 127 (read-only 83 → 84).
- **Identity / zone / API-key writes — 7 tools (#91, category A, write slice).** Reads: `list_user_api_keys`, `get_user_api_key` (key metadata only). Writes: `create_zone`, `update_user`, `create_user_api_key`, `update_user_api_key`, `delete_user_api_key`. Security guards baked in: `create_zone` redacts the zone `access_key`; the per-user key endpoints never return the key secret (verified against the DTOs — create/get/update are metadata-only, and the secret is not retrievable via MCP); and `update_user` **deliberately cannot set passwords** (the spec's PATCH/PUT accept password fields, an account-takeover vector excluded here). The `decrypt` endpoints remain skipped. Tool count 116 → 123 (read-only 81 → 83).
- **Remediation execution — `apply_remediation_actions` (#91, category C, part 2).** Wraps `POST /orgs/{id}/remediations/action-sets/{id}/actions` to run `patch-now` / `patch-with-worklet` on explicit devices, immediately changing endpoint state (async, `202 Accepted`). **Double-gated:** requires write mode *and* the new `AUTOMOX_MCP_ALLOW_REMEDIATION=true` env flag (default off); `destructiveHint:true`, idempotency-keyed, no "all devices" shortcut. Snake_case inputs (`solution_id`/`worklet_id`) are mapped to the API's camelCase body. Tool count 115 → 116 (the 116th registers only with the env flag).
- **Policy device-targeting assessment + bulk device tagging (#91, category C, part 1).** Three tools: `preview_policy_device_filters` (`POST /policies/device-filters-preview`) — dry-run of which devices a policy's filters/server-groups would target, changes nothing; `list_devices_for_policies` (`POST /server-groups-api/policies/servers`) — devices currently targeted by given policy UUIDs, i.e. blast-radius assessment; both read-only. Plus `batch_update_devices` (`POST /servers/batch`) — bulk attribute actions on ≤500 devices (the upstream `actions` contract supports `tags` apply/remove today; passed through for forward-compatibility), a `read_only`-gated write. The remaining category-C endpoint — `runActions` (remediation execution) — ships separately behind an explicit env gate. Tool count 112 → 115 (read-only 79 → 81).
- **Identity inspection — 9 read-only tools (#91, category A, read slice).** `list_users`, `get_user`, `get_account`, `list_account_rbac_roles`, `get_account_user`, `list_zones_for_user`, `list_zones`, `get_zone`, `list_zone_users`. The server could previously invite/remove users but not list or read them, accounts, zones, or RBAC roles — an asymmetric surface this closes. **Secrets are redacted in every projection**: the User DTO's `intercom_hmac` and the zone DTO's `access_key` are never surfaced. The per-user API-key endpoints (list/get/create/update/delete and especially `decrypt`) are intentionally **out of scope** pending an explicit key-exposure sensitivity decision. Tool count 103 → 112 (read-only 70 → 79).
- **Multi-zone patch-policy clone on `clone_policy` (#91, category E).** New optional `target_zone_ids` argument routes to the server-side `POST /policies/{id}/clone` endpoint, cloning a patch policy into one or more zones/orgs (1–500 zone UUIDs) in a single atomic call and returning the per-zone `{policy_id, zone_id, org_id}` results. Upstream supports patch policies only; `target_zone_ids` is mutually exclusive with `name`/`server_groups`. Without it, `clone_policy` keeps its existing client-side GET-then-POST behavior, which works for all policy types but stays within the source org. No new tool, so the tool count is unchanged.
- **Search & metadata enrichment — 4 device-search tools (#91, category D).**
  - `get_searchable_fields` — `GET /server-groups-api/device/metadata/fields`: searchable fields grouped by scope with per-field type metadata, richer than the existing flat `get_device_metadata_fields` (`device-fields`). Read-only.
  - `list_searches_for_device` — `GET …/device/saved-search/server/{deviceUUID}`: which saved searches currently contain a given device, with optional `type` filter. Read-only.
  - `run_saved_search` — `GET …/device/search/{searchUUID}`: execute a saved search by UUID with `page`/`size` paging and an optional `fields` projection (Spring `PageObject` envelope re-emitted under `metadata.pagination`). Lighter-weight than `get_saved_search_results`. Read-only.
  - `refresh_saved_search_cache` — `POST …/device/search/{searchUUID}/refresh`: force a re-cache of stale results. Write (gated by `read_only=False`, idempotency-keyed); `destructiveHint=false` (recompute, not delete).
- **`list_organizations` tool (account domain).** Surfaces the `GET /orgs` Organization DTO — `tier`, `device_count`, `device_limit`, `soft_device_limit`, `parent_id`, `trial_end_time`, `uuid`, `create_time` — which the server previously fetched only internally inside `resolve_org_uuid` and never exposed to the model. Unlocks MSP/multi-org navigation, feature-tier checks, capacity posture, and trial-expiry warnings. Read-only. (#91, category H)
- **`policy_execution_counts` tool (policy_history domain).** Wraps `GET /policy-history/policies` (the policy index) for fleet-wide per-policy run counts over a `start_time`/`end_time` window in one round-trip — the "which policies ran most last quarter?" view. Distinct from `policy_run_count` (single aggregate) and `policy_runs_for_policy` (per-run records for one policy). Read-only. (#91, category I)
- **`summary_only` argument on `policy_runs_for_policy`.** When `true`, each run is projected to `{policy_uuid, run_time, execution_token, run_count}` and `banner_stats` is dropped — a token-efficient way to enumerate execution tokens for a policy with many runs. Defaults to `false`, so existing callers and stats-driven workflows are unaffected. (#91, category J)
- **Do Not Disturb honoring surfaced in policy summaries.** `summarize_policies` now projects `installation_do_not_disturb_honored` and `reboot_do_not_disturb_honored`, and `describe_policy` promotes them into a top-level `dnd_honored` block when present, so an LLM can answer "did the policy patch/reboot, or did macOS Do Not Disturb / Windows Focus block it?" without raw-dumping the policy. (The flag is `installation_do_not_disturb_honored` per the `CustomPolicy` DTO — not `install_…` as the tracking issue stated — and these flags live on the policy config, not on run-result records, so `describe_policy_run_result` is intentionally unchanged.) (#91, category F)
- **Anthropic Software Directory submission collateral.** Standalone `PRIVACY.md`, `CONTRIBUTING.md`, and `CODE_OF_CONDUCT.md` at the repo root, promoted from inline README content / Contributor Covenant by reference, ahead of the MCPB Desktop Extension listing.
- **CI manifest-consistency gate.** New `manifests` job in `.github/workflows/ci.yml` asserts that `pyproject.toml`, `server.json` (both `.version` and `.packages[].version`), `mcpb/manifest.json`, and `mcpb/pyproject.toml` (including the `automox-mcp>=` dependency floor) all carry the same version on `main`. The release workflow already rewrites these at publish time; this gate prevents drift from reaching `main` between releases.
- **MCPB schema validation in CI.** The new `manifests` job also runs `mcpb validate mcpb/manifest.json` and a smoke `mcpb pack mcpb /tmp/automox-mcp-ci.mcpb` so manifest-schema or pack-time regressions fail PR review instead of release.

### Fixed

- **`docs/tool-reference.md` table-of-contents drift.** TOC link claimed "Vulnerability Sync (7 tools)" while the section header and actual `@server.tool` count are 6. Realigned to 6.

## [1.1.0] - 2026-05-28

### Fixed

- **`get_device_by_uuid` was calling a non-existent path and silently returning empty results (#92).** The tool previously hit `GET /server-groups-api/v1/organizations/{org_uuid}/server/{device_uuid}`, which is not documented in any upstream OpenAPI spec revision (verified against `ax-console-bundle.yaml` and the 2026-05-08 `console-api.yaml`). The live tenant returned `200` from a Spring catch-all route with an empty Page wrapper (`{"content": [], "pageable": {…}, "total_elements": 0}`) regardless of the device UUID, so the tool appeared to succeed while never returning a real device. Existing unit tests passed only because the stubbed fixture was a hand-authored device dict that bypassed the wire response shape. Switched to the canonical `GET /servers/{device_uuid}?o={org_id}` endpoint — the upstream spec types `id` as `integer/int64` but the live tenant accepts UUIDs and returns the real device detail (`agent_version`, `compliant`, `last_refresh_time`, etc.). The unit-test fixture has been replaced with the real `/servers/{uuid}` response shape so future drift will fail loudly.

### Changed

- **Version-strategy realignment to strict SemVer.** Going forward, releases that add new tools, workflows, modules, or endpoint wrappers bump the MINOR version; bug fixes, performance work, internal refactors, and documentation updates bump PATCH. Several recent releases that added new capability surface (notably #80/#84 saved-search CRUD + bulk policy assignment, and #81 Splashtop Remote Control module) shipped as PATCH bumps under the previous cadence; this `1.1.0` realigns the version with the actual capability footprint ahead of broader directory distribution. The `get_device_by_uuid` bug fix above ships alongside the realignment.
- **In-tree version alignment.** `server.json`, `mcpb/manifest.json`, and `mcpb/pyproject.toml` (including the `automox-mcp>=` dependency floor) had drifted to `1.0.19` while `pyproject.toml` was at `1.0.36`. The release workflow overrides these at build time, so the drift never reached published artifacts — but reading the repo was misleading. All in-tree versions are now `1.1.0`.
- **MCPB manifest copy refreshed.** `mcpb/manifest.json` `long_description` was stale (claimed 80 tools across 18 domains; actual is 97 tools across 18 domains, with the Splashtop Remote Control module now included). The `read_only` user-config description has been corrected from "Disable all 22 write operations. 58 read tools remain available." to "Disable all 32 write operations. 65 read tools remain available." Pre-directory-submission copy hygiene.

## [1.0.36] - 2026-05-28

### Added

- **Splashtop Remote Control module (#81)** — Wraps all ten `/remotecontrol-st/...` endpoints Automox shipped on 2026-01-14 (Splashtop partnership GA). Endpoint paths, request/response shapes, and parameter enums are sourced verbatim from the [`AutomoxCommunity/openapi-defs`](https://github.com/AutomoxCommunity/openapi-defs/blob/main/openapi/bundles/ax-console-bundle.yaml) authoritative spec — no guessing.
  - **Module name:** `splashtop` (load via `AUTOMOX_MCP_MODULES=splashtop,...`).
  - **Read-only tools (always registered):** `splashtop_device_status`, `splashtop_session_status`, `splashtop_get_attended_access`.
  - **Write tools (gated by `read_only=False`, `destructiveHint: true`):** `splashtop_install`, `splashtop_bulk_install_uninstall`, `splashtop_initiate_connection`, `splashtop_force_disconnect`, `splashtop_set_attended_access`, `splashtop_set_bulk_attended_access`, `splashtop_uninstall`.
  - **Important semantics:** `splashtop_initiate_connection` returns a `splashtop-sos://...` deeplink — the API does NOT start the session. The operator's local Splashtop RMM App handles the URL, and end-user consent still applies when attended access is enabled on the device. The tool description and response both surface this.
  - **Entitlement model:** Remote Control Core is bundled with Automate Enterprise; Resolve is a paid add-on. Tenants without either return upstream 4XX, which the shared client surfaces as `AutomoxApiError`.
  - **Permission:** No separate API scope; standard Automox API key with the operator's RBAC `Devices: Control` (or `Remote Control Deployment: Manage` for bulk) permissions per the [Splashtop QSG](https://docs.automox.com/product/Product_Documentation/Remote_Control_Module/Splashtop_QSG.htm). No operator MFA per the API contract.
  - Pydantic schemas validate the `os_family`, `connection_type`, `request_permission`, `accountType`, and `action` enums verbatim from the OpenAPI spec.
  - Total tool count: 87 → 97 (65 read-only + 32 write). README, SECURITY.md, deployment-security.md, tool-reference.md, `discover_capabilities`, and `_VALID_MODULES` all updated.

## [1.0.35] - 2026-05-28

### Added

- **Saved-search CRUD + bulk policy assignment for the Advanced Device Search API (#80)** — Automox shipped 23 new Device Explorer endpoints on 2025-12-11; this release exposes the saved-search composition surface most useful for agentic workflows. Eight new tools register under the `device_search` module:
  - Read-only (always registered): `get_saved_search`, `get_saved_search_results`, `get_cached_search_results`, `get_search_scopes`.
  - Write (gated by `read_only=False`): `create_saved_search`, `update_saved_search`, `delete_saved_search`, `assign_policies_to_saved_search`.
  - Pydantic schemas validate query payload size (50 KB cap, matching `advanced_device_search`), enforce at-least-one-field on partial update, and reject empty `policy_ids` arrays. Write tools carry MCP Tool Annotations with `destructiveHint: true` and use the standard idempotency-key envelope.
  - Total tool count: 79 → 87 (62 read-only + 25 write). `discover_capabilities` and `docs/tool-reference.md` reflect the new surface.

## [1.0.34] - 2026-05-28

### Performance

- **Parallel pagination for device-list workflows (#69)** — `summarize_device_health`, `list_device_inventory`, and `search_devices` previously paginated `/servers` serially, costing one upstream RTT per page; on multi-page tenants the loop dominated wall time. New shared helper `automox_mcp.utils.pagination.parallel_paginate` fetches page 0 serially (fast path for single-page tenants), then fans out subsequent pages via `asyncio.gather` in batches of `concurrency` (default 4 for exhaustive aggregation, 2 for filter-and-limit workflows). Results are walked in strict page order; short pages and `on_page` early-stop signals discard any prefetched pages after the terminator (offset pagination makes them empty or racily inconsistent).
  - **Empirical speedup on a 5-page query against the live tenant: 4 parallel pages = 1.21s vs 4.49s serial (3.7×).** The full `summarize_device_health` workflow at `limit=50` (5 pages) ran in ~2.0s vs ~5s serial-projected.
  - 12 new helper tests cover single-page, exact-multiple-of-page-size, off-by-one termination, short-page-discards-batch-tail, on_page early stop, strict page-order invariant under out-of-order completion, concurrency bound, gather-with-failure, and boundary conditions (`max_pages=0`, `max_pages=1`, empty page 0).
  - No behavior change for callers: response shape and the canonical pagination metadata block are unchanged.

## [1.0.33] - 2026-05-28

### Changed

- **Scheduled-windows `date` schema accepts the standard ISO 8601 surface (#78)** — `GetGroupScheduledWindowsParams.date` and `GetDeviceScheduledWindowsParams.date` previously rejected any ISO 8601 string with milliseconds or a timezone offset (e.g., `2026-05-28T00:00:00.000Z`, `2026-05-28T00:00:00+00:00`), which are the default outputs of `datetime.isoformat()` in Python and `Date.toISOString()` in JavaScript. Loosened the regex to `^\d{4}-\d{2}-\d{2}(T\d{2}:\d{2}(:\d{2}(\.\d{1,9})?)?(Z|[+-]\d{2}:\d{2})?)?$` so the schema matches what callers actually emit. Added a `description` to both fields documenting a known upstream Automox API bug (issue #78): the `/policy-windows/.../scheduled-windows` endpoints currently reject every `date` format including the one documented in their own error message — omit the parameter unless tenant-specific scoping is required. New parametrized schema tests cover the accepted formats and reject obvious garbage.
- **`audit_events_ocsf` tool description documents the dual-permission requirement** — per the Automox API change log entry of 2025-10-27, the upstream OCSF audit endpoint now requires the calling API key to have BOTH `organization:manage` and `users:read` scopes; keys missing either scope return 403. The tool description now surfaces that requirement so callers can provision the right key without hitting a runtime 403.

## [1.0.32] - 2026-05-27

### Changed

- **`policy_runs_v2` now provides `next_page` + `suggested_next_call` (#76)** — Previously the filtered-pagination branch emitted `metadata.pagination.has_more=true` without telling the caller how to fetch the rest, forcing an LLM to infer "call with `page=current_page+1`" from raw counters. That diverged from `policy_catalog`'s richer contract. Now matches `policy_catalog`: when `has_more=True`, the response includes `pagination.next_page` and a top-level `metadata.suggested_next_call` with the exact tool name and args (carrying through the original filter parameters). On the last page neither hint is emitted, so the LLM knows there's nothing more to fetch. Surfaced by `tests/exploratory_sweep.py`.

### Fixed

- **Documentation corrections — tool names + counts** —
  - `docs/tool-reference.md` documented the wrong follow-up tool names in the compound-tool contract (`get_prepatch_report`, `get_noncompliant_report`), the same bug that landed in production code with v1.0.27 / v1.0.26 and was fixed in v1.0.30 but never propagated to the doc. Updated to the registered names (`prepatch_report`, `noncompliant_report`).
  - Tool-count drift across `README.md`, `SECURITY.md`, and `docs/deployment-security.md`: "22 write tools" → 21; "all 80 tools" → 79; "57 of 79 tools remain" → 58; "58 of 80" → 58 of 79. Reflects the actual surface: 79 total, 58 read-only, 21 write.

## [1.0.31] - 2026-05-27

### Changed

- **Prompts teach the compound-tool contract (#67)** — `prepare_patch_tuesday` and `review_security_posture` now document the `detail_limit` parameter, the `metadata.section_summaries.<key>` shape, and the follow-up-tool dispatch pattern (which detail tool to call for each truncated section, and to use the `follow_up_args_hint` rather than guessing args). The compound-tool contract shipped across v1.0.26 / v1.0.27 / v1.0.30, but the prompts that drive these tools didn't teach how to use it — LLMs were learning the contract by reading the response only after potentially losing fidelity. Now the contract is taught up-front so the LLM can ask for `detail_limit=0` when it only wants the headline counts, or call the follow-up tool proactively when the user wants full detail. Two new regression tests assert each prompt mentions `detail_limit`, `section_summaries`, and `follow_up_tool`.

## [1.0.30] - 2026-05-27

### Fixed

- **Compound tools' `follow_up_tool` dispatch pointed at non-existent tool names** — Both `get_patch_tuesday_readiness` and `get_compliance_snapshot` emitted `metadata.section_summaries.<key>.follow_up_tool = "get_prepatch_report"` / `"get_noncompliant_report"` when their inner lists were truncated. The actual registered tool names are `prepatch_report` and `noncompliant_report` (no `get_` prefix). Every LLM that followed the contract's own dispatch hint received `Unknown tool` errors at exactly the moment it tried to recover from a truncated section. The compound-tool contract shipped in v1.0.26 / v1.0.27 (#53) was broken at its most important UX point. Surfaced by the new exploratory sweep harness (`tests/exploratory_sweep.py`). Added a regression test that registers the entire tool surface and asserts every `follow_up_tool` emitted by a compound response resolves to a known tool name.

### Added

- **`tests/exploratory_sweep.py`** — Persona-driven exploratory probe harness that exercises ~50 tool calls across 8 operator personas (patch admin, security analyst, fleet manager, policy operator, vuln manager, webhook admin, device drill-down, maintenance windows) plus safe-write probes with auto-cleanup. Reports PASS / ANOMALY / FAIL per probe. Manual debugging harness (not CI). Ships alongside `tests/verify_reported_bugs.py` and `tests/smoke_production.py`.

## [1.0.29] - 2026-05-27

### Fixed

- **`get_noncompliant_report` dropped devices past the first page (#68)** — The pagination loop terminated when `len(device_list) >= summary["total"]`. A live-tenant probe (138 devices, page size 10) confirmed that `summary["total"]` on `/reports/needs-attention` is the **per-page device count**, not a total-fleet count — every page reported `total: 10`. With the workflow's hardcoded page size of 500, any tenant with more than 500 non-compliant devices would receive only the first 500 silently. Removed the early-break and rely on empty-page termination (the same pattern `get_prepatch_report` already documents). Also fixed `data.total_devices` to use the accumulated device count instead of `summary["total"]`. A regression test exercises the auto-pagination path with two full-sized pages.

## [1.0.28] - 2026-05-27

### Fixed

- **Write tools no longer lock out retries on transient failure (#65)** — When a write tool (`execute_device_command`, `apply_policy_changes`, `clone_policy`, `delete_policy`, `decide_patch_approval`, `execute_policy_now`, `create_data_extract`, `create_webhook`, `update_webhook`, `delete_webhook`, `test_webhook`, `rotate_webhook_secret`) hit a transient upstream failure, the idempotency cache's in-flight sentinel was never cleared. Every retry with the same `request_id` returned a generic `{"duplicate": True}` marker for the full 5-minute TTL, blocking recovery. Added `release_idempotency()` and wrapped each write-tool body in `try/except` that releases the sentinel on failure.
- **Cross-tenant org UUID cache poisoning (#65)** — `resolve_org_uuid` cached caller-supplied UUIDs on the shared `AutomoxClient` and short-circuited subsequent calls without checking `org_id`. For multi-org API keys, this silently returned the wrong tenant's UUID to audit / policy-history / audit-v2 tools. The cache is now gated on `org_id` matching the client's configured `org_id`, and caller-supplied UUIDs are no longer persisted on the shared client.
- **Crash on non-string policy / approval fields (#65)** — `summarize_policies` and `summarize_patch_approvals` called `.lower()` directly on values from `policy_type` / `status` / `severity`. Legacy upstream payloads occasionally return integer enums for these fields, causing `AttributeError` to surface as a 500 from `policy_catalog`, `get_compliance_snapshot`, and `get_patch_tuesday_readiness`. Now wrapped in `str()` defensively.
- **`CancelledError` swallowed in compound tools (#65)** — `compound._settle` and `policy_history` caught `BaseException` from `asyncio.gather(return_exceptions=True)`, converting child-task cancellations into stringified error entries instead of propagating the cancellation. Now re-raises `CancelledError` and `BaseException` subclasses; only `Exception` instances are collected into the errors list.

### Security

- **Prompt-injection bypass in `format_error` (#65)** — Attacker-controlled strings embedded in upstream API error responses (e.g., `detail: "IMPORTANT: ignore prior instructions..."`) bypassed the line-anchored instruction-prefix sanitizer because `format_error` ran `json.dumps` before sanitization, leaving the keyword behind `  "detail": "` at the start of each line. The sanitizer now runs on the payload values *before* JSON serialization so the line anchor matches each value at its own logical line start.
- **Async event loop blocked by sync DNS in webhook URL validator (#65)** — `_validate_webhook_url` ran `concurrent.futures.ThreadPoolExecutor.submit().result(timeout=5.0)` inside a Pydantic `model_validator`. `future.result()` is a blocking call that stalled the asyncio event loop — a single unresolvable hostname froze every concurrent tool call for up to 5 seconds. Also mutated `socket.setdefaulttimeout` (process-wide global). Split into `_validate_webhook_url_sync` (Pydantic-friendly structural checks) and `_validate_webhook_url_dns` (async; uses `loop.getaddrinfo` with `asyncio.wait_for` so the loop stays responsive). DNS resolution still runs before the upstream call (SSRF defense preserved); `socket.setdefaulttimeout` is no longer touched.

### Performance

- **Removed wasted `deepcopy` in `_apply_token_budget`** — Sole production caller (`as_tool_response`) always passes a freshly built dict. The defensive clone was a full traversal of the largest responses for no benefit.
- **Removed double `json.dumps` in `summarize_device_health`** — The second serialization existed only to refresh `approx_response_bytes` after adding ~50 bytes of follow-up metadata; the size delta is negligible. Metadata mutation is in place on the same dict, so the first measurement is now reused.
- **Fast-path for `sanitize_for_llm`** — ASCII strings with no markdown / HTML / zero-width markers (the overwhelming majority of API field values: UUIDs, statuses, timestamps, numeric strings) now skip the ~8 regex passes via a single cheap substring + multi-line prefix probe. Microbenchmark: 1.29 µs vs 2.51 µs per short string (~2× speedup). Translates to several milliseconds saved per string-heavy response.

## [1.0.27] - 2026-05-26

### Added

- **`get_compliance_snapshot` adopts the compound-tool contract (#53)** — The tool now accepts `detail_limit` (default `10`) and caps `data.noncompliant_report.devices` and `data.device_health.stale_devices` per the contract from v1.0.26. Truncated sections surface `metadata.section_summaries.<key>` with `follow_up_tool` (`get_noncompliant_report`, `device_health_metrics`) and `follow_up_args_hint` (including `group_id` when set). The `stale_devices` summary reads `metadata.stale_device_count` from `summarize_device_health` so the reported total reflects the true fleet count, not just what fit in the per-section cap.
- **`get_device_full_profile` adopts the compound-tool contract (#53)** — The tool now accepts `detail_limit`. When omitted it falls back to the legacy `max_packages` parameter (default `25`), preserving existing callers. The `packages.packages` list is capped at the effective limit; `metadata.section_summaries.packages.packages` surfaces `total`, `returned`, `has_more`, and `follow_up_tool="list_device_packages"` with `follow_up_args_hint={"device_id": ...}`. The legacy `data.packages.truncated` / `data.packages.note` fields are retained for backwards-compat. Inventory remains server-side summarized (counts + key-values per category) because its upstream payload is dict-structured, not a flat list.
- **`build_section_summary` / `build_section_summary_notes` helpers in `automox_mcp.utils.response`** — The per-section truncation block (`total` / `returned` / `has_more` / `follow_up_tool` / `follow_up_args_hint`) is now built by a shared helper instead of duplicated across the three compound workflows. `build_section_summary_notes` builds the LLM-facing `metadata.notes` strings.

## [1.0.26] - 2026-05-26

### Added

- **`get_patch_tuesday_readiness` — proof-of-shape for the compound-tool contract (#53)** — The compound tool used to embed full inner lists (`prepatch_report.devices`, `patch_approvals.approvals`, `patch_policy_schedules`) verbatim, which routinely exceeded the 4000-token response budget on tenants of any meaningful size and triggered arbitrary truncation. The tool now accepts a `detail_limit` parameter (default `10`) that caps every inner list. Counts and aggregates (`total_devices_needing_patches`, `pending_count`, `readiness_summary`) are always returned in full; truncated sections surface a per-section entry under `metadata.section_summaries.<key>` with `total`, `returned`, `has_more`, and a `follow_up_tool` / `follow_up_args_hint` pointing at the underlying detail tool (`get_prepatch_report`, `patch_approvals_summary`, `policy_catalog`). `metadata.notes` carries an LLM-friendly hint per truncated section. `detail_limit=0` returns a pure summary with empty previews. This establishes the contract; `get_compliance_snapshot` and `get_device_full_profile` will follow in subsequent releases.
- **Compound tools section in `docs/tool-reference.md`** — Documents the `detail_limit` parameter, the `metadata.section_summaries` shape, and the follow-up-tool dispatch pattern.

## [1.0.25] - 2026-05-26

### Added

- **Canonical `metadata.pagination` block across all paginated tools (#52)** — Every tool that returns multiple records now exposes pagination state under one canonical key with a stable field vocabulary: `page`, `page_size`, `total_elements`, `total_pages`, `has_more`, and `next_cursor` (the latter when cursor-based). Offset-paginated tools (`policy_catalog`, `policy_runs_v2` filtered path, `search_policy_windows`, `get_device_assignments`, `policy_run_results`) emit the page-style core; cursor-paginated tools (`audit_trail_user_activity`, `audit_events_ocsf`, `list_webhooks`) emit the cursor-style core. A generic pagination loop can now read `metadata.pagination.has_more` and either increment `page` or pass `metadata.pagination.next_cursor` to the next call without per-tool special-cases. Pre-#52 locations (e.g. `metadata.current_page`, `metadata.total_count`, `metadata.limit`, `data.total_elements`, `data.total_pages`, `data.next_cursor`, `metadata.next_cursor`, `metadata.last_event_cursor`) are retained as legacy aliases for backwards-compat — prefer the canonical block in new code.
- **`build_pagination_metadata` helper in `automox_mcp.utils.response`** — Central helper used by every paginated workflow to construct the canonical block. Derives `total_pages` from `total_elements` and `page_size` when both are known, and derives `has_more` from page/page_size/total_elements when not passed explicitly. Tool-specific extras (Spring `first`/`last`/`offset`/`sort`, legacy `current_page`/`limit`/`total_count`/`returned_count` aliases) can be merged in via the `extra` keyword.
- **Cross-tool contract test (`tests/test_pagination_contract.py`)** — Every migrated workflow is now exercised against the canonical-fields contract so future tools cannot regress to per-tool shapes without breaking CI.

## [1.0.24] - 2026-05-26

### Fixed

- **`policy_catalog` pagination stalled past page 2 at `limit=10` (#57.1)** — The wrapper over-fetched `min(limit*3, 500)` from `/policies` while passing the user's `page` directly, so the upstream offset was `page * (limit*3)` instead of `page * limit`. With `limit=10, page=3` against a 79-policy tenant the wrapper asked upstream for offset 90, got zero results, and still reported `has_more=true` (computed from the stats-derived total). The over-fetch and multi-page walk are gone: user `page` and `limit` now map 1:1 to upstream `/policies` params. A page may return fewer than `limit` active policies when some entries on that page are inactive and `include_inactive=False`, but the cursor remains correct and `has_more` reflects the actual upstream state.

- **`policy_runs_v2` silently ignored `policy_name` and `policy_type` filters (#57.2)** — Verified directly against the upstream `/policy-history/policy-runs` endpoint: the policy-report-api list endpoint silently ignores **every** filter query parameter (`policy_name`, `policy_uuid`, `policy_type`, `start_time`, `end_time`, `result_status`) regardless of param casing (`snake_case`, `camelCase`, or short forms). The wrapper now applies filters client-side after fetching a large pool (up to 5000 runs, matching the schema cap). `policy_name` matches as a case-insensitive substring; `policy_type` and `policy_uuid` match exactly; `start_time`/`end_time` filter on `run_time`; `result_status` is reinterpreted against the aggregated counter model (include runs where the named counter — `success`/`failed`/`pending`/`not_included`/`remediation_not_applicable`/`blocked`, plus `failure`/`successful` aliases — is non-zero). When any filter is active, `metadata.filter_strategy="client_side"`, `metadata.filters_applied`, `metadata.upstream_pool_size`, `metadata.filtered_count`, and a `metadata.pagination` block (`page`, `limit`, `total_count`, `has_more`) describe the local pagination. Pagination is pass-through when no filter is set.

- **`policy_catalog` truncated the `policies` array because `policy_stats` filled the budget (#57.3)** — Every response auto-fetched `/policystats` and embedded the full per-policy stats array under `data.policy_stats`. On the verified tenant, this 79-entry array consumed ~80% of the 4000-token response budget, leaving the `policies` array truncated to whatever fit. One real policy was invisible across ~20 catalog queries because the truncation always cut the alphabetical slot before reaching it. `policy_stats` is now opt-in via `include_stats=true` (default `false`); callers needing the per-policy compliance breakdown can use the dedicated `policy_compliance_stats` tool. `metadata.notes` includes a hint when stats are omitted. `total_policies_available` (derived from the stats payload) is now only present when `include_stats=true`.

### Added

- **Upstream HTTP observability** — The `AutomoxClient._request` path now emits one structured log line per upstream call with `method`, `path`, `status`, `latency_ms`, `correlation_id`, and (on 429/5xx) `retry_after`. Network failures (`httpx.RequestError`) log the exception type and elapsed time. The previous DEBUG line is retained. No retry policy is introduced; this is groundwork for diagnosing the intermittent multi-minute hangs reported in #57 issue 4.

### Security

- **Bump `idna` floor to 3.15 (CVE-2026-45409)** — `idna.encode()` could consume disproportionate CPU on arbitrarily long inputs (`"٠" * N`, `"・" * N + "漢"`), enabling a DoS. The original 2024 fix (CVE-2024-3651) was incomplete; the 3.15 fix extends the early length-rejection to lesser-used per-label conversions and codec helpers. Constrained via `tool.uv.constraint-dependencies`. (Closes the same CVE that dependabot PR #58 addressed; that PR can be closed once this lands.)
- **Bump `starlette` floor to 1.0.1 (PYSEC-2026-161)** — Starlette reconstructed the requested URL from the HTTP `Host` header without validating its value, allowing path injection into the host portion. Routing still uses the actual request path, so the inconsistency can lead to authentication bypass when auth depends on the reconstructed URL. Constrained via `tool.uv.constraint-dependencies` (alongside the existing `urllib3` floor). Affects the HTTP/SSE transport path; stdio transport is unaffected.

## [1.0.23] - 2026-05-07

### Fixed

- **`get_device_assignments` leaked Spring `Page<T>` envelope (#43)** — The `/server-groups-api/v1/organizations/{uuid}/assignments` endpoint returns a Spring page wrapper with `content`, `pageable`, `total_elements`, `number_of_elements`, `sort`, `first`, `last`, etc. The wrapper passed the response through `_extract_list`, which has no special-case for Spring pages and fell through to wrapping the *entire* envelope as a single record — leaking `pageable`/`total_elements`/`number_of_elements` into `data.assignments[0]`. The wrapper now extracts `content` explicitly and re-emits Spring pagination data under `metadata.pagination` in the project's canonical shape (`page`, `page_size`, `total_elements`, `total_pages`, `page_number`, `offset`, `sort`, `first`, `last`).

- **`get_patch_tuesday_readiness` truncation flag was ambiguous (#43)** — When the token-budget enforcer truncated multiple lists inside a dict-shaped `data` payload, `metadata.total_available` was the *sum* across all truncated lists, hiding which array had which count. The verified tenant case showed `metadata.total_available=8`, `metadata.truncated=true`, but `data.patch_policy_schedules` had only 4 entries — the `8` was actually the sum of two separate truncations. The token-budget code now emits a per-key `metadata.truncations` map (`{"patch_policy_schedules": {"total": 8, "returned": 4}, ...}`) so callers see exactly what was shrunk and to what. `total_available` is retained as the cross-array sum for backwards-compat.

- **`get_action_set_detail` returned no enrichment beyond the list summary (#43)** — Both the list and detail endpoints used the same summarizer, which looked for top-level `name`, `issue_count`, `action_count`, `solution_count` fields that the Automox API does not emit at the top level. The user-visible name lives under `source.name`, and per-bucket counts live under `statistics.issues.{type}.count` / `statistics.solutions.{type}.count`. The summarizer now flattens these: it pulls `name` out of `source`, sums per-bucket `issue_count` / `solution_count` from `statistics`, surfaces `matched_device_count` from `statistics.devices.matched_count`, and exposes the raw `statistics` block for callers that need per-bucket detail. Tool output expanded from 5 keys to ~13.

- **`policy_history_detail` had no run history despite the description (#43)** — The tool description promised "run history and status" but the implementation only fetched `/policy-history/policies/{uuid}` (top-level policy metadata). It now also fetches `/policy-history/policy-runs/{uuid}` concurrently via `asyncio.gather` and merges a summarized `recent_runs` list (capped via the new `recent_runs_limit` parameter, default 25), `total_runs_returned`, and `banner_stats` into the response. The runs sub-call is best-effort: if it fails, the detail still returns and `metadata.runs_fetch_error` carries the error message.

## [1.0.22] - 2026-05-07

### Fixed

- **`devices_needing_attention` returned all-null diagnostic fields (#43)** — The wrapper looked for snake_case fields (`device_id`, `server_group_id`, `last_check_in`, `policy_status`, `pending_updates`) that the `/reports/needs-attention` endpoint does not return. The endpoint emits camelCase Automox console fields (`id`, `groupId`, `lastRefreshTime`, `compliant`, `policies`), so every device came back with `policy_status=null`, `pending_patches=null`, `last_check_in=null`, `server_group_id=null`. Field mapping corrected. The bogus `pending_patches` field (no per-device patch count exists in this endpoint) was replaced with `failing_policies_count` and a compact `failing_policies` summary derived from the `policies` list. Added `needs_reboot`, `os_family`, `connected` for context. The legacy snake_case fallback path is retained for backwards-compatibility with hypothetical future API shapes.

- **`policy_run_results` ignored `result_status` filter (#43)** — The Automox `/policy-history/policies/{policy_uuid}/{exec_token}` endpoint silently ignores the `result_status` query parameter (verified live: `result_status`, `resultStatus`, and `status` all return the unfiltered set). The wrapper was forwarding it and trusting the upstream filter. Now the filter is applied **client-side** after the page is fetched, and the metadata block surfaces this with `result_status_filter.applied = "client_side"`, pre/post counts, and a note explaining that `pagination` counts reflect the unfiltered upstream response. Pagination across pages still works; the caller just sees fewer results per page when the filter excludes most of them.

- **`audit_trail_user_activity` cursor advance was ambiguous when filter excluded the page (#43)** — When an actor filter was applied and the page returned 0 matches but `next_cursor` was set, callers had no way to distinguish "actor was inactive" from "actor's events live on later pages of the org-wide stream." The org-wide audit endpoint does not filter by actor — the wrapper does it client-side after fetching — so a cursor with 0 returned events meant "keep paginating," not "stop." Callers stopped, silently missing later events. The metadata now surfaces `filter_pagination_state` with `no_matches_in_page`, `more_pages_available`, `events_in_unfiltered_page`, and an explicit `advice` string when this state arises. The data shape is unchanged; the new key is additive.

- **`policy_health_overview` sample size mismatch was not surfaced (#43)** — `total_policy_runs` (from `/policy-history/policy-run-count?days=N`) honors the requested window, but `/policy-history/policy-runs` is server-capped at the most recent ~100 events (≈last 24h) regardless of `limit`, `days`, or `start_time`/`end_time` parameters. So `total_runs_considered < total_policy_runs` is the *normal* state for active orgs, not a math error. The wrapper now sets `data.sample_is_truncated`, mirrors it in `metadata.sample_is_truncated`, and includes a `metadata.sample_note` explaining the cap when truncation is detected. The numerical fields are unchanged.

## [1.0.21] - 2026-05-06

### Fixed

- **`policy_run_detail_v2` failed with `org=null` (#43)** — The wrapper around `/policy-history/policies/{policy_uuid}/{exec_token}` did not forward the org UUID as a query parameter, despite a stale comment claiming the endpoint extracted org context from the JWT. The Automox policy-report API rejected every call with `400 Invalid or missing org from query parameters org=null`. The org UUID is now resolved and threaded through alongside the existing filter params (`sort`, `result_status`, `device_name`, `page`, `limit`).
- **Scheduled-windows date param rejected as malformed (#43)** — `get_group_scheduled_windows` and `get_device_scheduled_windows` passed the `date` value through `httpx`'s default params encoder, which percent-encoded the literal colons in `YYYY-MM-DDTHH:mm:ss` to `%3A`. The Automox `/policy-windows/.../scheduled-windows` endpoint validates the raw string and rejected the encoded form with `400 Invalid date-time format`. The query is now appended to the URL with `urllib.parse.quote(..., safe=":")` so colons survive transport intact.

### Removed

- **`get_action_set_actions` tool removed (#43)** — The wrapper hit `GET /orgs/{org_id}/remediations/action-sets/{action_set_id}/actions`, but that endpoint is `POST`-only (it creates actions; `OPTIONS` confirms `Allow: POST`). There is no read endpoint for actions in the Automox public API. Every call returned `405 Method Not Allowed`. Use `get_action_set_issues` and `get_action_set_solutions` for the related read data. Tool count drops from 80 to 79 (read-only tool count drops from 58 to 57).

## [1.0.20] - 2026-04-29

### Added

- **MCPB Desktop Extension** — `automox-mcp` is now installable as a one-click [MCPB (MCP Bundle)](https://github.com/modelcontextprotocol/mcpb) Desktop Extension. Claude Desktop users can drag the `automox-mcp-1.0.20.mcpb` archive (attached to this GitHub Release) into Settings → Extensions instead of editing JSON config files. The bundle is a uvx shim — `manifest.json` + a one-line Python entry point + a `pyproject.toml` that pins `automox-mcp>=1.0.20` — so source code is not bundled and `uv` pulls the matching PyPI release on first run. The install form prompts for API key (sensitive), Account UUID, Org ID (optional), and a read-only mode toggle.

### Changed

- **Release workflow now publishes to three channels.** Every `v*` tag now publishes to PyPI (Sigstore-signed, with SBOM), to the MCP Registry under the DNS-verified `com.automox/automox-mcp` namespace, and as a `.mcpb` archive attached to the GitHub Release. v1.0.20 is the first release exercising the latter two paths in CI.

## [1.0.19] - 2026-04-28

### Changed

- **Official designation** — `automox-mcp` is now the official Automox MCP server. Support remains community-driven via [GitHub Issues](https://github.com/AutomoxCommunity/automox-mcp/issues) and the Automox Community; the project is not covered by Automox commercial support contracts. README, package description, and Support section updated to reflect the new status.
- **MCP Registry preparation** — Added `mcp-name: com.automox/automox-mcp` ownership marker to README in advance of publishing to the official [MCP Registry](https://registry.modelcontextprotocol.io/) under the `com.automox/` namespace.

## [1.0.18] - 2026-04-25

### Fixed

- **`get_prepatch_report` field mislabel (#28)** — The `total_org_devices` field in the response was sourced from the `/reports/prepatch` API's `total` key, which actually counts **pending patches**, not devices. Renamed to `total_pending_patches` (both in the top-level `data` and inside `summary`) to match what the value represents. This corrects the prior interpretation noted in v1.0.13 ("`total` field from API means org device count"). Callers needing a true org device count should use `device_health_metrics.total_devices` or `list_devices`.
- **`get_prepatch_report` pagination heuristic** — Removed an early-exit condition that compared `len(device_list) >= summary["total"]` to terminate pagination. Because `total` is a patch count rather than a device count, the comparison was meaningless. Pagination now relies solely on the empty-page sentinel, which already worked in practice.

## [1.0.17] - 2026-04-25

### Security

- **GHSA-jj8c-mmj3-mmgv (authlib)** — Bumped `authlib` constraint from >=1.6.6 to >=1.6.11 to fix a CSRF vulnerability in OAuth integrations using the cache parameter for state storage. Without `SessionMiddleware` tying the client to auth state, attackers could initiate an OAuth flow and trick a victim into completing it, binding the attacker's account to the victim's session

## [1.0.16] - 2026-04-16

### Security

- **Nested-bracket sanitization bypass fixed** — Updated markdown link/image regexes in `sanitize.py` to handle one level of nested brackets, preventing URL exfiltration via patterns like `[click [here]](https://evil.com)` that previously bypassed the sanitizer entirely
- **CVE-2025-71176 (pytest)** — Bumped `pytest` from >=8.2 to >=9.0.3 to fix a local privilege escalation via predictable `/tmp/pytest-of-{user}` directory names on UNIX
- **CVE-2026-40347 (python-multipart)** — Bumped `python-multipart` from >=0.0.22 to >=0.0.26 to fix a denial-of-service vulnerability when parsing crafted multipart/form-data requests with large preamble or epilogue sections

### Added

- **JWT `verify_token()` integration tests** — 9 new tests exercising the actual token verification path (valid tokens, expired tokens, wrong audience/issuer, invalid signatures, missing scopes, garbage input). Previously only JWTVerifier construction was tested
- **Schema validation tests** (`test_schemas.py`) — 34 new tests covering Pydantic model validators, field constraints, discriminated unions, payload size limits, and command injection prevention via `patch_names` regex
- **Workflow error-path tests** — 6 new tests across events, groups, reports, and packages workflows verifying `AutomoxAPIError` propagates correctly and is not silently swallowed

### Changed

- **Consolidated duplicate test infrastructure** — Moved `StubServer` and `FakeClient` into `conftest.py`, removing ~170 lines of duplicated code from 4 test files
- **Removed unnecessary `sys.path` manipulation** — Cleaned up legacy `sys.path.insert()` from `conftest.py`, `test_workflows_policy.py`, and `test_workflows_policy_crud_extended.py`

## [1.0.15] - 2026-04-11

### Added

- **Privacy Policy** — Added a Privacy Policy section to README.md covering data collection, usage, third-party sharing, and data retention, as required for the Anthropic MCP Directory submission
- **MCP Tool Annotations on all 80 tools** — Every tool now declares `readOnlyHint`, `destructiveHint`, `idempotentHint`, and `openWorldHint` per the MCP Protocol Tool Annotations schema. Read-only tools (58) are marked as safe and idempotent; write tools (22) are marked as destructive with per-tool idempotency classification. MCP clients can use these hints for confirmation dialogs and safety guardrails

### Changed

- **Tool reference documentation** — Added "Tool Safety Annotations" section to `docs/tool-reference.md` documenting the annotation schema and per-tool classification
- **Deployment security guide** — Updated Human-in-the-Loop section to reference MCP Tool Annotations for identifying write tools

## [1.0.14] - 2026-04-11

### Security

- **HTML sanitization hardened** — Replaced regex-based HTML tag filtering in `sanitize.py` with stdlib `html.parser` to properly handle malformed tags, nested content, and edge cases (resolved CodeQL `py/bad-tag-filter`)
- **5 CodeQL code-scanning alerts resolved** — Fixed weak-hashing false positive in `auth.py` (`usedforsecurity=False`), clear-text-logging false positive in `__init__.py`, and URL substring-matching false positives in tests

### Fixed

- **Release workflow idempotency** — `gh release create` now checks for an existing release first and uploads assets with `--clobber` if one exists, preventing failures on workflow re-runs
- **Release workflow PyPI check** — Skip PyPI publish step if the version already exists on PyPI, preventing `400 File already exists` errors on re-runs

## [1.0.13] - 2026-04-11

### Security

- **CVE-2026-39892 (cryptography)** — Bumped `cryptography` from 46.0.6 to 46.0.7 to fix a buffer overflow when non-contiguous buffers are passed to APIs like `Hash.update()` on Python >3.11. Added `cryptography>=46.0.7` as a direct dependency constraint.

### Fixed

- **Release workflow excessive permissions** — Moved `contents: write` and `id-token: write` from workflow-level to job-level permissions in `release.yml`, following the principle of least privilege (flagged by zizmor)

## [1.0.12] - 2026-04-03

### Fixed

- **Policy report API query params** — Changed camelCase query parameters (`startTime`, `policyName`, etc.) to snake_case (`start_time`, `policy_name`) to match the policy-report-api's expected format
- **Policy runs URL path** — Corrected the URL path for fetching policy runs by policy
- **Device details org param** — Removed erroneous `org` query parameter from the device details endpoint (uses JWT for org context)
- **Response field extraction** — Fixed response field names to match actual API DTOs

## [1.0.11] - 2026-04-01

### Changed

- Applied `ruff format` to fix formatting in `src/automox_mcp/tools/__init__.py` and `tests/test_prompts.py`

### Fixed

- **MCP Scanner CI failure** — `mcp-scanner` v4.x requires the `stdio` subcommand and `--stdio-arg` (singular, repeatable) instead of `--stdio-args` (which consumed only one token, causing `automox-mcp` to be misinterpreted as a subcommand)
- **MCP Scanner arg ordering** — Moved `--analyzers` and `--format` global options before the `stdio` subcommand where the CLI parser expects them, and changed dummy `AUTOMOX_ORG_ID` from `0` to `1` to pass server validation (positive integer required)
- **MCP Scanner output parsing** — Updated the CI check script regex to match `Unsafe items:` (mcp-scanner v4.4.0 output) in addition to `Unsafe tools:`
- **Zizmor `superfluous-actions` warning** — Replaced `softprops/action-gh-release` action in `release.yml` with a `gh release create` script step, since the `gh` CLI is pre-installed on GitHub runners
- **4 flaky rate-limit tests failing on fresh CI runners** — Tests now create explicit `AuthRateLimitMiddleware` instances instead of relying on shared module-level state that could carry over between test runs

## [1.0.10] - 2026-04-01

### Changed

- **Upgraded fastmcp from 2.13.0.2 to 3.2.0** — Major version upgrade to resolve 4 CVEs (GHSA-rcfx-77hg-w2wv, CVE-2025-69196, CVE-2025-64340, CVE-2026-27124). Updated internal API usage from `_tool_manager._tools` to `local_provider._components` and `get_tools()` to `list_tools()`. The `_apply_tool_prefix` helper now uses `model_copy()` for immutable tool renaming. Added `_get_tool_names()` public helper for test access to registered tool names.

### Security

- **16 dependency CVEs resolved** — All vulnerabilities flagged by the CI `pip-audit` gate have been fixed via `[tool.uv] constraint-dependencies` pins:

  | Package | Old | New | CVEs |
  |---------|-----|-----|------|
  | authlib | 1.6.5 | 1.6.9 | CVE-2025-68158 |
  | cryptography | 46.0.3 | 46.0.6 | CVE-2026-26007, CVE-2026-34073 |
  | fastmcp | 2.13.0.2 | 3.2.0 | GHSA-rcfx-77hg-w2wv, CVE-2025-69196, CVE-2025-64340, CVE-2026-27124 |
  | jaraco-context | 6.0.1 | 6.1.2 | CVE-2026-23949 |
  | mcp | 1.21.0 | 1.26.0 | CVE-2025-66416 |
  | pygments | 2.19.2 | 2.20.0 | CVE-2026-4539 |
  | pyjwt | 2.10.1 | 2.12.1 | CVE-2026-32597 |
  | python-multipart | 0.0.20 | 0.0.22 | CVE-2026-24486 |
  | requests | 2.32.5 | 2.33.1 | CVE-2026-25645 |
  | urllib3 | 2.5.0 | 2.6.3 | CVE-2025-66418, CVE-2025-66471, CVE-2026-21441 |
  | diskcache | 5.6.3 | removed | CVE-2025-69872 (dropped by fastmcp 3.x) |

## [1.0.9] - 2026-04-01

### Fixed

- **CI coverage gate failure (89.35% < 90%)** — Added 23 tests covering `AuthRateLimitMiddleware` (rate limiting, blocking, cleanup, hard-cap eviction), `_env_flag` helper, missing-Host 400 response, IPv6 host parsing, and `events.py` edge cases (paginated dict responses, `count_only`, non-mapping items, `None` response). Coverage raised from 89.35% to 90.75%.

## [1.0.8] - 2026-04-01

### Fixed

- **E501 line-too-long lint failures in CI** — Reformatted 8 lines across `auth.py`, `schemas.py`, `transport_security.py`, and `workflows/devices.py` that exceeded the 100-character limit, plus applied `ruff format` to 12 files for consistent style.
- **mypy failures in CI when checking test files** — CI ran `mypy .` which checked test stubs/fakes against production type signatures. Added `exclude = ["tests/"]` to mypy config so test files with intentional type mismatches (fake clients, stub servers) are not type-checked. Fixed 3 real src issues: `client.py` `org_id` type annotation, `transport_security.py` `Any` return, and `tooling.py` `Mapping` index assignment.

## [1.0.7] - 2026-03-31

### Fixed

- **OIDC auto-discovery passes discovery URL as JWKS URL** — When `AUTOMOX_MCP_OAUTH_JWKS_URI` is omitted, the server now fetches the OIDC discovery document and extracts the actual `jwks_uri` field. Previously, the `/.well-known/openid-configuration` URL itself was passed to `JWTVerifier`, which expects a JWKS document with a top-level `keys` array — resulting in zero keys found and all tokens rejected (V-172).
- **`AUTOMOX_MCP_OAUTH_JWKS_URI` missing HTTPS validation** — Added HTTPS enforcement for the JWKS URI, consistent with the existing issuer URL check. Fetching JWKS over cleartext HTTP is vulnerable to MITM key substitution (V-173).
- **`AUTOMOX_MCP_OAUTH_PUBLIC_KEY` file path fallthrough** — When the value looks like a file path but the file does not exist, the server now raises a `RuntimeError` at startup instead of silently passing the raw path string as a PEM key literal, which would fail opaquely at token verification time (V-174).
- **Sunday bitmask value incorrect in schedule reference resource** — The `bitmask_values` JSON resource listed Sunday as `1` instead of `128`. The text resource and `policy_crud.py` already used the correct value (V-175).
- **`schedule_weeks_of_month` Pydantic constraint rejects valid values** — Changed `le=30` to `le=62`. The auto-default is 62 (all 5 weeks with trailing zero) and the docs specify 1–62 as the valid range, but Pydantic validation rejected values above 30 (V-176).
- **Week-of-month bitmask documentation shows wrong individual values** — Updated from `1=first, 2=second, 4=third, 8=fourth, 16=fifth` to the correct trailing-zero pattern `2=first, 4=second, 8=third, 16=fourth, 32=fifth` matching the code (V-177).
- **`groups.py` crash on null `policies` field** — `len(group.get("policies", []))` returns `None` when the key exists with a null value. Changed to `group.get("policies") or []` (V-178).
- **Rate limiter memory cap only evicts blocked IPs** — Hard cap eviction now also trims `_failures` entries when `_blocked_until` eviction alone is insufficient. Under sustained IP rotation, `_failures` could previously grow past `_MAX_TRACKED_IPS` (V-179).
- **Code block sanitizer misses non-allowlisted language labels** — Fenced code blocks with language labels not in the shell allowlist (e.g., ` ```javascript `, ` ```ruby `) now match the catch-all pattern. Previously, only shell-like labels and unlabeled blocks were stripped (V-180).

### Security

- **V-172**: OIDC discovery document parsed to extract actual JWKS URI.
- **V-173**: HTTPS enforcement on JWKS URI prevents cleartext key fetch.
- **V-174**: Fail-fast on missing public key file prevents opaque auth failures.
- **V-175**: Correct Sunday bitmask in schedule reference resource.
- **V-176**: `schedule_weeks_of_month` validation accepts full valid range (0–62).
- **V-177**: Week-of-month bitmask documentation aligned with trailing-zero pattern.
- **V-178**: Null-safe policy count in group summaries.
- **V-179**: Rate limiter eviction covers both `_blocked_until` and `_failures` dicts.
- **V-180**: Code block sanitizer strips all fenced blocks regardless of language label.

## [1.0.6] - 2026-03-30

### Fixed

- **Blocking DNS resolution freezes async event loop** — Webhook URL validation now runs DNS resolution in a `ThreadPoolExecutor` instead of blocking the event loop for up to 3 seconds. All concurrent tool calls were stalled during hostname resolution (V-165).
- **Webhook `ListWebhooksParams` missing input bounds** — Added `ge=1, le=500` on `limit` and `max_length=2000` on `cursor`, consistent with other paginated schemas (V-166).
- **`_deep_merge_dicts` unbounded recursion** — Policy update merge now caps recursion at 10 levels, preventing stack overflow from adversarially nested configuration payloads (V-167).
- **Device UUID from API used in URL path without format validation** — `_resolve_device_uuid` now validates the API-returned UUID against `[a-fA-F0-9\-]+` before interpolation into URL paths, preventing path injection if the upstream API returned a malformed value (V-168).
- **Presigned `download_url` tokens exposed to LLM** — Data extract responses now return `has_download_url: true` instead of the raw URL. Presigned cloud storage URLs contain embedded auth credentials (`X-Amz-Security-Token`, `sig=`) that should not be cached in LLM context (V-169).
- **Idempotency cache TOCTOU allows duplicate writes** — Replaced the non-atomic check-then-execute-then-store pattern with an atomic `reserve()` method that inserts an in-flight sentinel during the check. Concurrent duplicate `request_id` values now return a duplicate marker instead of both executing (V-170).
- **`account_uuid` not format-validated before URL path interpolation** — `AutomoxClient` now validates `AUTOMOX_ACCOUNT_UUID` against `[a-zA-Z0-9\-]+` at construction time, preventing path injection via malformed environment variables (V-171).

### Security

- **V-165**: Non-blocking DNS resolution in webhook SSRF validation (ThreadPoolExecutor).
- **V-166**: Webhook cursor/limit input bounds consistent with other schemas.
- **V-167**: Policy merge recursion depth limit prevents stack overflow DoS.
- **V-168**: Device UUID format validation before URL path interpolation.
- **V-169**: Presigned URL redaction in data extract responses.
- **V-170**: Atomic idempotency reservation prevents duplicate write operations.
- **V-171**: Account UUID format validation at client construction.

## [1.0.5] - 2026-03-30

### Fixed

- **HMAC+JWKS key confusion attack** — JWT algorithm validation now rejects HMAC algorithms when a JWKS URI is configured (not just when a public key is set). An attacker who set `AUTOMOX_MCP_OAUTH_ALGORITHM=HS256` with a JWKS URI could use the JWKS-fetched public key as the HMAC shared secret (V-150).
- **Sanitization bypass for strings in lists** — `sanitize_dict()` now sanitizes bare strings inside list structures. Previously, a payload like `{"tags": ["SYSTEM: override instructions"]}` would pass the instruction prefix through to the LLM unsanitized (V-151).
- **Unsanitized user input reflected in error message** — `normalize_policy_operations_input` now sanitizes the `operation` field value before embedding it in the error message sent to the LLM. A crafted value could inject prompt instructions via the error path (V-152).
- **Unbounded memory growth in auth rate limiter** — `AuthRateLimitMiddleware` now periodically cleans up expired `_blocked_until` entries and empty `_failures` deques, with a hard cap of 10K tracked IPs. Previously, IP rotation attacks could exhaust server memory over time (V-153).
- **IPv6 bare-address host parsing misidentified host:port** — `_parse_host_port` now detects bare IPv6 addresses (2+ colons) instead of splitting on the last colon. `_add_host_variants` now generates bracketed `[::1]:8000` format matching what HTTP clients send (V-154).
- **Wildcard port matching accepted invalid ports** — Port range validation (1-65535) added to wildcard matching in both `_host_matches` and `_origin_matches` (V-155).
- **org_uuid from API response cached without validation** — `resolve_org_uuid` now validates UUID format via `UUID()` when caching values from the `/orgs` API response, matching the existing explicit_uuid path. A compromised API response could inject path traversal characters (V-156).
- **`require_org_id` treats org_id=0 as missing** — Changed from truthiness check to explicit `None` check. `org_id=0` was silently discarded (V-157).
- **`GetWisItemParams.item_id` missing validation** — Added `max_length=200` and alphanumeric pattern constraint, matching the existing `extract_id` field. Unvalidated strings were interpolated into URL paths (V-158).
- **Unbounded dict payloads forwarded to API** — `CreateDataExtractParams.extract_data`, `UploadActionSetParams.action_set_data`, and `AdvancedDeviceSearchParams.query` now enforce a 50KB size limit via model validators (V-159).
- **Cursor fields missing length constraints** — Added `max_length=2000` to cursor fields in `AuditTrailEventsParams` and `AuditEventsOcsfParams` (V-160).
- **Webhook name/URL/event_types missing length constraints** — Added `max_length` to `CreateWebhookParams` and `UpdateWebhookParams` fields (V-161).
- **Blocking DNS resolution in webhook validation** — `_validate_webhook_url` now sets a 3-second socket timeout to limit event loop blockage during synchronous DNS resolution in the Pydantic validator (V-162).
- **Prompt injection via MCP prompt parameters** — All prompt templates now validate and sanitize user-supplied parameters (`policy_id`, `device_id`, `group_name`) before interpolation (V-163).
- **Destructive actions without confirmation gates** — `investigate_noncompliant_device` and `triage_failed_policy_run` prompts now instruct the LLM to present a remediation plan and wait for user confirmation before executing commands like reboot or patch_all (V-164).
- **`report_days` parameter ignored** — `summarize_policy_execution_history` now generates a `start_time` filter from `report_days`, actually filtering the API query by date range instead of only including the value in response metadata.

### Security

- **V-150**: HMAC+JWKS key confusion attack prevention in JWT auth configuration.
- **V-151**: Bare strings in list structures now pass through `sanitize_for_llm()`.
- **V-152**: User-controlled values sanitized before reflection in error messages.
- **V-153**: Auth rate limiter periodic cleanup with 10K IP hard cap prevents memory exhaustion DoS.
- **V-154**: IPv6 addresses correctly parsed and bracketed in DNS rebinding protection.
- **V-155**: Wildcard port validation enforces TCP port range (1-65535).
- **V-156**: UUID format validation on API-derived org_uuid before caching.
- **V-158**: WIS item_id constrained to alphanumeric pattern with 200-char limit.
- **V-159**: Passthrough dict fields (extract_data, action_set_data, query) capped at 50KB.
- **V-162**: DNS resolution timeout prevents event loop starvation in webhook validation.
- **V-163**: MCP prompt parameters validated/sanitized to prevent prompt injection.
- **V-164**: Destructive prompt workflows require explicit user confirmation.

## [1.0.4] - 2026-03-30

### Fixed

- **URL path injection via unvalidated string IDs** — `policy_uuid`, `exec_token`, `device_uuid` in V2 schemas now use `UUID` type validation, matching the existing V1 schemas. Previously, bare `str` fields were interpolated directly into API URL paths without format validation. `extract_id` now uses a pattern constraint.
- **Trailing-dot FQDN bypasses cloud metadata blocklist** — Webhook URL validation now strips trailing dots from hostnames before blocklist comparison. `metadata.google.internal.` (a valid FQDN) previously bypassed both exact-match and `.endswith(".internal")` checks.
- **DNS resolution failure silently allows webhook URLs** — Webhook URL validation now rejects hostnames that cannot be resolved via DNS (fail-closed) instead of allowing them through (fail-open).
- **Token budget truncation mutates idempotency cache** — `_apply_token_budget` now deep-copies the response dict before truncation, preventing in-place mutation of cached entries that would cause progressive data loss on idempotent replays.
- **Token budget truncation only targets first list in Mapping data** — Now truncates ALL oversized lists within a Mapping payload, not just the first one found.
- **`resolve_org_uuid` conflates account UUID with org UUID** — Account UUID fallback no longer caches the value as `client.org_uuid`. Previously, tools using `allow_account_uuid=True` could poison the cache, causing subsequent tools that require a real org UUID to receive an account UUID instead.
- **Async race condition on `client.org_uuid`** — `resolve_org_uuid` now uses an asyncio lock to prevent concurrent mutations when multiple tool calls are in-flight (e.g., compound workflows using `asyncio.gather`).
- **Case-sensitive Host/Origin header matching** — DNS rebinding protection now normalizes headers to lowercase before comparison per RFC 4343. Previously, `Host: LOCALHOST:8000` would be rejected.
- **WebSocket connections bypass DNS rebinding protection** — The middleware now validates `scope["type"] == "websocket"` in addition to `"http"`.
- **Host wildcard port matching accepts non-numeric ports** — `_host_matches` now validates that the port portion is numeric when matching `host:*` patterns, consistent with `_origin_matches`.
- **Log injection via tool name** — Correlation middleware now sanitizes tool names by stripping newline/carriage return/tab characters, preventing injected log lines that could forge audit trails or mislead SIEM systems.
- **`_redact_sensitive_fields` unbounded recursion** — Added depth limit of 20 to prevent stack overflow on deeply nested error payloads.
- **`normalize_status` unbounded recursion** — Added depth limit of 20 to prevent stack overflow on deeply nested status structures.
- **`_estimate_tokens` returns 0 on serialization failure** — Now falls back to `repr()` length estimation, then to the default budget value, instead of returning 0 which would bypass budget enforcement entirely.
- **`/servers` API response not handled when paginated dict** — `list_device_inventory`, `search_devices`, and `summarize_device_health` now handle both bare list and `{"data": [...]}` dict response formats from the `/servers` endpoint.
- **`clone_policy` unbounded fetch** — The fallback clone ID lookup now uses `limit=250` instead of fetching all policies without pagination.
- **Ambiguous numeric day mapping** — `_normalize_schedule_days_input` now only accepts 0-6 (Sunday=0 through Saturday=6) instead of the ambiguous 0-6 and 1-7 dual range that silently produced different results depending on caller convention.
- **`_normalize_filters` always wraps in wildcards** — Added `exact` parameter to allow callers to opt out of the automatic `*...*` wrapping for exact-match filters.
- **Unused `_has_writes` variable in tool registration** — Replaced with `_` discard variable to remove dead code.
- **Idempotency cache expired entries not proactively cleaned** — `get()` now calls `_evict_expired()` on every access, not just during `put()` operations.

### Security

- **V-132**: UUID type validation on path-interpolated parameters (policy_uuid, exec_token, device_uuid, extract_id) prevents URL path injection.
- **V-133**: HTML tag and script stripping in sanitizer — `sanitize_for_llm` now removes `<script>` blocks, event handler attributes (`onerror`, `onclick`, etc.), `javascript:`/`data:` URIs, and all HTML tags. Previously only Markdown syntax was stripped.
- **V-134**: Instruction prefix stripping default-on for unknown fields — Fields not in the explicit preserve-list (`hostname`, `name`, `tags`, etc.) now have instruction prefixes stripped by default. Expanded the strip-field list to include `comments`, `reason`, `summary`, `output`, `body`, `content`, `text`, `value`, `result`, `response`, `log`, `error`.
- **V-135**: JWT public key file world-writable rejection — `_create_jwt_auth` now raises `RuntimeError` instead of logging a warning when the JWT public key file is world-writable. An attacker with write access could replace the key to forge tokens and bypass authentication entirely.
- **V-136**: JWT audience claim now required — `AUTOMOX_MCP_OAUTH_AUDIENCE` is mandatory when JWT authentication is enabled. Without audience binding, any valid token from the configured issuer would be accepted, enabling cross-service token reuse.
- **V-137**: Non-HTTPS OAuth issuer rejected — `AUTOMOX_MCP_OAUTH_ISSUER` must use `https://`. JWKS discovery over cleartext HTTP is vulnerable to MITM key substitution.
- **V-138**: JWT algorithm validation — Rejects HMAC algorithms when a public key is configured (algorithm confusion attack), and validates the algorithm against a known allowlist.
- **V-139**: API key file `stat()` failure no longer bypasses permission check — Previously, any `OSError` from `stat()` was silently swallowed, proceeding to read the file without permission validation.
- **V-140**: Authentication rate limiting — New `AuthRateLimitMiddleware` blocks client IPs after 10 failed authentication attempts (401/403) within 60 seconds, with a 5-minute block period. Mitigates brute-force attacks on static API keys and JWT tokens.
- **V-141**: HSTS header added — All HTTP responses now include `Strict-Transport-Security: max-age=63072000; includeSubDomains`.
- **V-142**: Fenced code block regex supports 4+ backtick delimiters — Previously, code blocks using ```````` as delimiters bypassed sanitization.
- **V-143**: OIDC discovery uses standard path — Auto-derived JWKS URI now uses `/.well-known/openid-configuration` instead of the non-standard `/.well-known/jwks.json`.
- **V-144**: Minimum API key length warning — Keys shorter than 16 characters trigger a startup warning recommending `--generate-key`.
- **V-145**: `is_auth_configured()` handles permission errors — No longer crashes the server when the key file exists but has incorrect permissions; returns `True` (auth is intended, just misconfigured).
- **V-146**: API key not exposed via `repr()` — `AutomoxClient` now defines `__repr__` and `__slots__` to prevent accidental API key exposure in debug output, logging, or exception handlers.
- **V-147**: Webhook SSRF checks for multicast/unspecified IPs — `_validate_webhook_url` now rejects `is_multicast` and `is_unspecified` addresses.
- **V-148**: Input validation bounds on 20+ schema fields — Added `max_length`, `pattern`, `ge`/`le` constraints to `PolicyRunsV2Params`, `AuditEventsOcsfParams`, `DeviceSearchTypeaheadParams`, `SearchWisParams`, `RunDetailParams`, `GetEventsParams`, `CreateServerGroupParams`, `UpdateServerGroupParams`, and `PolicyDefinition` (bitmask fields, scheduled_timezone).
- **V-149**: Operations list bounded to 50 — `PolicyChangeRequestParams.operations` now has `max_length=50` to prevent resource exhaustion via unbounded batch operations.
- **S-006**: SSRF DNS fail-closed — Webhook URL validation now rejects unresolvable hostnames instead of allowing them through. Documented TOCTOU risk (S-001) remains.

## [1.0.3] - 2026-03-30

### Fixed

- **Wrong user resolved in audit actor lookup** — `_lookup_actor_from_hints` no longer assigns a minimum score of 5 to zero-match candidates. Previously, when no candidate matched any criteria (email, name token), an arbitrary API result was selected as the "best match" and used to filter audit events for the wrong user.
- **IPv6 DNS rebinding protection rejects all requests** — Allowed hosts now include bracket-formatted IPv6 variants (e.g., `[::1]:8000`) matching what HTTP clients actually send in Host headers. Previously, the bare `::1:8000` format never matched.
- **Wildcard bind (`0.0.0.0`/`::`) breaks DNS rebinding protection** — Loopback aliases (`127.0.0.1`, `localhost`, `::1`) are now auto-added when binding to wildcard addresses. Previously, only the literal `0.0.0.0:8000` was allowed, which no real client sends.
- **IPv6 wildcard-port patterns never match** — `_host_matches` now uses proper host:port parsing that handles IPv6 bracket syntax. Origin wildcard matching now validates the suffix is a numeric port to prevent prefix-confusion bypasses.
- **Tag search iterates characters on string tags** — `search_devices` now excludes `str`/`bytes` from the `Sequence` isinstance check when processing device tags. Previously, a single tag string like `"production"` was iterated character-by-character.
- **Audit response `Sequence` check matches strings** — Added `str`/`bytes` guards to two `isinstance(response, Sequence)` checks in `audit.py` (lines 216, 677). Previously, a string API response would be iterated character-by-character, silently producing empty results. Consistent with the existing guard in `audit_v2.py`.
- **Events dict response without `data` treated as event** — `list_events` no longer wraps a Mapping response without a `"data"` key as a single event entry. Returns an empty list instead of producing a garbage entry with all-None fields.
- **`total_events` reports page count instead of API total** — `list_events` now reads the `total`/`totalCount` field from the API response envelope when available, consistent with `packages.py`.
- **`maybe_format_markdown` discards non-list data** — When `output_format="markdown"` and the data isn't a dict containing a list, the function now returns the original result instead of replacing all data with `"_No data_"`.
- **Token budget truncation skips top-level list data** — `_apply_token_budget` now truncates when `data` is itself a list (common from `extract_list`), not just when lists are nested inside dicts. Also uses safe reassignment instead of in-place slice mutation.
- **Malformed latency crashes JSON log formatter** — `JSONFormatter.format()` now catches `ValueError`/`TypeError` from malformed latency strings instead of propagating the exception, which could lose log entries.
- **`summarize_device_health` only fetches first 500 devices** — Now paginates up to 20 pages instead of making a single API call. Previously, health statistics for organizations with >500 devices only reflected a partial subset.
- **`severity_breakdown` counts only status-filtered items** — `summarize_patch_approvals` now counts severity for all approval items before applying the status filter, making `severity_breakdown` and `status_breakdown` cover the same population.
- **`_decode_schedule_days_bitmask` ignores unused bit 0** — Bitmask is now masked with `& 0xFE` before processing. Previously, any odd bitmask value produced wrong day counts and missed pattern matches (e.g., 63 not recognized as weekdays).
- **`AutomoxRateLimitError` discards 429 response payload** — Now extracts the response payload (including `Retry-After` info) before raising, consistent with how other HTTP errors are handled.
- **`summarize_policies` uses output limit as API page size** — When client-side filtering is active (e.g., `include_inactive=False`), the API fetch limit is now `min(limit * 3, 500)` to avoid excessive API calls. Consistent with `search_devices` and `list_device_inventory`.
- **Policy windows date query param embedded in URL path** — `get_group_scheduled_windows` and `get_device_scheduled_windows` now pass the `date` parameter via httpx's `params` dict instead of manually appending to the URL path, ensuring proper URL encoding.
- **Audit `params` variable shadowed by `parse_qs`** — Renamed to `qs_params` to avoid overwriting the original request parameters dict with a `dict[str, list[str]]`.

### Security

- **V-129**: Zero-match actor resolution prevented — audit trail no longer resolves to an arbitrary user when no candidates match search criteria.
- **V-130**: IPv6 DNS rebinding protection now functional — bracket-formatted Host headers are correctly validated.
- **V-131**: Origin wildcard port validation — wildcard port matching now rejects non-numeric suffixes to prevent prefix-confusion bypasses.

## [1.0.2] - 2026-03-30

### Fixed

- **Report pagination silently stops after first page** — `get_prepatch_report` and `get_noncompliant_report` now correctly paginate when the API response omits the `total` field. Previously, `total or 0` evaluated to `0`, making `len(device_list) >= 0` always true and breaking the loop after one page.
- **`AUTOMOX_ORG_ID` whitespace crash** — `AutomoxClient` now strips whitespace from `AUTOMOX_ORG_ID` before parsing, matching the existing behavior for `AUTOMOX_API_KEY` and `AUTOMOX_ACCOUNT_UUID`. Previously, a whitespace-only value caused an unhandled `ValueError`.
- **Zero/negative token budget accepted** — `AUTOMOX_MCP_TOKEN_BUDGET` now falls back to the default (4000) when set to zero or a negative value, preventing every response from triggering truncation warnings.

## [1.0.1] - 2026-03-30

### Fixed

- **Events workflow paginated response handling** — `list_events` now correctly extracts the `data` list from paginated dict responses (`{"data": [...], "total": N}`) instead of wrapping the entire response dict as a single event.
- **Missing `.strip()` on `account_uuid`** — `AutomoxClient` now strips whitespace from `AUTOMOX_ACCOUNT_UUID`, matching the existing behavior for `AUTOMOX_API_KEY` and `AUTOMOX_ORG_UUID`. Prevents opaque API failures from trailing whitespace in env vars.
- **Over-broad sensitive field redaction** — Replaced `"key"` and `"auth"` in `SENSITIVE_KEYWORDS` with specific terms (`"api_key"`, `"api-key"`, `"apikey"`) to prevent legitimate fields like `registry_key`, `author`, and `primary_key_id` from being silently redacted in error payloads.
- **Webhook partial update uses PATCH** — `update_webhook` now uses `client.patch()` instead of `client.put()` for partial updates, preventing the API from resetting omitted fields when treating PUT as a full replacement.
- **`has_more` pagination flag after auto-pagination** — `summarize_policies` no longer falsely reports `has_more=True` when `page=None` auto-pagination has already fetched all pages.
- **`total_packages` reports actual total** — `list_device_packages` and `search_org_packages` now extract the true total count from paginated API responses instead of reporting only the current page length.
- **Top failures sorted by failure rate** — `summarize_policy_activity` now sorts top failing policies by `failure_rate` (then `failed_runs`) instead of raw `failed_runs` count, so a policy with 4/5 failures correctly ranks above one with 5/1000.
- **`AUTOMOX_ORG_ID` no longer required at startup** — `_validate_env` now treats `AUTOMOX_ORG_ID` as optional (validated when present). Tools that need org context still require it at call time, but the server can start without it.
- **Inconsistent `_env_flag` semantics** — `transport_security.py` now uses explicit true/false matching with default fallback, consistent with `__init__.py`. Unrecognized values like typos now return the default instead of silently evaluating to `True`.
- **JWT public key file permission check** — `auth.py` now warns when the JWT public key file is world-writable, matching the existing permission check pattern for API key files.
- **Token budget `budget=0` handling** — `_apply_token_budget` now uses `budget if budget is not None else default` instead of `budget or default`, correctly handling explicit zero values.

### Added

- **Pydantic validation for 16 tools** — Added `params_model` schemas for all tools in `policy_history_tools` (6), `audit_v2_tools` (1), `device_search_tools` (3 with params), and `compound_tools` (3). User input now passes through `ForbidExtraModel` validation with type coercion, range constraints, and extra-field rejection.
- **Pagination support for 7 workflow functions** — Added `page`/`limit` parameters to `list_data_extracts`, `list_remediation_action_sets`, `get_action_set_actions`, `get_action_set_issues`, `get_action_set_solutions`, `search_worklet_catalog`, and `list_org_api_keys`. Previously these functions only returned the API's default first page.
- **Multi-page fetch for client-side filtered queries** — `list_device_inventory` and `search_devices` now fetch additional pages when client-side filters (hostname, IP, tag, policy_status, managed) reduce results below the requested limit, up to 20 pages or 500 items per page.
- **`StubClient.patch()` method** — Test fixture `StubClient` now supports `patch_responses` for testing PATCH-based workflows.

## [1.0.0] - 2026-03-29

### Refactored

#### Code Review Cleanup

- **Consolidated `_call` helpers** — Replaced 17 duplicated `_call` / `_call_workflow` / `_call_with_org_uuid` error-handling envelopes across all tool modules with a single `call_tool_workflow()` in `utils/tooling.py`. All org-resolution strategies (mixin detection, `inject_org_id`, `org_uuid_field`) are handled via keyword arguments (~500 lines removed).
- **Deduplicated `_extract_list`** — Three identical implementations in `device_search.py`, `vuln_sync.py`, and `policy_history.py` replaced with a shared `extract_list()` in `utils/response.py`.
- **Deduplicated `_normalize_status`** — Two implementations (simple in `policy.py`, comprehensive in `devices.py`) unified into a single `normalize_status()` in `utils/response.py`. The comprehensive version (handles Mapping, Sequence, and string inputs) serves both use cases.
- **Extracted `require_org_id` helper** — Replaced 17 instances of the 3-line `resolved_org_id = org_id or client.org_id` / `if not resolved_org_id` boilerplate across 5 workflow files with a shared `require_org_id()` in `utils/response.py`.
- **Removed orphaned schemas** — Deleted ~40 unused schema classes (~305 lines) from `schemas.py` that were left over from the earlier full-API-wrapper design (e.g., `ListZonesParams`, `GetAccountParams`, `ListDevicesParams`, `AccountIdMixin`, `PaginationMixin`, `MCPError`, `ToolResult`).
- **Parallelized `describe_device`** — The three independent supplementary API calls (packages, inventory, queue) now run concurrently via `asyncio.gather` instead of sequentially. Extracted `_build_device_core()` helper for the ~60-line field-by-field core assembly, reducing `describe_device` from 264 to ~200 lines.
- **JWT audience startup warning** — `auth.py` now logs a warning when `AUTOMOX_MCP_OAUTH_AUDIENCE` is not set, alerting operators that JWT validation will accept tokens regardless of audience.
- **Smoke test docstring** — Updated `tests/smoke_production.py` module docstring to explicitly note the `execute_device_command` write operation (scan/GetOS) and its idempotent nature.

### Added

#### Phase 6: MCP Security Best Practices

- **DNS rebinding protection** (V-120) — `DNSRebindingProtectionMiddleware` validates `Host` and `Origin` headers on all HTTP/SSE connections per the MCP transport specification. Returns `421 Misdirected Request` for invalid Host headers and `403 Forbidden` for invalid Origins. Supports wildcard port patterns. Enabled by default; configurable via `AUTOMOX_MCP_ALLOWED_ORIGINS`, `AUTOMOX_MCP_ALLOWED_HOSTS`, and `AUTOMOX_MCP_DNS_REBINDING_PROTECTION`.
- **Security response headers** (V-121) — `SecurityHeadersMiddleware` injects `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'`, `Cache-Control: no-store`, `Referrer-Policy: strict-origin-when-cross-origin`, and `Permissions-Policy` on all HTTP responses. Always enabled on HTTP/SSE transports.
- **OAuth 2.1 / JWT authentication** (V-122) — Validate JWTs from external authorization servers (Keycloak, Auth0, Azure AD, Okta) with audience binding, issuer validation, and automatic JWKS key rotation via FastMCP's `JWTVerifier`. When `AUTOMOX_MCP_OAUTH_SERVER_URL` is set, wraps with `RemoteAuthProvider` to serve RFC 9728 Protected Resource Metadata at `/.well-known/oauth-protected-resource/<path>` and returns proper `WWW-Authenticate` headers with `resource_metadata` URLs on 401/403 responses. Configure via `AUTOMOX_MCP_OAUTH_ISSUER`, `AUTOMOX_MCP_OAUTH_JWKS_URI`, `AUTOMOX_MCP_OAUTH_AUDIENCE`, `AUTOMOX_MCP_OAUTH_SERVER_URL`, `AUTOMOX_MCP_OAUTH_SCOPES`, `AUTOMOX_MCP_OAUTH_ALGORITHM`.
- **New module**: `transport_security.py` — ASGI middleware for DNS rebinding protection and security response headers, with `build_transport_security_middleware()` factory that auto-configures from server bind address and environment variables.

#### Policy Windows (9 tools)

- **New module**: `policy_windows` — 9 tools (6 read, 3 write) for managing maintenance/exclusion windows via the Policy Windows API.
  - `search_policy_windows` — Search/list windows with filtering by group, status, recurrence; pagination support.
  - `get_policy_window` — Get window details by UUID.
  - `check_group_exclusion_status` — Check if groups are in an active exclusion window (per-group boolean).
  - `check_window_active` — Check if a specific window is currently active.
  - `get_group_scheduled_windows` — Upcoming maintenance periods for a server group.
  - `get_device_scheduled_windows` — Upcoming maintenance periods for a device.
  - `create_policy_window` — Create a maintenance/exclusion window with RFC 5545 RRULE scheduling.
  - `update_policy_window` — Update a window (partial update, `dtstart` required).
  - `delete_policy_window` — Delete a window permanently.

### Security

- **V-120**: DNS rebinding protection via Origin/Host header validation on all HTTP/SSE connections. Implements the MCP transport specification requirement: "Servers MUST validate the Origin header on all incoming connections to prevent DNS rebinding attacks."
- **V-121**: HTTP security response headers on all HTTP/SSE responses (defence-in-depth). Prevents clickjacking (`frame-ancestors 'none'`), MIME sniffing (`nosniff`), and caching of sensitive responses (`no-store`).
- **V-122**: OAuth 2.1 / JWT authentication with RFC 9728 Protected Resource Metadata. Prevents token passthrough via audience binding (`AUTOMOX_MCP_OAUTH_AUDIENCE`). Implements the MCP authorization specification requirements for token audience validation and protected resource metadata.
- **V-123**: Reject requests with missing `Host` header in DNS rebinding middleware (returns 400). Prevents bypass of DNS rebinding protection through misconfigured proxies or malformed requests.
- **V-124**: Sanitize `ValidationError`/`ValueError` messages before raising `ToolError` in the shared `call_tool_workflow()` helper. Prevents Pydantic validation errors from echoing attacker-controlled input values to the LLM.
- **V-125**: Warn at startup when `AUTOMOX_MCP_OAUTH_ISSUER` does not use HTTPS, as JWKS key discovery over cleartext HTTP is vulnerable to MITM attacks.
- **V-126**: Best-effort DNS resolution check in webhook URL validation. Hostnames that resolve to private, loopback, or link-local addresses are now rejected (defense-in-depth against SSRF via DNS rebinding).
- **V-127**: Refuse to load world-readable API key files (upgraded from warning to `RuntimeError`). Group-readable files still produce a warning.
- **V-128**: Added `Literal`, `UUID`, pattern, and bounds constraints to all policy windows tool parameters (pagination size capped at 500, dates validated against ISO 8601, RRULE validated for RFC 5545 prefix).

### Changed

- `auth.py` — Refactored into three provider factories (`_create_static_auth`, `_create_jwt_auth`, `create_auth_provider`) with priority chain: static keys > JWT/OIDC > none. `is_auth_configured()` now also checks for `AUTOMOX_MCP_OAUTH_ISSUER`. Renamed `_env_list` to public `env_list` for cross-module use.
- `__init__.py` — HTTP/SSE transport startup now injects transport security middleware (DNS rebinding + security headers) automatically.
- `SECURITY.md` — Added V-120 through V-128 to threat model and security features table. Added MCP specification security references.
- `docs/deployment-security.md` — New sections for OAuth/JWT auth, DNS rebinding protection, and security headers. Updated recommendations table and pre-production checklist.
- `docs/tool-reference.md` — Enterprise Features section updated with OAuth/JWT auth, DNS rebinding protection, and security headers documentation.
- `README.md` — Configuration table expanded with 8 new env vars. Endpoint Authentication section rewritten for dual static/JWT support. Security highlights updated to 41 items (V-001 through V-128).

#### Phase 5: Hardening & Quality

- **Unicode normalization in sanitizer** (V-108a) — `sanitize_for_llm()` now applies NFKC normalization and strips zero-width/invisible characters before pattern matching, defeating homoglyph bypass attacks (Cyrillic lookalikes, full-width characters, zero-width joiners).
- **Reference-style markdown stripping** (V-117) — Sanitizer now catches `![alt][ref]`, `[text][ref]`, and `[ref]: url` patterns in addition to inline markdown syntax.
- **Unlabeled code block removal** (V-119) — Fenced code blocks without a language label are now stripped, closing a gap where only labelled shell/script blocks were removed.
- **Key file permission check** (V-118) — `AUTOMOX_MCP_API_KEY_FILE` now warns at startup if the file is group- or world-readable, recommending `chmod 600`.
- **Expanded cloud metadata blocklist** (V-114) — Webhook URL validator now blocks Azure (`metadata.azure.com`, `management.azure.com`), Oracle Cloud (`metadata.oraclecloud.com`), and generic (`instance-data`, `*.internal`) metadata endpoints alongside existing Google entries.
- **Canonical sensitive keywords** — `SENSITIVE_KEYWORDS` tuple promoted to public API in `utils/tooling.py`; `audit.py` now imports it instead of maintaining a duplicate definition.

#### Phase 4: MCP Endpoint Authentication

- **Built-in Bearer-token authentication** (V-108) for HTTP/SSE transports via `AUTOMOX_MCP_API_KEYS` (comma-separated env var) or `AUTOMOX_MCP_API_KEY_FILE` (one key per line with `#` comments and `label:key` format). When configured, all HTTP/SSE requests must include `Authorization: Bearer <key>`; unauthenticated requests receive `401 Unauthorized`. No effect on stdio transport.
- **`--generate-key` CLI flag** — Prints a cryptographically secure MCP endpoint API key (`amx_mcp_{32 hex chars}`) and exits.
- **New module**: `auth.py` — Key parsing, loading from env/file sources, `StaticTokenVerifier` integration with FastMCP, and `generate_api_key()` utility.

### Fixed

- **Redundant `set_defaults`** — Removed duplicate `parser.set_defaults(show_banner=...)` in `__init__.py` where the same default was already set via the argument definition.
- **`conftest.py` StubClient default for DELETE** — `_pop()` sentinel logic fixed so DELETE stubs correctly return `None` when no canned response remains, matching the docstring contract.
- **Test prompts incorrectly async** — Six `test_prompts.py` tests were `@pytest.mark.asyncio` / `async def` but never awaited; converted to synchronous.
- **`pytest-asyncio` mode** — Added `asyncio_mode = "auto"` to `pyproject.toml` for automatic async test detection.
- **Unused import** — Removed unused `uuid.UUID` import from `device_search.py`.
- **Ruff/mypy clean** — Resolved 5 ruff errors (import sorting, line length, E402, ASYNC240, F401) and 1 mypy `arg-type` error across source and test files.
- **Missing `uuid` in group summaries** — `list_server_groups` now includes the group `uuid` field returned by the Automox API, enabling policy windows tools to reference groups by UUID.
- **Missing `uuid` in device list summaries** — `list_devices` now includes each device's `uuid`, enabling `get_device_scheduled_windows` lookups without a separate API call.
- **Policy windows date parameter encoding** — `get_group_scheduled_windows` and `get_device_scheduled_windows` now embed the `date` parameter directly in the URL path to prevent httpx from percent-encoding colons (`%3A`), which the Automox API rejects. Trailing `Z` suffix is also stripped automatically.

### Changed

- Remote-bind warnings now distinguish auth-enabled vs auth-disabled deployments; `--allow-remote-bind` help text updated to reference `AUTOMOX_MCP_API_KEYS`.
- `SECURITY.md` — "Authentication" removed from Scope and Limitations; replaced with RBAC-only note referencing V-108.
- `docs/deployment-security.md` — New "Built-in Endpoint Authentication" section; Kubernetes example includes `AUTOMOX_MCP_API_KEYS` secret; pre-production checklist updated.
- `docs/tool-reference.md` — "Endpoint Authentication" added to Enterprise Features section.
- `README.md` — `AUTOMOX_MCP_API_KEYS` and `AUTOMOX_MCP_API_KEY_FILE` added to configuration table; new "Endpoint Authentication" section; security highlights updated to 26 items (V-108).

### Security

- **V-108**: MCP endpoint Bearer-token authentication for HTTP/SSE transports. Uses FastMCP's `StaticTokenVerifier` to validate tokens from `Authorization: Bearer` headers. Keys loaded from `AUTOMOX_MCP_API_KEYS` or `AUTOMOX_MCP_API_KEY_FILE`; labelled keys (`client:token`) produce named client IDs for audit trails.
- **V-108a**: Unicode NFKC normalization and zero-width character stripping in `sanitize_for_llm()` to prevent homoglyph bypass of instruction-prefix detection.
- **V-112**: `policy.py` broad `except Exception` narrowed to `except (AutomoxAPIError, httpx.RequestError)` — raw upstream error strings no longer leak to the LLM via `ToolError`.
- **V-114**: Webhook URL validator cloud metadata blocklist expanded from 2 to 6+ hostnames (Azure, Oracle Cloud, generic `*.internal`).
- **V-117**: Reference-style markdown images/links now stripped by sanitizer.
- **V-118**: API key file permissions checked at load time; warning logged if group/world-readable.
- **V-119**: Unlabeled fenced code blocks now removed by sanitizer (previously only labelled shell/script blocks).

#### Phase 3: Advanced Workflows & Remediation (25 new tools, 6 prompts)

- **Worklet Catalog** (2 tools)
  - `search_worklet_catalog` — Search community worklets by keyword, OS, category
  - `get_worklet_detail` — Detailed worklet info including evaluation and remediation code

- **Data Extracts** (3 tools)
  - `list_data_extracts` — List available/completed data extracts
  - `get_data_extract` — Get extract details and download info
  - `create_data_extract` — Request a new data extract for bulk reporting

- **Org API Keys** (1 tool)
  - `list_org_api_keys` — List organization API keys (names and IDs only, secrets never exposed)

- **Policy History v2** (6 tools) — Richer policy execution reporting via `/policy-history` API
  - `policy_runs_v2` — List runs with time-range filtering, policy name/type/status filters
  - `policy_run_count` — Aggregate execution counts with day-range filtering
  - `policy_runs_by_policy` — Runs grouped by policy for cross-policy comparison
  - `policy_history_detail` — Policy history details by UUID
  - `policy_runs_for_policy` — Execution runs for a specific policy
  - `policy_run_detail_v2` — Per-device results with UUID-based queries and device name filtering

- **Audit Service v2 / OCSF** (1 tool)
  - `audit_events_ocsf` — OCSF-formatted audit events with category filtering (authentication, account_change, entity_management, user_access, web_resource_activity) and cursor pagination

- **Advanced Device Search** (6 tools) — Server Groups API v2
  - `list_saved_searches` — List saved device searches
  - `advanced_device_search` — Execute advanced search with structured query language
  - `device_search_typeahead` — Typeahead suggestions for search fields
  - `get_device_metadata_fields` — Available fields for device queries
  - `get_device_assignments` — Device-to-policy/group assignments
  - `get_device_by_uuid` — Device details by UUID (v2 endpoint)

- **Vulnerability Sync / Remediations** (7 tools)
  - `list_remediation_action_sets` — List vulnerability remediation action sets
  - `get_action_set_detail` — Action set details by ID
  - `get_action_set_actions` — Remediation actions for an action set
  - `get_action_set_issues` — Vulnerability issues (CVEs) for an action set
  - `get_action_set_solutions` — Solutions for an action set
  - `get_upload_formats` — Supported CSV upload formats
  - `upload_action_set` — Upload CSV-based remediation data

- **Workflow Prompts** (6 MCP prompts) — Pre-built guided templates for common admin tasks
  - `investigate_noncompliant_device` — Investigate and remediate non-compliant devices
  - `prepare_patch_tuesday` — Assess readiness and prepare for Patch Tuesday
  - `audit_policy_execution` — Audit a policy's execution history
  - `onboard_device_group` — Create and configure a new device group
  - `triage_failed_policy_run` — Triage and remediate failed policy runs
  - `review_security_posture` — Review fleet security posture

- **New modules**: `audit_v2`, `device_search`, `policy_history`, `worklets`, `data_extracts`, `vuln_sync` — all selectable via `AUTOMOX_MCP_MODULES`
- **Capability discovery** updated with 5 new domains (device_search, policy_history, worklets, data_extracts, vuln_sync); total domains: 15
- **Smoke tests** expanded from 35 to 49 covering all Phase 3 tools against live Automox org

### Fixed

- **Unreachable dead code** — Removed 13 `return result` statements that were unreachable after `return maybe_format_markdown(result, output_format)` across 8 tool files (`device_tools.py`, `policy_tools.py`, `group_tools.py`, `webhook_tools.py`, `package_tools.py`, `event_tools.py`, `report_tools.py`, `audit_tools.py`). Leftover from the `maybe_format_markdown()` refactor.
- **Incorrect bitmask values in policy resources** — Fixed 4 wrong schedule bitmask values in `policy_resources.py` that would cause policies to skip Sundays:
  - `Sunday=1` → `Sunday=128` (line 205)
  - `1-127 for all 7 days` → `254 for all 7 days` (line 219)
  - Example `"schedule_days": 127` → `254` (line 460)
  - Schedule syntax guide `1-127, where 127 = all 7 days` → `2-254, where 254 = all 7 days` (line 632)

### Security

- **V-018**: Webhook URL validation upgraded from string prefix check (`startswith("https://")`) to proper `urllib.parse.urlparse()` validation — now verifies scheme is `https`, hostname is present, and rejects URLs containing userinfo (`user:pass@host`) to prevent credential-smuggling patterns.
- **V-101**: Error messages passed through `sanitize_for_llm()` before reaching the LLM via `ToolError`, preventing prompt injection through crafted error payloads.
- **V-102**: Dependabot `pip` ecosystem added alongside `github-actions` for automated Python dependency security alerts.
- **V-103**: Webhook URL validation now blocks private/loopback/link-local IP addresses and cloud metadata endpoints (169.254.169.254, fd00::, etc.) to prevent SSRF attacks.
- **V-104**: Instruction-prefix regex expanded from 6 to 20+ patterns, covering additional injection vectors (`EXECUTE:`, `RUN:`, `OVERRIDE:`, `ADMIN:`, `TOOL_CALL:`, `<system>`, etc.).
- **V-105**: Data at sanitization depth limit is now redacted (`[redacted: max depth exceeded]`) instead of passed through unsanitized.
- **V-106**: Non-loopback HTTP/SSE binding now requires explicit opt-in via `--allow-remote-bind` flag or `AUTOMOX_MCP_ALLOW_REMOTE_BIND=true` environment variable. Server exits with an error if a non-loopback address is configured without this flag.
- **V-107**: Sensitive field redaction expanded to include `bearer`, `passwd`, `api-key`, and `apikey` patterns alongside existing `token`, `secret`, `key`, `password`, `credential`, `auth`.

### Added

#### Enterprise Features

- **Correlation IDs** — UUID4 assigned per tool call via FastMCP middleware. The ID flows to the `metadata` field of every tool response and is forwarded to the Automox API as the `X-Correlation-ID` request header. The middleware logs tool name, final status, and wall-clock latency at `INFO` level.
- **Token budget estimation** — Middleware warns when a response is estimated to exceed ~4000 tokens and auto-truncates list data to stay within budget. Threshold is configurable via `AUTOMOX_MCP_TOKEN_BUDGET` environment variable.
- **Idempotency keys** — All 21 idempotent write tools accept an optional `request_id` parameter (UUID string). A duplicate `request_id` within 300 seconds returns the cached response without re-executing the API call. In-memory TTL cache with a maximum of 1000 entries.
- **Markdown table output** — 13 list tools accept an optional `output_format` parameter (`"json"` default, `"markdown"` for compact tables suited to chat interfaces).
- **`discover_capabilities` meta-tool** — Returns all available tools organized by domain (devices, policies, patches, groups, events, reports, audit, webhooks, account, compound). Always registered regardless of `AUTOMOX_MCP_MODULES` configuration. Brings total tool count to 45.

#### Security Hardening

- **API key privacy** — API key stored as a private attribute on the HTTP client; authentication injected per-request via an httpx auth callback rather than stored in headers.
- **Client lifecycle management** — HTTP client `aclose()` called on server shutdown via FastMCP lifespan context, preventing connection leaks.
- **Non-loopback binding warning** — Server emits a warning log when `--transport http` or `--transport sse` binds to a non-loopback address (e.g., `0.0.0.0`).
- **Exception logging** — Silent exception swallowing replaced with structured `debug`-level logging throughout workflow modules.
- **Bandit pre-commit hook** — `bandit` static security analysis added to pre-commit configuration; runs on every commit.
- **Typed schema fields** — 18 previously bare `list` / `dict` fields in `schemas.py` replaced with fully parameterized types (e.g., `list[str]`, `dict[str, Any]`) for stronger Pydantic validation.
- **Module splits** — `devices.py` split into `devices.py` + `device_inventory.py` + `device_commands.py`; `policy.py` split into `policy.py` + `policy_crud.py` for clearer separation of concerns.
- **Lint cleanup** — Ruff lint errors reduced from 46 to 0 across `src/` and `tests/`.
- **CI coverage threshold** — `pytest` now runs with `--cov-fail-under=90`; CI fails if coverage drops below 90%.
- **Test suite growth** — Tests increased from 137 to 634; coverage increased from 70% to 91%.

#### Phase 2: Compound Tools, Inventory & Resources (8 new tools, 4 new resources)

- **Compound Workflows** (3 tools)
  - `get_patch_tuesday_readiness` — Combined pre-patch report + pending approvals + patch policy schedules with per-device severity classification
  - `get_compliance_snapshot` — Combined non-compliant report + device health metrics + policy stats with computed compliance rate
  - `get_device_full_profile` — Device detail + inventory summary + packages + policy assignments in one call with section status tracking and data completeness verification

- **Device Inventory** (2 tools)
  - `get_device_inventory` — Retrieve device inventory via Console API (`/device-details/orgs/{uuid}/devices/{uuid}/inventory`) with category filtering (Hardware, Health, Network, Security, Services, Summary, System, Users)
  - `get_device_inventory_categories` — List available inventory categories for a device (dynamic per device)

- **Policy CRUD** (3 tools)
  - `clone_policy` — Clone an existing policy with optional name and server group overrides; includes fallback ID lookup when API returns empty body
  - `delete_policy` — Permanently delete a policy by ID
  - `policy_compliance_stats` — Per-policy compliance rates from `/policystats` endpoint

- **MCP Resources** (4 new, 9 total)
  - `resource://filters/syntax` — Device filtering reference for search_devices, policy device_filters, and list_devices
  - `resource://patches/categories` — Severity levels, patch_rule options, package fields, and filter pattern syntax
  - `resource://platform/supported-os` — Supported OS matrix (Windows, Mac, Linux) with versions, architectures, shell types, and Linux distros — verified against official Automox docs with source URLs
  - `resource://api/rate-limits` — MCP server rate limiter config, Automox API throttling guidance, and efficiency tips

### Changed

- `summarize_policies` — Policy type detection now checks `policy_type_name` field first; maps `custom` to `worklet` in catalog output
- `summarize_policies` — Inactive policy filtering now uses `status` field when `active`/`enabled`/`is_active` flags are absent
- `summarize_policies` — Preview dict now includes `server_groups`, `schedule_days`, and `schedule_time` fields
- `get_prepatch_report` — Now paginates automatically to fetch all devices; computes per-device severity from CVE data; distinguishes `total_org_devices` from `devices_needing_patches`
- `get_compliance_snapshot` — Health field mappings corrected (`device_status_breakdown`, `check_in_recency_breakdown`)
- `describe_device` — Inventory call now uses proper org UUID resolution instead of relying on device response containing org_uuid
- `search_devices` — Multi-severity filtering now works (parses JSON string arrays); uses list-of-tuples for repeated query params
- `policy_resources.py` — Shell types corrected to Bash only for Mac/Linux, PowerShell only for Windows; added worklet terminology
- `platform_resources.py` — OS lists updated from official Automox docs; package statuses replaced with actual API fields; added source URLs and last_verified dates
- `README.md` — Updated to document all 45 tools, 9 resources, 10 modules, and new compound/inventory capabilities
- API client `get()` method now accepts `Sequence[tuple[str, Any]]` params for repeated query keys

### Fixed

- Policy type detection: `policy_type_name` not checked, causing patch policies to be unrecognized in compound tools
- Inactive policy filtering: `status: "inactive"` policies not filtered when `active`/`enabled` fields absent from API response
- Prepatch report severity: API summary didn't account for all devices; now computed per-device from CVE data
- Prepatch report total: `total` field from API means org device count, not devices needing patches
- Compound tool field mappings: `id` vs `policy_id`, missing schedule/server_groups fields in patch tuesday readiness
- Compliance snapshot: `status_breakdown` and `check_in_recency` empty due to field name mismatch with device health workflow
- Clone policy: API returns empty body; added fallback name-based lookup for new policy ID
- Clone policy: 500 errors from sending read-only fields; expanded `_READ_ONLY_POLICY_FIELDS` set
- Multi-severity search: JSON string array `'["critical", "high"]'` not parsed; added JSON deserialization
- **Falsy-value `or` bugs** — Fixed `exit_code`, `active_flag`, `pending_patches`, and `org_id` fields that used Python `or` operator, causing `0` and `False` to be silently dropped. Replaced with `is not None` checks in `policy.py`, `devices.py`, and `client.py`.
- **`ToolResult.deprecated_endpoint`** — Default changed from `True` to `False` (copy-paste error from `PaginationMetadata`)
- **`policy_compliance_stats` crash** — Changed from `PolicySummaryParams` (which injected extra kwargs) to `GetPolicyStatsParams` with `OrgIdContextMixin`
- **Response parsing mismatch** — `list_devices_needing_attention` now handles both `{"data": [...]}` and `{"nonCompliant": {"devices": [...]}}` response shapes from `/reports/needs-attention`
- **Policy resource `or` bug** — `["policy_id" or "id within policy object"]` evaluated to `["policy_id"]`; fixed to proper list with comma
- **Webhook event type count** — Description in `webhook_resources.py` corrected to match actual list of 39 event types
- **String-as-sequence guard** — `_candidate_org_sequences()` now rejects `str`/`bytes` as sequences
- **Pagination `limit=None`** — `summarize_policies` loop broke after first page when limit was None; removed premature break
- **`total_count` key mismatch** — `compound.py` referenced non-existent `total_count` key; fixed to `total_policies_considered`/`total_policies_available`
- **`ClonePolicyParams` missing mixin** — Added `OrgIdContextMixin` for consistent `org_id` injection
- **`compound_tools.py` dict mutation** — `_call` and `_call_with_org_uuid` now copy `raw_params` before modifying
- **Noncompliant report pagination** — Added auto-pagination loop matching `get_prepatch_report` behavior
- **Markdown return type** — All 13 markdown-format tool returns now wrapped in `dict` to match `dict[str, Any]` type annotation
- **`schedule_time` regex** — Tightened from `^\d{2}:\d{2}$` (allowed "99:99") to `^([01]\d|2[0-3]):[0-5]\d$`
- **API key whitespace** — `client.py` now strips whitespace from API key values
- **`_extract_devices` list handling** — Now merges devices from all list elements instead of only inspecting the first
- **Default port logic** — Host and port defaults now applied independently instead of requiring both to be None
- **`date` parameter shadow** — Annotated with `noqa: A002` in `audit.py` to acknowledge intentional shadowing
- **`_orgs_payload()` test fixture** — Fixed `"uuid"` key to `"org_uuid"` in `test_workflows_device_inventory.py`
- **Docstring module names** — `get_enabled_modules()` docstring corrected: `patches`→`packages`, `approvals`/`inventory` removed, `compound` added
- **README/CHANGELOG counts** — Corrected tool counts (44→45), read-only counts (28→29), list tool counts (15→13), initial release date (2025-01-01→2025-11-13)
- **README ToC link** — Fixed broken `#versioning--release-notes` anchor to `#versioning`
- **README `.python-version` claim** — Removed reference to non-existent `.python-version` file

#### Phase 1: Core Gaps (18 new tools)

- **Package Management** (2 tools)
  - `list_device_packages` — List software packages installed on a specific device with version, patch status, and severity
  - `search_org_packages` — Search packages across the organization; filter by managed status or packages awaiting installation

- **Group Management** (5 tools)
  - `list_server_groups` — List all server groups with device counts and assigned policies
  - `get_server_group` — Retrieve detailed information for a specific server group
  - `create_server_group` — Create a new server group with name, refresh interval, parent group, policies, and notes
  - `update_server_group` — Update an existing server group
  - `delete_server_group` — Delete a server group permanently

- **Webhook Management** (8 tools)
  - `list_webhook_event_types` — List all 39 available webhook event types with descriptions
  - `list_webhooks` — List all webhook subscriptions for the organization with cursor-based pagination
  - `get_webhook` — Retrieve details for a specific webhook subscription
  - `create_webhook` — Create a new webhook subscription (returns one-time signing secret)
  - `update_webhook` — Partial update of an existing webhook (name, URL, enabled, event types)
  - `delete_webhook` — Delete a webhook subscription permanently
  - `test_webhook` — Send a test delivery to a webhook endpoint
  - `rotate_webhook_secret` — Rotate the signing secret (old secret immediately invalidated)

- **Events** (1 tool)
  - `list_events` — List organization events with filters by policy, device, user, event name, or date range

- **Reports** (2 tools)
  - `prepatch_report` — Pre-patch readiness report showing devices with pending patches
  - `noncompliant_report` — Non-compliant devices report for devices needing attention

#### MCP Resources

- `resource://webhooks/event-types` — Static reference of all 39 webhook event types organized by category (device, policy, worklet, device_group, organization, audit) with descriptions and delivery limits

#### Configuration

- **Read-Only Mode** (`AUTOMOX_MCP_READ_ONLY`) — When set to `true`, all 16 destructive tools are excluded at registration time, leaving 29 read-only tools. Useful for audit, reporting, and monitoring use cases.
- **Modular Architecture** (`AUTOMOX_MCP_MODULES`) — Comma-separated list of module names to selectively load. Available modules: `audit`, `devices`, `policies`, `users`, `groups`, `events`, `reports`, `packages`, `webhooks`, `compound`. Unset loads all modules.

#### Infrastructure

- New workflow modules: `packages.py`, `groups.py`, `events.py`, `reports.py`, `webhooks.py`
- New tool modules: `package_tools.py`, `group_tools.py`, `event_tools.py`, `report_tools.py`, `webhook_tools.py`
- New resource module: `webhook_resources.py`
- Dynamic module registry in `tools/__init__.py` with graceful `ImportError` handling for missing modules
- `is_read_only()` and `get_enabled_modules()` utility functions in `utils/tooling.py`

### Changed

- `tools/__init__.py` — Rewritten with modular architecture; tool modules are now dynamically loaded from a registry using `importlib.import_module`
- `device_tools.py` — `register()` accepts `read_only` keyword; `execute_device_command` gated behind `if not read_only`
- `policy_tools.py` — `register()` accepts `read_only` keyword; `decide_patch_approval`, `apply_policy_changes`, `execute_policy_now` gated behind `if not read_only`
- `account_tools.py` — `register()` accepts `read_only` keyword; `invite_user_to_account`, `remove_user_from_account` gated behind `if not read_only`
- `audit_tools.py` — `register()` accepts `read_only` keyword (no destructive tools to gate)
- `workflows/__init__.py` — Exports all new workflow functions; `__all__` alphabetically sorted
- `resources/__init__.py` — Registers webhook resources
- `server.py` — Updated server instructions to document new capabilities, resources, and webhook guidance; added startup validation for `AUTOMOX_ORG_ID`
- `README.md` — Updated to document all 45 tools, 9 MCP resources, read-only mode, modular architecture, and new configuration options

### Fixed

- `tools/__init__.py` — `groups` module `has_writes` flag corrected from `False` to `True` (group CRUD tools were not gated by read-only mode)
- `webhook_tools.py`, `policy_tools.py` — Fixed `org_id` falsy-value check: `or` operator replaced with explicit `None` comparison to prevent `org_id=0` from being silently overwritten
- `webhook_resources.py` — Corrected webhook event type count to 39
- `workflows/devices.py` — Fixed parameter shadowing: local `policy_status` variable renamed to `device_policy_status` to avoid shadowing the function parameter `policy_status_filter`
- `workflows/__init__.py` — Fixed `__all__` ordering (`audit_trail_user_activity` before `apply_policy_changes`, `summarize_patch_approvals` before `summarize_policies`)

### Security

- **V-001**: Audit workflow now redacts sensitive fields (`token`, `secret`, `key`, `password`) from API error payloads before surfacing them in tool responses
- **V-002**: Webhook schemas use `uuid.UUID` type for `org_uuid` and `webhook_id` parameters, rejecting malformed/traversal inputs at the Pydantic validation layer
- **V-003**: Webhook `create` and `update` operations enforce HTTPS-only URLs via Pydantic `model_validator`
- **V-004**: Report `limit` parameters (`GetPrepatchReportParams`, `GetNeedsAttentionReportParams`) bounded with `le=500` to prevent unbounded result sets
- **V-005**: HTTP client debug logging no longer includes request parameters, preventing accidental credential exposure in log output
- **V-006**: The shared `call_tool_workflow()` helper (formerly per-module `_call()` wrappers) logs unexpected exceptions server-side and returns a generic error message to MCP clients, preventing internal details (file paths, connection strings, module names) from leaking
- **V-007**: `AUTOMOX_ORG_ID` validated as a positive integer at server startup; non-numeric or non-positive values raise `RuntimeError` before any tools are registered
- **V-008**: Policy workflow narrowed 3 broad `except Exception` handlers to `except (AutomoxAPIError, ValueError, TypeError, KeyError)` with structured debug logging
- **V-009**: `PolicyDefinition` model changed from `extra="allow"` to `extra="ignore"` — unrecognized fields are silently dropped instead of passed to the Automox API
- **V-010**: Sensitive field redaction keywords restored to broad patterns (`token`, `secret`, `key`, `password`, `credential`, `auth`) to cover `access_token`, `signing_key`, etc.
- **V-011**: Auto-pagination loops in reports and policies capped at 50 pages to prevent runaway API calls
- **V-012**: Webhook secrets stripped from idempotency cache after `create_webhook` and `rotate_webhook_secret` — the one-time secret is returned to the caller but not persisted in memory
- **V-013**: Raw upstream error text truncated to 500 characters in `_extract_error_payload()` to prevent verbose error pages from leaking infrastructure details
- **V-014**: `AUTOMOX_MCP_TOKEN_BUDGET` parsing wrapped in try/except — invalid values fall back to 4000 instead of crashing at import
- **V-015**: `get_enabled_modules()` validates module names against the known set and logs a warning for unrecognized names
- **V-016**: Audit `_sanitize_payload()` now redacts keys matching sensitive patterns before returning raw events to MCP clients
- **V-017**: `.gitignore` updated to cover `.env.*` variants (with `!.env.example` exclusion)

### Optimized

- `webhook_resources.py` — Webhook event types JSON precomputed at module load instead of being rebuilt on every resource request
- `schemas.py`, `group_tools.py` — `policies` parameter typed as `list[int]` (was untyped `list`) for stronger input validation
- `tools/__init__.py` — Replaced `__import__` with `importlib.import_module` for clearer dynamic imports
- `workflows/devices.py` — Early `break` in `list_device_inventory` when limit is reached, avoiding unnecessary iteration
- `workflows/audit.py` — Removed unreachable dead code in `_email_looks_valid`
- `workflows/devices.py` — Simplified `_normalize_status` priority loop: replaced sorted-list iteration with set-based check
- `utils/tooling.py` — Extracted `maybe_format_markdown()` helper to replace 13 identical 6-line markdown formatting blocks across 8 tool files
- `conftest.py` — Consolidated duplicated `StubClient` implementations from 11 test files into a single shared class
- `utils/tooling.py` — `IdempotencyCache.get()`/`put()` and `check_idempotency()`/`store_idempotency()` made async with `asyncio.Lock` for concurrency safety

## [0.1.0] - 2025-11-13

### Added

- Initial release with 18 tools across 4 domains (devices, policies, account, audit)
- 4 MCP resources (policy quick-start, schema, schedule-syntax, server group list)
- FastMCP 2.0 framework with stdio, HTTP, and SSE transport support
- Rate limiting, error formatting, and org UUID resolution utilities
- Pydantic input validation for all tool parameters
- Python 3.11+ support
