#!/usr/bin/env python3
"""
OASIS Social Simulation Lab — Demo Script
==========================================

Runs a 20-agent Misinformation Spread simulation and saves outputs to outputs/.

Works without any API key (mock/dry-run mode auto-detected).

Usage:
    python demo.py
    python demo.py --scenario crisis_communication --agents 30
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

# ── Load env before any imports that might need it ───────────────────────────
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# ── Rich console (optional) ───────────────────────────────────────────────────
try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.progress import Progress, SpinnerColumn, TextColumn
    from rich.table import Table
    from rich import print as rprint
    console = Console()
    RICH = True
except ImportError:
    RICH = False
    console = None

    class _FallbackConsole:
        def print(self, *args, **kwargs):
            print(*args)
        def rule(self, *args, **kwargs):
            print("─" * 60)
    console = _FallbackConsole()


def banner():
    msg = """
╔══════════════════════════════════════════════════════════╗
║         OASIS  Social  Simulation  Lab                   ║
║         Powered by CAMEL-AI OASIS Framework              ║
╚══════════════════════════════════════════════════════════╝
"""
    print(msg)


def log(msg: str):
    print(f"  {msg}")


def main():
    from oasis_social_simulat.scenarios import SCENARIOS as _SCENARIOS
    _scenario_keys = list(_SCENARIOS.keys())

    parser = argparse.ArgumentParser(
        description="OASIS Social Simulation Lab — Demo",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"Available scenarios: {', '.join(_scenario_keys)}",
    )
    parser.add_argument(
        "--scenario",
        default="misinformation_spread",
        choices=_scenario_keys,
        help="Scenario to run (default: misinformation_spread)",
    )
    parser.add_argument(
        "--agents", type=int,
        default=int(os.getenv("DEMO_AGENTS", "20")),
        help="Number of simulated agents (default: 20)",
    )
    parser.add_argument(
        "--timesteps", type=int,
        default=int(os.getenv("DEFAULT_TIMESTEPS", "15")),
        help="Maximum simulation timesteps (default: 15)",
    )
    parser.add_argument(
        "--seed", type=int, default=42,
        help="Random seed for reproducibility",
    )
    parser.add_argument(
        "--outputs-dir",
        default=os.getenv("OUTPUTS_DIR", "outputs"),
        help="Directory for output files (default: outputs/)",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Validate config and exit without running the simulation",
    )
    parser.add_argument(
        "--compare", nargs="+", metavar="SCENARIO",
        help="Run multiple scenarios and compare side-by-side (e.g. --compare misinfo crisis)",
    )
    parser.add_argument(
        "--what-if", dest="what_if", metavar="PARAM",
        choices=["spread_base_prob", "debunk_base_prob", "seed_fraction", "agent_count"],
        help="Run sensitivity analysis by sweeping this parameter",
    )
    parser.add_argument(
        "--format", dest="output_format",
        choices=["json", "csv", "pdf", "narrative", "markdown", "all"],
        default=os.getenv("OUTPUT_FORMAT", "all"),
        help="Output format(s) to generate (default: all)",
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true",
        help="Show detailed log output",
    )
    args = parser.parse_args()

    banner()
    print(f"Scenario : {args.scenario}")
    print(f"Agents   : {args.agents}")
    print(f"Timesteps: {args.timesteps}")
    print(f"Outputs  : {args.outputs_dir}/")
    print(f"Format   : {args.output_format}")
    if args.dry_run:
        print(f"Mode     : DRY-RUN (validation only)")
    print()

    api_key = os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENAI_API_KEY")
    mode = "REAL (API)" if api_key else "MOCK (no API key)"
    print(f"Mode     : {mode}")
    if not api_key:
        print("  ℹ  No OPENROUTER_API_KEY or OPENAI_API_KEY found.")
        print("     Running probabilistic mock simulation — no API calls made.")
    print()

    verbose_log = log if args.verbose else (lambda m: None)

    # ── Comparison mode ───────────────────────────────────────────────────
    if args.compare:
        return _run_comparison(args, api_key, verbose_log)

    # ── What-if / sensitivity mode ────────────────────────────────────────
    if args.what_if:
        return _run_what_if(args, verbose_log)

    # ── Run simulation ────────────────────────────────────────────────────
    print("━" * 60)
    print("RUNNING SIMULATION")
    print("━" * 60)

    from oasis_social_simulat.runner import SimulationRunner

    runner = SimulationRunner(
        scenario_name=args.scenario,
        agent_count=args.agents,
        api_key=api_key,
        timesteps=args.timesteps,
        seed=args.seed,
        dry_run=args.dry_run,
    )

    results = runner.run(log_callback=log)

    print()
    print("━" * 60)
    print("SIMULATION COMPLETE")
    print("━" * 60)
    print(f"  Spread rate  : {results['spread_rate']:.1%}")
    print(f"  Debunk rate  : {results['debunk_rate']:.1%}")
    print(f"  Report rate  : {results['report_rate']:.1%}")
    print(f"  Exposure rate: {results['exposure_rate']:.1%}")
    print(f"  Peak believers: {results['peak_believers']} at t={results['peak_timestep']}")
    print()

    # ── Save outputs ──────────────────────────────────────────────────────
    outputs_dir = Path(args.outputs_dir)
    outputs_dir.mkdir(parents=True, exist_ok=True)

    save_results = {k: v for k, v in results.items() if k != "graph"}
    fmt = args.output_format
    saved_files = []

    print("Saving outputs …")

    # JSON always saved unless format is explicitly non-json
    if fmt in ("json", "all"):
        json_path = outputs_dir / "simulation_results.json"
        with open(json_path, "w") as f:
            json.dump(save_results, f, indent=2, default=str)
        print(f"  ✓ {json_path}")
        saved_files.append("simulation_results.json")

    graph_path = None
    if fmt in ("pdf", "all"):
        from oasis_social_simulat.visualizer import NetworkVisualizer
        viz = NetworkVisualizer(outputs_dir=str(outputs_dir))
        graph = results.get("graph")
        graph_path = viz.render_network(
            results=save_results, graph=graph, filename="network_graph.png",
        )
        print(f"  ✓ {graph_path}")
        saved_files.append("network_graph.png")

        prop_path = viz.render_propagation_chart(
            results=save_results, filename="propagation_chart.png",
        )
        print(f"  ✓ {prop_path}")
        saved_files.append("propagation_chart.png")

        heatmap_path = viz.render_heatmap(
            results=save_results, filename="heatmap.png",
        )
        print(f"  ✓ {heatmap_path}")
        saved_files.append("heatmap.png")

    if fmt in ("pdf", "all") and graph_path:
        from oasis_social_simulat.reporter import ReportGenerator
        reporter = ReportGenerator(outputs_dir=str(outputs_dir))
        pdf_path = reporter.generate(
            results=save_results,
            graph_image_path=graph_path,
            filename="report.pdf",
        )
        print(f"  ✓ {pdf_path}")
        saved_files.append("report.pdf")

    if fmt in ("csv", "all"):
        from oasis_social_simulat.exporter import ResultExporter
        exp = ResultExporter(outputs_dir=str(outputs_dir))
        csv_paths = exp.to_csv(save_results, prefix=args.scenario)
        for name, path in csv_paths.items():
            print(f"  ✓ {path}")
            saved_files.append(Path(path).name)

    if fmt in ("narrative", "all"):
        from oasis_social_simulat.exporter import ResultExporter
        exp = ResultExporter(outputs_dir=str(outputs_dir))
        narrative_path = exp.save_narrative(save_results, filename="narrative.txt")
        print(f"  ✓ {narrative_path}")
        saved_files.append("narrative.txt")

    if fmt in ("markdown", "all"):
        from oasis_social_simulat.exporter import ResultExporter
        exp = ResultExporter(outputs_dir=str(outputs_dir))
        md_path = exp.save_markdown(save_results, filename="report.md")
        print(f"  ✓ {md_path}")
        saved_files.append("report.md")

    # Always save summary.txt
    txt_path = outputs_dir / "summary.txt"
    timing = save_results.get("timing", {})
    ci = save_results.get("confidence_intervals", {})
    with open(txt_path, "w") as f:
        f.write("OASIS Social Simulation Lab — Summary\n")
        f.write("=" * 50 + "\n\n")
        f.write(f"Scenario    : {results['scenario_name']}\n")
        f.write(f"Agents      : {results['agent_count']}\n")
        f.write(f"Timesteps   : {results['timesteps']}\n")
        f.write(f"Mode        : {results.get('mode', 'mock').upper()}\n")
        f.write(f"Spread Rate : {results['spread_rate']:.1%}")
        sr_ci = ci.get("spread_rate_95ci", [None, None])
        if sr_ci[0] is not None:
            f.write(f"  [95% CI: {sr_ci[0]:.3f}–{sr_ci[1]:.3f}]")
        f.write("\n")
        f.write(f"Debunk Rate : {results['debunk_rate']:.1%}\n")
        f.write(f"Report Rate : {results['report_rate']:.1%}\n")
        if timing.get("duration_seconds"):
            f.write(f"Duration    : {timing['duration_seconds']:.3f}s\n")
        if timing.get("started_at"):
            f.write(f"Started     : {timing['started_at']}\n")
        f.write("\nNetwork Stats:\n")
        for k, v in results.get("network_stats", {}).items():
            f.write(f"  {k}: {v}\n")
        f.write("\nKey Findings:\n")
        for i, finding in enumerate(results.get("key_findings", []), 1):
            f.write(f"  {i}. {finding}\n")
        f.write("\nPropagation Curve:\n  ")
        f.write(", ".join(str(x) for x in results.get("propagation_curve", [])))
        f.write("\n")
    print(f"  ✓ {txt_path}")
    saved_files.append("summary.txt")

    print()
    print("━" * 60)
    print("KEY FINDINGS")
    print("━" * 60)
    for i, finding in enumerate(results.get("key_findings", []), 1):
        print(f"  {i}. {finding}")

    if timing.get("duration_seconds"):
        print(f"\n  ⏱  Simulation completed in {timing['duration_seconds']:.3f}s")
    if sr_ci[0] is not None:
        print(f"  📊  Spread rate 95% CI: [{sr_ci[0]:.3f}, {sr_ci[1]:.3f}]")

    print()
    print("━" * 60)
    print(f"All outputs saved to: {outputs_dir}/")
    for f_name in saved_files:
        print(f"  • {f_name}")
    print()
    print("Run 'python app.py' to launch the interactive Gradio UI.")
    print("━" * 60)

    return 0


def _run_comparison(args, api_key, log_cb) -> int:
    """Handle --compare mode."""
    from oasis_social_simulat.comparison import ScenarioComparison
    from oasis_social_simulat.visualizer import NetworkVisualizer

    outputs_dir = Path(args.outputs_dir)
    outputs_dir.mkdir(parents=True, exist_ok=True)

    # Resolve short names to full keys
    from oasis_social_simulat.scenarios import SCENARIOS
    all_keys = list(SCENARIOS.keys())
    scenario_keys = []
    for s in args.compare:
        # Allow prefix matching
        matches = [k for k in all_keys if k.startswith(s) or s in k]
        if matches:
            scenario_keys.append(matches[0])
        else:
            print(f"  ✗ Unknown scenario '{s}'. Available: {', '.join(all_keys)}")
            return 1

    print("━" * 60)
    print(f"COMPARISON MODE: {', '.join(scenario_keys)}")
    print("━" * 60)

    cmp = ScenarioComparison(
        agent_count=args.agents,
        timesteps=args.timesteps,
        seed=args.seed,
        api_key=api_key,
    )
    report = cmp.run(scenario_keys, log_callback=log_cb)

    print()
    print(report["summary"])
    print()

    viz = NetworkVisualizer(outputs_dir=str(outputs_dir))
    chart_path = viz.render_comparison_chart(
        comparison_table=report["comparison_table"],
        filename="comparison_chart.png",
        title=f"Scenario Comparison — {', '.join(scenario_keys)}",
    )
    print(f"  ✓ Comparison chart: {chart_path}")

    cmp_json = outputs_dir / "comparison_results.json"
    save = {
        "comparison_table": report["comparison_table"],
        "winner": report["winner"],
        "fastest_spread": report["fastest_spread"],
        "summary": report["summary"],
    }
    with open(cmp_json, "w") as f:
        json.dump(save, f, indent=2, default=str)
    print(f"  ✓ Comparison JSON: {cmp_json}")
    return 0


def _run_what_if(args, log_cb) -> int:
    """Handle --what-if mode."""
    from oasis_social_simulat.analyzer import SensitivityAnalyzer
    from oasis_social_simulat.visualizer import NetworkVisualizer

    outputs_dir = Path(args.outputs_dir)
    outputs_dir.mkdir(parents=True, exist_ok=True)

    param = args.what_if
    print("━" * 60)
    print(f"WHAT-IF ANALYSIS: sweeping '{param}' for '{args.scenario}'")
    print("━" * 60)

    sa = SensitivityAnalyzer(
        scenario_key=args.scenario,
        agent_count=args.agents,
        timesteps=args.timesteps,
        seed=args.seed,
        log_callback=log_cb,
    )
    values = SensitivityAnalyzer.default_sweep_values(param)
    results = sa.sweep(param, values)

    print()
    print(results["summary"])
    print()

    viz = NetworkVisualizer(outputs_dir=str(outputs_dir))
    chart_path = viz.render_sensitivity_chart(
        sweep_results=results,
        filename=f"sensitivity_{param}.png",
    )
    print(f"  ✓ Sensitivity chart: {chart_path}")

    json_path = outputs_dir / f"sensitivity_{param}.json"
    with open(json_path, "w") as f:
        json.dump(results, f, indent=2, default=str)
    print(f"  ✓ Sensitivity JSON: {json_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
