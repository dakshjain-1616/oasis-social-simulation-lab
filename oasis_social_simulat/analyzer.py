"""
SensitivityAnalyzer — what-if / parameter sweep analysis.

Runs a single scenario repeatedly while varying one parameter at a time
to show how simulation outcomes (spread_rate, debunk_rate, exposure_rate)
respond to changes in spread_base_prob, debunk_base_prob, agent_count,
or seed_fraction.

Usage::

    from simulation.analyzer import SensitivityAnalyzer
    sa = SensitivityAnalyzer("misinformation_spread", agent_count=30, timesteps=12)
    results = sa.sweep("spread_base_prob", [0.1, 0.2, 0.3, 0.4, 0.5])
    # results["sweep_table"] → list of {param_value, spread_rate, debunk_rate, …}
"""

from __future__ import annotations

import dataclasses
import logging
from typing import Any, Callable, Dict, List, Optional, Union

from .runner import MockSimulation, SimulationRunner
from .scenarios import get_scenario

logger = logging.getLogger(__name__)

# Metrics tracked in sensitivity sweeps
SWEEP_METRICS = ["spread_rate", "debunk_rate", "exposure_rate", "peak_timestep", "peak_believers"]

# Supported sweep parameters and their valid ranges
SWEEP_PARAMS: Dict[str, Dict[str, Any]] = {
    "spread_base_prob":  {"min": 0.01, "max": 0.99, "type": float},
    "debunk_base_prob":  {"min": 0.01, "max": 0.99, "type": float},
    "seed_fraction":     {"min": 0.01, "max": 0.50, "type": float},
    "agent_count":       {"min": 5,    "max": 500,   "type": int},
}


class SensitivityAnalyzer:
    """
    Sweeps a single scenario parameter and records how metrics change.

    All runs use mock mode for speed and reproducibility regardless of
    whether an API key is set.
    """

    def __init__(
        self,
        scenario_key: str,
        agent_count: int = 30,
        timesteps: int = 15,
        seed: int = 42,
        log_callback: Optional[Callable[[str], None]] = None,
    ):
        self.scenario_key = scenario_key
        self.base_agent_count = agent_count
        self.timesteps = timesteps
        self.seed = seed
        self.log = log_callback or (lambda m: None)

    def sweep(
        self,
        param: str,
        values: List[Union[float, int]],
    ) -> Dict[str, Any]:
        """
        Run the scenario once per value in ``values``, varying ``param``.

        Parameters
        ----------
        param  : one of the keys in SWEEP_PARAMS
        values : list of values to test

        Returns
        -------
        dict with:
          - ``param``        : parameter name
          - ``values``       : the values tested
          - ``sweep_table``  : list of {param_value, spread_rate, debunk_rate, …}
          - ``summary``      : markdown summary string
        """
        if param not in SWEEP_PARAMS:
            available = ", ".join(SWEEP_PARAMS.keys())
            raise ValueError(f"Unknown sweep parameter '{param}'. Available: {available}")

        self.log(f"[Analyzer] Sweeping '{param}' over {len(values)} values for '{self.scenario_key}'")

        sweep_table: List[Dict[str, Any]] = []

        for val in values:
            self.log(f"[Analyzer]   {param}={val}")
            try:
                r = self._run_with_param(param, val)
                row: Dict[str, Any] = {"param_value": val}
                for m in SWEEP_METRICS:
                    row[m] = r.get(m)
                sweep_table.append(row)
            except Exception as exc:
                self.log(f"[Analyzer]   ERROR at {param}={val}: {exc}")
                sweep_table.append({"param_value": val, "error": str(exc)})

        # Find inflection point (where spread_rate starts decreasing)
        valid = [r for r in sweep_table if "spread_rate" in r and r.get("spread_rate") is not None]
        max_row = max(valid, key=lambda r: r["spread_rate"]) if valid else None
        min_row = min(valid, key=lambda r: r["spread_rate"]) if valid else None

        summary_lines = [f"## Sensitivity Analysis: `{param}`", ""]
        for row in sweep_table:
            err = row.get("error")
            if err:
                summary_lines.append(f"- **{param}={row['param_value']}**: ERROR — {err}")
            else:
                summary_lines.append(
                    f"- **{param}={row['param_value']}**: "
                    f"spread={row.get('spread_rate', '?'):.3f}  "
                    f"debunk={row.get('debunk_rate', '?'):.3f}  "
                    f"exposure={row.get('exposure_rate', '?'):.3f}"
                )
        if max_row:
            summary_lines.append(f"\n**Max spread** at {param}={max_row['param_value']}: {max_row['spread_rate']:.1%}")
        if min_row:
            summary_lines.append(f"**Min spread** at {param}={min_row['param_value']}: {min_row['spread_rate']:.1%}")

        return {
            "scenario": self.scenario_key,
            "param": param,
            "values": values,
            "sweep_table": sweep_table,
            "max_spread_row": max_row,
            "min_spread_row": min_row,
            "summary": "\n".join(summary_lines),
        }

    def _run_with_param(self, param: str, value: Union[float, int]) -> Dict[str, Any]:
        """Run one simulation with the specified parameter overridden."""
        scenario = get_scenario(self.scenario_key)
        agent_count = self.base_agent_count

        if param == "agent_count":
            agent_count = int(value)
        else:
            scenario = dataclasses.replace(scenario, **{param: float(value)})

        scenario = dataclasses.replace(scenario, timesteps=self.timesteps)

        sim = MockSimulation(
            scenario=scenario,
            agent_count=agent_count,
            seed=self.seed,
        )
        return sim.run()

    @staticmethod
    def default_sweep_values(param: str) -> List[Union[float, int]]:
        """Return sensible default sweep values for a given parameter."""
        defaults: Dict[str, List] = {
            "spread_base_prob":  [0.05, 0.10, 0.20, 0.30, 0.40, 0.50, 0.60],
            "debunk_base_prob":  [0.02, 0.05, 0.10, 0.15, 0.20, 0.30, 0.40],
            "seed_fraction":     [0.01, 0.03, 0.05, 0.10, 0.15, 0.20, 0.30],
            "agent_count":       [10, 20, 30, 50, 75, 100, 150],
        }
        if param not in defaults:
            raise ValueError(f"No defaults for '{param}'. Available: {', '.join(defaults)}")
        return defaults[param]
