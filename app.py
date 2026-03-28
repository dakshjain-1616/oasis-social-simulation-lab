#!/usr/bin/env python3
"""
OASIS Social Simulation Lab — Gradio UI
========================================

Interactive web UI for configuring and running social media simulations.
Supports all 6 pre-built scenarios with live logging, result visualisations,
scenario comparison, and what-if sensitivity analysis.

Launch: python app.py
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from queue import Empty, Queue
from typing import Any, Dict, Generator, List, Optional, Tuple

# ── Load env ──────────────────────────────────────────────────────────────────
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

import gradio as gr

from oasis_social_simulat.scenarios import SCENARIOS, list_scenarios
from oasis_social_simulat.runner import SimulationRunner
from oasis_social_simulat.visualizer import NetworkVisualizer
from oasis_social_simulat.reporter import ReportGenerator

# ── Constants from env ────────────────────────────────────────────────────────
OUTPUTS_DIR = os.getenv("OUTPUTS_DIR", "outputs")
GRADIO_HOST = os.getenv("GRADIO_HOST", "127.0.0.1")
GRADIO_PORT = int(os.getenv("GRADIO_PORT", "7860"))
MAX_AGENTS = int(os.getenv("MAX_AGENTS", "200"))
DEFAULT_TIMESTEPS = int(os.getenv("DEFAULT_TIMESTEPS", "20"))
SHOW_TOKEN_ESTIMATE = os.getenv("SHOW_TOKEN_ESTIMATE", "true").lower() == "true"

# ── Model registry ────────────────────────────────────────────────────────────
AVAILABLE_MODELS: List[Tuple[str, str]] = [
    # Display name, model ID
    ("GPT-5.4 Mini (Default, 400k ctx)", "openai/gpt-5.4-mini"),
    ("GPT-5.4 Nano (Fast, 400k ctx)", "openai/gpt-5.4-nano"),
    ("GPT-5.4 (Premium, 1050k ctx)", "openai/gpt-5.4"),
    ("Mistral Small 2603 (262k ctx)", "mistralai/mistral-small-2603"),
    ("MiniMax M2.7 (204k ctx)", "minimax/minimax-m2.7"),
    ("GLM-5 Turbo (202k ctx)", "z-ai/glm-5-turbo"),
    ("Grok 4.20 Beta (2000k ctx)", "x-ai/grok-4.20-beta"),
    ("Nemotron 120B (Free, 262k ctx)", "nvidia/nemotron-3-super-120b-a12b:free"),
]
MODEL_CHOICES = [(label, mid) for label, mid in AVAILABLE_MODELS]
DEFAULT_MODEL_ID = os.getenv("MODEL_NAME", "openai/gpt-5.4-mini")
# Find matching display label or fall back to ID
DEFAULT_MODEL_CHOICE = next(
    (mid for _, mid in AVAILABLE_MODELS if mid == DEFAULT_MODEL_ID),
    DEFAULT_MODEL_ID,
)

Path(OUTPUTS_DIR).mkdir(parents=True, exist_ok=True)

# ── Scenario emoji map ────────────────────────────────────────────────────────
SCENARIO_ICONS = {
    "misinformation_spread": "🦠",
    "crisis_communication": "🚨",
    "market_research": "📱",
    "polarization_dynamics": "⚔️",
    "health_misinformation": "💉",
    "election_influence": "🗳️",
}

# ── Scenario short descriptions for Radio labels ──────────────────────────────
SCENARIO_SHORT_DESCRIPTIONS = {
    "misinformation_spread": "False claim spreads vs. debunkers on a scale-free network",
    "crisis_communication": "Crisis response races against panic in a trust-fragmented network",
    "market_research": "Product word-of-mouth: influencers, fans & skeptical reviewers",
    "polarization_dynamics": "Two opposing camps, bridge-builders & undecided agents",
    "health_misinformation": "Vaccine myths vs. expert corrections on a health-aware network",
    "election_influence": "Coordinated influence campaign vs. media-literacy defenders",
}

SCENARIO_RADIO_CHOICES = [
    (
        f"{SCENARIO_ICONS.get(sc.key, '🔬')} {sc.name}  —  "
        f"{SCENARIO_SHORT_DESCRIPTIONS.get(sc.key, sc.description[:60])}",
        sc.key,
    )
    for sc in SCENARIOS.values()
]

SCENARIO_CHOICES = SCENARIO_RADIO_CHOICES

# ─────────────────────────────────────────────────────────────────────────────
#  Token estimation (rough heuristic for mock mode display)
# ─────────────────────────────────────────────────────────────────────────────

def _estimate_tokens(agent_count: int, timesteps: int) -> int:
    """Rough token estimate for a real (non-mock) OASIS run."""
    avg_tokens_per_agent_turn = 150
    return agent_count * timesteps * avg_tokens_per_agent_turn


# ─────────────────────────────────────────────────────────────────────────────
#  Simulation worker
# ─────────────────────────────────────────────────────────────────────────────

def run_simulation(
    scenario_key: str,
    agent_count: int,
    model_name: str,
    max_timesteps: int,
    log_queue: Queue,
) -> Optional[Dict[str, Any]]:
    """Run simulation in a background thread, pushing log lines to queue."""
    def log_cb(msg: str):
        log_queue.put(msg)

    try:
        api_key = os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENAI_API_KEY")
        runner = SimulationRunner(
            scenario_name=scenario_key,
            agent_count=int(agent_count),
            model_name=model_name,
            api_key=api_key,
            timesteps=int(max_timesteps),
        )
        results = runner.run(log_callback=log_cb)
        return results
    except Exception as exc:
        log_queue.put(f"[ERROR] {exc}")
        import traceback
        log_queue.put(traceback.format_exc())
        return None


def run_comparison(
    scenario_keys: List[str],
    agent_count: int,
    model_name: str,
    max_timesteps: int,
    log_queue: Queue,
) -> Optional[Dict[str, Any]]:
    """Run comparison in background thread."""
    from oasis_social_simulat.comparison import ScenarioComparison

    def log_cb(msg: str):
        log_queue.put(msg)

    try:
        api_key = os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENAI_API_KEY")
        cmp = ScenarioComparison(
            agent_count=int(agent_count),
            timesteps=int(max_timesteps),
            model_name=model_name,
            api_key=api_key,
        )
        return cmp.run(scenario_keys, log_callback=log_cb)
    except Exception as exc:
        log_queue.put(f"[ERROR] {exc}")
        return None


def run_sensitivity(
    scenario_key: str,
    param: str,
    agent_count: int,
    timesteps: int,
    log_queue: Queue,
) -> Optional[Dict[str, Any]]:
    """Run sensitivity analysis in background thread."""
    from oasis_social_simulat.analyzer import SensitivityAnalyzer

    def log_cb(msg: str):
        log_queue.put(msg)

    try:
        sa = SensitivityAnalyzer(
            scenario_key=scenario_key,
            agent_count=int(agent_count),
            timesteps=int(timesteps),
            log_callback=log_cb,
        )
        values = SensitivityAnalyzer.default_sweep_values(param)
        return sa.sweep(param, values)
    except Exception as exc:
        log_queue.put(f"[ERROR] {exc}")
        return None


# ─────────────────────────────────────────────────────────────────────────────
#  Event handlers
# ─────────────────────────────────────────────────────────────────────────────

def get_scenario_info(scenario_key: str) -> str:
    """Return a markdown summary card for the selected scenario."""
    sc = SCENARIOS.get(scenario_key)
    if not sc:
        return "Select a scenario above."
    icon = SCENARIO_ICONS.get(scenario_key, "🔬")
    roles_md = "\n".join(
        f"• **{r.replace('_', ' ').title()}** ({p:.0%}) — {sc.role_descriptions.get(r, '')}"
        for r, p in sc.agent_roles.items()
    )
    return (
        f"### {icon} {sc.name}\n\n"
        f"{sc.description}\n\n"
        f"**Network:** {sc.network_type.replace('_', ' ').title()}  "
        f"**Timesteps:** {sc.timesteps}  "
        f"**Seed fraction:** {sc.seed_fraction:.0%}\n\n"
        f"**Agent Roles:**\n{roles_md}"
    )


def get_token_estimate(agent_count: int, timesteps: int) -> str:
    """Return a human-readable token estimate string for the UI."""
    if not SHOW_TOKEN_ESTIMATE:
        return ""
    api_key = os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENAI_API_KEY")
    if not api_key:
        return "*(Mock mode — no API tokens used)*"
    est = _estimate_tokens(int(agent_count), int(timesteps))
    return f"~{est:,} tokens estimated for real mode"


def update_stats_display(agent_count: int, timesteps: int, scenario_key: str) -> str:
    """Update the live stats panel with current configuration values."""
    sc = SCENARIOS.get(scenario_key)
    n_roles = len(sc.agent_roles) if sc else 0
    token_est = _estimate_tokens(int(agent_count), int(timesteps))
    api_key = os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENAI_API_KEY")
    mode_str = "Real (API)" if api_key else "Mock"
    return (
        f"**Agents:** {agent_count}  |  **Timesteps:** {timesteps}  |  "
        f"**Roles:** {n_roles}  |  **Mode:** {mode_str}  |  "
        f"**Token est.:** {f'~{token_est:,}' if api_key else 'n/a (mock)'}"
    )


def launch_simulation(
    scenario_key: str,
    agent_count: int,
    model_name: str,
    max_timesteps: int,
) -> Generator:
    """
    Generator that yields (log_text, status, graph_img, json_out, findings_md,
    stats_md, heatmap_img) while simulation runs.
    """
    if not scenario_key:
        yield ("Please select a scenario.", gr.update(), gr.update(),
               gr.update(), gr.update(), gr.update(), gr.update())
        return

    log_queue: Queue = Queue()
    log_lines: List[str] = []
    result_holder: List[Optional[Dict]] = [None]
    start_time = time.perf_counter()

    def worker():
        result_holder[0] = run_simulation(
            scenario_key, agent_count, model_name, max_timesteps, log_queue
        )
        log_queue.put("__DONE__")

    t = threading.Thread(target=worker, daemon=True)
    t.start()

    while True:
        try:
            msg = log_queue.get(timeout=0.4)
        except Empty:
            elapsed = time.perf_counter() - start_time
            live_stats = f"⏱ {elapsed:.1f}s elapsed | agents={agent_count} | t_max={max_timesteps}"
            yield (
                "\n".join(log_lines[-120:]),
                gr.update(value=f"Running… ({elapsed:.0f}s)"),
                gr.update(), gr.update(), gr.update(),
                gr.update(value=live_stats),
                gr.update(),
            )
            continue

        if msg == "__DONE__":
            break
        log_lines.append(msg)
        elapsed = time.perf_counter() - start_time
        live_stats = f"⏱ {elapsed:.1f}s elapsed | agents={agent_count} | t_max={max_timesteps}"
        yield (
            "\n".join(log_lines[-120:]),
            gr.update(value=f"Running… ({elapsed:.0f}s)"),
            gr.update(), gr.update(), gr.update(),
            gr.update(value=live_stats),
            gr.update(),
        )

    # ── Post-process ──────────────────────────────────────────────────
    results = result_holder[0]
    elapsed = time.perf_counter() - start_time

    if results is None:
        yield (
            "\n".join(log_lines) + "\n\n[ERROR] Simulation failed.",
            gr.update(value="Error ✗"),
            gr.update(), gr.update(), gr.update(),
            gr.update(value="Error"),
            gr.update(),
        )
        return

    try:
        graph = results.get("graph")
        save_results = {k: v for k, v in results.items() if k != "graph"}

        viz = NetworkVisualizer(outputs_dir=OUTPUTS_DIR)
        graph_path = viz.render_network(
            results=save_results, graph=graph,
            filename=f"{scenario_key}_network.png",
        )
        viz.render_propagation_chart(
            results=save_results,
            filename=f"{scenario_key}_propagation.png",
        )
        heatmap_path = viz.render_heatmap(
            results=save_results,
            filename=f"{scenario_key}_heatmap.png",
        )

        reporter = ReportGenerator(outputs_dir=OUTPUTS_DIR)
        pdf_path = reporter.generate(
            results=save_results, graph_image_path=graph_path,
            filename=f"{scenario_key}_report.pdf",
        )

        json_str = json.dumps(save_results, indent=2, default=str)

        findings_md = "### Key Findings\n\n" + "\n\n".join(
            f"**{i}.** {f}" for i, f in enumerate(results.get("key_findings", []), 1)
        )

        sr = results.get("spread_rate", 0)
        dr = results.get("debunk_rate", 0)
        er = results.get("exposure_rate", 0)
        timing = results.get("timing", {})
        dur = timing.get("duration_seconds", elapsed)
        ci = results.get("confidence_intervals", {})
        sr_ci = ci.get("spread_rate_95ci", [None, None])
        sim_stats = results.get("simulation_stats", {})

        findings_md += (
            f"\n\n---\n"
            f"**spread** = `{sr:.1%}`  **debunk** = `{dr:.1%}`  "
            f"**exposure** = `{er:.1%}`\n\n"
            f"**agents** = `{results.get('agent_count')}`  "
            f"**timesteps** = `{results.get('timesteps')}`  "
            f"**duration** = `{dur:.2f}s`"
        )
        if sr_ci[0] is not None:
            findings_md += f"\n\n**95% CI spread rate:** `[{sr_ci[0]:.3f}, {sr_ci[1]:.3f}]`"

        stats_final = (
            f"✅ Done in {dur:.2f}s  |  "
            f"spread={sr:.1%}  debunk={dr:.1%}  exposure={er:.1%}  |  "
            f"peak_believers={results.get('peak_believers', '?')} @t={results.get('peak_timestep', '?')}  |  "
            f"actions={sim_stats.get('total_agent_actions', '?')}  |  "
            f"tokens={'~' + str(_estimate_tokens(int(agent_count), int(results.get('timesteps', max_timesteps)))) if (os.getenv('OPENROUTER_API_KEY') or os.getenv('OPENAI_API_KEY')) else 'n/a (mock)'}"
        )

        log_lines.append(f"\n✓ Report saved: {pdf_path}")
        log_lines.append(f"✓ Graph saved: {graph_path}")
        log_lines.append(f"✓ Heatmap saved: {heatmap_path}")

        yield (
            "\n".join(log_lines[-120:]),
            gr.update(value="Complete ✓"),
            gr.update(value=graph_path),
            gr.update(value=json_str),
            gr.update(value=findings_md),
            gr.update(value=stats_final),
            gr.update(value=heatmap_path),
        )

    except Exception as exc:
        import traceback
        yield (
            "\n".join(log_lines) + f"\n[POST-PROCESS ERROR] {exc}\n{traceback.format_exc()}",
            gr.update(value="Post-process Error"),
            gr.update(), gr.update(), gr.update(),
            gr.update(value=f"Error: {exc}"),
            gr.update(),
        )


def launch_comparison(
    selected_scenarios: List[str],
    agent_count: int,
    model_name: str,
    max_timesteps: int,
) -> Generator:
    """Generator for comparison mode — runs multiple scenarios side-by-side."""
    if not selected_scenarios or len(selected_scenarios) < 2:
        yield "Select at least 2 scenarios.", gr.update(), gr.update()
        return

    log_queue: Queue = Queue()
    log_lines: List[str] = []
    result_holder: List[Optional[Dict]] = [None]

    def worker():
        result_holder[0] = run_comparison(
            selected_scenarios, agent_count, model_name, max_timesteps, log_queue
        )
        log_queue.put("__DONE__")

    t = threading.Thread(target=worker, daemon=True)
    t.start()

    while True:
        try:
            msg = log_queue.get(timeout=0.5)
        except Empty:
            yield "\n".join(log_lines[-80:]), gr.update(), gr.update()
            continue
        if msg == "__DONE__":
            break
        log_lines.append(msg)
        yield "\n".join(log_lines[-80:]), gr.update(), gr.update()

    report = result_holder[0]
    if report is None:
        yield "\n".join(log_lines) + "\n[ERROR]", gr.update(), gr.update()
        return

    try:
        viz = NetworkVisualizer(outputs_dir=OUTPUTS_DIR)
        chart_path = viz.render_comparison_chart(
            comparison_table=report["comparison_table"],
            filename="comparison_chart.png",
        )
        summary = report.get("summary", "")
        yield "\n".join(log_lines[-80:]), gr.update(value=chart_path), gr.update(value=summary)
    except Exception as exc:
        yield "\n".join(log_lines) + f"\n[ERROR] {exc}", gr.update(), gr.update()


def launch_sensitivity(
    scenario_key: str,
    param: str,
    agent_count: int,
    max_timesteps: int,
) -> Generator:
    """Generator for what-if sensitivity analysis."""
    if not scenario_key or not param:
        yield "Select a scenario and parameter.", gr.update(), gr.update()
        return

    log_queue: Queue = Queue()
    log_lines: List[str] = []
    result_holder: List[Optional[Dict]] = [None]

    def worker():
        result_holder[0] = run_sensitivity(
            scenario_key, param, agent_count, max_timesteps, log_queue
        )
        log_queue.put("__DONE__")

    t = threading.Thread(target=worker, daemon=True)
    t.start()

    while True:
        try:
            msg = log_queue.get(timeout=0.5)
        except Empty:
            yield "\n".join(log_lines[-80:]), gr.update(), gr.update()
            continue
        if msg == "__DONE__":
            break
        log_lines.append(msg)
        yield "\n".join(log_lines[-80:]), gr.update(), gr.update()

    results = result_holder[0]
    if results is None:
        yield "\n".join(log_lines) + "\n[ERROR]", gr.update(), gr.update()
        return

    try:
        viz = NetworkVisualizer(outputs_dir=OUTPUTS_DIR)
        chart_path = viz.render_sensitivity_chart(
            sweep_results=results,
            filename=f"sensitivity_{param}.png",
        )
        summary = results.get("summary", "")
        yield "\n".join(log_lines[-80:]), gr.update(value=chart_path), gr.update(value=summary)
    except Exception as exc:
        yield "\n".join(log_lines) + f"\n[ERROR] {exc}", gr.update(), gr.update()


# ─────────────────────────────────────────────────────────────────────────────
#  Scenario cards markdown
# ─────────────────────────────────────────────────────────────────────────────

def _build_scenario_cards() -> str:
    """Build a markdown gallery of all available scenario cards."""
    lines = []
    for sc in SCENARIOS.values():
        icon = SCENARIO_ICONS.get(sc.key, "🔬")
        roles_str = "  •  ".join(
            f"{r.replace('_', ' ').title()} ({p:.0%})"
            for r, p in sc.agent_roles.items()
        )
        lines.append(
            f"### {icon} {sc.name}\n"
            f"**Network:** {sc.network_type.replace('_', ' ').title()}  "
            f"**Timesteps:** {sc.timesteps}  "
            f"**Spread prob:** {sc.spread_base_prob:.0%}  "
            f"**Debunk prob:** {sc.debunk_base_prob:.0%}\n\n"
            f"{sc.description}\n\n"
            f"**Roles:** {roles_str}\n\n---"
        )
    return "\n\n".join(lines)


# ─────────────────────────────────────────────────────────────────────────────
#  Gradio UI layout
# ─────────────────────────────────────────────────────────────────────────────

_api_key_present = bool(os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENAI_API_KEY"))

CSS = """
/* Button accents */
#run-btn {
    background: linear-gradient(135deg, #7c3aed, #2563eb) !important;
    font-size: 1.05em !important;
    font-weight: 600 !important;
}
#cmp-btn, #sa-btn {
    background: linear-gradient(135deg, #2563eb, #059669) !important;
    font-size: 1em !important;
}
/* Stats bar */
.stats-bar {
    background: rgba(124, 58, 237, 0.08);
    padding: 8px 14px;
    border-radius: 8px;
    border-left: 3px solid #7c3aed;
    font-size: 0.9em;
}
/* Scenario info card */
.scenario-info {
    background: rgba(37, 99, 235, 0.06);
    padding: 12px 16px;
    border-radius: 8px;
    border-left: 3px solid #2563eb;
}
/* Radio labels — give each option breathing room */
.scenario-radio label {
    padding: 6px 0 !important;
    line-height: 1.4 !important;
}
/* Mobile: stack columns */
@media (max-width: 768px) {
    .gr-row { flex-direction: column !important; }
}
"""

with gr.Blocks(
    title="OASIS Social Simulation Lab",
    css=CSS,
    theme=gr.themes.Soft(primary_hue="violet", neutral_hue="slate"),
) as demo:

    # ── Header ────────────────────────────────────────────────────────────
    gr.Markdown(
        """
