"""
ResultExporter — exports simulation results to CSV and narrative text formats.

Three export modes:
  1. CSV tables  — agents.csv, timestep_records.csv, propagation_curve.csv
  2. Narrative   — human-readable "story" timeline of agent actions
  3. Markdown    — structured report fragment for embedding in documents

Usage::

    from simulation.exporter import ResultExporter
    exp = ResultExporter(outputs_dir="outputs")
    paths = exp.to_csv(results)
    narrative = exp.to_narrative(results)
    exp.save_narrative(results, "story.txt")
"""

from __future__ import annotations

import csv
import textwrap
from pathlib import Path
from typing import Any, Dict, List, Optional


class ResultExporter:
    """Exports simulation results to CSV and/or narrative text formats."""

    def __init__(self, outputs_dir: str = "outputs"):
        self.outputs_dir = Path(outputs_dir)
        self.outputs_dir.mkdir(parents=True, exist_ok=True)

    # ─── CSV export ───────────────────────────────────────────────────────

    def to_csv(
        self,
        results: Dict[str, Any],
        prefix: Optional[str] = None,
    ) -> Dict[str, str]:
        """
        Export all structured tables to CSV files.

        Returns a dict mapping table name → file path.
        """
        pfx = prefix or results.get("scenario", "simulation")
        paths: Dict[str, str] = {}

        paths["agents"] = self._export_agents(results, pfx)
        paths["timestep_records"] = self._export_timestep_records(results, pfx)
        paths["propagation_curve"] = self._export_propagation_curve(results, pfx)
        paths["role_breakdown"] = self._export_role_breakdown(results, pfx)
        paths["action_log"] = self._export_action_log(results, pfx)
        paths["summary_metrics"] = self._export_summary_metrics(results, pfx)

        return {k: v for k, v in paths.items() if v is not None}

    def _export_agents(self, results: Dict[str, Any], pfx: str) -> str:
        agents = results.get("agents", [])
        path = str(self.outputs_dir / f"{pfx}_agents.csv")
        if not agents:
            return path
        fieldnames = list(agents[0].keys())
        with open(path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(agents)
        return path

    def _export_timestep_records(self, results: Dict[str, Any], pfx: str) -> str:
        records = results.get("timestep_records", [])
        path = str(self.outputs_dir / f"{pfx}_timestep_records.csv")
        if not records:
            return path
        fieldnames = list(records[0].keys())
        with open(path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(records)
        return path

    def _export_propagation_curve(self, results: Dict[str, Any], pfx: str) -> str:
        prop = results.get("propagation_curve", [])
        exp = results.get("exposed_curve", [])
        path = str(self.outputs_dir / f"{pfx}_propagation_curve.csv")
        with open(path, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["timestep", "believers", "exposed"])
            for t, (b, e) in enumerate(zip(prop, exp or [0] * len(prop))):
                writer.writerow([t, b, e])
        return path

    def _export_role_breakdown(self, results: Dict[str, Any], pfx: str) -> str:
        rb = results.get("role_breakdown", {})
        path = str(self.outputs_dir / f"{pfx}_role_breakdown.csv")
        with open(path, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["role", "count", "spreads", "debunks", "spread_rate"])
            for role, stats in sorted(rb.items()):
                count = stats.get("count", 0)
                spreads = stats.get("spreads", 0)
                debunks = stats.get("debunks", 0)
                rate = spreads / max(1, count)
                writer.writerow([role, count, spreads, debunks, f"{rate:.4f}"])
        return path

    def _export_action_log(self, results: Dict[str, Any], pfx: str) -> str:
        log = results.get("action_log", [])
        path = str(self.outputs_dir / f"{pfx}_action_log.csv")
        if not log:
            return path
        fieldnames = list(log[0].keys())
        with open(path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(log)
        return path

    def _export_summary_metrics(self, results: Dict[str, Any], pfx: str) -> str:
        path = str(self.outputs_dir / f"{pfx}_summary_metrics.csv")
        timing = results.get("timing", {})
        ci = results.get("confidence_intervals", {})
        net = results.get("network_stats", {})
        rows = [
            ("scenario", results.get("scenario", "")),
            ("scenario_name", results.get("scenario_name", "")),
            ("mode", results.get("mode", "")),
            ("agent_count", results.get("agent_count", "")),
            ("timesteps", results.get("timesteps", "")),
            ("spread_rate", results.get("spread_rate", "")),
            ("debunk_rate", results.get("debunk_rate", "")),
            ("report_rate", results.get("report_rate", "")),
            ("exposure_rate", results.get("exposure_rate", "")),
            ("peak_believers", results.get("peak_believers", "")),
            ("peak_timestep", results.get("peak_timestep", "")),
            ("spread_rate_ci_low", ci.get("spread_rate_95ci", [None, None])[0]),
            ("spread_rate_ci_high", ci.get("spread_rate_95ci", [None, None])[1]),
            ("network_nodes", net.get("nodes", "")),
            ("network_edges", net.get("edges", "")),
            ("network_avg_degree", net.get("avg_degree", "")),
            ("network_clustering", net.get("clustering_coefficient", "")),
            ("started_at", timing.get("started_at", "")),
            ("duration_seconds", timing.get("duration_seconds", "")),
        ]
        with open(path, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["metric", "value"])
            writer.writerows(rows)
        return path

    # ─── Narrative export ─────────────────────────────────────────────────

    def to_narrative(self, results: Dict[str, Any]) -> str:
        """
        Generate a human-readable "story" timeline from agent action logs.

        Returns a multi-line string describing what happened in the simulation
        in plain English, ordered by timestep.
        """
        scenario_name = results.get("scenario_name", results.get("scenario", "Simulation"))
        agent_count = results.get("agent_count", "?")
        total_t = results.get("timesteps", "?")
        spread_rate = results.get("spread_rate", 0)
        debunk_rate = results.get("debunk_rate", 0)
        timing = results.get("timing", {})
        duration = timing.get("duration_seconds", "?")
        mode = results.get("mode", "mock")

        lines: List[str] = []
        lines.append("=" * 70)
        lines.append(f"  SIMULATION NARRATIVE: {scenario_name.upper()}")
        lines.append("=" * 70)
        lines.append(f"  Agents: {agent_count}  |  Timesteps: {total_t}  |  Mode: {mode.upper()}")
        if timing.get("started_at"):
            lines.append(f"  Run at: {timing['started_at']}  |  Duration: {duration}s")
        lines.append("")

        # Opening context
        lines.append("BACKGROUND")
        lines.append("-" * 40)
        from .scenarios import SCENARIOS
        sc = SCENARIOS.get(results.get("scenario", ""), None)
        if sc:
            for line in textwrap.wrap(sc.description, width=68):
                lines.append(f"  {line}")
            lines.append("")
            lines.append(f"  Initial content: \"{sc.initial_content[:100]}…\"")
        lines.append("")

        # Timestep narrative
        action_log = results.get("action_log", [])
        timestep_records = results.get("timestep_records", [])
        prop_curve = results.get("propagation_curve", [])

        # Group actions by timestep
        from collections import defaultdict
        actions_by_t: Dict[int, List[Dict]] = defaultdict(list)
        for act in action_log:
            actions_by_t[act.get("timestep", 0)].append(act)

        lines.append("TIMELINE")
        lines.append("-" * 40)

        max_t = max(actions_by_t.keys()) if actions_by_t else 0
        for t in range(0, max_t + 1):
            acts = actions_by_t.get(t, [])
            believers = prop_curve[t] if t < len(prop_curve) else "?"
            rec = next((r for r in timestep_records if r.get("timestep") == t), {})

            if t == 0:
                lines.append(f"\n[T=0] SEEDING — {len(acts)} agent(s) receive initial content")
                for act in acts[:5]:
                    lines.append(f"  Agent {act['agent_id']:3d} ({act['role']:20s}) → {act['action']}")
                if len(acts) > 5:
                    lines.append(f"  … and {len(acts) - 5} more")
                lines.append(f"  → {believers} believers in network")
            else:
                spreads = rec.get("spreads", len([a for a in acts if "spread" in a.get("action", "")]))
                debunks = rec.get("debunks", len([a for a in acts if a.get("action") == "debunk"]))
                new_exp = rec.get("newly_exposed", "?")

                if acts or rec:
                    lines.append(
                        f"\n[T={t:02d}] believers={believers}  "
                        f"spreads={spreads}  debunks={debunks}  new_exposed={new_exp}"
                    )
                    # Highlight notable actions
                    notable = [a for a in acts if a.get("action") in ("debunk", "spread") and
                               a.get("role", "").endswith("influencer") or
                               a.get("role", "").endswith("debunker") or
                               a.get("role", "").endswith("journalist")][:3]
                    for act in notable:
                        lines.append(f"  Agent {act['agent_id']:3d} ({act['role']:20s}) → {act['action']}")

        lines.append("")
        lines.append("OUTCOME")
        lines.append("-" * 40)
        lines.append(f"  Final spread rate  : {spread_rate:.1%} of agents believed/spread content")
        lines.append(f"  Debunk rate        : {debunk_rate:.1%} of agents actively debunked")
        lines.append(f"  Peak believers     : {results.get('peak_believers', '?')} at t={results.get('peak_timestep', '?')}")

        ci = results.get("confidence_intervals", {})
        sr_ci = ci.get("spread_rate_95ci", [None, None])
        if sr_ci[0] is not None:
            lines.append(f"  95% CI spread rate : [{sr_ci[0]:.3f}, {sr_ci[1]:.3f}]")

        lines.append("")
        lines.append("KEY FINDINGS")
        lines.append("-" * 40)
        for i, finding in enumerate(results.get("key_findings", []), 1):
            for line in textwrap.wrap(f"{i}. {finding}", width=68):
                lines.append(f"  {line}")

        lines.append("")
        lines.append("=" * 70)

        return "\n".join(lines)

    def save_narrative(
        self,
        results: Dict[str, Any],
        filename: Optional[str] = None,
    ) -> str:
        """Generate and save narrative to a .txt file. Returns the path."""
        if filename is None:
            scenario = results.get("scenario", "simulation")
            filename = f"{scenario}_narrative.txt"
        path = str(self.outputs_dir / filename)
        narrative = self.to_narrative(results)
        with open(path, "w") as f:
            f.write(narrative)
        return path

    # ─── Markdown export ──────────────────────────────────────────────────

    def to_markdown(self, results: Dict[str, Any]) -> str:
        """
        Generate a structured Markdown report fragment.

        Returns a string with headers, tables, and bullet points
        suitable for embedding in a README or research note.
        """
        scenario_name = results.get("scenario_name", results.get("scenario", "Simulation"))
        timing = results.get("timing", {})
        ci = results.get("confidence_intervals", {})
        net = results.get("network_stats", {})
        sr_ci = ci.get("spread_rate_95ci", [None, None])

        lines: List[str] = [
            f"## {scenario_name}",
            "",
            f"**Mode:** {results.get('mode', 'mock').upper()}  "
            f"**Agents:** {results.get('agent_count', '?')}  "
            f"**Timesteps:** {results.get('timesteps', '?')}  ",
        ]
        if timing.get("started_at"):
            lines.append(f"**Run at:** {timing['started_at']}  **Duration:** {timing.get('duration_seconds', '?')}s  ")
        lines.append("")

        lines += [
            "### Metrics",
            "",
            "| Metric | Value | 95% CI |",
            "|--------|-------|--------|",
            f"| Spread Rate | {results.get('spread_rate', 0):.1%} | "
            f"[{sr_ci[0]:.3f}, {sr_ci[1]:.3f}] |" if sr_ci[0] is not None else
            f"| Spread Rate | {results.get('spread_rate', 0):.1%} | — |",
            f"| Debunk Rate | {results.get('debunk_rate', 0):.1%} | — |",
            f"| Exposure Rate | {results.get('exposure_rate', 0):.1%} | — |",
            f"| Peak Believers | {results.get('peak_believers', '?')} at t={results.get('peak_timestep', '?')} | — |",
            "",
        ]

        lines += [
            "### Network",
            "",
            f"- **Type:** {net.get('network_type', '?').replace('_', ' ').title()}",
            f"- **Nodes:** {net.get('nodes', '?')}  **Edges:** {net.get('edges', '?')}",
            f"- **Avg Degree:** {net.get('avg_degree', '?')}  "
            f"**Clustering:** {net.get('clustering_coefficient', '?')}",
            "",
        ]

        lines.append("### Key Findings")
        lines.append("")
        for i, finding in enumerate(results.get("key_findings", []), 1):
            lines.append(f"{i}. {finding}")
        lines.append("")

        return "\n".join(lines)

    def save_markdown(
        self,
        results: Dict[str, Any],
        filename: Optional[str] = None,
    ) -> str:
        """Generate and save Markdown report. Returns the path."""
        if filename is None:
            scenario = results.get("scenario", "simulation")
            filename = f"{scenario}_report.md"
        path = str(self.outputs_dir / filename)
        md = self.to_markdown(results)
        with open(path, "w") as f:
            f.write(md)
        return path
