from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from siphon.beacon.server import BeaconStore
from siphon.proxy.core import FlowStore

PROJECT_VERSION = "1.0"


def save_project(
    flow_store: FlowStore,
    beacon_store: BeaconStore | None = None,
) -> str:
    data = flow_store.get_flows(limit=100_000)
    flows = data["flows"] if isinstance(data, dict) else data

    project_info = flow_store.get_project_info()

    project: dict[str, Any] = {
        "version": PROJECT_VERSION,
        "tool": "Siphon",
        "saved_at": datetime.now(tz=timezone.utc).isoformat(),
        "project": {
            "name": project_info["name"],
            "client": project_info["client"],
            "description": project_info["description"],
            "created_at": project_info["created_at"],
            "last_modified": project_info["last_modified"],
        },
        "flows": flows,
        "evidence": flow_store.list_evidence(),
        "scope": flow_store.get_scope(),
        "beacon": {
            "tokens": beacon_store.list_tokens() if beacon_store else [],
            "interactions": beacon_store.get_all_interactions() if beacon_store else [],
        },
    }

    flow_store.mark_clean()
    return json.dumps(project, indent=2, default=str)


def load_project(
    project_json: str,
    flow_store: FlowStore,
    beacon_store: BeaconStore | None = None,
    merge: bool = False,
) -> dict[str, int]:
    project = json.loads(project_json)

    if not merge:
        flow_store.clear()
        if beacon_store:
            beacon_store.clear()

        # Load project metadata
        project_meta = project.get("project", {})
        flow_store.set_project_info(
            name=project_meta.get("name", "Untitled Project"),
            client=project_meta.get("client", ""),
            description=project_meta.get("description", ""),
        )
        # Restore created_at timestamp
        if "created_at" in project_meta:
            with flow_store._lock:
                flow_store._project_created_at = project_meta["created_at"]

    flows = project.get("flows", [])
    for f in flows:
        flow_store.add_flow(f)

    evidence = project.get("evidence", [])
    for ev in evidence:
        flow_store.add_evidence(ev)

    scope = project.get("scope", {})
    if scope.get("patterns"):
        flow_store.set_scope(scope["patterns"])
    if scope.get("enabled") is not None:
        flow_store.set_scope_enabled(scope["enabled"])

    beacon = project.get("beacon", {})
    if beacon_store:
        for tok in beacon.get("tokens", []):
            beacon_store.import_token(tok)
        for ix in beacon.get("interactions", []):
            beacon_store.import_interaction(ix)

    flow_store.mark_clean()

    return {
        "flows": len(flows),
        "evidence": len(evidence),
        "beacon_tokens": len(beacon.get("tokens", [])),
        "beacon_interactions": len(beacon.get("interactions", [])),
    }