# 🧪 OASIS Social Simulation Lab
### Research platform for social media dynamics — powered by CAMEL-AI OASIS

Configure a simulation scenario, set parameters, and click **Run Simulation** to
observe information spread, community formation, and polarisation dynamics.

> Built autonomously by **[NEO](https://heyneo.so)** — your autonomous AI Agent &nbsp;·&nbsp; [![Install NEO](https://img.shields.io/badge/VS%20Code-Install%20NEO-7B61FF?logo=visual-studio-code)](https://marketplace.visualstudio.com/items?itemName=NeoResearchInc.heyneo)
        """
    )

    # ── API status badge ──────────────────────────────────────────────────
    gr.Markdown(
        "**Mode:** 🟢 Real (API key detected)"
        if _api_key_present
        else "**Mode:** 🟡 Mock (no API key — set `OPENROUTER_API_KEY` for real agents)"
    )
    gr.Markdown("---")

    # ── Main tabs ─────────────────────────────────────────────────────────
    with gr.Tabs():

        # ── Tab 1: Run Simulation ─────────────────────────────────────────
        with gr.Tab("▶ Run Simulation"):

            # Scenario selector (Radio with descriptive labels)
            with gr.Accordion("🎬 Choose a Scenario", open=True):
                scenario_radio = gr.Radio(
                    label="Scenario",
                    choices=SCENARIO_RADIO_CHOICES,
                    value=SCENARIO_RADIO_CHOICES[0][1],
                    interactive=True,
                    elem_classes=["scenario-radio"],
                )
                scenario_info_md = gr.Markdown(
                    value=get_scenario_info(SCENARIO_RADIO_CHOICES[0][1]),
                    elem_classes=["scenario-info"],
                )

            gr.Markdown("---")

            with gr.Row():
                # Left: run controls
                with gr.Column():
                    with gr.Accordion("⚙️ Simulation Parameters", open=True):
                        agent_slider = gr.Slider(
                            minimum=5, maximum=MAX_AGENTS, value=50, step=5,
                            label="Agent Count",
                        )
                        timestep_slider = gr.Slider(
                            minimum=5, maximum=50, value=DEFAULT_TIMESTEPS, step=5,
                            label="Max Timesteps",
                        )
                        model_dd = gr.Dropdown(
                            label="LLM Model (real mode only)",
                            choices=MODEL_CHOICES,
                            value=DEFAULT_MODEL_CHOICE,
                            interactive=True,
                        )

                # Right: stats + launch
                with gr.Column():
                    stats_md = gr.Markdown(
                        value=update_stats_display(50, DEFAULT_TIMESTEPS, SCENARIO_RADIO_CHOICES[0][1]),
                        elem_classes=["stats-bar"],
                    )
                    run_btn = gr.Button("▶ Run Simulation", variant="primary", elem_id="run-btn")
                    status_box = gr.Textbox(
                        label="Status", value="Ready", interactive=False, max_lines=1,
                    )
                    live_stats_bar = gr.Markdown(
                        value="",
                        elem_classes=["stats-bar"],
                    )

            gr.Markdown("---")

            # Results sub-tabs
            with gr.Tabs():
                with gr.Tab("📡 Live Log"):
                    live_log = gr.Textbox(
                        label="Simulation Log", lines=28, interactive=False,
                        placeholder="Run a simulation to see live agent activity logs …",
                    )
                with gr.Tab("🌐 Network Graph"):
                    network_img = gr.Image(
                        label="Agent Network & Propagation Curve",
                        type="filepath", height=500,
                    )
                    gr.Markdown(
                        "_Nodes coloured by role. Size = influence. "
                        "Spreaders are larger; debunkers have a green border._"
                    )
                with gr.Tab("🔥 Action Heatmap"):
                    heatmap_img = gr.Image(
                        label="Agent Action Heatmap (agents × timesteps)",
                        type="filepath", height=400,
                    )
                    gr.Markdown(
                        "_Rows = agents, columns = timesteps. "
                        "Red = spread, Green = debunk, Blue/dark = idle._"
                    )
                with gr.Tab("📊 Key Findings"):
                    findings_md = gr.Markdown(value="_Run a simulation to see key findings._")
                with gr.Tab("🗂 Raw JSON"):
                    json_out = gr.Code(
                        label="simulation_results.json", language="json", value="{}",
                    )

            # ── Wiring ────────────────────────────────────────────────────
            scenario_radio.change(fn=get_scenario_info, inputs=[scenario_radio], outputs=[scenario_info_md])
            scenario_radio.change(
                fn=update_stats_display,
                inputs=[agent_slider, timestep_slider, scenario_radio],
                outputs=[stats_md],
            )
            agent_slider.change(
                fn=update_stats_display,
                inputs=[agent_slider, timestep_slider, scenario_radio],
                outputs=[stats_md],
            )
            timestep_slider.change(
                fn=update_stats_display,
                inputs=[agent_slider, timestep_slider, scenario_radio],
                outputs=[stats_md],
            )
            run_btn.click(
                fn=launch_simulation,
                inputs=[scenario_radio, agent_slider, model_dd, timestep_slider],
                outputs=[live_log, status_box, network_img, json_out,
                         findings_md, live_stats_bar, heatmap_img],
            )

        # ── Tab 2: Compare Scenarios ──────────────────────────────────────
        with gr.Tab("⚖️ Compare Scenarios"):
            gr.Markdown(
                "### Multi-Scenario Comparison\n"
                "Select 2–6 scenarios to run side-by-side with identical parameters "
                "and see a comparative bar chart."
            )
            with gr.Row():
                with gr.Column():
                    cmp_scenarios = gr.CheckboxGroup(
                        label="Scenarios to Compare",
                        choices=SCENARIO_RADIO_CHOICES,
                        value=[SCENARIO_RADIO_CHOICES[0][1], SCENARIO_RADIO_CHOICES[1][1]],
                    )
                with gr.Column():
                    cmp_agents = gr.Slider(
                        minimum=5, maximum=MAX_AGENTS, value=30, step=5,
                        label="Agents per Scenario",
                    )
                    cmp_timesteps = gr.Slider(
                        minimum=5, maximum=30, value=15, step=5,
                        label="Timesteps",
                    )
                    cmp_model = gr.Dropdown(
                        label="Model", choices=MODEL_CHOICES,
                        value=DEFAULT_MODEL_CHOICE, interactive=True,
                    )
                    cmp_btn = gr.Button("⚖️ Run Comparison", variant="primary", elem_id="cmp-btn")
                    cmp_status = gr.Textbox(label="Status", value="Ready", interactive=False, max_lines=1)

            with gr.Row():
                with gr.Column():
                    cmp_log = gr.Textbox(label="Comparison Log", lines=12, interactive=False)
                with gr.Column():
                    cmp_chart = gr.Image(label="Comparison Chart", type="filepath", height=380)
            cmp_summary = gr.Markdown(value="_Run a comparison to see results._")

            cmp_btn.click(
                fn=launch_comparison,
                inputs=[cmp_scenarios, cmp_agents, cmp_model, cmp_timesteps],
                outputs=[cmp_log, cmp_chart, cmp_summary],
            )

        # ── Tab 3: What-If Analysis ───────────────────────────────────────
        with gr.Tab("🔬 What-If Analysis"):
            gr.Markdown(
                "### Sensitivity / What-If Analysis\n"
                "Sweep a single parameter and observe how simulation metrics respond. "
                "Uses mock mode for speed — results are reproducible."
            )
            with gr.Row():
                with gr.Column():
                    sa_scenario = gr.Radio(
                        label="Scenario",
                        choices=SCENARIO_RADIO_CHOICES,
                        value=SCENARIO_RADIO_CHOICES[0][1],
                        interactive=True,
                        elem_classes=["scenario-radio"],
                    )
                    sa_param = gr.Radio(
                        label="Parameter to Sweep",
                        choices=[
                            ("Spread Base Probability — how likely agents re-share", "spread_base_prob"),
                            ("Debunk Base Probability — how likely agents correct", "debunk_base_prob"),
                            ("Seed Fraction — initial spreader density", "seed_fraction"),
                            ("Agent Count — network size", "agent_count"),
                        ],
                        value="spread_base_prob",
                        interactive=True,
                    )
                    sa_agents = gr.Slider(
                        minimum=5, maximum=100, value=30, step=5,
                        label="Base Agent Count",
                    )
                    sa_timesteps = gr.Slider(
                        minimum=5, maximum=30, value=12, step=5,
                        label="Timesteps",
                    )
                    sa_btn = gr.Button("🔬 Run Analysis", variant="primary", elem_id="sa-btn")

                with gr.Column():
                    sa_chart = gr.Image(label="Sensitivity Chart", type="filepath", height=380)
                    sa_summary = gr.Markdown(value="_Run analysis to see results._")

            sa_log = gr.Textbox(label="Analysis Log", lines=10, interactive=False)

            sa_btn.click(
                fn=launch_sensitivity,
                inputs=[sa_scenario, sa_param, sa_agents, sa_timesteps],
                outputs=[sa_log, sa_chart, sa_summary],
            )

        # ── Tab 4: Scenario Gallery ───────────────────────────────────────
        with gr.Tab("📋 Scenario Gallery"):
            gr.Markdown("### All Available Scenarios")
            gr.Markdown(_build_scenario_cards())

    # ── Footer ────────────────────────────────────────────────────────────
    gr.Markdown(
        """
---
<small>
OASIS Social Simulation Lab &nbsp;·&nbsp; 6 scenarios &nbsp;·&nbsp; Built on CAMEL-AI OASIS &nbsp;·&nbsp;
Outputs saved to <code>outputs/</code> &nbsp;·&nbsp;
<a href="https://github.com/camel-ai/oasis">OASIS GitHub</a> &nbsp;·&nbsp;
Built autonomously using <a href="https://heyneo.so">NEO</a> — your autonomous AI Agent
</small>
        """
    )


# ─────────────────────────────────────────────────────────────────────────────
#  Entry point
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("━" * 60)
    print("  OASIS Social Simulation Lab")
    print(f"  URL: http://{GRADIO_HOST}:{GRADIO_PORT}")
    print(f"  Scenarios: {len(SCENARIOS)}")
    print(f"  Mode: {'Real (API)' if _api_key_present else 'Mock (no API key)'}")
    print("━" * 60)
    demo.launch(
        server_name=GRADIO_HOST,
        server_port=GRADIO_PORT,
        show_error=True,
        quiet=False,
    )
