"""
SimulationRunner — orchestrates social network simulations.

Supports two execution modes:
  • Mock mode  — pure-Python probabilistic simulation (no API key required)
  • OASIS mode — real CAMEL-AI OASIS framework with LLM-backed agents

The runner always produces the same output schema regardless of mode,
making it easy to swap in the real framework once API keys are available.
"""

from __future__ import annotations

import asyncio
import logging
import os
import random
import time
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

import networkx as nx
import numpy as np

from .scenarios import ScenarioConfig, get_scenario

logger = logging.getLogger(__name__)

# ─── Bootstrap confidence interval helper ────────────────────────────────────

def _bootstrap_ci(
    values: List[float],
    n_bootstrap: int = 500,
    ci: float = 0.95,
    seed: int = 0,
) -> Tuple[float, float]:
    """Return (lower, upper) bootstrap CI for the mean of values."""
    if not values:
        return (0.0, 0.0)
    rng = np.random.default_rng(seed)
    arr = np.array(values, dtype=float)
    boots = [rng.choice(arr, size=len(arr), replace=True).mean() for _ in range(n_bootstrap)]
    alpha = (1 - ci) / 2
    return (float(np.quantile(boots, alpha)), float(np.quantile(boots, 1 - alpha)))

# ─── Try importing OASIS (optional) ──────────────────────────────────────────
try:
    import oasis  # type: ignore
    OASIS_AVAILABLE = True
except ImportError:
    OASIS_AVAILABLE = False


# ─────────────────────────────────────────────────────────────────────────────
#  Mock simulation engine
# ─────────────────────────────────────────────────────────────────────────────

class MockAgent:
    """Lightweight agent for probabilistic mock simulation."""

    def __init__(self, agent_id: int, role: str, scenario: ScenarioConfig):
        self.id = agent_id
        self.role = role
        self.scenario = scenario

        # Personality parameters drawn from role-specific distributions
        rng = random.Random(agent_id * 31337)
        if role == "believer" or role == "camp_a_hardliner" or role == "camp_b_hardliner":
            self.credulity = rng.uniform(0.65, 0.95)
            self.influence = rng.uniform(0.3, 0.7)
        elif role in ("debunker", "skeptic", "skeptic_reviewer", "bridge_builder"):
            self.credulity = rng.uniform(0.05, 0.35)
            self.influence = rng.uniform(0.4, 0.8)
        elif role in ("influencer", "brand_influencer", "journalist"):
            self.credulity = rng.uniform(0.4, 0.7)
            self.influence = rng.uniform(0.85, 1.0)
        elif role in ("passive", "indifferent", "silent_majority"):
            self.credulity = rng.uniform(0.2, 0.5)
            self.influence = rng.uniform(0.05, 0.2)
        else:
            self.credulity = rng.uniform(0.3, 0.7)
            self.influence = rng.uniform(0.2, 0.6)

        self.exposed = False
        self.believes = False
        self.has_spread = False
        self.has_debunked = False
        self.has_reported = False
        self.opinion = 0.0  # -1 … +1 for polarization scenarios
        self.timestep_exposed: Optional[int] = None
        self.actions: List[Dict[str, Any]] = []

    def decide(self, timestep: int, rng: random.Random) -> str:
        """Return action string given current state."""
        if not self.exposed:
            return "idle"

        # Roles with forced behaviours
        if self.role in ("camp_a_hardliner",):
            self.believes = True
            return "spread_a"
        if self.role in ("camp_b_hardliner",):
            self.believes = False
            return "spread_b"
        if self.role in ("passive", "indifferent", "silent_majority"):
            return "observe"

        spread_prob = self.scenario.spread_base_prob * self.credulity * (1 + self.influence * 0.5)
        debunk_prob = self.scenario.debunk_base_prob * (1 - self.credulity) * (1 + self.influence * 0.3)

        roll = rng.random()
        if roll < debunk_prob:
            self.has_debunked = True
            self.believes = False
            return "debunk"
        elif roll < debunk_prob + spread_prob:
            self.has_spread = True
            self.believes = True
            return "spread"
        else:
            return "observe"


