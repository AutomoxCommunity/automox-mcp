"""Meta-tools for capability discovery."""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP

from ..client import AutomoxClient
from ..utils.tooling import get_tool_prefix

_DOMAIN_CATALOG: dict[str, list[tuple[str, str]]] = {
    "devices": [
        ("list_devices", "List devices with per-device detail"),
        ("device_detail", "Detailed info and recent activity for a device"),
        ("devices_needing_attention", "Devices flagged for immediate action"),
        ("search_devices", "Search by hostname, IP, tag, severity, or patch status"),
        ("device_health_metrics", "Aggregate fleet-wide health statistics"),
        ("get_device_inventory", "Detailed device inventory data"),
        ("get_device_inventory_categories", "Available inventory categories"),
        ("execute_device_command", "Issue scan/patch/reboot command"),
        ("batch_update_devices", "Bulk attribute actions (e.g. tags) on many devices"),
        ("update_device", "Update one device: name, group, exception, tags, IPs"),
        ("delete_device", "Delete a device record (requires AUTOMOX_MCP_ALLOW_DELETE_DEVICE)"),
        ("get_device_full_profile", "Complete profile: detail + inventory + packages"),
    ],
    "device_search": [
        ("list_saved_searches", "List saved device searches"),
        ("advanced_device_search", "Execute advanced search with structured query"),
        ("device_search_typeahead", "Typeahead suggestions for search fields"),
        ("get_device_metadata_fields", "Available fields for device queries"),
        ("get_device_assignments", "Device-to-policy/group assignments"),
        ("get_device_by_uuid", "Get device by UUID (raw payload with compliance legend)"),
        ("get_saved_search", "Retrieve a single saved search by ID"),
        ("get_saved_search_results", "Execute a saved search and return device results"),
        ("get_cached_search_results", "Retrieve cached results for a prior search execution"),
        ("get_search_scopes", "Available device-search scope options"),
        ("get_searchable_fields", "Searchable fields grouped by scope with type metadata"),
        ("list_searches_for_device", "Saved searches whose results contain a device"),
        ("run_saved_search", "Execute a saved search by UUID with paging + field projection"),
        ("create_saved_search", "Create a new saved device search"),
        ("update_saved_search", "Update an existing saved device search"),
        ("delete_saved_search", "Permanently delete a saved device search"),
        ("assign_policies_to_saved_search", "Bulk-assign policies to a saved-search result set"),
        ("refresh_saved_search_cache", "Force a re-cache of a saved search's results"),
    ],
    "policies": [
        ("policy_catalog", "List policies with type and status summaries"),
        ("policy_detail", "Configuration and recent history for a policy"),
        ("policy_health_overview", "Summarize recent policy activity"),
        ("policy_execution_timeline", "Recent executions for a policy"),
        ("policy_run_results", "Per-device results for a policy execution"),
        ("policy_compliance_stats", "Per-policy compliance statistics"),
        ("apply_policy_changes", "Create or update policies"),
        ("preview_policy_device_filters", "Dry-run: which devices a policy's filters target"),
        ("list_devices_for_policies", "Devices targeted by given policy UUIDs (blast radius)"),
        ("clone_policy", "Clone a policy (in-org, or multi-zone for patch policies)"),
        ("delete_policy", "Delete a policy permanently"),
        ("execute_policy_now", "Execute a policy immediately"),
        (
            "upload_policy_file",
            "Upload a local installer to a Required Software policy "
            "(requires AUTOMOX_MCP_ALLOW_UPLOAD_POLICY_FILE + allowlist, stdio only)",
        ),
    ],
    "policy_history": [
        ("policy_runs_v2", "List policy runs with time-range and status filters"),
        ("policy_run_count", "Aggregate policy execution counts"),
        ("policy_runs_by_policy", "Runs grouped by policy for comparison"),
        ("policy_history_detail", "Policy history details by UUID"),
        ("policy_runs_for_policy", "Execution runs for a specific policy"),
        ("policy_run_detail_v2", "Per-device results for a run (UUID-based)"),
        ("policy_execution_counts", "Fleet-wide run counts per policy over a window"),
    ],
    "patches": [
        ("list_device_packages", "Software packages on a specific device"),
        ("search_org_packages", "Search packages across the organization"),
        ("patch_approvals_summary", "Pending patch approvals and severity"),
        ("decide_patch_approval", "Approve or reject a patch approval"),
        ("prepatch_report", "Pre-patch readiness report"),
    ],
    "groups": [
        ("list_server_groups", "List server groups with device counts"),
        ("get_server_group", "Details for a specific server group"),
        ("create_server_group", "Create a new server group"),
        ("update_server_group", "Update an existing server group"),
        ("delete_server_group", "Delete a server group"),
    ],
    "device_settings": [
        ("list_device_settings_jobs", "Device settings apply jobs in progress"),
        ("get_device_settings_job", "Status and outcome counts of a settings job"),
        ("create_device_settings_job", "Set scan interval, OS auto update or WSUS on devices"),
        ("cancel_device_settings_job", "Cancel a device settings apply job"),
        ("add_device_setting_value", "Add a scan interval or WSUS server value"),
    ],
    "events": [
        ("list_events", "Organization events with optional filters"),
    ],
    "reports": [
        ("prepatch_report", "Pre-patch readiness report"),
        ("noncompliant_report", "Non-compliant devices report"),
        ("get_compliance_snapshot", "Combined compliance posture view"),
        ("get_patch_tuesday_readiness", "Patch Tuesday readiness view"),
    ],
    "audit": [
        ("audit_trail_user_activity", "Audit trail events by user and date"),
        ("audit_events_ocsf", "OCSF-formatted audit events with category filtering"),
    ],
    "webhooks": [
        ("list_webhook_event_types", "Available webhook event types"),
        ("list_webhooks", "All webhook subscriptions"),
        ("get_webhook", "Details for a specific webhook"),
        ("list_webhook_deliveries", "Recent delivery attempts for a webhook"),
        ("create_webhook", "Create a new webhook subscription"),
        ("update_webhook", "Update an existing webhook"),
        ("delete_webhook", "Delete a webhook"),
        ("test_webhook", "Send a test delivery"),
        ("rotate_webhook_secret", "Rotate signing secret"),
    ],
    "worklets": [
        ("search_worklet_catalog", "Search community worklet catalog"),
        ("get_worklet_detail", "Detailed worklet info with code"),
    ],
    "data_extracts": [
        ("list_data_extracts", "List available data extracts"),
        ("get_data_extract", "Get extract details and download info"),
        ("create_data_extract", "Request a new data extract"),
    ],
    "vuln_sync": [
        ("list_remediation_action_sets", "List vulnerability action sets"),
        ("get_action_set_detail", "Action set details"),
        ("get_action_set_issues", "Vulnerability issues for an action set"),
        ("get_action_set_solutions", "Solutions for an action set"),
        ("get_upload_formats", "Supported CSV upload formats"),
        ("upload_action_set", "Upload CSV remediation data"),
        ("delete_action_set", "Delete one remediation action set"),
        ("delete_action_sets_bulk", "Delete multiple action sets by ID"),
        (
            "apply_remediation_actions",
            "Execute remediations now (requires AUTOMOX_MCP_ALLOW_APPLY_REMEDIATION_ACTIONS)",
        ),
    ],
    "vulnerability_findings": [
        ("list_vuln_sync_configs", "Tenable/Rapid7 sync configs (config_id for findings)"),
        ("get_vulnerability_view_summary", "Row counts for the four default views"),
        ("list_vulnerability_view", "A default view's findings by solution, filtered and paged"),
        (
            "get_vulnerability_solution",
            "One solution and its devices; patchable adds bulk-dispatch IDs",
        ),
        (
            "remediate_vulnerabilities",
            "Patch vulnerability findings now "
            "(requires AUTOMOX_MCP_ALLOW_REMEDIATE_VULNERABILITIES)",
        ),
        (
            "get_remediation_batch_status",
            "Progress of a patch batch remediate_vulnerabilities started",
        ),
    ],
    "account": [
        ("invite_user_to_account", "Invite a user with zone assignments"),
        ("remove_user_from_account", "Remove a user by UUID"),
        ("list_org_api_keys", "List organization API keys (names only)"),
        ("list_organizations", "List orgs with tier, device count/limit, parent, trial"),
        ("list_users", "List users with name, email, and RBAC roles"),
        ("get_user", "Get a single user by numeric ID"),
        ("get_account", "Account detail (id, name, type, timestamps)"),
        ("list_account_rbac_roles", "Available RBAC roles in the account"),
        ("get_account_user", "Account-scoped user record (status, role, 2FA)"),
        ("list_zones_for_user", "Zones a given user belongs to"),
        ("list_zones", "Zones (organizations) in the account"),
        ("get_zone", "Single zone by UUID (access_key redacted)"),
        ("list_zone_users", "Users assigned to a given zone"),
        ("list_user_api_keys", "A user's API keys (metadata only)"),
        ("get_user_api_key", "One user API key by ID (metadata only)"),
        ("create_zone", "Create a new zone (access_key redacted)"),
        ("update_user", "Update user profile fields (no password)"),
        ("create_user_api_key", "Create a user API key (secret not returned)"),
        ("update_user_api_key", "Enable/disable a user API key"),
        ("delete_user_api_key", "Delete a user API key"),
        ("list_global_api_keys", "Global (account-scoped) API keys (metadata only)"),
        ("create_global_api_key", "Create a global API key (secret not returned)"),
        ("update_global_api_key", "Enable/disable a global API key"),
        ("delete_global_api_key", "Delete a global API key"),
    ],
    "compound": [
        ("get_patch_tuesday_readiness", "Patch Tuesday readiness view"),
        ("get_compliance_snapshot", "Compliance posture view"),
        ("get_device_full_profile", "Complete device profile"),
    ],
    "splashtop": [
        ("splashtop_device_status", "Splashtop installation and registration status"),
        ("splashtop_session_status", "Active Splashtop sessions and capacity for a device"),
        ("splashtop_get_attended_access", "Current attended-access setting for a device"),
        ("splashtop_install", "Install the Splashtop RMM client on a device"),
        (
            "splashtop_bulk_install_uninstall",
            "Bulk install/uninstall across a server group "
            "(requires AUTOMOX_MCP_ALLOW_SPLASHTOP_BULK_INSTALL_UNINSTALL)",
        ),
        ("splashtop_initiate_connection", "Generate a splashtop-sos:// deeplink for an operator"),
        ("splashtop_force_disconnect", "Force-disconnect all active sessions on a device"),
        ("splashtop_set_attended_access", "Set the end-user-consent requirement for a device"),
        ("splashtop_set_bulk_attended_access", "Bulk-set end-user consent across many devices"),
        ("splashtop_uninstall", "Uninstall Splashtop and delete the device registration"),
    ],
    "policy_windows": [
        ("search_policy_windows", "Search maintenance/exclusion windows"),
        ("get_policy_window", "Details for a specific window"),
        ("check_group_exclusion_status", "Check if groups are in an exclusion window"),
        ("check_window_active", "Check if a window is currently active"),
        ("get_group_scheduled_windows", "Upcoming maintenance periods for a group"),
        ("get_device_scheduled_windows", "Upcoming maintenance periods for a device"),
        ("create_policy_window", "Create a maintenance/exclusion window"),
        ("update_policy_window", "Update a maintenance window"),
        ("delete_policy_window", "Delete a maintenance window"),
    ],
}

