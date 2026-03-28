"""
ScenarioComparison — run multiple scenarios side-by-side and produce
a comparative metrics table.

Usage::

    from simulation.comparison import ScenarioComparison
    cmp = ScenarioComparison(agent_count=30, timesteps=15, seed=42)
    report = cmp.run(["misinformation_spread", "crisis_communication"])
    # report["comparison_table"] → list of per-scenario metric dicts
    # report["comparison_chart_path"] → PNG path (if visualizer provided)
"""

from __future__ import annotations

import logging
import time
from typing import Any, Callable, Dict, List, Optional

from .runner import SimulationRunner

logger = logging.getLogger(__name__)

# Metrics surfaced in the comparison table
COMPARISON_METRICS = [
    "spread_rate",
    "debunk_rate",
    "report_rate",
    "exposure_rate",
    "peak_believers",
    "peak_timestep",
    "timesteps",
]


class ScenarioComparison:
    """
    Runs N scenarios with identical parameters and collects side-by-side metrics.

    Results include a ``comparison_table`` list and raw per-scenario results
    under ``scenario_results``.
    """

    def __init__(
        self,
        agent_count: int = 30,
        timesteps: int = 15,
        seed: int = 42,
        model_name: Optional[str] = None,
        api_key: Optional[str] = None,
    ):
        self.agent_count = agent_count
        self.timesteps = timesteps
        self.seed = seed
        self.model_name = model_name
        self.api_key = api_key

    def run(
        self,
        scenario_keys: List[str],
        log_callback: Optional[Callable[[str], None]] = None,
    ) -> Dict[str, Any]:
        """
        Run each scenario and return a comparison report.

        Parameters
        ----------
        scenario_keys : list of scenario key strings
        log_callback  : optional callback for log messages

        Returns
        -------
        dict with keys:
          - ``scenario_results``  : {key: full results dict}
          - ``comparison_table``  : list of {scenario, metric: value, …}
          - ``winner``            : scenario with lowest spread_rate
          - ``fastest_spread``    : scenario with highest spread_rate
          - ``summary``           : human-readable text block
        """
        log = log_callback or (lambda m: None)
        if not scenario_keys:
            raise ValueError("scenario_keys must not be empty")

        scenario_results: Dict[str, Any] = {}
        comparison_table: List[Dict[str, Any]] = []

        for key in scenario_keys:
            log(f"[Comparison] Running scenario: {key} …")
            t0 = time.perf_counter()
            try:
                runner = SimulationRunner(
                    scenario_name=key,
                    agent_count=self.agent_count,
                    timesteps=self.timesteps,
                    seed=self.seed,
                    model_name=self.model_name,
                    api_key=self.api_key,
                )
                r = runner.run(log_callback=log)
                elapsed = time.perf_counter() - t0
                log(f"[Comparison] '{key}' done in {elapsed:.1f}s — spread={r['spread_rate']:.1%}")
                scenario_results[key] = r
            except Exception as exc:
                log(f"[Comparison] '{key}' FAILED: {exc}")
                scenario_results[key] = {"error": str(exc), "scenario": key}
                continue

            row: Dict[str, Any] = {
                "scenario": key,
                "scenario_name": r.get("scenario_name", key),
                "mode": r.get("mode", "unknown"),
            }
            for metric in COMPARISON_METRICS:
                row[metric] = r.get(metric, None)
            # Add CIs if present
            ci = r.get("confidence_intervals", {})
            row["spread_rate_ci_low"] = ci.get("spread_rate_95ci", [None, None])[0]
            row["spread_rate_ci_high"] = ci.get("spread_rate_95ci", [None, None])[1]
            comparison_table.append(row)

        # Rank by spread_rate
        valid_rows = [r for r in comparison_table if r.get("spread_rate") is not None]
        winner = min(valid_rows, key=lambda r: r["spread_rate"])["scenario"] if valid_rows else None
        fastest = max(valid_rows, key=lambda r: r["spread_rate"])["scenario"] if valid_rows else None

        summary_lines = ["## Scenario Comparison Summary", ""]
        for row in comparison_table:
            err = scenario_results.get(row["scenario"], {}).get("error")
            if err:
                summary_lines.append(f"- **{row['scenario_name']}**: ERROR — {err}")
            else:
                summary_lines.append(
                    f"- **{row['scenario_name']}**: spread={row['spread_rate']:.1%}  "
                    f"debunk={row['debunk_rate']:.1%}  "
                    f"exposure={row['exposure_rate']:.1%}  "
                    f"peak_t={row['peak_timestep']}"
                )
        if winner:
            summary_lines.append(f"\n**Lowest spread:** {winner}  |  **Fastest spread:** {fastest}")

        return {
            "scenario_results": scenario_results,
            "comparison_table": comparison_table,
            "winner": winner,
            "fastest_spread": fastest,
            "metrics": COMPARISON_METRICS,
            "summary": "\n".join(summary_lines),
        }