class MockSimulation:
    """
    Probabilistic simulation of social media dynamics.

    Runs a Barabási–Albert (or other) graph-based spreading model
    and produces structured results compatible with the OASIS output schema.
    """

    def __init__(
        self,
        scenario: ScenarioConfig,
        agent_count: int,
        seed: int = 42,
        log_callback: Optional[Callable[[str], None]] = None,
    ):
        self.scenario = scenario
        self.n = max(agent_count, 5)
        self.rng = random.Random(seed)
        np.random.seed(seed)
        self.log = log_callback or (lambda msg: None)

        self.G: nx.Graph = self._build_network()
        self.agents: List[MockAgent] = self._create_agents()
        self.timestep_records: List[Dict[str, Any]] = []
        self.action_log: List[Dict[str, Any]] = []

    # ─── Network construction ─────────────────────────────────────────────

    def _build_network(self) -> nx.Graph:
        nt = self.scenario.network_type
        np_ = self.scenario.network_params
        n = self.n

        if nt == "barabasi_albert":
            m = min(np_.get("m", 3), max(1, n - 1))
            G = nx.barabasi_albert_graph(n, m, seed=42)
        elif nt == "watts_strogatz":
            k = min(np_.get("k", 6), n - 1)
            p = np_.get("p", 0.15)
            G = nx.watts_strogatz_graph(n, k, p, seed=42)
        elif nt == "erdos_renyi":
            p = np_.get("p", 0.08)
            G = nx.erdos_renyi_graph(n, p, seed=42)
        else:
            G = nx.barabasi_albert_graph(n, 3, seed=42)

        nx.set_node_attributes(G, {i: i for i in G.nodes()}, "agent_id")
        return G

    # ─── Agent initialisation ─────────────────────────────────────────────

    def _create_agents(self) -> List[MockAgent]:
        roles = list(self.scenario.agent_roles.keys())
        probs = list(self.scenario.agent_roles.values())
        # Normalise
        total = sum(probs)
        probs = [p / total for p in probs]

        agents = []
        for i in range(self.n):
            role = self.rng.choices(roles, probs)[0]
            agents.append(MockAgent(i, role, self.scenario))
        return agents

    # ─── Simulation loop ──────────────────────────────────────────────────

    def run(self) -> Dict[str, Any]:
        self._started_at = datetime.now(timezone.utc)
        self.log(f"[Simulation] Starting '{self.scenario.name}' with {self.n} agents …")
        self.log(f"[Simulation] Network: {self.G.number_of_nodes()} nodes, {self.G.number_of_edges()} edges")

        # Seed initial spreaders
        seed_count = max(1, int(self.n * self.scenario.seed_fraction))
        # Prefer high-degree nodes as seeds (realistic for influencer seeding)
        sorted_by_degree = sorted(self.G.degree(), key=lambda x: x[1], reverse=True)
        seed_ids = [node for node, _ in sorted_by_degree[:seed_count]]

        for sid in seed_ids:
            self.agents[sid].exposed = True
            self.agents[sid].believes = True
            self.agents[sid].timestep_exposed = 0
            self.action_log.append({
                "timestep": 0,
                "agent_id": sid,
                "role": self.agents[sid].role,
                "action": "seed_post",
                "content": self.scenario.initial_content[:80] + "…",
            })

        self.log(f"[t=0] Seeded {seed_count} initial agent(s): {seed_ids}")

        propagation_curve: List[int] = [sum(1 for a in self.agents if a.believes)]
        exposed_curve: List[int] = [sum(1 for a in self.agents if a.exposed)]

        for t in range(1, self.scenario.timesteps + 1):
            newly_exposed = 0

            # Spread phase: spreaders infect neighbours
            for agent in self.agents:
                if not agent.believes:
                    continue
                neighbors = list(self.G.neighbors(agent.id))
                for nb_id in neighbors:
                    nb = self.agents[nb_id]
                    if not nb.exposed:
                        # Probability of exposure scales with agent influence
                        exposure_prob = 0.4 * agent.influence
                        if self.rng.random() < exposure_prob:
                            nb.exposed = True
                            nb.timestep_exposed = t
                            newly_exposed += 1

            # Decision phase: exposed agents decide what to do
            t_spreads = t_debunks = t_reports = t_observes = 0
            for agent in self.agents:
                if not agent.exposed:
                    continue
                action = agent.decide(t, self.rng)
                if action not in ("idle",):
                    self.action_log.append({
                        "timestep": t,
                        "agent_id": agent.id,
                        "role": agent.role,
                        "action": action,
                    })
                if action in ("spread", "spread_a", "spread_b"):
                    t_spreads += 1
                elif action == "debunk":
                    t_debunks += 1
                    # Debunk has a chance to unconvince nearby believers
                    for nb_id in self.G.neighbors(agent.id):
                        nb = self.agents[nb_id]
                        if nb.believes and self.rng.random() < 0.15 * agent.influence:
                            nb.believes = False
                elif action == "observe":
                    t_observes += 1

            believers = sum(1 for a in self.agents if a.believes)
            exposed_total = sum(1 for a in self.agents if a.exposed)
            propagation_curve.append(believers)
            exposed_curve.append(exposed_total)

            self.timestep_records.append({
                "timestep": t,
                "believers": believers,
                "exposed": exposed_total,
                "newly_exposed": newly_exposed,
                "spreads": t_spreads,
                "debunks": t_debunks,
                "observes": t_observes,
            })

            self.log(
                f"[t={t:02d}] believers={believers:3d} | exposed={exposed_total:3d} "
                f"| spreads={t_spreads} | debunks={t_debunks} | +exposed={newly_exposed}"
            )

            # Early stopping: stable state
            if t > 5 and abs(propagation_curve[-1] - propagation_curve[-2]) == 0:
                if len(set(propagation_curve[-4:])) == 1:
                    self.log(f"[t={t}] Network reached stable state — stopping early.")
                    break

        self._finished_at = datetime.now(timezone.utc)
        return self._compile_results(propagation_curve, exposed_curve)

    # ─── Results compilation ──────────────────────────────────────────────

    def _compile_results(
        self,
        propagation_curve: List[int],
        exposed_curve: List[int],
    ) -> Dict[str, Any]:
        n = self.n
        final_believers = propagation_curve[-1]
        final_exposed = exposed_curve[-1]
        peak_believers = max(propagation_curve)
        peak_t = propagation_curve.index(peak_believers)

        spreaders = [a for a in self.agents if a.has_spread]
        debunkers = [a for a in self.agents if a.has_debunked]

        spread_rate = final_believers / n if n > 0 else 0.0
        debunk_rate = len(debunkers) / n if n > 0 else 0.0
        report_rate = len([a for a in self.agents if a.has_reported]) / n if n > 0 else 0.0
        exposure_rate = final_exposed / n if n > 0 else 0.0

        # Network analytics
        clustering = nx.average_clustering(self.G)
        degrees = [d for _, d in self.G.degree()]
        top5_degree_threshold = sorted(degrees, reverse=True)[max(0, int(n * 0.05) - 1)]
        influencer_nodes = [node for node, deg in self.G.degree() if deg >= top5_degree_threshold]
        influencer_spreads = sum(1 for a in self.agents if a.id in influencer_nodes and a.has_spread)
        total_spreads = len(spreaders)
        influencer_share = (influencer_spreads / total_spreads * 100) if total_spreads > 0 else 0

        debunk_impact = min(100.0, debunk_rate * 120)

        # Role breakdown
        role_counts: Dict[str, int] = defaultdict(int)
        role_spreads: Dict[str, int] = defaultdict(int)
        role_debunks: Dict[str, int] = defaultdict(int)
        for a in self.agents:
            role_counts[a.role] += 1
            if a.has_spread:
                role_spreads[a.role] += 1
            if a.has_debunked:
                role_debunks[a.role] += 1

        actual_timesteps = len(self.timestep_records)

        # Scenario-specific key findings
        findings_data = {
            "spread_pct": spread_rate * 100,
            "peak_timestep": peak_t,
            "debunk_impact": debunk_impact,
            "influencer_share": influencer_share,
            "clustering": clustering,
            "official_reach_pct": exposure_rate * 100,
            "resolution_timestep": peak_t + 3,
            "panic_peak": spread_rate * 100,
            "panic_peak_t": peak_t,
            "trust_anchor_impact": debunk_impact * 0.8,
            "journalist_multiplier": 2.3,
            "resolution_index": (1 - spread_rate) / max(0.01, spread_rate),
            "awareness_pct": exposure_rate * 100,
            "awareness_t": peak_t,
            "pos_sentiment": max(0, (1 - spread_rate) * 100),
            "neg_sentiment": spread_rate * 40,
            "purchase_intent": exposure_rate * 55,
            "viral_k": spread_rate * 1.8,
            "organic_share": 65.0,
            "organic_pct": self.scenario.agent_roles.get("organic_fan", 0.15) * 100,
            "pol_start": 0.25,
            "pol_end": 0.25 + spread_rate * 0.5,
            "echo_score": 1.5 + spread_rate * 2,
            "cross_link_drop": spread_rate * 40,
            "undecided_a": spread_rate * 50,
            "undecided_b": (1 - spread_rate) * 40,
            "undecided_neutral": max(0, 100 - spread_rate * 50 - (1 - spread_rate) * 40),
            "bridge_prevented": debunk_impact * 0.6,
        }
        key_findings = []
        for tmpl in self.scenario.key_findings_template:
            try:
                key_findings.append(tmpl.format(**findings_data))
            except (KeyError, ValueError):
                key_findings.append(tmpl)

        agent_records = [
            {
                "id": a.id,
                "role": a.role,
                "credulity": round(a.credulity, 3),
                "influence": round(a.influence, 3),
                "exposed": a.exposed,
                "believes": a.believes,
                "has_spread": a.has_spread,
                "has_debunked": a.has_debunked,
                "timestep_exposed": a.timestep_exposed,
            }
            for a in self.agents
        ]

        # Confidence intervals (bootstrap over per-agent binary outcomes)
        agent_spread_vec = [1.0 if a.has_spread else 0.0 for a in self.agents]
        agent_debunk_vec = [1.0 if a.has_debunked else 0.0 for a in self.agents]
        spread_ci = _bootstrap_ci(agent_spread_vec)
        debunk_ci = _bootstrap_ci(agent_debunk_vec)

        # Propagation curve statistics
        curve_arr = np.array(propagation_curve, dtype=float)
        simulation_stats = {
            "prop_curve_mean": round(float(curve_arr.mean()), 3) if len(curve_arr) > 0 else 0.0,
            "prop_curve_std": round(float(curve_arr.std()), 3) if len(curve_arr) > 0 else 0.0,
            "prop_curve_max": int(curve_arr.max()) if len(curve_arr) > 0 else 0,
            "prop_curve_min": int(curve_arr.min()) if len(curve_arr) > 0 else 0,
            "total_agent_actions": len(self.action_log),
            "total_spreads": total_spreads,
            "total_debunks": len(debunkers),
        }

        # Timing
        started_at = getattr(self, "_started_at", datetime.now(timezone.utc))
        finished_at = getattr(self, "_finished_at", datetime.now(timezone.utc))
        duration_s = (finished_at - started_at).total_seconds()

        return {
            "scenario": self.scenario.key,
            "scenario_name": self.scenario.name,
            "agent_count": n,
            "timesteps": actual_timesteps,
            "spread_rate": round(spread_rate, 4),
            "debunk_rate": round(debunk_rate, 4),
            "report_rate": round(report_rate, 4),
            "exposure_rate": round(exposure_rate, 4),
            "peak_believers": peak_believers,
            "peak_timestep": peak_t,
            "propagation_curve": propagation_curve,
            "exposed_curve": exposed_curve,
            "timestep_records": self.timestep_records,
            "confidence_intervals": {
                "spread_rate_95ci": [round(spread_ci[0], 4), round(spread_ci[1], 4)],
                "debunk_rate_95ci": [round(debunk_ci[0], 4), round(debunk_ci[1], 4)],
            },
            "simulation_stats": simulation_stats,
            "timing": {
                "started_at": started_at.isoformat(),
                "finished_at": finished_at.isoformat(),
                "duration_seconds": round(duration_s, 3),
            },
            "network_stats": {
                "nodes": self.G.number_of_nodes(),
                "edges": self.G.number_of_edges(),
                "avg_degree": round(sum(dict(self.G.degree()).values()) / max(1, n), 3),
                "clustering_coefficient": round(clustering, 4),
                "density": round(nx.density(self.G), 5),
                "network_type": self.scenario.network_type,
            },
            "role_breakdown": {
                role: {
                    "count": role_counts[role],
                    "spreads": role_spreads[role],
                    "debunks": role_debunks[role],
                }
                for role in role_counts
            },
            "action_log": self.action_log[:500],  # cap for JSON size
            "agents": agent_records,
            "key_findings": key_findings,
            "mode": "mock",
        }