# Tools that register only behind an opt-in env gate. Discovery always lists
# them so operators learn the capability exists, but marks availability and
# names the gate so a client can filter to actually-callable tools (#217).
# Guarded against drift by tests/test_meta_tools.py (gated set == full-gates
# registration minus default registration).
_GATED_TOOLS: dict[str, str] = {
    "delete_device": "AUTOMOX_MCP_ALLOW_DELETE_DEVICE",
    "upload_policy_file": "AUTOMOX_MCP_ALLOW_UPLOAD_POLICY_FILE",
    "splashtop_bulk_install_uninstall": "AUTOMOX_MCP_ALLOW_SPLASHTOP_BULK_INSTALL_UNINSTALL",
    "apply_remediation_actions": "AUTOMOX_MCP_ALLOW_APPLY_REMEDIATION_ACTIONS",
    "remediate_vulnerabilities": "AUTOMOX_MCP_ALLOW_REMEDIATE_VULNERABILITIES",
}

# Domains whose every entry is cross-listed from a home domain elsewhere.
_ALIAS_DOMAINS = frozenset({"compound"})


def _unique_tool_names() -> set[str]:
    return {name for tools in _DOMAIN_CATALOG.values() for name, _ in tools}


def _cross_listed_tools() -> set[str]:
    """Tool names that appear in more than one domain of the catalog."""
    seen: set[str] = set()
    crossed: set[str] = set()
    for tools in _DOMAIN_CATALOG.values():
        for name, _ in tools:
            if name in seen:
                crossed.add(name)
            seen.add(name)
    return crossed


