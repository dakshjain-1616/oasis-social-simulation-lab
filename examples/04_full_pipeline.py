#!/usr/bin/env python3
"""
04_full_pipeline.py — End-to-end workflow: run, compare, analyse, and export.

Demonstrates the complete project capability:
  1. Run a primary simulation and save JSON + CSV
  2. Multi-scenario comparison (ScenarioComparison)
  3. What-if sensitivity analysis (SensitivityAnalyzer)
  4. Network visualisation — graph PNG, propagation chart, heatmap
  5. PDF report generation
  6. Narrative text and Markdown export
  7. Print a structured summary table to the terminal

Usage:
    python examples/04_full_pipeline.py
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import json
from pathlib import Path

from oasis_social_simulat import (
    SimulationRunner,
    ScenarioComparison,
    SensitivityAnalyzer,
    NetworkVisualizer,
    ReportGenerator,
    ResultExporter,
)

OUTPUTS = Path("outputs/pipeline")
OUTPUTS.mkdir(parents=True, exist_ok=True)

# ── 1. Primary simulation ──────────────────────────────────────────────────────
print("═" * 60)
print("Step 1: Primary simulation — misinformation_spread, 40 agents")
print("═" * 60)
runner = SimulationRunner(
    scenario_name="misinformation_spread",
    agent_count=40,
    api_key=None,
    timesteps=20,
    seed=42,
)
results = runner.run(log_callback=lambda m: print(f"  {m}"))
save = {k: v for k, v in results.items() if k != "graph"}
graph = results.get("graph")

json_path = OUTPUTS / "simulation_results.json"
with open(json_path, "w") as f:
    json.dump(save, f, indent=2, default=str)
print(f"\n  Saved: {json_path}")
print(f"  Spread={results['spread_rate']:.1%}  Debunk={results['debunk_rate']:.1%}"
      f"  Exposure={results['exposure_rate']:.1%}")

# ── 2. Scenario comparison ─────────────────────────────────────────────────────
print("\n" + "═" * 60)
print("Step 2: Compare 3 scenarios side-by-side")
print("═" * 60)
cmp = ScenarioComparison(agent_count=20, timesteps=15, seed=42)
report = cmp.run(
    ["misinformation_spread", "crisis_communication", "polarization_dynamics"],
    log_callback=lambda m: print(f"  {m}"),
)
print()
print(report["summary"])
cmp_json = OUTPUTS / "comparison.json"
with open(cmp_json, "w") as f:
    json.dump({k: v for k, v in report.items() if k != "scenario_results"}, f, indent=2, default=str)
print(f"  Saved: {cmp_json}")

# ── 3. Sensitivity analysis ────────────────────────────────────────────────────
print("\n" + "═" * 60)
print("Step 3: What-if — sweep spread_base_prob [0.1 → 0.5]")
print("═" * 60)
sa = SensitivityAnalyzer(
    scenario_key="misinformation_spread",
    agent_count=20,
    timesteps=15,
    seed=42,
)
sweep = sa.sweep("spread_base_prob", [0.10, 0.20, 0.30, 0.40, 0.50])
print()
print(sweep["summary"])
print(f"  {'prob':>6}  {'spread_rate':>12}  {'debunk_rate':>12}")
for row in sweep["sweep_table"]:
    print(f"  {row['param_value']:>6.2f}  {row['spread_rate']:>12.1%}  {row['debunk_rate']:>12.1%}")

# ── 4. Visualisations ──────────────────────────────────────────────────────────
print("\n" + "═" * 60)
print("Step 4: Generate visualisations")
print("═" * 60)
viz = NetworkVisualizer(outputs_dir=str(OUTPUTS))
graph_path = viz.render_network(results=save, graph=graph, filename="network.png")
print(f"  Network graph  : {graph_path}")
prop_path = viz.render_propagation_chart(results=save, filename="propagation.png")
print(f"  Propagation    : {prop_path}")
heat_path = viz.render_heatmap(results=save, filename="heatmap.png")
print(f"  Heatmap        : {heat_path}")
sens_path = viz.render_sensitivity_chart(sweep_results=sweep, filename="sensitivity.png")
print(f"  Sensitivity    : {sens_path}")

# ── 5. PDF report ──────────────────────────────────────────────────────────────
print("\n" + "═" * 60)
print("Step 5: Generate PDF report")
print("═" * 60)
gen = ReportGenerator(outputs_dir=str(OUTPUTS))
pdf_path = gen.generate(results=save, graph_image_path=graph_path, filename="report.pdf")
print(f"  PDF report     : {pdf_path}")

# ── 6. Narrative and Markdown export ──────────────────────────────────────────
print("\n" + "═" * 60)
print("Step 6: Export narrative and Markdown")
print("═" * 60)
exp = ResultExporter(outputs_dir=str(OUTPUTS))
narrative_path = exp.save_narrative(save, filename="narrative.txt")
print(f"  Narrative text : {narrative_path}")
md_path = exp.save_markdown(save, filename="report.md")
print(f"  Markdown       : {md_path}")
csv_paths = exp.to_csv(save, prefix="misinformation_spread")
for name, path in csv_paths.items():
    print(f"  CSV [{name:20s}]: {path}")

# ── 7. Summary ─────────────────────────────────────────────────────────────────
print("\n" + "═" * 60)
print("Pipeline complete — all outputs in:", OUTPUTS)
print("═" * 60)
print(f"  Spread rate  : {results['spread_rate']:.1%}")
print(f"  Debunk rate  : {results['debunk_rate']:.1%}")
print(f"  Exposure rate: {results['exposure_rate']:.1%}")
ci = results["confidence_intervals"].get("spread_rate_95ci", [None, None])
if ci[0] is not None:
    print(f"  95% CI spread: [{ci[0]:.3f} – {ci[1]:.3f}]")
print(f"  Duration     : {results['timing']['duration_seconds']:.3f}s")
print(f"  Scenario winner (lowest spread): {report['winner']}")
