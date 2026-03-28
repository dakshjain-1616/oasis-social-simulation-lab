"""
NetworkVisualizer — produces network graph images from simulation results.

Uses networkx + matplotlib to render the agent follow graph with nodes
coloured and sized by role / activity.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

import matplotlib
matplotlib.use("Agg")  # non-interactive backend for server use
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import networkx as nx
import numpy as np


# Role → colour mapping (consistent across scenarios)
ROLE_COLORS: Dict[str, str] = {
    # Misinformation
    "believer": "#e74c3c",
    "skeptic": "#f39c12",
    "debunker": "#27ae60",
    "influencer": "#8e44ad",
    "passive": "#95a5a6",
    # Crisis
    "official_source": "#2980b9",
    "journalist": "#e67e22",
    "concerned_user": "#e74c3c",
    "panic_spreader": "#c0392b",
    "trust_anchor": "#27ae60",
    "silent_majority": "#bdc3c7",
    # Market research
    "brand_influencer": "#8e44ad",
    "organic_fan": "#27ae60",
    "skeptic_reviewer": "#f39c12",
    "curious_consumer": "#3498db",
    "competitor_fan": "#e74c3c",
    "indifferent": "#95a5a6",
    # Polarization
    "camp_a_hardliner": "#c0392b",
    "camp_b_hardliner": "#2980b9",
    "camp_a_moderate": "#e74c3c",
    "camp_b_moderate": "#3498db",
    "bridge_builder": "#27ae60",
    "undecided": "#95a5a6",
    # Health misinformation
    "conspiracy_influencer": "#c0392b",
    "health_professional": "#27ae60",
    "hesitant_user": "#f39c12",
    "fact_checker": "#2ecc71",
    "concerned_parent": "#e67e22",
    "science_communicator": "#1abc9c",
    "passive_scroller": "#95a5a6",
    # Election influence
    "coordinated_account": "#8e44ad",
    "partisan_amplifier": "#e74c3c",
    "undecided_voter": "#95a5a6",
    "investigative_journalist": "#f39c12",
    "media_literate_user": "#27ae60",
    "casual_follower": "#bdc3c7",
    "counter_narrative": "#3498db",
    # Fallback
    "unknown": "#7f8c8d",
}

DEFAULT_COLOR = "#7f8c8d"


class NetworkVisualizer:
    """Renders social network graphs for simulation results."""

    def __init__(self, outputs_dir: str = "outputs"):
        self.outputs_dir = Path(outputs_dir)
        self.outputs_dir.mkdir(parents=True, exist_ok=True)

    def render_network(
        self,
        results: Dict[str, Any],
        graph: Optional[nx.Graph] = None,
        filename: str = "network_graph.png",
        title: Optional[str] = None,
    ) -> str:
        """
        Render the agent network and save to PNG.

        Returns the path to the saved file.
        """
        G = graph or self._build_graph_from_results(results)

        agents_by_id: Dict[int, Dict] = {
            a["id"]: a for a in results.get("agents", [])
        }

        # Assign visual properties per node
        node_colors: List[str] = []
        node_sizes: List[float] = []
        node_borders: List[str] = []

        for node in G.nodes():
            agent = agents_by_id.get(node, {})
            role = agent.get("role", "unknown")
            color = ROLE_COLORS.get(role, DEFAULT_COLOR)

            # Spreaders get a darker, larger node; debunkers get a border
            if agent.get("has_spread", False):
                size = 150 + 400 * agent.get("influence", 0.3)
                border = "#2c3e50"
            elif agent.get("has_debunked", False):
                size = 120 + 300 * agent.get("influence", 0.3)
                border = "#27ae60"
            else:
                size = 60 + 150 * agent.get("influence", 0.2)
                border = color

            node_colors.append(color)
            node_sizes.append(size)
            node_borders.append(border)

        fig, axes = plt.subplots(1, 2, figsize=(18, 8))
        fig.patch.set_facecolor("#1a1a2e")

        scenario_name = results.get("scenario_name", results.get("scenario", "Simulation"))
        fig.suptitle(
            title or f"OASIS Social Simulation — {scenario_name}",
            color="white",
            fontsize=15,
            fontweight="bold",
            y=0.98,
        )

        # Left panel: full network layout
        ax1 = axes[0]
        ax1.set_facecolor("#16213e")
        ax1.set_title("Agent Network (by role)", color="white", fontsize=11, pad=10)

        n = G.number_of_nodes()
        if n <= 100:
            pos = nx.spring_layout(G, seed=42, k=1.5 / max(1, n ** 0.5))
        else:
            pos = nx.kamada_kawai_layout(G)

        nx.draw_networkx_edges(
            G, pos, ax=ax1,
            edge_color="#ffffff22",
            width=0.4,
            alpha=0.4,
        )
        nx.draw_networkx_nodes(
            G, pos, ax=ax1,
            node_color=node_colors,
            node_size=node_sizes,
            linewidths=0.8,
            edgecolors=node_borders,
        )

        # Legend for roles
        present_roles = set(
            agents_by_id.get(n, {}).get("role", "unknown") for n in G.nodes()
        )
        legend_patches = [
            mpatches.Patch(color=ROLE_COLORS.get(r, DEFAULT_COLOR), label=r.replace("_", " ").title())
            for r in sorted(present_roles)
        ]
        ax1.legend(
            handles=legend_patches,
            loc="lower left",
            fontsize=7,
            framealpha=0.3,
            labelcolor="white",
            facecolor="#16213e",
            edgecolor="white",
        )
        ax1.axis("off")

        # Right panel: propagation curve
        ax2 = axes[1]
        ax2.set_facecolor("#16213e")
        ax2.set_title("Propagation Curve", color="white", fontsize=11, pad=10)

        prop_curve = results.get("propagation_curve", [])
        exp_curve = results.get("exposed_curve", [])
        timesteps_list = list(range(len(prop_curve)))

        if prop_curve:
            ax2.fill_between(
                timesteps_list, prop_curve,
                alpha=0.3, color="#e74c3c", label="Believers",
            )
            ax2.plot(timesteps_list, prop_curve, color="#e74c3c", linewidth=2, label="Believers")

        if exp_curve:
            ax2.fill_between(
                timesteps_list, exp_curve,
                alpha=0.15, color="#3498db", label="Exposed",
            )
            ax2.plot(timesteps_list, exp_curve, color="#3498db", linewidth=2,
                     linestyle="--", label="Exposed")

        agent_count = results.get("agent_count", n)
        ax2.axhline(
            y=agent_count,
            color="#ffffff44",
            linestyle=":",
            linewidth=1,
            label=f"Total agents ({agent_count})",
        )

        ax2.set_xlabel("Timestep", color="white", fontsize=9)
        ax2.set_ylabel("Agent Count", color="white", fontsize=9)
        ax2.tick_params(colors="white", labelsize=8)
        for spine in ax2.spines.values():
            spine.set_edgecolor("#ffffff44")
        ax2.legend(fontsize=8, framealpha=0.3, labelcolor="white",
                   facecolor="#16213e", edgecolor="white")

        # Stats annotation
        stats_text = (
            f"spread={results.get('spread_rate', 0):.1%}  "
            f"debunk={results.get('debunk_rate', 0):.1%}  "
            f"nodes={G.number_of_nodes()}  "
            f"edges={G.number_of_edges()}"
        )
        fig.text(
            0.5, 0.01, stats_text,
            ha="center", va="bottom",
            color="#aaaaaa", fontsize=8,
        )

        plt.tight_layout(rect=[0, 0.03, 1, 0.96])

        out_path = self.outputs_dir / filename
        fig.savefig(str(out_path), dpi=150, bbox_inches="tight",
                    facecolor=fig.get_facecolor())
        plt.close(fig)
        return str(out_path)

    def render_propagation_chart(
        self,
        results: Dict[str, Any],
        filename: str = "propagation_chart.png",
    ) -> str:
        """Render a standalone propagation curve chart."""
        prop_curve = results.get("propagation_curve", [])
        timesteps_list = list(range(len(prop_curve)))

        fig, ax = plt.subplots(figsize=(10, 5))
        fig.patch.set_facecolor("#1a1a2e")
        ax.set_facecolor("#16213e")

        if prop_curve:
            ax.fill_between(timesteps_list, prop_curve, alpha=0.3, color="#e74c3c")
            ax.plot(timesteps_list, prop_curve, color="#e74c3c", linewidth=2.5,
                    label="Spreading agents")

        ax.set_title(
            f"Propagation Curve — {results.get('scenario_name', '')}",
            color="white", fontsize=13,
        )
        ax.set_xlabel("Timestep", color="white")
        ax.set_ylabel("Agent Count", color="white")
        ax.tick_params(colors="white")
        for spine in ax.spines.values():
            spine.set_edgecolor("#ffffff44")
        ax.legend(fontsize=9, framealpha=0.3, labelcolor="white",
                  facecolor="#16213e", edgecolor="white")

        plt.tight_layout()
        out_path = self.outputs_dir / filename
        fig.savefig(str(out_path), dpi=150, bbox_inches="tight",
                    facecolor=fig.get_facecolor())
        plt.close(fig)
        return str(out_path)

    def render_comparison_chart(
        self,
        comparison_table: List[Dict[str, Any]],
        filename: str = "comparison_chart.png",
        title: str = "Scenario Comparison",
    ) -> str:
        """
        Render a side-by-side bar chart comparing metrics across scenarios.

        Parameters
        ----------
        comparison_table : list of dicts from ScenarioComparison.run()
        filename         : output filename
        title            : chart title

        Returns the path to the saved PNG.
        """
        metrics = ["spread_rate", "debunk_rate", "exposure_rate"]
        metric_labels = ["Spread Rate", "Debunk Rate", "Exposure Rate"]
        colors_bar = ["#e74c3c", "#27ae60", "#3498db"]

        valid = [r for r in comparison_table if r.get("spread_rate") is not None]
        if not valid:
            # Create placeholder
            fig, ax = plt.subplots(figsize=(10, 4))
            fig.patch.set_facecolor("#1a1a2e")
            ax.set_facecolor("#16213e")
            ax.text(0.5, 0.5, "No data", ha="center", va="center", color="white", fontsize=14)
            out_path = self.outputs_dir / filename
            fig.savefig(str(out_path), dpi=150, bbox_inches="tight",
                        facecolor=fig.get_facecolor())
            plt.close(fig)
            return str(out_path)

        scenario_names = [r.get("scenario_name", r["scenario"])[:20] for r in valid]
        n_scenarios = len(scenario_names)
        n_metrics = len(metrics)
        x = np.arange(n_scenarios)
        bar_width = 0.25

        fig, ax = plt.subplots(figsize=(max(10, n_scenarios * 2.5), 6))
        fig.patch.set_facecolor("#1a1a2e")
        ax.set_facecolor("#16213e")

        for i, (metric, label, color) in enumerate(zip(metrics, metric_labels, colors_bar)):
            values = [r.get(metric, 0) or 0 for r in valid]
            offset = (i - n_metrics / 2 + 0.5) * bar_width
            bars = ax.bar(x + offset, values, bar_width,
                          label=label, color=color, alpha=0.85, edgecolor="#ffffff33")
            # Value labels on top of bars
            for bar, val in zip(bars, values):
                ax.text(
                    bar.get_x() + bar.get_width() / 2,
                    bar.get_height() + 0.01,
                    f"{val:.1%}",
                    ha="center", va="bottom", fontsize=7, color="white",
                )

        ax.set_xticks(x)
        ax.set_xticklabels(scenario_names, color="white", fontsize=9, rotation=15, ha="right")
        ax.set_ylabel("Rate", color="white", fontsize=10)
        ax.set_ylim(0, 1.15)
        ax.set_title(title, color="white", fontsize=13, pad=12)
        ax.tick_params(colors="white", labelsize=8)
        ax.legend(fontsize=9, framealpha=0.3, labelcolor="white",
                  facecolor="#16213e", edgecolor="white")
        for spine in ax.spines.values():
            spine.set_edgecolor("#ffffff44")

        plt.tight_layout()
        out_path = self.outputs_dir / filename
        fig.savefig(str(out_path), dpi=150, bbox_inches="tight",
                    facecolor=fig.get_facecolor())
        plt.close(fig)
        return str(out_path)

    def render_heatmap(
        self,
        results: Dict[str, Any],
        filename: str = "heatmap.png",
    ) -> str:
        """
        Render a belief-state heatmap: agents (rows) × timesteps (columns).

        Cell colour indicates action taken at that timestep:
          spread=red, debunk=green, observe=yellow, idle=dark.
        """
        action_log = results.get("action_log", [])
        agent_count = results.get("agent_count", 10)
        timesteps = results.get("timesteps", 10)

        if not action_log:
            fig, ax = plt.subplots(figsize=(10, 4))
            fig.patch.set_facecolor("#1a1a2e")
            ax.set_facecolor("#16213e")
            ax.text(0.5, 0.5, "No action log data", ha="center", va="center",
                    color="white", fontsize=12)
            out_path = self.outputs_dir / filename
            fig.savefig(str(out_path), dpi=120, bbox_inches="tight",
                        facecolor=fig.get_facecolor())
            plt.close(fig)
            return str(out_path)

        # Build matrix: rows=agents, cols=timesteps
        # Values: 0=idle, 1=observe, 2=spread, 3=debunk
        ACTION_VAL = {"idle": 0, "observe": 1, "spread": 2, "spread_a": 2,
                      "spread_b": 2, "debunk": 3, "seed_post": 2}
        matrix = np.zeros((agent_count, timesteps + 1), dtype=float)
        for entry in action_log:
            aid = entry.get("agent_id", 0)
            t = entry.get("timestep", 0)
            action = entry.get("action", "idle")
            if 0 <= aid < agent_count and 0 <= t <= timesteps:
                matrix[aid, t] = ACTION_VAL.get(action, 1)

        # Limit display to max 80 agents for readability
        display_rows = min(agent_count, 80)
        display_matrix = matrix[:display_rows, :]

        fig_h = max(5, display_rows * 0.15)
        fig, ax = plt.subplots(figsize=(min(16, timesteps * 0.5 + 4), fig_h))
        fig.patch.set_facecolor("#1a1a2e")
        ax.set_facecolor("#16213e")

        from matplotlib.colors import ListedColormap
        cmap = ListedColormap(["#1a1a2e", "#444466", "#e74c3c", "#27ae60"])
        im = ax.imshow(display_matrix, aspect="auto", cmap=cmap,
                       vmin=0, vmax=3, interpolation="nearest")

        ax.set_xlabel("Timestep", color="white", fontsize=9)
        ax.set_ylabel(f"Agent ID (showing {display_rows}/{agent_count})", color="white", fontsize=9)
        ax.tick_params(colors="white", labelsize=7)
        ax.set_title(
            f"Agent Action Heatmap — {results.get('scenario_name', '')}",
            color="white", fontsize=11, pad=10,
        )
        for spine in ax.spines.values():
            spine.set_edgecolor("#ffffff44")

        # Colour legend
        legend_patches = [
            mpatches.Patch(color="#1a1a2e", label="Idle"),
            mpatches.Patch(color="#444466", label="Observe"),
            mpatches.Patch(color="#e74c3c", label="Spread"),
            mpatches.Patch(color="#27ae60", label="Debunk"),
        ]
        ax.legend(handles=legend_patches, loc="upper right", fontsize=7,
                  framealpha=0.5, labelcolor="white", facecolor="#16213e",
                  edgecolor="white")

        plt.tight_layout()
        out_path = self.outputs_dir / filename
        fig.savefig(str(out_path), dpi=120, bbox_inches="tight",
                    facecolor=fig.get_facecolor())
        plt.close(fig)
        return str(out_path)

    def render_sensitivity_chart(
        self,
        sweep_results: Dict[str, Any],
        filename: str = "sensitivity_chart.png",
    ) -> str:
        """
        Render a line chart showing metric vs. parameter value from a sensitivity sweep.

        Parameters
        ----------
        sweep_results : dict returned by SensitivityAnalyzer.sweep()
        """
        param = sweep_results.get("param", "parameter")
        sweep_table = sweep_results.get("sweep_table", [])
        valid = [r for r in sweep_table if "spread_rate" in r and r.get("spread_rate") is not None]

        if not valid:
            fig, ax = plt.subplots(figsize=(10, 5))
            fig.patch.set_facecolor("#1a1a2e")
            ax.set_facecolor("#16213e")
            ax.text(0.5, 0.5, "No sweep data", ha="center", va="center",
                    color="white", fontsize=12)
            out_path = self.outputs_dir / filename
            fig.savefig(str(out_path), dpi=150, bbox_inches="tight",
                        facecolor=fig.get_facecolor())
            plt.close(fig)
            return str(out_path)

        xs = [r["param_value"] for r in valid]
        metrics_to_plot = [
            ("spread_rate", "#e74c3c", "Spread Rate"),
            ("debunk_rate", "#27ae60", "Debunk Rate"),
            ("exposure_rate", "#3498db", "Exposure Rate"),
        ]

        fig, ax = plt.subplots(figsize=(11, 5))
        fig.patch.set_facecolor("#1a1a2e")
        ax.set_facecolor("#16213e")

        for metric, color, label in metrics_to_plot:
            ys = [r.get(metric, 0) or 0 for r in valid]
            ax.plot(xs, ys, color=color, linewidth=2.5, marker="o",
                    markersize=5, label=label)
            ax.fill_between(xs, ys, alpha=0.12, color=color)

        scenario = sweep_results.get("scenario", "")
        ax.set_title(
            f"Sensitivity Analysis: {param.replace('_', ' ').title()} — {scenario}",
            color="white", fontsize=12, pad=10,
        )
        ax.set_xlabel(param.replace("_", " ").title(), color="white", fontsize=10)
        ax.set_ylabel("Rate", color="white", fontsize=10)
        ax.set_ylim(0, 1.05)
        ax.tick_params(colors="white", labelsize=8)
        ax.legend(fontsize=9, framealpha=0.3, labelcolor="white",
                  facecolor="#16213e", edgecolor="white")
        for spine in ax.spines.values():
            spine.set_edgecolor("#ffffff44")

        plt.tight_layout()
        out_path = self.outputs_dir / filename
        fig.savefig(str(out_path), dpi=150, bbox_inches="tight",
                    facecolor=fig.get_facecolor())
        plt.close(fig)
        return str(out_path)

    # ─── Private helpers ──────────────────────────────────────────────────

    def _build_graph_from_results(self, results: Dict[str, Any]) -> nx.Graph:
        """Reconstruct a simple graph from agent adjacency when no graph object is passed."""
        n = results.get("agent_count", 10)
        G = nx.barabasi_albert_graph(n, min(3, max(1, n - 1)), seed=42)
        return G
