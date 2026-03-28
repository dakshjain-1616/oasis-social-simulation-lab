## Misinformation Spread

**Mode:** MOCK  **Agents:** 20  **Timesteps:** 12
**Run at:** 2026-03-28T10:00:00.000000+00:00  **Duration:** 0.231s

### Metrics

| Metric | Value | 95% CI |
|--------|-------|--------|
| Spread Rate | 45.0% | [0.250, 0.650] |
| Debunk Rate | 10.0% | — |
| Exposure Rate | 75.0% | — |
| Peak Believers | 9 at t=7 | — |

### Network

- **Type:** Barabasi Albert
- **Nodes:** 20  **Edges:** 51
- **Avg Degree:** 5.1  **Clustering:** 0.2941

### Propagation Curve

| Timestep | Believers | Exposed |
|----------|-----------|---------|
| 0  | 1  | 1  |
| 1  | 2  | 3  |
| 2  | 3  | 5  |
| 3  | 5  | 8  |
| 4  | 7  | 11 |
| 5  | 8  | 13 |
| 6  | 9  | 14 |
| 7  | 9  | 15 |
| 8  | 8  | 15 |
| 9  | 8  | 15 |
| 10 | 9  | 15 |
| 11 | 9  | 15 |
| 12 | 9  | 15 |

### Role Breakdown

| Role | Count | Spreads | Debunks | Spread % |
|------|-------|---------|---------|----------|
| Believer   | 8 | 6 | 0 | 75% |
| Skeptic    | 5 | 2 | 1 | 40% |
| Debunker   | 2 | 0 | 2 |  0% |
| Influencer | 1 | 1 | 0 | 100% |
| Passive    | 4 | 0 | 0 |  0% |

### Key Findings

1. Misinformation reached 45% of the network within 7 timesteps.
2. Debunkers reduced final belief rate by an estimated 12%.
3. Influencer nodes (top 5% by degree) accounted for 11% of all reposts.
4. The rumor propagation curve peaked at timestep 7 then declined as corrections spread.
5. Network clustering coefficient: 0.294 — high clustering accelerated spread.