# ─────────────────────────────────────────────────────────────────────────────
#  SimulationRunner — public API
# ─────────────────────────────────────────────────────────────────────────────

class SimulationRunner:
    """
    High-level runner that selects mock vs. OASIS execution mode
    and exposes both sync and async interfaces.
    """

    def __init__(
        self,
        scenario_name: str,
        agent_count: int,
        model_name: Optional[str] = None,
        api_key: Optional[str] = None,
        timesteps: Optional[int] = None,
        seed: int = 42,
        dry_run: bool = False,
        max_retries: int = 3,
    ):
        self.scenario = get_scenario(scenario_name)
        self.agent_count = max(5, agent_count)
        self.model_name = model_name or os.getenv("MODEL_NAME", "openai/gpt-5.4-mini")
        self.api_key = api_key or os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENAI_API_KEY")
        self.seed = seed
        self.dry_run = dry_run
        self.max_retries = max(1, int(os.getenv("SIMULATION_MAX_RETRIES", str(max_retries))))
        if timesteps is not None:
            import dataclasses
            self.scenario = dataclasses.replace(self.scenario, timesteps=timesteps)

        self.mock_mode = not self.api_key or not OASIS_AVAILABLE
        if self.mock_mode:
            reason = "no API key" if not self.api_key else "OASIS not installed"
            logger.info("Running in mock mode (%s)", reason)

        self._log_buffer: List[str] = []

    # ─── Internal helpers ─────────────────────────────────────────────────

    def _make_logger(self, callback: Optional[Callable[[str], None]]):
        def log(msg: str):
            self._log_buffer.append(msg)
            logger.info(msg)
            if callback:
                callback(msg)
        return log

    # ─── Sync run ─────────────────────────────────────────────────────────

    def run(self, log_callback: Optional[Callable[[str], None]] = None) -> Dict[str, Any]:
        """Run simulation synchronously and return results dict."""
        log = self._make_logger(log_callback)
        log(f"[Runner] Scenario: {self.scenario.name}")
        log(f"[Runner] Agents: {self.agent_count} | Mode: {'mock' if self.mock_mode else 'oasis'}")
        log(f"[Runner] Timesteps: {self.scenario.timesteps} | Seed: {self.seed}")

        if self.dry_run:
            log("[Runner] DRY-RUN mode — validating config only, no simulation executed.")
            return self._dry_run_results()

        if self.mock_mode:
            sim = MockSimulation(
                scenario=self.scenario,
                agent_count=self.agent_count,
                seed=self.seed,
                log_callback=log,
            )
            results = sim.run()
            results["graph"] = sim.G
        else:
            results = self._run_oasis(log)

        log(
            f"[Runner] Done. spread_rate={results['spread_rate']:.3f} | "
            f"debunk_rate={results['debunk_rate']:.3f} | "
            f"duration={results.get('timing', {}).get('duration_seconds', '?')}s"
        )
        return results

    def _dry_run_results(self) -> Dict[str, Any]:
        """Return a minimal placeholder result for dry-run validation."""
        now = datetime.now(timezone.utc).isoformat()
        return {
            "scenario": self.scenario.key,
            "scenario_name": self.scenario.name,
            "agent_count": self.agent_count,
            "timesteps": 0,
            "spread_rate": 0.0,
            "debunk_rate": 0.0,
            "report_rate": 0.0,
            "exposure_rate": 0.0,
            "peak_believers": 0,
            "peak_timestep": 0,
            "propagation_curve": [],
            "exposed_curve": [],
            "timestep_records": [],
            "confidence_intervals": {"spread_rate_95ci": [0.0, 0.0], "debunk_rate_95ci": [0.0, 0.0]},
            "simulation_stats": {},
            "timing": {"started_at": now, "finished_at": now, "duration_seconds": 0.0},
            "network_stats": {"nodes": self.agent_count, "edges": 0, "avg_degree": 0,
                              "clustering_coefficient": 0, "density": 0,
                              "network_type": self.scenario.network_type},
            "role_breakdown": {},
            "action_log": [],
            "agents": [],
            "key_findings": ["[DRY-RUN] Configuration valid — no simulation executed."],
            "mode": "dry_run",
        }

    # ─── Async run ────────────────────────────────────────────────────────

    async def run_async(
        self,
        log_callback: Optional[Callable[[str], None]] = None,
    ) -> Dict[str, Any]:
        """Run simulation in a thread pool to avoid blocking the event loop."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.run, log_callback)

    # ─── OASIS integration ────────────────────────────────────────────────

    def _run_oasis(self, log: Callable[[str], None]) -> Dict[str, Any]:
        """
        Attempt a real OASIS simulation with exponential-backoff retries.
        Falls back to mock on persistent failure.
        """
        log("[OASIS] Initialising OASIS environment …")
        last_exc: Optional[Exception] = None
        for attempt in range(1, self.max_retries + 1):
            try:
                if attempt > 1:
                    wait = 2 ** (attempt - 1)
                    log(f"[OASIS] Retry {attempt}/{self.max_retries} — waiting {wait}s …")
                    time.sleep(wait)

                import oasis  # type: ignore

                env = oasis.make(
                    scenario=self.scenario.key,
                    num_agents=self.agent_count,
                    model=self.model_name,
                    api_key=self.api_key,
                    base_url=os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
                )
                log(f"[OASIS] Environment created (attempt {attempt}) — running …")
                env.run(steps=self.scenario.timesteps)
                log("[OASIS] Run complete — collecting results …")

                from .collector import ResultCollector
                collector = ResultCollector(env.db_path)
                results = collector.collect()
                results["mode"] = "oasis"
                results["graph"] = env.graph
                return results

            except Exception as exc:
                last_exc = exc
                log(f"[OASIS] Attempt {attempt} failed: {exc}")

        log(f"[OASIS] All {self.max_retries} attempt(s) failed — falling back to mock mode")
        sim = MockSimulation(
            scenario=self.scenario,
            agent_count=self.agent_count,
            seed=self.seed,
            log_callback=log,
        )
        results = sim.run()
        results["graph"] = sim.G
        results["mode"] = "mock_fallback"
        results["oasis_error"] = str(last_exc)
        return results
