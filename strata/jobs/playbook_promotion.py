"""Daily playbook promotion job — clusters traces into candidate playbooks."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

import yaml

from strata.paths import DEFAULT_PLAYBOOKS_DIR


def cluster_traces(
    traces: list[dict[str, object]],
    min_cluster: int = 5,
) -> list[list[dict[str, object]]]:
    """Cluster by normalized tool-call sequence."""
    buckets: dict[str, list[dict[str, object]]] = defaultdict(list)
    for trace in traces:
        tools = trace.get("tools_called", [])
        if not isinstance(tools, list):
            tools = []
        key = "|".join(str(tool) for tool in tools)
        buckets[key].append(trace)
    return [cluster for cluster in buckets.values() if len(cluster) >= min_cluster]


def generate_playbook_yaml(cluster: list[dict[str, object]], index: int) -> dict[str, object]:
    first = cluster[0]
    content = str(first.get("input", "task"))
    tools = first.get("tools_called", [])
    tool_name = tools[0] if isinstance(tools, list) and tools else None
    playbook: dict[str, object] = {
        "name": f"promoted_{index}",
        "description": f"Auto-promoted from {len(cluster)} successful traces",
        "triggers": [{"keywords": [content.split()[0].lower()]}],
        "initial_state": "respond",
        "states": [
            {
                "name": "respond",
                "action": "respond",
                "response_template": str(first.get("output", "Done.")),
            },
        ],
    }
    if tool_name:
        playbook["initial_state"] = "call_tool"
        playbook["states"] = [
            {
                "name": "call_tool",
                "action": "call_tool",
                "tool_name": tool_name,
                "tool_args_template": {"message": "{content}"},
                "next_state": "respond",
            },
            {
                "name": "respond",
                "action": "respond",
                "response_template": "{tool_output}",
            },
        ]
    return playbook


def run(
    trace_dir: str = "data/traces",
    output_dir: str = f"{DEFAULT_PLAYBOOKS_DIR}/candidates",
    min_cluster: int = 5,
) -> int:
    """Write candidate playbook YAML files for human review."""
    directory = Path(trace_dir)
    traces: list[dict[str, object]] = []
    if directory.exists():
        for path in directory.glob("*.jsonl"):
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    entry = json.loads(line)
                    if isinstance(entry, dict):
                        traces.append(entry)

    clusters = cluster_traces(traces, min_cluster=min_cluster)
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    for index, cluster in enumerate(clusters):
        playbook = generate_playbook_yaml(cluster, index)
        target = out / f"candidate_{index}.yaml"
        with target.open("w", encoding="utf-8") as handle:
            yaml.safe_dump(playbook, handle, sort_keys=False)
    print(f"Playbook promotion stub: wrote {len(clusters)} candidates to {out}")
    return len(clusters)


def accept_candidate(candidate_path: str, playbooks_dir: str = DEFAULT_PLAYBOOKS_DIR) -> Path:
    """Move an accepted candidate into the active playbooks directory."""
    source = Path(candidate_path)
    target = Path(playbooks_dir) / source.name
    target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    return target


if __name__ == "__main__":
    run()
