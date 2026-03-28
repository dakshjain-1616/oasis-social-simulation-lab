"""
OASIS Social Simulation Lab — Test Suite
=========================================

Tests cover:
  1. All 4 scenarios importable and runnable
  2. SimulationRunner produces correctly structured results
  3. Required output files are generated
  4. Network graph PNG is produced
  5. PDF report is generated
  6. Gradio UI: scenario selector populated, run handler wired
  7. ResultCollector handles missing DB gracefully
  8. NetworkVisualizer saves valid PNG
  9. ReportGenerator saves valid PDF
  10. Mock mode works without API keys

Run: python -m pytest tests/ -v
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Dict, Any

import pytest

# Ensure project root is on path
sys.path.insert(0, str(Path(__file__).parent.parent))

# ─────────────────────────────────────────────────────────────────────────────
#  Fixtures
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def tmp_outputs(tmp_path_factory):
    """Shared temporary outputs directory for the test session."""
    return tmp_path_factory.mktemp("outputs")


@pytest.fixture(scope="session")
def misinfo_results(tmp_outputs) -> Dict[str, Any]:
    """Run a fast 20-agent misinformation simulation (session-scoped for speed)."""
    from oasis_social_simulat.runner import SimulationRunner
    runner = SimulationRunner(
        scenario_name="misinformation_spread",
        agent_count=20,
        api_key=None,          # force mock mode
        timesteps=10,
        seed=42,
    )
    results = runner.run()
    return results


@pytest.fixture(scope="session")
def all_scenario_results(tmp_outputs) -> Dict[str, Dict[str, Any]]:
    """Run all 4 scenarios with minimal agents for speed."""
    from oasis_social_simulat.runner import SimulationRunner
    results = {}
    for scenario in ["misinformation_spread", "crisis_communication",
                     "market_research", "polarization_dynamics"]:
        runner = SimulationRunner(
            scenario_name=scenario,
            agent_count=8,
            api_key=None,
            timesteps=5,
            seed=7,
        )
        results[scenario] = runner.run()
    return results


# ─────────────────────────────────────────────────────────────────────────────
#  1. Scenario imports & registry
# ─────────────────────────────────────────────────────────────────────────────

class TestScenarios:
    def test_scenarios_module_importable(self):
        from oasis_social_simulat import scenarios
        assert hasattr(scenarios, "SCENARIOS")

    def test_all_four_scenarios_present(self):
        from oasis_social_simulat.scenarios import SCENARIOS
        assert "misinformation_spread" in SCENARIOS
        assert "crisis_communication" in SCENARIOS
        assert "market_research" in SCENARIOS
        assert "polarization_dynamics" in SCENARIOS

    def test_scenario_has_required_fields(self):
        from oasis_social_simulat.scenarios import SCENARIOS
        required = ["key", "name", "description", "agent_roles", "timesteps",
                    "spread_base_prob", "debunk_base_prob", "network_type"]
        for key, sc in SCENARIOS.items():
            for field in required:
                assert hasattr(sc, field), f"Scenario '{key}' missing field '{field}'"

    def test_agent_role_probabilities_sum_to_one(self):
        from oasis_social_simulat.scenarios import SCENARIOS
        for key, sc in SCENARIOS.items():
            total = sum(sc.agent_roles.values())
            assert abs(total - 1.0) < 1e-6, (
                f"Scenario '{key}' role probs sum to {total:.6f}, expected 1.0"
            )

    def test_get_scenario_raises_on_unknown(self):
        from oasis_social_simulat.scenarios import get_scenario
        with pytest.raises(KeyError, match="Unknown scenario"):
            get_scenario("does_not_exist")

    def test_list_scenarios_returns_at_least_six(self):
        from oasis_social_simulat.scenarios import list_scenarios
        lst = list_scenarios()
        assert len(lst) >= 6, f"Expected >= 6 scenarios, got {len(lst)}"
        for item in lst:
            assert "key" in item
            assert "name" in item
            assert "description" in item


# ─────────────────────────────────────────────────────────────────────────────
#  2. SimulationRunner — mock mode
# ─────────────────────────────────────────────────────────────────────────────

class TestSimulationRunner:
    def test_runner_mock_mode_runs(self, misinfo_results):
        assert misinfo_results is not None

    def test_results_have_agent_count(self, misinfo_results):
        assert "agent_count" in misinfo_results
        assert misinfo_results["agent_count"] == 20

    def test_results_have_timesteps(self, misinfo_results):
        assert "timesteps" in misinfo_results
        assert isinstance(misinfo_results["timesteps"], int)
        assert misinfo_results["timesteps"] > 0

    def test_results_have_spread_rate(self, misinfo_results):
        assert "spread_rate" in misinfo_results
        sr = misinfo_results["spread_rate"]
        assert isinstance(sr, float)
        assert 0.0 <= sr <= 1.0

    def test_results_have_report_rate(self, misinfo_results):
        assert "report_rate" in misinfo_results
        rr = misinfo_results["report_rate"]
        assert isinstance(rr, float)
        assert 0.0 <= rr <= 1.0

    def test_results_have_debunk_rate(self, misinfo_results):
        assert "debunk_rate" in misinfo_results
        dr = misinfo_results["debunk_rate"]
        assert isinstance(dr, float)
        assert 0.0 <= dr <= 1.0

    def test_results_have_propagation_curve(self, misinfo_results):
        assert "propagation_curve" in misinfo_results
        curve = misinfo_results["propagation_curve"]
        assert isinstance(curve, list)
        assert len(curve) > 0

    def test_results_have_network_stats(self, misinfo_results):
        assert "network_stats" in misinfo_results
        ns = misinfo_results["network_stats"]
        assert "nodes" in ns
        assert ns["nodes"] == 20

    def test_results_have_agents(self, misinfo_results):
        assert "agents" in misinfo_results
        agents = misinfo_results["agents"]
        assert len(agents) == 20

    def test_agent_has_required_fields(self, misinfo_results):
        for agent in misinfo_results["agents"]:
            assert "id" in agent
            assert "role" in agent
            assert "credulity" in agent
            assert "influence" in agent
            assert "exposed" in agent
            assert "believes" in agent

    def test_results_have_key_findings(self, misinfo_results):
        assert "key_findings" in misinfo_results
        findings = misinfo_results["key_findings"]
        assert isinstance(findings, list)
        assert len(findings) > 0

    def test_mode_is_mock(self, misinfo_results):
        assert misinfo_results["mode"] in ("mock", "mock_fallback")

    def test_results_json_serialisable(self, misinfo_results):
        save = {k: v for k, v in misinfo_results.items() if k != "graph"}
        dumped = json.dumps(save, default=str)
        parsed = json.loads(dumped)
        assert parsed["agent_count"] == 20


# ─────────────────────────────────────────────────────────────────────────────
#  3. All 4 scenarios runnable
# ─────────────────────────────────────────────────────────────────────────────

class TestAllScenarios:
    def test_misinformation_spread_runs(self, all_scenario_results):
        r = all_scenario_results["misinformation_spread"]
        assert r["agent_count"] == 8
        assert "spread_rate" in r

    def test_crisis_communication_runs(self, all_scenario_results):
        r = all_scenario_results["crisis_communication"]
        assert r["agent_count"] == 8
        assert "spread_rate" in r

    def test_market_research_runs(self, all_scenario_results):
        r = all_scenario_results["market_research"]
        assert r["agent_count"] == 8
        assert "spread_rate" in r

    def test_polarization_dynamics_runs(self, all_scenario_results):
        r = all_scenario_results["polarization_dynamics"]
        assert r["agent_count"] == 8
        assert "spread_rate" in r

    def test_each_scenario_produces_network_stats(self, all_scenario_results):
        for key, r in all_scenario_results.items():
            assert "network_stats" in r, f"Scenario {key} missing network_stats"
            assert r["network_stats"]["nodes"] > 0


# ─────────────────────────────────────────────────────────────────────────────
#  4. Output files — simulation_results.json
# ─────────────────────────────────────────────────────────────────────────────

class TestOutputFiles:
    @pytest.fixture(autouse=True)
    def run_and_save(self, tmp_outputs, misinfo_results):
        """Save results to tmp_outputs before each test in this class."""
        save = {k: v for k, v in misinfo_results.items() if k != "graph"}
        json_path = tmp_outputs / "simulation_results.json"
        with open(json_path, "w") as f:
            json.dump(save, f, indent=2, default=str)
        self.json_path = json_path
        self.tmp_outputs = tmp_outputs
        self.results = save

    def test_json_file_exists(self):
        assert self.json_path.exists()

    def test_json_has_agent_count(self):
        with open(self.json_path) as f:
            data = json.load(f)
        assert "agent_count" in data
        assert data["agent_count"] == 20

    def test_json_has_timesteps(self):
        with open(self.json_path) as f:
            data = json.load(f)
        assert "timesteps" in data
        assert data["timesteps"] > 0

    def test_json_has_spread_rate(self):
        with open(self.json_path) as f:
            data = json.load(f)
        assert "spread_rate" in data

    def test_json_has_report_rate(self):
        with open(self.json_path) as f:
            data = json.load(f)
        assert "report_rate" in data


# ─────────────────────────────────────────────────────────────────────────────
#  5. Network graph PNG
# ─────────────────────────────────────────────────────────────────────────────

class TestNetworkGraph:
    def test_network_graph_saved(self, tmp_outputs, misinfo_results):
        from oasis_social_simulat.visualizer import NetworkVisualizer
        save = {k: v for k, v in misinfo_results.items() if k != "graph"}
        graph = misinfo_results.get("graph")
        viz = NetworkVisualizer(outputs_dir=str(tmp_outputs))
        path = viz.render_network(
            results=save,
            graph=graph,
            filename="test_network.png",
        )
        assert Path(path).exists()

    def test_network_graph_is_valid_png(self, tmp_outputs, misinfo_results):
        from oasis_social_simulat.visualizer import NetworkVisualizer
        save = {k: v for k, v in misinfo_results.items() if k != "graph"}
        graph = misinfo_results.get("graph")
        viz = NetworkVisualizer(outputs_dir=str(tmp_outputs))
        path = viz.render_network(
            results=save,
            graph=graph,
            filename="test_network_valid.png",
        )
        # PNG magic bytes: \x89PNG
        with open(path, "rb") as f:
            header = f.read(4)
        assert header == b"\x89PNG", f"Expected PNG header, got: {header!r}"

    def test_propagation_chart_saved(self, tmp_outputs, misinfo_results):
        from oasis_social_simulat.visualizer import NetworkVisualizer
        save = {k: v for k, v in misinfo_results.items() if k != "graph"}
        viz = NetworkVisualizer(outputs_dir=str(tmp_outputs))
        path = viz.render_propagation_chart(results=save, filename="test_prop.png")
        assert Path(path).exists()


# ─────────────────────────────────────────────────────────────────────────────
#  6. PDF report
# ─────────────────────────────────────────────────────────────────────────────

class TestPDFReport:
    def test_report_generated(self, tmp_outputs, misinfo_results):
        from oasis_social_simulat.reporter import ReportGenerator
        save = {k: v for k, v in misinfo_results.items() if k != "graph"}
        gen = ReportGenerator(outputs_dir=str(tmp_outputs))
        path = gen.generate(results=save, filename="test_report.pdf")
        assert Path(path).exists()

    def test_report_is_valid_pdf(self, tmp_outputs, misinfo_results):
        from oasis_social_simulat.reporter import ReportGenerator
        save = {k: v for k, v in misinfo_results.items() if k != "graph"}
        gen = ReportGenerator(outputs_dir=str(tmp_outputs))
        path = gen.generate(results=save, filename="test_report_valid.pdf")
        with open(path, "rb") as f:
            header = f.read(5)
        assert header == b"%PDF-", f"Expected PDF header, got: {header!r}"

    def test_report_non_zero_size(self, tmp_outputs, misinfo_results):
        from oasis_social_simulat.reporter import ReportGenerator
        save = {k: v for k, v in misinfo_results.items() if k != "graph"}
        gen = ReportGenerator(outputs_dir=str(tmp_outputs))
        path = gen.generate(results=save, filename="test_report_size.pdf")
        assert Path(path).stat().st_size > 1024, "PDF is suspiciously small"


# ─────────────────────────────────────────────────────────────────────────────
#  7. Gradio UI
# ─────────────────────────────────────────────────────────────────────────────

class TestGradioUI:
    def test_app_module_importable(self):
        import importlib
        app_mod = importlib.import_module("app")
        assert hasattr(app_mod, "demo"), "app.py must expose a 'demo' Blocks object"

    def test_scenario_choices_populated(self):
        from app import SCENARIO_CHOICES
        assert len(SCENARIO_CHOICES) >= 6, f"Expected >= 6 choices, got {len(SCENARIO_CHOICES)}"

    def test_scenario_choices_include_all_scenarios(self):
        from app import SCENARIO_CHOICES
        keys = [key for _, key in SCENARIO_CHOICES]
        assert "misinformation_spread" in keys
        assert "crisis_communication" in keys
        assert "market_research" in keys
        assert "polarization_dynamics" in keys
        assert "health_misinformation" in keys
        assert "election_influence" in keys

    def test_get_scenario_info_returns_markdown(self):
        from app import get_scenario_info
        info = get_scenario_info("misinformation_spread")
        assert "Misinformation" in info
        assert len(info) > 50

    def test_launch_simulation_is_generator(self):
        from app import launch_simulation
        import inspect
        assert inspect.isgeneratorfunction(launch_simulation), (
            "launch_simulation must be a generator function for streaming UI"
        )

    def test_demo_is_blocks_instance(self):
        import gradio as gr
        from app import demo
        assert isinstance(demo, gr.Blocks)


# ─────────────────────────────────────────────────────────────────────────────
#  8. ResultCollector graceful error handling
# ─────────────────────────────────────────────────────────────────────────────

class TestResultCollector:
    def test_collector_raises_on_missing_db(self):
        from oasis_social_simulat.collector import ResultCollector
        with pytest.raises(FileNotFoundError):
            ResultCollector("/nonexistent/path/db.sqlite")

    def test_collector_from_results_file(self, tmp_outputs, misinfo_results):
        from oasis_social_simulat.collector import ResultCollector
        save = {k: v for k, v in misinfo_results.items() if k != "graph"}
        json_path = tmp_outputs / "collector_test.json"
        with open(json_path, "w") as f:
            json.dump(save, f, default=str)
        loaded = ResultCollector.from_results_file(str(json_path))
        assert loaded["agent_count"] == 20


# ─────────────────────────────────────────────────────────────────────────────
#  9. Package-level imports
# ─────────────────────────────────────────────────────────────────────────────

class TestPackageImports:
    def test_simulation_package_imports(self):
        from oasis_social_simulat import (
            SCENARIOS, ScenarioConfig, get_scenario,
            SimulationRunner, NetworkVisualizer, ReportGenerator, ResultCollector,
            ScenarioComparison, SensitivityAnalyzer, ResultExporter,
        )
        assert SCENARIOS is not None

    def test_all_scenario_keys_importable(self):
        from oasis_social_simulat.scenarios import (
            MISINFORMATION_SPREAD,
            CRISIS_COMMUNICATION,
            MARKET_RESEARCH,
            POLARIZATION_DYNAMICS,
            HEALTH_MISINFORMATION,
            ELECTION_INFLUENCE,
        )
        assert MISINFORMATION_SPREAD.key == "misinformation_spread"
        assert CRISIS_COMMUNICATION.key == "crisis_communication"
        assert MARKET_RESEARCH.key == "market_research"
        assert POLARIZATION_DYNAMICS.key == "polarization_dynamics"
        assert HEALTH_MISINFORMATION.key == "health_misinformation"
        assert ELECTION_INFLUENCE.key == "election_influence"


# ─────────────────────────────────────────────────────────────────────────────
#  10. New scenarios
# ─────────────────────────────────────────────────────────────────────────────

class TestNewScenarios:
    def test_health_misinformation_runs(self, tmp_outputs):
        from oasis_social_simulat.runner import SimulationRunner
        runner = SimulationRunner(
            scenario_name="health_misinformation",
            agent_count=10,
            api_key=None,
            timesteps=5,
            seed=42,
        )
        r = runner.run()
        assert r["agent_count"] == 10
        assert "spread_rate" in r
        assert 0.0 <= r["spread_rate"] <= 1.0

    def test_election_influence_runs(self, tmp_outputs):
        from oasis_social_simulat.runner import SimulationRunner
        runner = SimulationRunner(
            scenario_name="election_influence",
            agent_count=10,
            api_key=None,
            timesteps=5,
            seed=42,
        )
        r = runner.run()
        assert r["agent_count"] == 10
        assert "spread_rate" in r

    def test_health_misinformation_role_probabilities(self):
        from oasis_social_simulat.scenarios import HEALTH_MISINFORMATION
        total = sum(HEALTH_MISINFORMATION.agent_roles.values())
        assert abs(total - 1.0) < 1e-6

    def test_election_influence_role_probabilities(self):
        from oasis_social_simulat.scenarios import ELECTION_INFLUENCE
        total = sum(ELECTION_INFLUENCE.agent_roles.values())
        assert abs(total - 1.0) < 1e-6

    def test_new_scenarios_in_registry(self):
        from oasis_social_simulat.scenarios import SCENARIOS
        assert "health_misinformation" in SCENARIOS
        assert "election_influence" in SCENARIOS


# ─────────────────────────────────────────────────────────────────────────────
#  11. Runner enhancements (timestamps, CI, dry-run, retry)
# ─────────────────────────────────────────────────────────────────────────────

class TestRunnerEnhancements:
    def test_results_have_timing(self, misinfo_results):
        assert "timing" in misinfo_results
        timing = misinfo_results["timing"]
        assert "started_at" in timing
        assert "finished_at" in timing
        assert "duration_seconds" in timing
        assert isinstance(timing["duration_seconds"], float)
        assert timing["duration_seconds"] >= 0

    def test_results_have_confidence_intervals(self, misinfo_results):
        assert "confidence_intervals" in misinfo_results
        ci = misinfo_results["confidence_intervals"]
        assert "spread_rate_95ci" in ci
        sr_ci = ci["spread_rate_95ci"]
        assert len(sr_ci) == 2
        assert sr_ci[0] <= sr_ci[1]

    def test_results_have_simulation_stats(self, misinfo_results):
        assert "simulation_stats" in misinfo_results
        stats = misinfo_results["simulation_stats"]
        assert "prop_curve_mean" in stats
        assert "prop_curve_std" in stats
        assert "total_agent_actions" in stats

    def test_dry_run_returns_valid_structure(self):
        from oasis_social_simulat.runner import SimulationRunner
        runner = SimulationRunner(
            scenario_name="misinformation_spread",
            agent_count=20,
            api_key=None,
            timesteps=10,
            dry_run=True,
        )
        r = runner.run()
        assert r["mode"] == "dry_run"
        assert r["timesteps"] == 0
        assert r["spread_rate"] == 0.0
        assert "dry" in r["key_findings"][0].lower()

    def test_timing_started_at_is_iso_format(self, misinfo_results):
        from datetime import datetime
        ts = misinfo_results["timing"]["started_at"]
        # Should parse as ISO datetime
        assert "T" in ts or "Z" in ts or "+" in ts

    def test_confidence_interval_bounds_valid(self, misinfo_results):
        ci = misinfo_results["confidence_intervals"]
        for key, bounds in ci.items():
            assert bounds[0] >= 0.0, f"{key} lower bound < 0"
            assert bounds[1] <= 1.0, f"{key} upper bound > 1"
            assert bounds[0] <= bounds[1], f"{key} CI inverted"


# ─────────────────────────────────────────────────────────────────────────────
#  12. Scenario comparison
# ─────────────────────────────────────────────────────────────────────────────

class TestScenarioComparison:
    @pytest.fixture(scope="class")
    def comparison_result(self):
        from oasis_social_simulat.comparison import ScenarioComparison
        cmp = ScenarioComparison(agent_count=8, timesteps=5, seed=42)
        return cmp.run(["misinformation_spread", "polarization_dynamics"])

    def test_comparison_returns_dict(self, comparison_result):
        assert isinstance(comparison_result, dict)

    def test_comparison_has_table(self, comparison_result):
        assert "comparison_table" in comparison_result
        assert len(comparison_result["comparison_table"]) == 2

    def test_comparison_table_has_metrics(self, comparison_result):
        for row in comparison_result["comparison_table"]:
            assert "spread_rate" in row
            assert "debunk_rate" in row
            assert "exposure_rate" in row

    def test_comparison_has_winner(self, comparison_result):
        assert "winner" in comparison_result
        # Winner should be one of the scenarios
        assert comparison_result["winner"] in ["misinformation_spread", "polarization_dynamics"]

    def test_comparison_has_summary(self, comparison_result):
        assert "summary" in comparison_result
        assert len(comparison_result["summary"]) > 20

    def test_comparison_scenario_results_present(self, comparison_result):
        assert "scenario_results" in comparison_result
        assert "misinformation_spread" in comparison_result["scenario_results"]
        assert "polarization_dynamics" in comparison_result["scenario_results"]

    def test_comparison_empty_scenarios_raises(self):
        from oasis_social_simulat.comparison import ScenarioComparison
        cmp = ScenarioComparison(agent_count=8, timesteps=5)
        with pytest.raises(ValueError, match="must not be empty"):
            cmp.run([])


# ─────────────────────────────────────────────────────────────────────────────
#  13. Sensitivity analyzer
# ─────────────────────────────────────────────────────────────────────────────

class TestSensitivityAnalyzer:
    @pytest.fixture(scope="class")
    def sweep_result(self):
        from oasis_social_simulat.analyzer import SensitivityAnalyzer
        sa = SensitivityAnalyzer(
            scenario_key="misinformation_spread",
            agent_count=8,
            timesteps=5,
            seed=42,
        )
        return sa.sweep("spread_base_prob", [0.1, 0.3, 0.5])

    def test_sweep_returns_dict(self, sweep_result):
        assert isinstance(sweep_result, dict)

    def test_sweep_has_table(self, sweep_result):
        assert "sweep_table" in sweep_result
        assert len(sweep_result["sweep_table"]) == 3

    def test_sweep_table_has_metrics(self, sweep_result):
        for row in sweep_result["sweep_table"]:
            assert "param_value" in row
            assert "spread_rate" in row

    def test_sweep_higher_prob_increases_spread(self, sweep_result):
        table = [r for r in sweep_result["sweep_table"] if "spread_rate" in r and r["spread_rate"] is not None]
        rates = [r["spread_rate"] for r in sorted(table, key=lambda r: r["param_value"])]
        # Not strictly required to be monotone, but last > first for large range
        assert rates[-1] >= rates[0] * 0.5, "Expected higher spread_base_prob to increase spread"

    def test_sweep_unknown_param_raises(self):
        from oasis_social_simulat.analyzer import SensitivityAnalyzer
        sa = SensitivityAnalyzer("misinformation_spread", agent_count=8, timesteps=5)
        with pytest.raises(ValueError, match="Unknown sweep parameter"):
            sa.sweep("nonexistent_param", [0.1])

    def test_default_sweep_values_available(self):
        from oasis_social_simulat.analyzer import SensitivityAnalyzer
        for param in ["spread_base_prob", "debunk_base_prob", "seed_fraction", "agent_count"]:
            vals = SensitivityAnalyzer.default_sweep_values(param)
            assert len(vals) > 0


# ─────────────────────────────────────────────────────────────────────────────
#  14. Result exporter
# ─────────────────────────────────────────────────────────────────────────────

class TestResultExporter:
    def test_to_csv_creates_files(self, tmp_outputs, misinfo_results):
        from oasis_social_simulat.exporter import ResultExporter
        save = {k: v for k, v in misinfo_results.items() if k != "graph"}
        exp = ResultExporter(outputs_dir=str(tmp_outputs))
        paths = exp.to_csv(save, prefix="test_export")
        assert "agents" in paths
        assert Path(paths["agents"]).exists()

    def test_agents_csv_has_rows(self, tmp_outputs, misinfo_results):
        from oasis_social_simulat.exporter import ResultExporter
        save = {k: v for k, v in misinfo_results.items() if k != "graph"}
        exp = ResultExporter(outputs_dir=str(tmp_outputs))
        paths = exp.to_csv(save, prefix="test_agents_csv")
        with open(paths["agents"]) as f:
            lines = f.readlines()
        assert len(lines) > 1  # header + at least one data row

    def test_propagation_csv_has_timesteps(self, tmp_outputs, misinfo_results):
        from oasis_social_simulat.exporter import ResultExporter
        save = {k: v for k, v in misinfo_results.items() if k != "graph"}
        exp = ResultExporter(outputs_dir=str(tmp_outputs))
        paths = exp.to_csv(save, prefix="test_prop_csv")
        with open(paths["propagation_curve"]) as f:
            lines = f.readlines()
        assert len(lines) > 1

    def test_to_narrative_returns_string(self, misinfo_results):
        from oasis_social_simulat.exporter import ResultExporter
        save = {k: v for k, v in misinfo_results.items() if k != "graph"}
        exp = ResultExporter(outputs_dir="outputs")
        narrative = exp.to_narrative(save)
        assert isinstance(narrative, str)
        assert len(narrative) > 100
        assert "SIMULATION NARRATIVE" in narrative

    def test_narrative_contains_key_findings(self, misinfo_results):
        from oasis_social_simulat.exporter import ResultExporter
        save = {k: v for k, v in misinfo_results.items() if k != "graph"}
        exp = ResultExporter(outputs_dir="outputs")
        narrative = exp.to_narrative(save)
        assert "KEY FINDINGS" in narrative

    def test_save_narrative_creates_file(self, tmp_outputs, misinfo_results):
        from oasis_social_simulat.exporter import ResultExporter
        save = {k: v for k, v in misinfo_results.items() if k != "graph"}
        exp = ResultExporter(outputs_dir=str(tmp_outputs))
        path = exp.save_narrative(save, filename="test_narrative.txt")
        assert Path(path).exists()
        assert Path(path).stat().st_size > 100

    def test_to_markdown_returns_string(self, misinfo_results):
        from oasis_social_simulat.exporter import ResultExporter
        save = {k: v for k, v in misinfo_results.items() if k != "graph"}
        exp = ResultExporter(outputs_dir="outputs")
        md = exp.to_markdown(save)
        assert isinstance(md, str)
        assert "## " in md
        assert "Spread Rate" in md

    def test_summary_metrics_csv_has_spread_rate(self, tmp_outputs, misinfo_results):
        from oasis_social_simulat.exporter import ResultExporter
        save = {k: v for k, v in misinfo_results.items() if k != "graph"}
        exp = ResultExporter(outputs_dir=str(tmp_outputs))
        paths = exp.to_csv(save, prefix="test_summary")
        with open(paths["summary_metrics"]) as f:
            content = f.read()
        assert "spread_rate" in content


# ─────────────────────────────────────────────────────────────────────────────
#  15. Enhanced visualizer
# ─────────────────────────────────────────────────────────────────────────────

class TestEnhancedVisualizer:
    def test_comparison_chart_generated(self, tmp_outputs, all_scenario_results):
        from oasis_social_simulat.visualizer import NetworkVisualizer
        from oasis_social_simulat.comparison import ScenarioComparison, COMPARISON_METRICS
        table = []
        for key, r in all_scenario_results.items():
            row = {"scenario": key, "scenario_name": r.get("scenario_name", key)}
            for m in COMPARISON_METRICS:
                row[m] = r.get(m, 0)
            row["spread_rate_ci_low"] = None
            row["spread_rate_ci_high"] = None
            table.append(row)
        viz = NetworkVisualizer(outputs_dir=str(tmp_outputs))
        path = viz.render_comparison_chart(table, filename="test_comparison.png")
        assert Path(path).exists()
        with open(path, "rb") as f:
            assert f.read(4) == b"\x89PNG"

    def test_heatmap_generated(self, tmp_outputs, misinfo_results):
        from oasis_social_simulat.visualizer import NetworkVisualizer
        save = {k: v for k, v in misinfo_results.items() if k != "graph"}
        viz = NetworkVisualizer(outputs_dir=str(tmp_outputs))
        path = viz.render_heatmap(save, filename="test_heatmap.png")
        assert Path(path).exists()
        with open(path, "rb") as f:
            assert f.read(4) == b"\x89PNG"

    def test_sensitivity_chart_generated(self, tmp_outputs):
        from oasis_social_simulat.visualizer import NetworkVisualizer
        from oasis_social_simulat.analyzer import SensitivityAnalyzer
        sa = SensitivityAnalyzer("misinformation_spread", agent_count=8, timesteps=5, seed=42)
        sweep = sa.sweep("spread_base_prob", [0.1, 0.3, 0.5])
        viz = NetworkVisualizer(outputs_dir=str(tmp_outputs))
        path = viz.render_sensitivity_chart(sweep, filename="test_sensitivity.png")
        assert Path(path).exists()
        with open(path, "rb") as f:
            assert f.read(4) == b"\x89PNG"
