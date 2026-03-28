"""
ResultCollector — reads simulation trace data from OASIS SQLite database
and normalises it into the standard results dict schema used by the lab.

When OASIS is not available (mock mode), this module is not called;
the MockSimulation compiles results directly.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional


class ResultCollector:
    """
    Reads OASIS SQLite trace and computes simulation metrics.

    OASIS stores every agent action in a `actions` table with columns:
        timestep, agent_id, action_type, content, target_id
    Agent profiles are in `agents`:
        id, username, role, follower_count, following_count
    """

    def __init__(self, db_path: str):
        self.db_path = Path(db_path)
        if not self.db_path.exists():
            raise FileNotFoundError(f"OASIS database not found: {db_path}")

    def collect(self) -> Dict[str, Any]:
        con = sqlite3.connect(str(self.db_path))
        con.row_factory = sqlite3.Row

        agents = self._load_agents(con)
        actions = self._load_actions(con)
        con.close()

        return self._compile(agents, actions)

    # ─── Private helpers ──────────────────────────────────────────────────

    def _load_agents(self, con: sqlite3.Connection) -> List[Dict]:
        try:
            rows = con.execute("SELECT * FROM agents").fetchall()
            return [dict(r) for r in rows]
        except sqlite3.OperationalError:
            return []

    def _load_actions(self, con: sqlite3.Connection) -> List[Dict]:
        try:
            rows = con.execute(
                "SELECT * FROM actions ORDER BY timestep ASC"
            ).fetchall()
            return [dict(r) for r in rows]
        except sqlite3.OperationalError:
            return []

    def _compile(
        self,
        agents: List[Dict],
        actions: List[Dict],
    ) -> Dict[str, Any]:
        n = len(agents)
        spreaders = {a["agent_id"] for a in actions if "post" in a.get("action_type", "")}
        debunkers = {a["agent_id"] for a in actions if "debunk" in a.get("action_type", "")}
        reporters = {a["agent_id"] for a in actions if "report" in a.get("action_type", "")}

        timesteps_seen = sorted({a["timestep"] for a in actions}) if actions else [0]
        max_t = max(timesteps_seen) if timesteps_seen else 0

        # Build propagation curve (cumulative unique spreaders per timestep)
        curve: List[int] = []
        seen: set = set()
        for t in range(max_t + 1):
            for a in actions:
                if a["timestep"] == t and "post" in a.get("action_type", ""):
                    seen.add(a["agent_id"])
            curve.append(len(seen))

        spread_rate = len(spreaders) / max(1, n)
        debunk_rate = len(debunkers) / max(1, n)
        report_rate = len(reporters) / max(1, n)

        return {
            "agent_count": n,
            "timesteps": max_t,
            "spread_rate": round(spread_rate, 4),
            "debunk_rate": round(debunk_rate, 4),
            "report_rate": round(report_rate, 4),
            "exposure_rate": round(spread_rate, 4),
            "peak_believers": max(curve) if curve else 0,
            "peak_timestep": curve.index(max(curve)) if curve else 0,
            "propagation_curve": curve,
            "action_log": actions[:500],
            "agents": agents,
            "network_stats": {
                "nodes": n,
                "edges": 0,
                "avg_degree": 0,
                "clustering_coefficient": 0,
                "density": 0,
                "network_type": "oasis",
            },
            "role_breakdown": {},
            "key_findings": [],
            "mode": "oasis",
        }

    # ─── Static helpers ───────────────────────────────────────────────────

    @staticmethod
    def from_results_file(path: str) -> Dict[str, Any]:
        """Load a previously saved results JSON file."""
        with open(path) as f:
            return json.load(f)
