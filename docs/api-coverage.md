# API Coverage & Intentional Omissions

This document records what the Automox MCP server deliberately does **not** expose, and the policy that governs destructive operations. It exists so that a coverage gap is never ambiguous: every documented Automox Console API operation is either wrapped, tracked for build, or intentionally omitted here with a rationale.

Audited against the Automox Console API OpenAPI bundle (`ax-console-bundle.yaml`, version `2026-05-28`): **115 documented operations**. Coverage verified by registering the server and reading the live tool set, not by reading prose. Undocumented-but-wrapped paths (endpoints the live tenant serves that the spec omits) are tracked separately in [#95](https://github.com/AutomoxCommunity/automox-mcp/issues/95) and are **not** coverage gaps.

The server exposes 144 tools (92 read / 52 write). Effectively every documented **read** operation is covered; the omissions below are all secret-exposing endpoints (every documented write/delete/upload is now either wrapped or gated).

The **Webhooks API** is a *separate* published OpenAPI document (`Automox Webhooks API` v1.0.0), not part of the Console API bundle above. The server now wraps **all 9** of its paths — see [Webhooks API coverage](#webhooks-api-coverage) below. The **Device Settings API** is a third OpenAPI document; all 5 of its operations are wrapped, see [Device Settings API coverage](#device-settings-api-coverage). Taken together, the server can assert it wraps **100% of the published Automox Console API and Webhooks API**, and all of the Device Settings API, with the single deliberate exception of secret-exposing endpoints (Section 1).

## Three categories

Everything the server chooses not to do falls into one of three buckets:

1. **Secrets** — never handled, in or out. Permanent.
2. **Destructive** — exposed under a two-tier safety policy (ask-first vs. gated), or omitted when neither tier is appropriate.
3. **Everything else** — a build backlog, tracked as issues.

---

## 1. Secrets — never handled

**Principle: the server never returns secret material and never lets the model set it.** Credentials enter only via environment/config (`AUTOMOX_API_KEY`, etc.) and are never logged, persisted, or echoed back through a tool. The model can neither read a secret nor write one.

This is permanent policy, not a backlog item. It unifies several decisions:

| Omitted / guarded | Operation | Rationale |
|---|---|---|
| `decryptOrganizationApiKey` | `POST /users/{userId}/api_keys/{id}/decrypt` | Returns a live plaintext API key. Never wrapped. |
| `decryptGlobalApiKey` | `POST /global/api_keys/{keyId}/decrypt` | Returns a live plaintext account-scoped key. Never wrapped. |
| `FullUpdateUserById` | `PUT /users/{userId}` | Full-replace body accepts `password`/`password1`/`password2`/`tfa_type` — an account-takeover write. We wrap the `PATCH` variant (`update_user`) instead, with password fields stripped. |
| (field redaction) | User DTO `intercom_hmac`, Zone DTO `access_key` | Secret fields are redacted from every projection that would otherwise surface them. |

API-key **metadata** (list/create/get/update) is wrapped — only the secret material is off-limits.

---

## 2. Destructive operations — a two-tier policy

Most destructive operations **are** exposed; the server already ships create/update/delete tools across policies, webhooks, groups, saved searches, API keys, windows, users, and remote-control actions. The question for each is *how* it is exposed.

**Meta-principle: gate (require an explicit, default-off env flag) only when per-call human confirmation cannot meaningfully protect the operator.** Otherwise, rely on the host client's confirmation dialog.

### Tier 1 — Ask-first (default on, subject to `AUTOMOX_MCP_READ_ONLY`)

Single-target, human-vettable, recoverable destructive or real-world actions. Each carries `readOnlyHint: false` and `destructiveHint: true`, so a compliant host surfaces a confirmation dialog. The human in the loop is genuinely sufficient.

Examples: `delete_policy`, `delete_webhook`, `delete_server_group`, `delete_saved_search`, `delete_*_api_key`, `delete_policy_window`, `delete_action_set`/`delete_action_sets_bulk` (reconstructable via re-upload), `remove_user_from_account`, `execute_policy_now` (triggers a human-curated policy), `execute_device_command` (one device), `splashtop_install`/`uninstall`/`force_disconnect` (one device; `force_disconnect` is fully reversible — reconnect).

**Reversibility and disruption are handled here, not by gating.** A reboot is disruptive but recoverable and single-target → confirm, don't gate.

### Tier 2 — Gated (default-off env flag)

An operation is gated when confirmation is insufficient because it is:

- **(A) Uncontainable by scale** — acts across many endpoints in one call by design; the operator can't meaningfully reason about the blast radius from a confirmation prompt.
- **(B) Unrecoverable / self-lockout** — removes your own ability to manage or recover the endpoint afterward; there is no undo and no remote path back in.
- **(C) Opaque / arbitrary** — model-authored code execution on endpoints, where confirming the call doesn't reveal what will actually run.

Note: *bulk alone is not a gate.* `batch_update_devices` is bulk but only applies tags (reversible metadata) → Tier 1. The gate is bulk **and** destructive/real-world.

`create_device_settings_job` is the closest call: one job can change a real setting (scan interval, OS auto update, or the Windows update source, including a WSUS server) on up to 1,000 devices (500 to add, 500 to remove). It stays Tier 1 because the confirmation shows the whole change: one setting, one value, and the explicit device list, with no hidden payload (not C). The change is recoverable: another job with the earlier value, or a remove-only job with this value, restores the devices, and none of these settings removes the ability to manage the device (not B). It is also the only way to change these settings in an organization whose devices own them, so a default-off gate would leave those organizations, including every hosted user, without the tool. A wrong WSUS URL is the costliest mistake it allows, which is why the tool description asks to check the URL before sending it.

| Tool | Flag | Trigger |
|---|---|---|
| `apply_remediation_actions` | `AUTOMOX_MCP_ALLOW_APPLY_REMEDIATION_ACTIONS` | **(C)** `patch-with-worklet` runs a model-selected worklet (arbitrary script) on endpoints; a confirmation dialog can't convey the payload. (Triggering a *human-built* worklet policy via `execute_policy_now` stays Tier 1 — a human vetted that payload.) |
| `remediate_vulnerabilities` | `AUTOMOX_MCP_ALLOW_REMEDIATE_VULNERABILITIES` | **(A)** one bulk-dispatch call patches up to 1,000 device IDs; the operator can't reason about that blast radius from a confirmation prompt. It installs only Automox patches, so it is not (C), and it has its own flag so enabling it does not also enable `apply_remediation_actions`'s worklet path. |
| `splashtop_bulk_install_uninstall` | `AUTOMOX_MCP_ALLOW_SPLASHTOP_BULK_INSTALL_UNINSTALL` | **(A)** one call installs/uninstalls the Splashtop client across an entire server group. The flag name mirrors the tool: it gates *deploying/removing the client software* fleet-wide, not starting remote-control sessions (`splashtop_initiate_connection`, which is not env-gated). |
| `delete_device` | `AUTOMOX_MCP_ALLOW_DELETE_DEVICE` | **(B)** `DELETE /servers/{id}` destroys the device record and its history — not reconstructable through the MCP, and there is no create-device counterpart (agents self-register), so a wrongly deleted record has no MCP-side undo. Per-call confirmation cannot restore it. |

### MCP App write-flows

Interactive MCP App UIs (the `io.modelcontextprotocol/ui` extension; see `docs/tool-reference.md`) that drive a write are **review surfaces over an existing write tool — not a new tool and not a new gate.** The UI calls the underlying tool by name through the host's `CallTool` bridge, so the write inherits that tool's tier verbatim: the host confirmation dialog (Tier 1) or env flag (Tier 2) fires exactly as it does for a direct call. The patch-approval review App (`ui://automox/patch-approval.html`) drives the Tier-1 `decide_patch_approval`, and the policy blast-radius review App (`ui://automox/policy-blast-radius.html`) re-invokes the Tier-1 `apply_policy_changes` with `preview=false`; in read-only mode those write tools are not registered, so the Apps degrade to view-only. The remediation-apply review App (`ui://automox/remediation-apply.html`) drives the **Tier-2** `apply_remediation_actions` (patch-now) — and because that tool is registered only when `AUTOMOX_MCP_ALLOW_APPLY_REMEDIATION_ACTIONS` is set, the App's apply is inert until the env gate is on (the review remains usable). The App deliberately does **not** offer `patch-with-worklet` — that arbitrary-code path (trigger C) stays a direct, explicitly-constructed tool call. When adding a write-flow App, pick the entry/write tool by its existing tier here — do **not** add a parallel gate for the App.

**Bridge-reuse security invariants.** Reusing the existing gated write tool via the host `CallTool` bridge is the *safer* architecture — it inherits read-only-mode de-registration, idempotency (`request_id`), and `destructiveHint` annotations, all of which a new `@app.tool()` backend would bypass. But the destructive gate is **host-consent-driven** (there is no in-tool confirm token), so every write-flow App must hold:

1. **Host mediation.** An App→host `CallTool` on a `destructiveHint: true` tool must trigger the *same* host consent as a model-issued call; it must **not** auto-execute. Otherwise the sole human checkpoint for a patch/remediation write is lost.
2. **Review-↔-execute fidelity.** The bridge call must be built from the *same vetted data shown in the App review*, and the consent prompt should display the real params. App HTML renders tenant-controlled strings, so a "reviewed ≠ executed" decoupling is the worst-case bug. Concretely: keep the write-App client JS **minimal and `eval`-free**, and derive the `CallTool` params **only from vetted/escaped data** (the structured payload the App reviewed), never by re-parsing rendered HTML or interpolating raw tenant strings into the call. This — not a CSP knob — is the real defense against a tampered-payload write.
3. **CSP — deny-all, with a higher bar to loosen.** Write-App `ui://` resources stay **deny-all**: an empty `ResourceCSP`, no added allowed domains — the same floor as the read-only triage pilot, and the strictest setting the mechanism can express. (Verified against FastMCP 3.4.2: `ResourceCSP` is **domain-only** — `connect_domains`/`resource_domains`/`frame_domains`/`base_uri_domains` are origin source-lists that *add* origins to the host's directives; it exposes no `'unsafe-inline'`/`'unsafe-eval'`/nonce control, so the host owns the inline-script policy and there is nothing stricter to set.) The bar to **loosen** is higher for a write-App than for a read-only one: any domain addition needs explicit security justification, because a write-App's UI both *displays the data under review* and *triggers a privileged write* — a relaxed `connect-src` is an exfiltration/tamper channel. Never add a domain the review doesn't strictly need.

The shipped Apps (#179–#181) satisfy these: the apply payload is built from the reviewed structured data (the rendered approval id / the captured `operations` / the rendered solution + its devices) — never re-parsed from HTML — the client JS is `eval`-free and escapes every value before `innerHTML`, the bridge issues a host-mediated `tools/call` with no auto-execute, and each App ships an empty (deny-all) `ResourceCSP`.

**Access certification (#182) — write-side reality.** Review is fully supported: `list_users` surfaces `account_rbac_roles` / `rbac_roles`. Acting on findings is **partial**, and for three distinct reasons (do not conflate them):

- **Role change** — *no tool.* `update_user` is profile-only (firstname/lastname/email/tfa_type; password is deliberately excluded); a user's RBAC role is settable only at invite time via `invite_user_to_account(account_rbac_role=...)`. This is a true API gap.
- **Membership revoke** — *exists, gated, but unreachable.* `remove_user_from_account` is Tier-1 but **UUID-keyed**, and no sanctioned listing surfaces the account-user UUID (`list_users` / `get_user` project numeric `id`). Blocked on the UUID-listing gap ([#193](https://github.com/AutomoxCommunity/automox-mcp/issues/193)).
- **API-key revocation** — *fully wireable today, numeric-keyed:* `list_users` → `list_user_api_keys(user_id)` → `update_user_api_key(is_enabled=False)` / `delete_user_api_key`.

So #182 ships read-only by **deliberate scope choice** — **not** because "the API has no write." API-key revocation is deferred to a fast-follow ([#192](https://github.com/AutomoxCommunity/automox-mcp/issues/192)); role change is an API gap; membership revoke is blocked on the UUID gap ([#193](https://github.com/AutomoxCommunity/automox-mcp/issues/193)).

### Omitted on destructive grounds

None currently. `deleteDevice` (`DELETE /servers/{id}`) was the sole candidate and, after verified demand ([#123](https://github.com/AutomoxCommunity/automox-mcp/issues/123)), now ships **gated** behind `AUTOMOX_MCP_ALLOW_DELETE_DEVICE` (category B above) — not ask-first, consistent with the earlier statement that if a concrete need arose it would ship gated.

---

## 3. Build backlog

The documented-surface build items from [#111](https://github.com/AutomoxCommunity/automox-mcp/issues/111) are now **covered**:

| Operation | Tool | Tier |
|---|---|---|
| `PUT /servers/{id}` (`updateDevice`: `custom_name`, `server_group_id`, `exception`, `tags`, `ip_addrs`) | `update_device` | **Not destructive** — plain write, no gate. Fills the single-device-update hole `batch_update_devices` (tags only) doesn't cover. |
| `DELETE /orgs/{org}/remediations/action-sets/{id}` (`deleteActionSet`) | `delete_action_set` | Tier 1 ask-first (reconstructable via re-upload) |
| `DELETE /orgs/{org}/remediations/action-sets` (`deleteActionSetsBulk`) | `delete_action_sets_bulk` | Tier 1 ask-first (console metadata, not endpoint state) |

**Implementation note — `delete_action_sets_bulk`:** wraps the native bulk endpoint `DELETE /…/action-sets` with a JSON body `{"ids": [...]}` (schema `delete-action-set`, `console-api.yaml` `2026-05-08`; responds `204`) — a single atomic call.

**Multipart uploads ([#106](https://github.com/AutomoxCommunity/automox-mcp/issues/106)) — both covered:**

| Operation | Tool | Status |
|---|---|---|
| `POST /orgs/{org}/remediations/action-sets/upload` (`uploadRemediationCSV`) | `upload_action_set` | **Covered.** `AutomoxClient.post_multipart` now sends real `multipart/form-data`. Contract confirmed live 2026-05-31: `source` is a **query param** (enum); the body carries `file` + `format` (same enum). The earlier 500 was `source` sent as a form field with an empty query string. CSV arrives as inline `csv_content` text — no SSRF/file-read surface. |
| `POST /policies/{policyID}/files` (`uploadPolicyFile`) | `upload_policy_file` | **Covered, gated, local-only.** Required-Software installer upload (up to 10 GB). Mechanism decision: **`file_path`** (server reads a local file) — `base64` is impractical at GB scale and `file_url` was rejected (would require building SSRF defense from scratch for marginal value). Confined by: env-gate `AUTOMOX_MCP_ALLOW_UPLOAD_POLICY_FILE` (default off) + a required directory allowlist `AUTOMOX_MCP_UPLOAD_ALLOWED_DIRS` (paths canonicalized; `..`/symlink escape rejected) + **stdio-only** (the tool isn't registered under a remote transport, and `main()` refuses to start a remote transport while the flag is on). The installer streams to Automox and never passes through the model. |

---

## API key behavior — Advanced Device Search family (mechanism unconfirmed)

Account/global API keys behave **inconsistently** on the Server Groups API v2 search endpoints; org-scoped keys work reliably. Observed live (an earlier revision of this section claimed the endpoints flatly "only accept org-scoped keys" — that was an overclaim, falsified a day later by the same key working in one org):

| Key | When | Org(s) | Result |
|---|---|---|---|
| Account key (full admin, freshly issued) | day 1 | every org it could see | `403`, uniform |
| Org-scoped key (freshly issued) | day 2 | its org | `200` immediately, correct results |
| Same account key, untouched | day 2 | the org where the org key had been used | `200` |
| Same account key, untouched | day 2 | three other orgs | `403` |

Not explained by: key type alone, key age/propagation alone, the owner's org membership (member of all orgs), or any visible per-org role difference. One candidate is lazy per-org provisioning in the search service triggered by a successful org-key access — unconfirmed; raised with the platform team. Affected tools:

`advanced_device_search`, `device_search_typeahead`, `create_saved_search`, `update_saved_search`, `delete_saved_search`, `list_saved_searches`, `list_searches_for_device`, `get_device_assignments`

Other `/server-groups-api/` endpoints (`get_searchable_fields` / metadata, `list_devices_for_policies`) accepted the account key throughout — the inconsistency is endpoint-level, not family-wide. Classic v1 endpoints (`/servers`, `/policies`, …) accept either key type.

**Operational guidance (stands regardless of mechanism):** use an org-scoped key — the README setup instructions say so. A `403` on these tools while reads work elsewhere usually means the key, not the user's permissions.

---

## Webhooks API coverage

The Webhooks API (`Automox Webhooks API` v1.0.0) is published as a **separate** OpenAPI document from the Console API bundle. It defines 9 paths; the server now wraps **all of them**:

| Path | Tool |
|---|---|
| `GET /webhooks/event-types` | `list_webhook_event_types` |
| `GET /organizations/{org_uuid}/webhooks` | `list_webhooks` |
| `POST /organizations/{org_uuid}/webhooks` | `create_webhook` |
| `GET /organizations/{org_uuid}/webhooks/{id}` | `get_webhook` |
| `PUT /organizations/{org_uuid}/webhooks/{id}` | `update_webhook` (uses `PATCH` — see below) |
| `DELETE /organizations/{org_uuid}/webhooks/{id}` | `delete_webhook` |
| `POST /organizations/{org_uuid}/webhooks/{id}/test` | `test_webhook` |
| `POST /organizations/{org_uuid}/webhooks/{id}/secret/rotate` | `rotate_webhook_secret` |
| `GET /organizations/{org_uuid}/webhooks/{id}/deliveries` | `list_webhook_deliveries` |

**No webhook DTO returns secret material.** The signing secret is write/rotate-only — surfaced once on `create_webhook`/`rotate_webhook_secret` and never returned by any read. The `DeliveryLog` projection (`id, eventType, success, statusCode, error, durationMs, timestamp`) carries no credentials.

**Spec drift (cross-ref [#95](https://github.com/AutomoxCommunity/automox-mcp/issues/95)):** the doc documents the update operation as `PUT`, but `update_webhook` issues a `PATCH` (partial update) — which the live API accepts. Tracked with the other API-team spec gaps.

---

## Device Settings API coverage

In an organization whose devices own their settings, the scan interval, OS auto update and Windows update source are set per device through apply jobs, and server-group saves that change them are refused (`DEVICE_OWNED_SETTINGS`). Every operation of the Device Settings API is wrapped:

| Operation | Tool | Tier |
|---|---|---|
| `GET /organizations/{orgUuid}/scan/device-settings/jobs` | `list_device_settings_jobs` | Read |
| `GET /organizations/{orgUuid}/scan/device-settings/jobs/{jobId}` | `get_device_settings_job` | Read |
| `POST /organizations/{orgUuid}/scan/device-settings/jobs` | `create_device_settings_job` | Tier 1 ask-first. Bulk (up to 500 devices per half), but it changes configuration, not code. A job does not keep the devices' earlier values; another job with the earlier value undoes it, or a remove-only job with this value sends the devices back to the organization's default. |
| `POST /organizations/{orgUuid}/scan/device-settings/jobs/{jobId}/cancel` | `cancel_device_settings_job` | Tier 1 ask-first. Does not undo devices already changed. |
| `POST /organizations/{orgUuid}/scan/device-settings/values/{setting}` | `add_device_setting_value` | Plain write, no gate. Adds an option to the organization's list without applying it; values cannot be removed through the API. |

Selections are validated locally the way the API does (`add`, `remove` or both, each 1 to 500 distinct RFC 9562 device UUIDs, no device in both halves) and are never split into several jobs, because the newest job for a setting wins on every device it shares with an earlier one. A job create that ends with no clear result (no response, any 5xx or 3xx even with an error code, a 408 or 499 timeout, a reply that cannot be read or has no `jobId`, or a cancelled call) may have created its job, so it is not retried, a resend with its `request_id` is answered with `unclear: true` instead of being sent, and the error repeats the API's rule for a resend: look for the job first, and leave out devices that a later job for the same setting has changed since. The job list is capped at 15 jobs a page (the API allows 200) so a page fits the default response budget. Which value each device holds is not in the Device Settings API, so no tool reads it.

## Vulnerability Sync findings API coverage

The Vulnerability Sync API serves the findings that a Tenable or Rapid7 connection imports. It is not in the published Console API bundle, so it is outside the 100% claim above. Coverage is in the `vulnerability_findings` module: the reads, then bulk-dispatch (the CSV action-set tools stay in `vuln_sync`):

| Operation | Tool | Tier |
|---|---|---|
| `GET /organizations/{orgUuid}/vuln-sync/configs` | `list_vuln_sync_configs` | Read. Returns `id`, `vendor`, `name` and `status` per config; the other fields (schedule, vendor config, last sync) are dropped. The API returns every config in one page. |
| `GET /organizations/{orgUuid}/vuln-sync/configs/{configId}/findings/summary` | `get_vulnerability_view_summary` | Read. Returns only `viewCounts` (the four default views' card counts; the console's awaiting-rescan, outside-coverage and unmatched badges read the same fields, and its patchable badge reads `patchable.solutionCount`, the same number whenever every patchable row has a device) and `finishedAt`. A 404 before the first sync, and a summary written before view counts shipped, return a message instead of an error. `findings/view-stats` is not used: it returns one view per call. |
| `GET /organizations/{orgUuid}/vuln-sync/configs/{configId}/solutions/patchable` | `list_vulnerability_view` (`view=patchable`) | Read. Always sends `shape=lean`. Filters: `severity`, `osFamily`, `isKev` (`false` is confirmed not KEV; an unknown KEV status matches neither value), `search`; the other filters and `sortBy` are not exposed. The tool drops each row's `devices` (one row can hold thousands, and the budget cuts whole rows only); `deviceCount` stays and `get_vulnerability_solution` pages the devices. It also cuts `plugins` and `coveringPolicies` to the first 3, as `id` and `name`, with `pluginCount` and `coveringPolicyCount`: nested in a row, the budget never cuts them, and full objects are about 75 tokens each. `limit` 1 to 20 (default 10, which fits the default token budget; the budget halves a cut page once, so 20 is the most that fits after a cut), `cursor`/`nextCursor`. A reply whose `items`, `total` or `nextCursor` has the wrong type is an unexpected-shape error. The cursor is an offset pinned to the snapshot, filters and sort, but devices deleted after the sync are dropped before paging, so a row whose last device is deleted mid-walk moves the later rows up with no 409: the tool says to restart when `metadata.total` changes. When the token budget cuts rows, `next_cursor` is withheld, since it points past the whole page. The API caps a page by bytes, so a page can hold fewer rows than `limit` and still have a `nextCursor`. A 409 (a newer sync published mid-pagination) becomes an error that says to restart from the first page. |
| `GET /organizations/{orgUuid}/vuln-sync/configs/{configId}/solutions/unmatched` | `list_vulnerability_view` (`view=awaiting_rescan`, `outside_coverage` or `unmatched`) | Read. Always sends `view` and `shape=compact`, the lightest shape whose device rows carry `customerReason`. Each row is cut to the lean shape (no `cves`), its `devices` dropped as on the patchable list, and gets `reasons`: the devices' `customerReason` (or `unsupportedReason` when there is none, mapped back to its slug through the vocabulary's labels) counted, with labels, plus `otherReasons` from `supersededReasons` when any device has them. If the vocabulary cannot be read, the page is still served, each reason labelled with its slug and `metadata.labels` set. Same filters, paging, budget and 409 handling as the patchable list, plus `category` (comma-joined; the API requires `view`, and every category belongs to the unmatched view, so the tool refuses `category` with another view). The other filters, `groupOsMonthly` and `sortBy` are not exposed. |
| `GET /organizations/{orgUuid}/vuln-sync/configs/{configId}/solutions/vocabulary` | `list_vulnerability_view` (the three unmatched views) | Read once per call, after a page that has rows; an empty page skips it. Supplies the reason and category labels. Static per vuln-sync build and not cached across calls. |
| `GET /organizations/{orgUuid}/vuln-sync/configs/{configId}/solutions/patchable/{solutionKey}` and `.../solutions/unmatched/{solutionKey}` | `get_vulnerability_solution` (`view=patchable` reads the first; the three unmatched views read the second) | Read. The route returns every device at once and does not page, so the tool pages the devices itself and reads the whole drilldown on each page. It orders them by `deviceUuid` (the API does not promise an order), with the requested view's devices first on the unmatched views, then pages with `device_limit` (default 15, max 50) and an opaque `device_cursor`. The cursor holds the offset and a hash of the ordered device IDs, bound to the view and key: if the list changed between pages (a new sync, or the vocabulary ordering applied on one page and not on the next), the tool refuses the cursor and says to restart, instead of skipping or repeating a device. 15 devices with execution history plus 10 each of CVE IDs, plugins and covering policies with long names measured about 3,100 tokens, under the default budget. When the budget cuts a page anyway, `next_cursor` and `dispatch` are withheld and the tool says to retry with a smaller `device_limit`. `cveIds`, `plugins` and `coveringPolicies` are capped at 10 each, with `cveCount` (from the API), `pluginCount` and `coveringPolicyCount` as totals: they sit under `data.solution`, which the budget never cuts. Each device keeps 18 fields: `deviceUuid`, `customName`, `hostname`, `osFamily`, `serverGroup`, `patchStatus`, `fixedAt`, `daysExposed`, `covered`, `lastExecution` (patchable route only), `detectionConfidence` and `potentialReasons` (unmatched only) and the reason fields `customerReason`, `unsupportedReason`, `supersededReasons`, `upgradeOptions`, `versionLineEnded` and `versionCeiling`. Every other field is dropped, such as the match diagnostics, the IP address, freshness and the seen times. `plugins` and `coveringPolicies` keep `id` and `name`. The unmatched route takes no `view`: it returns the solution's devices in all three unmatched views and in none, and its `deviceCount` can be higher than the list row's. The tool does not filter them, since the API does not mark every device's view, but it puts the devices that the reason fields place in the requested view first: `customerReason` (present only in the serving view) through the vocabulary's reason `view`, else an `unsupportedReason` as `outside_coverage` unless it is "OS build no longer serviced", which is in no finding view. That needs `solutions/vocabulary`, read once per call on the unmatched route when the solution has more than one device; if it fails, the devices are ordered by `deviceUuid` only and `metadata.device_order` says so. A patchable page adds `dispatch` (`solutionId` = `solutionKey`, the AX package name; `deviceIds` = the page's `deviceUuid` values), one `items` entry for `remediate_vulnerabilities`, which sends it to `POST .../patches/bulk-dispatch`. The drilldown has one row per (solution, device), so the IDs need no de-duplicating. A reply without `solutionKey`, a device without `deviceUuid`, or a reason field or list of the wrong type is an unexpected-shape error. Unmatched keys are vendor plugin IDs, which bulk-dispatch refuses, so they get no `dispatch`. A 404 `Solution not found` becomes a not-found error; an unknown config stays an API error. |
| `POST /organizations/{orgUuid}/vuln-sync/configs/{configId}/patches/bulk-dispatch` | `remediate_vulnerabilities` | **Tier 2, gated** by `AUTOMOX_MCP_ALLOW_REMEDIATE_VULNERABILITIES` (category A). The route the console's Patch and Patch & Restart buttons call. Sends `items` (`solutionId`, `deviceIds`), `reboot` and `overrideExclusionWindows`; the tool checks the API's limits (1 to 100 items, 1 to 500 device IDs per item, 1,000 device IDs per call) before the call. The 202 reply is cut to `batch_id`, `batch_started_at`, `total_devices`, counts by status and the skipped (solution, device) pairs grouped by reason as dispatch items (a mapping, so the token budget never cuts it); the `dispatched` and `queued` rows (each with a `runId`) are counted, not listed. The POST gets a 60-second timeout, since a synchronous dispatch of 1,000 device IDs signs and publishes per device before it answers (the gateway may answer 503 or 504 first). A failure after the request was sent (a timeout, a network failure, a 5xx or an unreadable reply) returns `outcome: "unknown"`, not an error. With a `request_id`, the cache keeps that result for 300 seconds, so a retry cannot patch twice; a call cancelled after the POST started stores the same result. A 4xx other than 408 and 499 (including 429) still raises, because the API sent nothing. `overrideExclusionWindows` is honoured only for a user token. `POST /organizations/{orgUuid}/vuln-sync/remediate` is not wrapped: it takes scanner identities and CVEs for the Rapid7 InsightConnect plugin, and nothing in the console calls it. |
| `GET /organizations/{orgUuid}/vuln-sync/configs/{configId}/patch-batches/{batchId}` | `get_remediation_batch_status` | Read. The follow-up to `remediate_vulnerabilities`; the console never polls it. Returns `aggregateStatus` and the device counters, counts the `runs` by `vulnState` (or `status`), and lists at most 25 runs that ended without success, under a mapping with their total so the token budget cannot cut either; the other runs and `deviceExecutionIds` are dropped. Adds a `message` when the batch is `IN_PROGRESS` with no active run but a device without a run (its synchronous dispatch failed) or an `ERRORED` run: ax-vuln-sync never counts those as done, so the batch never finishes. Each read looks up every run by id (1,000 lookups for 1,000 devices, 10 at a time), so the description asks for at most one poll a minute. A 404 `Batch not found` (also for another config's batch, or a dispatch with `totalDevices` 0) becomes a not-found error; `Configuration not found` stays an API error. |

The read routes accept `remediation:read` (or `vi:access`); bulk-dispatch needs `remediation:execute` (or `vi_act:execute`).

## Not a gap — redundant

| Operation | Why |
|---|---|
| `GET /policy-history/policies/{policy_uuid}/runs` (`policyExecutionHistory`) | Returns `{policy_id, policy_uuid, run_time, execution_token}` — the exact data already surfaced by `policy_runs_for_policy` with `summary_only=true` (DTO-verified). |
