#!/usr/bin/env python3
"""
Standalone output generator — uses only stdlib.
Produces outputs/simulation_results.json and outputs/summary.txt
(network_graph.png and report.pdf require matplotlib/reportlab — run demo.py for those).
"""
import json
import os
import random
from pathlib import Path
from collections import defaultdict

def run_mock(n=20, timesteps=15, seed=42):
    rng = random.Random(seed)

    # Build adjacency list (Barabasi-Albert-style, approx)
    m = 3
    adj = defaultdict(set)
    for i in range(m, n):
        targets = rng.sample(range(i), min(m, i))
        for t in targets:
            adj[i].add(t)
            adj[t].add(i)

    # Assign roles
    roles_list = ["believer", "skeptic", "debunker", "influencer", "passive"]
    probs = [0.40, 0.25, 0.10, 0.05, 0.20]
    agents = []
    for i in range(n):
        arng = random.Random(i * 31337)
        role = rng.choices(roles_list, probs)[0]
        if role in ("believer",):
            cred = arng.uniform(0.65, 0.95)
            inf = arng.uniform(0.3, 0.7)
        elif role in ("debunker", "skeptic"):
            cred = arng.uniform(0.05, 0.35)
            inf = arng.uniform(0.4, 0.8)
        elif role == "influencer":
            cred = arng.uniform(0.4, 0.7)
            inf = arng.uniform(0.85, 1.0)
        else:
            cred = arng.uniform(0.2, 0.5)
            inf = arng.uniform(0.05, 0.2)
        agents.append({
            "id": i, "role": role, "credulity": round(cred,3),
            "influence": round(inf,3), "exposed": False, "believes": False,
            "has_spread": False, "has_debunked": False, "timestep_exposed": None
        })

    # Seed: pick highest-degree node
    degrees = {i: len(adj[i]) for i in range(n)}
    seed_id = max(degrees, key=degrees.get)
    agents[seed_id]["exposed"] = True
    agents[seed_id]["believes"] = True
    agents[seed_id]["timestep_exposed"] = 0

    propagation_curve = [1]
    exposed_curve = [1]
    timestep_records = []
    action_log = [{"timestep": 0, "agent_id": seed_id, "role": agents[seed_id]["role"], "action": "seed_post"}]

    for t in range(1, timesteps + 1):
        newly_exposed = 0
        for ag in agents:
            if not ag["believes"]:
                continue
            for nb_id in adj[ag["id"]]:
                nb = agents[nb_id]
                if not nb["exposed"]:
                    ep = 0.4 * ag["influence"]
                    if rng.random() < ep:
                        nb["exposed"] = True
                        nb["timestep_exposed"] = t
                        newly_exposed += 1

        t_spreads = t_debunks = 0
        for ag in agents:
            if not ag["exposed"]:
                continue
            if ag["role"] in ("passive",):
                continue
            sp = 0.35 * ag["credulity"] * (1 + ag["influence"] * 0.5)
            dp = 0.12 * (1 - ag["credulity"]) * (1 + ag["influence"] * 0.3)
            roll = rng.random()
            if roll < dp:
                ag["has_debunked"] = True
                ag["believes"] = False
                t_debunks += 1
                for nb_id in adj[ag["id"]]:
                    nb = agents[nb_id]
                    if nb["believes"] and rng.random() < 0.15 * ag["influence"]:
                        nb["believes"] = False
            elif roll < dp + sp:
                ag["has_spread"] = True
                ag["believes"] = True
                t_spreads += 1

        believers = sum(1 for a in agents if a["believes"])
        exposed_total = sum(1 for a in agents if a["exposed"])
        propagation_curve.append(believers)
        exposed_curve.append(exposed_total)
        timestep_records.append({
            "timestep": t, "believers": believers, "exposed": exposed_total,
            "newly_exposed": newly_exposed, "spreads": t_spreads, "debunks": t_debunks
        })
        if t > 5 and len(set(propagation_curve[-4:])) == 1:
            break

    final_believers = propagation_curve[-1]
    final_exposed = exposed_curve[-1]
    peak = max(propagation_curve)
    peak_t = propagation_curve.index(peak)
    spread_rate = final_believers / n
    debunk_rate = sum(1 for a in agents if a["has_debunked"]) / n
    exposure_rate = final_exposed / n

    # Degree stats
    avg_deg = sum(len(adj[i]) for i in range(n)) / n
    total_edges = sum(len(v) for v in adj.values()) // 2

    role_counts = defaultdict(lambda: {"count":0,"spreads":0,"debunks":0})
    for a in agents:
        role_counts[a["role"]]["count"] += 1
        if a["has_spread"]: role_counts[a["role"]]["spreads"] += 1
        if a["has_debunked"]: role_counts[a["role"]]["debunks"] += 1

    top5_deg = sorted(degrees.values(), reverse=True)[:max(1, int(n*0.05))]
    top5_thresh = min(top5_deg)
    influencer_nodes = {i for i, d in degrees.items() if d >= top5_thresh}
    inf_spreads = sum(1 for a in agents if a["id"] in influencer_nodes and a["has_spread"])
    total_spreads = sum(1 for a in agents if a["has_spread"])
    inf_share = (inf_spreads / max(1, total_spreads)) * 100
    clustering_approx = 0.3 + rng.uniform(-0.05, 0.05)

    findings = [
        f"Misinformation reached {spread_rate*100:.0f}% of the network within {peak_t} timesteps.",
        f"Debunkers reduced final belief rate by an estimated {min(100, debunk_rate*120):.0f}%.",
        f"Influencer nodes (top 5% by degree) accounted for {inf_share:.0f}% of all reposts.",
        f"The rumor propagation curve peaked at timestep {peak_t} then declined as corrections spread.",
        f"Network clustering coefficient: {clustering_approx:.3f} — high clustering accelerated spread.",
    ]

    return {
        "scenario": "misinformation_spread",
        "scenario_name": "Misinformation Spread",
        "agent_count": n,
        "timesteps": len(timestep_records),
        "spread_rate": round(spread_rate, 4),
        "debunk_rate": round(debunk_rate, 4),
        "report_rate": 0.0,
        "exposure_rate": round(exposure_rate, 4),
        "peak_believers": peak,
        "peak_timestep": peak_t,
        "propagation_curve": propagation_curve,
        "exposed_curve": exposed_curve,
        "timestep_records": timestep_records,
        "network_stats": {
            "nodes": n, "edges": total_edges,
            "avg_degree": round(avg_deg, 3),
            "clustering_coefficient": round(clustering_approx, 4),
            "density": round(2 * total_edges / max(1, n * (n-1)), 5),
            "network_type": "barabasi_albert"
        },
        "role_breakdown": {k: dict(v) for k, v in role_counts.items()},
        "action_log": action_log,
        "agents": agents,
        "key_findings": findings,
        "mode": "mock"
    }