def _registered_tool_names(server: FastMCP) -> set[str] | None:
    """Tool names currently registered on *server*, with any configured prefix
    stripped so they compare against catalog names.

    Returns ``None`` when the server doesn't expose FastMCP internals
    (lightweight test stubs) — callers then omit availability annotations.
    """
    lp = getattr(server, "local_provider", None)
    if lp is None:
        return None
    names = {comp.name for key, comp in lp._components.items() if key.startswith("tool:")}
    prefix = get_tool_prefix()
    if prefix:
        names = {name.removeprefix(f"{prefix}_") for name in names}
    return names


def register(server: FastMCP, *, read_only: bool = False, client: AutomoxClient) -> None:
    """Register capability discovery tools."""

    @server.tool(
        name="discover_capabilities",
        description=(
            "Canonical inventory of Automox MCP tools, organized by domain — "
            "prefer this over cached manifests. With a domain: that domain's "
            "tools with name, description, and per-session availability "
            "(unavailable tools carry available=false; opt-in gated tools name "
            "their gated_by env var). With no domain: the domain index plus "
            "self-check totals (unique_tool_count, registered_tool_count, "
            "per-domain counts) and alias/cross-listing metadata; pass "
            "list_all_tools=true for a flat deduplicated tool list. "
            "Valid domains: devices, device_search, policies, policy_history, "
            "patches, groups, device_settings, events, reports, audit, webhooks, worklets, "
            "data_extracts, vuln_sync, vulnerability_findings, account, compound, "
            "policy_windows, splashtop. "
            "This directory excludes discover_capabilities itself."
        ),
        annotations={
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    )
    async def discover_capabilities(
        domain: str | None = None,
        list_all_tools: bool = False,
    ) -> dict[str, Any]:
        # Introspected at call time (after all modules register and any tool
        # prefix is applied), so availability reflects the live registry —
        # env gates, read-only mode, and AUTOMOX_MCP_MODULES filtering.
        registered = _registered_tool_names(server)
        crossed = _cross_listed_tools()

        if domain is None:
            unique = _unique_tool_names()
            data: dict[str, Any] = {
                "available_domains": sorted(_DOMAIN_CATALOG.keys()),
                "domain_tool_counts": {
                    name: len(tools) for name, tools in sorted(_DOMAIN_CATALOG.items())
                },
                "unique_tool_count": len(unique),
                "alias_domains": sorted(_ALIAS_DOMAINS),
                "cross_listed_tools": sorted(crossed),
                "note": (
                    "Per-domain tool_count values are not summable: each "
                    "cross_listed_tools entry appears in two domains. This "
                    "directory excludes discover_capabilities itself, so "
                    "registered_tool_count may exceed unique_tool_count by one."
                ),
                "hint": "Pass a domain name to see its tools.",
            }
            if registered is not None:
                data["registered_tool_count"] = len(registered)
                unavailable = sorted(unique - registered)
                if unavailable:
                    data["unavailable_tools"] = unavailable
            if list_all_tools:
                data["all_tools"] = sorted(unique)
            return {"data": data, "metadata": {}}

        domain_lower = domain.strip().lower()
        if domain_lower not in _DOMAIN_CATALOG:
            return {
                "data": {
                    "error": (
                        f"Unknown domain '{domain}'. "
                        f"Available: {', '.join(sorted(_DOMAIN_CATALOG.keys()))}"
                    ),
                    "available_domains": sorted(_DOMAIN_CATALOG.keys()),
                },
                "metadata": {},
            }

        tools = []
        for name, desc in _DOMAIN_CATALOG[domain_lower]:
            entry: dict[str, Any] = {"name": name, "description": desc}
            if registered is not None:
                entry["available"] = name in registered
            if name in _GATED_TOOLS:
                entry["gated_by"] = _GATED_TOOLS[name]
            if name in crossed:
                entry["cross_listed"] = True
            tools.append(entry)

        data = {
            "domain": domain_lower,
            "tool_count": len(tools),
            "tools": tools,
        }
        if domain_lower in _ALIAS_DOMAINS:
            data["alias_domain"] = True
        return {"data": data, "metadata": {}}


__all__ = ["register"]
