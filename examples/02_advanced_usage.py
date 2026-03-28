#!/usr/bin/env python3
"""
02_advanced_usage.py — Advanced features: multiple scenarios, network stats,
confidence intervals, and export to JSON and CSV.

Demonstrates:
  - Running all 6 pre-built scenarios
  - Inspecting network statistics (clustering, density, degree distribution)
  - Bootstrap 95% confidence intervals on spread_rate
  - Exporting results to CSV files
  - Listing agent-level data

Usage:
    python examples/02_advanced_usage.py
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import json
from pathlib import Path
from oasis_social_simulat import SimulationRunner, ResultExporter, list_scenarios

OUTPUTS = Path("outputs/advanced")
OUTPUTS.mkdir(parents=True, exist_ok=True)

scenarios = list_scenarios()
print(f"Running {len(scenarios)} scenarios with 30 agents each ...\n")

for sc in scenarios:
    key = sc["key"]
    runner = SimulationRunner(
        scenario_name=key,
        agent_count=30,
        api_key=None,
        timesteps=20,
        seed=7,
    )
    results = runner.run()
    save = {k: v for k, v in results.items() if k != "graph"}

    # Network stats
    ns = results["network_stats"]
    ci = results["confidence_intervals"].get("spread_rate_95ci", [None, None])

    ci_str = f"[{ci[0]:.3f}–{ci[1]:.3f}]" if ci[0] is not None else "n/a"
    print(f"  {sc['name']}")
    print(f"    spread={results['spread_rate']:.1%}  debunk={results['debunk_rate']:.1%}"
          f"  exposure={results['exposure_rate']:.1%}  CI={ci_str}")
    print(f"    nodes={ns['nodes']}  edges={ns['edges']}"
          f"  clustering={ns.get('clustering_coefficient', 0):.3f}"
          f"  density={ns.get('density', 0):.3f}")

    # Export to CSV
    exp = ResultExporter(outputs_dir=str(OUTPUTS))
    paths = exp.to_csv(save, prefix=key)
    print(f"    CSV → {list(paths.values())[0]}")
    print()

# Inspect agent-level data from last run
print("Sample agents from last run:")
for agent in results["agents"][:5]:
    print(f"  id={agent['id']:2d}  role={agent['role']:20s}"
          f"  believes={agent['believes']}  exposed={agent['exposed']}")