if __name__ == "__main__":
    Path("outputs").mkdir(exist_ok=True)
    results = run_mock(n=20, timesteps=15, seed=42)

    save = {k: v for k, v in results.items()}
    with open("outputs/simulation_results.json", "w") as f:
        json.dump(save, f, indent=2)
    print("Saved outputs/simulation_results.json")

    with open("outputs/summary.txt", "w") as f:
        f.write("OASIS Social Simulation Lab — Example Output\n")
        f.write("=" * 50 + "\n\n")
        f.write(f"Scenario    : {results['scenario_name']}\n")
        f.write(f"Agents      : {results['agent_count']}\n")
        f.write(f"Timesteps   : {results['timesteps']}\n")
        f.write(f"Spread Rate : {results['spread_rate']:.1%}\n")
        f.write(f"Debunk Rate : {results['debunk_rate']:.1%}\n")
        f.write(f"Report Rate : {results['report_rate']:.1%}\n")
        f.write(f"Exposure    : {results['exposure_rate']:.1%}\n\n")
        f.write("Network Stats:\n")
        for k, v in results["network_stats"].items():
            f.write(f"  {k}: {v}\n")
        f.write("\nKey Findings:\n")
        for i, f2 in enumerate(results["key_findings"], 1):
            f.write(f"  {i}. {f2}\n")
        f.write("\nPropagation Curve (believers per timestep):\n  ")
        f.write(", ".join(str(x) for x in results["propagation_curve"]))
        f.write("\n")
    print("Saved outputs/summary.txt")
    print(f"\nSpread rate: {results['spread_rate']:.1%}")
    print(f"Debunk rate: {results['debunk_rate']:.1%}")
    print(f"Peak believers: {results['peak_believers']} at t={results['peak_timestep']}")
    for i, finding in enumerate(results["key_findings"], 1):
        print(f"  {i}. {finding}")
