# Examples

All scripts are self-contained and work without an API key (mock mode).
Run from the project root or from any directory — each script adds the project root to `sys.path` automatically.

```bash
python examples/01_quick_start.py
python examples/02_advanced_usage.py
python examples/03_custom_config.py
python examples/04_full_pipeline.py
```

## Scripts

| Script | Lines | What it demonstrates |
|--------|-------|----------------------|
| [`01_quick_start.py`](01_quick_start.py) | ~30 | Minimal working example — run one scenario, print key metrics |
| [`02_advanced_usage.py`](02_advanced_usage.py) | ~55 | All 6 scenarios, network stats, confidence intervals, CSV export |
| [`03_custom_config.py`](03_custom_config.py) | ~75 | Env-var config, patching ScenarioConfig, dry-run mode, network topology swap |
| [`04_full_pipeline.py`](04_full_pipeline.py) | ~110 | Full end-to-end: run → compare → sensitivity → visualise → PDF → CSV → Markdown |

## Details

### 01_quick_start.py
The fastest path to a result. Creates a `SimulationRunner` with 20 agents, runs it in mock mode, and prints spread/debunk/exposure rates plus key findings. Good starting point for understanding the output schema.

### 02_advanced_usage.py
Iterates all 6 pre-built scenarios and for each one prints network statistics (clustering coefficient, density, edges), the bootstrap 95% confidence interval on spread rate, and exports per-scenario CSV files to `outputs/advanced/`.

### 03_custom_config.py
Shows three customisation patterns:
1. **Env-var config** — reads `DEMO_AGENTS`, `DEFAULT_TIMESTEPS`, `OPENROUTER_API_KEY` from the environment (or `.env` file).
2. **Patching ScenarioConfig** — uses `dataclasses.replace()` to create a high-spread variant without editing source files.
3. **Network topology swap** — replaces the default Barabási-Albert graph with a Watts-Strogatz small-world network and compares clustering coefficients.

### 04_full_pipeline.py
End-to-end workflow saved to `outputs/pipeline/`:
- Primary simulation (JSON + CSV)
- 3-scenario comparison with summary table
- Parameter sweep of `spread_base_prob` over 5 values
- Network graph PNG, propagation chart, heatmap, sensitivity chart
- Multi-page PDF report
- Narrative `.txt` and Markdown `.md` exports
