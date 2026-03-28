"""
Pre-built simulation scenario configurations for the OASIS Social Simulation Lab.

Each scenario defines the social network context, agent role distributions,
initial content seeds, and simulation parameters.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class ScenarioConfig:
    """Full configuration for a single simulation scenario."""

    key: str
    name: str
    description: str
    initial_content: str
    agent_roles: Dict[str, float]          # role_name -> fraction of agents
    role_descriptions: Dict[str, str]      # role_name -> narrative description
    timesteps: int
    seed_fraction: float                    # fraction of agents seeded at t=0
    spread_base_prob: float                 # base probability an agent re-shares
    debunk_base_prob: float                 # base probability an agent debunks/reports
    network_type: str                       # "barabasi_albert" | "watts_strogatz" | "erdos_renyi"
    network_params: Dict[str, Any]
    metrics: List[str]                      # which metrics to collect
    key_findings_template: List[str]        # template strings for final report bullets
    params: Dict[str, Any] = field(default_factory=dict)


# ─────────────────────────────────────────────────────────────────────────────
#  Scenario 1 — Misinformation Spread
# ─────────────────────────────────────────────────────────────────────────────
MISINFORMATION_SPREAD = ScenarioConfig(
    key="misinformation_spread",
    name="Misinformation Spread",
    description=(
        "A false claim enters a social network from a small group of seed accounts. "
        "Agents vary in credulity, influence, and willingness to fact-check. "
        "Measures how fast misinformation propagates vs. how quickly the community debunks it."
    ),
    initial_content=(
        "BREAKING: Scientists confirm that drinking coffee reverses COVID-19 symptoms "
        "within 24 hours! Share immediately!"
    ),
    agent_roles={
        "believer": 0.40,      # shares misinformation without checking
        "skeptic": 0.25,       # tends to fact-check before sharing
        "debunker": 0.10,      # actively counters false claims
        "influencer": 0.05,    # high-reach account, amplifies whatever it receives
        "passive": 0.20,       # rarely posts, just observes
    },
    role_descriptions={
        "believer": "Accepts and shares claims at face value; high credulity.",
        "skeptic": "Pauses before sharing; sometimes debunks, sometimes spreads.",
        "debunker": "Actively looks for false information and posts corrections.",
        "influencer": "Has 10× the follower reach of an average agent.",
        "passive": "Reads content but rarely interacts.",
    },
    timesteps=20,
    seed_fraction=0.05,
    spread_base_prob=0.35,
    debunk_base_prob=0.12,
    network_type="barabasi_albert",
    network_params={"m": 3},
    metrics=["spread_rate", "debunk_rate", "report_rate", "peak_timestep", "propagation_curve"],
    key_findings_template=[
        "Misinformation reached {spread_pct:.0f}% of the network within {peak_timestep} timesteps.",
        "Debunkers reduced final belief rate by an estimated {debunk_impact:.0f}%.",
        "Influencer nodes (top 5% by degree) accounted for {influencer_share:.0f}% of all reposts.",
        "The rumor propagation curve peaked at timestep {peak_timestep} then declined as corrections spread.",
        "Network clustering coefficient: {clustering:.3f} — high clustering accelerated spread.",
    ],
)

# ─────────────────────────────────────────────────────────────────────────────
#  Scenario 2 — Crisis Communication
# ─────────────────────────────────────────────────────────────────────────────
CRISIS_COMMUNICATION = ScenarioConfig(
    key="crisis_communication",
    name="Crisis Communication",
    description=(
        "An organization faces a public crisis (data breach, product recall, etc.). "
        "Official accounts try to deliver accurate, calming messages while panic and "
        "rumours spread organically. Measures how well the official narrative competes "
        "with fear-driven misinformation over time."
    ),
    initial_content=(
        "⚠️ OFFICIAL NOTICE: We are aware of a security incident affecting a subset of "
        "user accounts. Our team is working around the clock. Details: [official link]"
    ),
    agent_roles={
        "official_source": 0.03,   # authoritative accounts (org, PR team)
        "journalist": 0.07,        # amplifies both official and rumour content
        "concerned_user": 0.40,    # worried, shares both panic and official updates
        "panic_spreader": 0.20,    # amplifies worst-case interpretations
        "trust_anchor": 0.10,      # trusted community member who endorses official line
        "silent_majority": 0.20,   # observes; reacts to panic level
    },
    role_descriptions={
        "official_source": "Provides verified, factual updates on the crisis.",
        "journalist": "Reports on the crisis; may amplify panic for engagement.",
        "concerned_user": "Average person affected; shares what they find compelling.",
        "panic_spreader": "Exaggerates the severity; feeds fear.",
        "trust_anchor": "Community leader who validates official messages.",
        "silent_majority": "Watches; acts only when panic reaches a threshold.",
    },
    timesteps=25,
    seed_fraction=0.03,
    spread_base_prob=0.45,
    debunk_base_prob=0.20,
    network_type="watts_strogatz",
    network_params={"k": 6, "p": 0.15},
    metrics=["panic_level", "trust_level", "official_reach", "rumour_reach", "resolution_timestep"],
    key_findings_template=[
        "Official message reached {official_reach_pct:.0f}% of agents by timestep {resolution_timestep}.",
        "Panic peaked at {panic_peak:.0f}% of the network at timestep {panic_peak_t}.",
        "Trust anchors reduced panic spread by an estimated {trust_anchor_impact:.0f}%.",
        "Journalists amplified content with {journalist_multiplier:.1f}× average reach.",
        "Crisis resolution index (official reach / panic reach): {resolution_index:.2f}.",
    ],
)

# ─────────────────────────────────────────────────────────────────────────────
#  Scenario 3 — Product Launch Market Research
# ─────────────────────────────────────────────────────────────────────────────
MARKET_RESEARCH = ScenarioConfig(
    key="market_research",
    name="Product Launch Market Research",
    description=(
        "A new product is launched via social media. Influencers receive early access "
        "and post reviews. The simulation tracks organic word-of-mouth spread, sentiment "
        "evolution, purchase intent signals, and the effect of paid vs. organic promotion."
    ),
    initial_content=(
        "🚀 Just tried the new NexaPhone Pro — honestly blown away by the camera. "
        "#NexaPhone #TechReview [affiliate link]"
    ),
    agent_roles={
        "brand_influencer": 0.05,    # paid promoter with high reach
        "organic_fan": 0.15,         # genuine enthusiast who spreads authentic reviews
        "skeptic_reviewer": 0.10,    # critical; posts balanced or negative reviews
        "curious_consumer": 0.40,    # may buy; shares content with intent signals
        "competitor_fan": 0.10,      # loyal to rival brand; posts counter-content
        "indifferent": 0.20,         # ignores product content
    },
    role_descriptions={
        "brand_influencer": "Paid partnership; posts enthusiastic content with CTAs.",
        "organic_fan": "Genuine fan; posts authentic, high-credibility reviews.",
        "skeptic_reviewer": "Posts balanced or critical analyses; earns trust.",
        "curious_consumer": "Interested buyer; shares hype and asks questions.",
        "competitor_fan": "Actively counters product with rival comparisons.",
        "indifferent": "Ignores product-related content entirely.",
    },
    timesteps=30,
    seed_fraction=0.05,
    spread_base_prob=0.30,
    debunk_base_prob=0.10,
    network_type="barabasi_albert",
    network_params={"m": 2},
    metrics=["awareness_rate", "positive_sentiment", "negative_sentiment", "purchase_intent", "viral_coefficient"],
    key_findings_template=[
        "Product awareness reached {awareness_pct:.0f}% of the simulated market by timestep {awareness_t}.",
        "Positive sentiment dominated at {pos_sentiment:.0f}% vs. {neg_sentiment:.0f}% negative.",
        "Estimated purchase intent: {purchase_intent:.0f}% of aware agents expressed buying signals.",
        "Viral coefficient K = {viral_k:.2f} — above 1.0 means the product went viral.",
        "Organic fans drove {organic_share:.0f}% of total impressions despite being only {organic_pct:.0f}% of agents.",
    ],
)

# ─────────────────────────────────────────────────────────────────────────────
#  Scenario 4 — Polarization Dynamics
# ─────────────────────────────────────────────────────────────────────────────
POLARIZATION_DYNAMICS = ScenarioConfig(
    key="polarization_dynamics",
    name="Polarization Dynamics",
    description=(
        "Two communities hold opposing views on a hot-button issue (climate policy, "
        "vaccine mandates, political candidates). Agents interact across community "
        "boundaries. Measures echo chamber formation, cross-community interaction decay, "
        "and the evolution of opinion extremity over time."
    ),
    initial_content=(
        "Claim A: 'Strong government intervention is essential to address the climate crisis.' "
        "| Claim B: 'Market-driven solutions are more effective than regulation.'"
    ),
    agent_roles={
        "camp_a_hardliner": 0.20,    # extreme view A; never changes position
        "camp_b_hardliner": 0.20,    # extreme view B; never changes position
        "camp_a_moderate": 0.15,     # view A but open to discussion
        "camp_b_moderate": 0.15,     # view B but open to discussion
        "bridge_builder": 0.05,      # tries to find common ground
        "undecided": 0.25,           # initially neutral; influenced by exposure
    },
    role_descriptions={
        "camp_a_hardliner": "Strongly committed to position A; reinforces echo chamber.",
        "camp_b_hardliner": "Strongly committed to position B; reinforces echo chamber.",
        "camp_a_moderate": "Leans A but engages constructively with opposing views.",
        "camp_b_moderate": "Leans B but engages constructively with opposing views.",
        "bridge_builder": "Promotes dialogue; reduces polarization when effective.",
        "undecided": "Open to both sides; their final position reflects network pressure.",
    },
    timesteps=35,
    seed_fraction=0.10,
    spread_base_prob=0.50,
    debunk_base_prob=0.05,
    network_type="erdos_renyi",
    network_params={"p": 0.08},
    metrics=["polarization_index", "echo_chamber_score", "cross_community_links", "undecided_distribution", "opinion_shift"],
    key_findings_template=[
        "Polarization index rose from {pol_start:.2f} to {pol_end:.2f} over the simulation.",
        "Echo chamber score (in-group / out-group interaction ratio): {echo_score:.2f}.",
        "Cross-community links decreased by {cross_link_drop:.0f}% from initial network.",
        "Undecided agents: {undecided_a:.0f}% adopted view A, {undecided_b:.0f}% adopted view B, {undecided_neutral:.0f}% remained neutral.",
        "Bridge-builders prevented {bridge_prevented:.0f}% of potential extreme polarization events.",
    ],
)

# ─────────────────────────────────────────────────────────────────────────────
#  Scenario 5 — Health Misinformation
# ─────────────────────────────────────────────────────────────────────────────
HEALTH_MISINFORMATION = ScenarioConfig(
    key="health_misinformation",
    name="Health Misinformation",
    description=(
        "Vaccine/health misinformation circulates in a mixed community. "
        "Medical professionals and fact-checkers race against conspiracy influencers "
        "and hesitant users. Measures how health narratives compete in dense networks "
        "and which interventions (expert voices, platform labels) slow viral spread."
    ),
    initial_content=(
        "⚠️ URGENT: New study (not peer-reviewed) shows common vaccine ingredient "
        "causes micro-clots. Share before they take it down! #VaccineTruth #DoYourResearch"
    ),
    agent_roles={
        "conspiracy_influencer": 0.05,   # high-reach; posts anti-vax content
        "health_professional": 0.08,     # doctor/nurse; posts corrections
        "hesitant_user": 0.35,           # on the fence; easily swayed either way
        "fact_checker": 0.07,            # actively debunks with citations
        "concerned_parent": 0.25,        # shares what worries them
        "science_communicator": 0.05,    # translates research for public
        "passive_scroller": 0.15,        # reads but rarely acts
    },
    role_descriptions={
        "conspiracy_influencer": "Large platform; posts health misinformation with emotional hooks.",
        "health_professional": "Trusted expert who corrects claims with evidence and citations.",
        "hesitant_user": "Genuinely uncertain; can be convinced in either direction.",
        "fact_checker": "Posts thorough debunks; lower reach but high credibility.",
        "concerned_parent": "Protective instinct drives sharing of alarming health content.",
        "science_communicator": "Translates complex research into accessible corrections.",
        "passive_scroller": "Reads content but rarely reposts; silently influenced.",
    },
    timesteps=25,
    seed_fraction=0.04,
    spread_base_prob=0.38,
    debunk_base_prob=0.18,
    network_type="watts_strogatz",
    network_params={"k": 8, "p": 0.12},
    metrics=["spread_rate", "debunk_rate", "hesitancy_shift", "expert_reach", "correction_velocity"],
    key_findings_template=[
        "Health misinformation reached {spread_pct:.0f}% of the network by timestep {peak_timestep}.",
        "Medical professionals and fact-checkers reduced final belief rate by ~{debunk_impact:.0f}%.",
        "Hesitant users were the largest amplifier group at {exposure_rate:.0%} exposure rate.",
        "Science communicators achieved {exposure_rate:.0%} indirect audience reach despite low count.",
        "Network clustering coefficient {clustering:.3f} enabled rapid community-level spread.",
    ],
)

# ─────────────────────────────────────────────────────────────────────────────
#  Scenario 6 — Election Influence Campaign
# ─────────────────────────────────────────────────────────────────────────────
ELECTION_INFLUENCE = ScenarioConfig(
    key="election_influence",
    name="Election Influence Campaign",
    description=(
        "A coordinated influence campaign attempts to shift voter sentiment ahead of "
        "an election. State-linked accounts, organic partisans, and undecided voters "
        "interact across a polarised network. Measures narrative penetration, "
        "cross-partisan exposure, and the effectiveness of media literacy interventions."
    ),
    initial_content=(
        "EXPOSED: Leaked documents prove Candidate X's secret ties to foreign donors. "
        "The media is burying this story — share now before it disappears! #Election2026"
    ),
    agent_roles={
        "coordinated_account": 0.05,   # inauthentic; posts narratives in synchrony
        "partisan_amplifier": 0.20,    # genuine partisan; high-volume reposter
        "undecided_voter": 0.30,       # open; influenced by both sides
        "investigative_journalist": 0.05,  # verifies and exposes coordinated activity
        "media_literate_user": 0.10,   # identifies and flags suspicious content
        "casual_follower": 0.25,       # low engagement; ambient exposure only
        "counter_narrative": 0.05,     # posts evidence-based rebuttals
    },
    role_descriptions={
        "coordinated_account": "Posts influence narratives at scale; masks inauthenticity.",
        "partisan_amplifier": "Genuine supporter who amplifies aligned content without verification.",
        "undecided_voter": "Genuinely uncertain; final opinion shaped by information environment.",
        "investigative_journalist": "Exposes coordinated campaigns; reduces their amplification.",
        "media_literate_user": "Flags suspicious content; reduces spread among their network.",
        "casual_follower": "Low attention; passively absorbs dominant narratives.",
        "counter_narrative": "Posts verified counter-evidence; slows but doesn't stop spread.",
    },
    timesteps=30,
    seed_fraction=0.05,
    spread_base_prob=0.42,
    debunk_base_prob=0.14,
    network_type="barabasi_albert",
    network_params={"m": 3},
    metrics=["spread_rate", "debunk_rate", "narrative_penetration", "undecided_shift", "detection_rate"],
    key_findings_template=[
        "Influence narrative reached {spread_pct:.0f}% of the simulated electorate by timestep {peak_timestep}.",
        "Coordinated accounts drove disproportionate early spread; narrative seeded in top-degree nodes.",
        "Media-literate users reduced final spread rate by ~{debunk_impact:.0f}%.",
        "Undecided voters showed {exposure_rate:.0%} exposure — highest-risk group for opinion shift.",
        "Network clustering {clustering:.3f} enabled rapid partisan echo-chamber reinforcement.",
    ],
    params={"seed_fraction_display": 0.05},
)

# ─────────────────────────────────────────────────────────────────────────────
#  Registry
# ─────────────────────────────────────────────────────────────────────────────
SCENARIOS: Dict[str, ScenarioConfig] = {
    "misinformation_spread": MISINFORMATION_SPREAD,
    "crisis_communication": CRISIS_COMMUNICATION,
    "market_research": MARKET_RESEARCH,
    "polarization_dynamics": POLARIZATION_DYNAMICS,
    "health_misinformation": HEALTH_MISINFORMATION,
    "election_influence": ELECTION_INFLUENCE,
}


def get_scenario(key: str) -> ScenarioConfig:
    """Return a ScenarioConfig by key, raising KeyError with a helpful message."""
    if key not in SCENARIOS:
        available = ", ".join(SCENARIOS.keys())
        raise KeyError(f"Unknown scenario '{key}'. Available: {available}")
    return SCENARIOS[key]


def list_scenarios() -> List[Dict[str, str]]:
    """Return a list of dicts with key/name/description for UI display."""
    return [
        {"key": sc.key, "name": sc.name, "description": sc.description}
        for sc in SCENARIOS.values()
    ]
