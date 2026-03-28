#!/usr/bin/env python3
"""
03_custom_config.py — Customising behaviour via env vars and config.

Demonstrates:
  - Reading configuration from environment variables (.env file)
  - Overriding scenario parameters by patching the ScenarioConfig dataclass
  - Controlling network topology (Watts-Strogatz vs Barabási-Albert)
  - Adjusting spread/debunk probabilities at runtime
  - Dry-run validation mode

Usage:
    python examples/03_custom_config.py

    # With env vars:
    DEMO_AGENTS=50 DEFAULT_TIMESTEPS=25 python examples/03_custom_config.py
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import dataclasses

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from oasis_social_simulat import SimulationRunner, get_scenario

# ── Read config from environment (with sensible defaults) ─────────────────────
agent_count = int(os.getenv("DEMO_AGENTS", "25"))
timesteps   = int(os.getenv("DEFAULT_TIMESTEPS", "20"))
api_key     = os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENAI_API_KEY")
log_level   = os.getenv("LOG_LEVEL", "INFO")

print(f"Config from env:")
print(f"  DEMO_AGENTS       = {agent_count}")
print(f"  DEFAULT_TIMESTEPS = {timesteps}")
print(f"  API_KEY           = {'set' if api_key else 'not set (mock mode)'}")
print(f"  LOG_LEVEL         = {log_level}")
print()

# ── Example 1: dry-run validation ─────────────────────────────────────────────
print("Example 1: Dry-run validation")
runner = SimulationRunner(
    scenario_name="crisis_communication",
    agent_count=agent_count,
    api_key=None,
    timesteps=timesteps,
    dry_run=True,
)
r = runner.run()
print(f"  Mode : {r['mode']}  (timesteps run: {r['timesteps']})")
print()

# ── Example 2: Patch spread/debunk probabilities ──────────────────────────────
print("Example 2: High-spread variant (spread_base_prob=0.70)")
base_scenario = get_scenario("misinformation_spread")
high_spread = dataclasses.replace(base_scenario, spread_base_prob=0.70, debunk_base_prob=0.05)

runner2 = SimulationRunner(
    scenario_name="misinformation_spread",
    agent_count=agent_count,
    api_key=None,
    timesteps=timesteps,
    seed=42,
)
# Inject patched scenario directly (bypasses scenario registry lookup)
runner2.scenario = high_spread
r2 = runner2._run_mock()
print(f"  spread_rate = {r2['spread_rate']:.1%}  (base scenario would be lower)")
print()

# ── Example 3: Watts-Strogatz network topology ────────────────────────────────
print("Example 3: Watts-Strogatz network (k=6, p=0.15)")
ws_scenario = dataclasses.replace(
    base_scenario,
    network_type="watts_strogatz",
    network_params={"k": 6, "p": 0.15},
)
runner3 = SimulationRunner(
    scenario_name="misinformation_spread",
    agent_count=agent_count,
    api_key=None,
    timesteps=timesteps,
    seed=42,
)
runner3.scenario = ws_scenario
r3 = runner3._run_mock()
ns = r3["network_stats"]
print(f"  nodes={ns['nodes']}  edges={ns['edges']}"
      f"  clustering={ns.get('clustering_coefficient', 0):.3f}")
print(f"  spread_rate={r3['spread_rate']:.1%}")
