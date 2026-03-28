#!/usr/bin/env python3
"""
01_quick_start.py — Minimal working example.

Run a 20-agent Misinformation Spread simulation in mock mode (no API key needed)
and print the key metrics to the terminal.

Usage:
    python examples/01_quick_start.py
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from oasis_social_simulat import SimulationRunner

runner = SimulationRunner(
    scenario_name="misinformation_spread",
    agent_count=20,
    api_key=None,   # mock mode — no API key required
    timesteps=15,
    seed=42,
)

results = runner.run()

print(f"Scenario : {results['scenario_name']}")
print(f"Agents   : {results['agent_count']}")
print(f"Mode     : {results['mode']}")
print(f"Spread   : {results['spread_rate']:.1%}")
print(f"Debunk   : {results['debunk_rate']:.1%}")
print(f"Exposure : {results['exposure_rate']:.1%}")
print(f"Duration : {results['timing']['duration_seconds']:.3f}s")
print()
print("Key Findings:")
for i, finding in enumerate(results["key_findings"], 1):
    print(f"  {i}. {finding}")
