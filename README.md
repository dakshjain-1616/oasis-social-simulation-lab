# OASIS Social Simulation Lab – Simulate information epidemics on social networks

> *Made autonomously using [NEO](https://heyneo.so) · [![Install NEO Extension](https://img.shields.io/badge/VS%20Code-Install%20NEO-7B61FF?logo=visual-studio-code)](https://marketplace.visualstudio.com/items?itemName=NeoResearchInc.heyneo)*

[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Tests](https://img.shields.io/badge/tests-80%20passed-brightgreen.svg)]()

> Drop in a social network, pick a scenario, watch misinformation spread (or not) — fully reproducible, no API key required.

## Install

```bash
git clone https://github.com/dakshjain-1616/oasis-social-simulation-lab
cd oasis-social-simulation-lab
pip install -r requirements.txt
```

## What problem this solves

Researchers studying misinformation, crisis communication, and polarization dynamics are stuck between two bad options: toy SIR models that ignore network topology, and full agent frameworks like CAMEL-AI OASIS that require extensive infrastructure setup and API keys just to run a single experiment. Existing tools like NetLogo lack modern data pipeline integration, while raw OASIS `oasis.make()` calls demand deep knowledge of async agent orchestration and SQLite trace parsing. This project wraps OASIS into a user-friendly lab with pre-built scenarios, parameter controls, and automatic report generation, allowing you to test hypotheses like "does a Watts-Strogatz topology slow misinformation more than Barabási-Albert?" without writing boilerplate agent code.

## Real world examples

```python
# Run a misinformation spread simulation with 100 agents
from oasis_social_simulat.runner import SimulationRunner
runner = SimulationRunner(scenario="misinformation", agent_count=100)
results = runner.run()
# Output: Simulation complete. Trace saved to oasis_trace.db
```

```python
# Visualize network topology and information flow
from oasis_social_simulat.analyzer import NetworkAnalyzer
analyzer = NetworkAnalyzer(trace_path="oasis_trace.db")
analyzer.plot_network_graph()
# Output: Saves network_visualization.png with igraph layout
```

```python
# Export structured PDF report with metrics
from oasis_social_simulat.reporter import ReportGenerator
report = ReportGenerator(results_df=results)
report.generate_pdf("simulation_report.pdf")
# Output: simulation_report.pdf generated with 12 pages of analytics
```

## Who it's for

This tool is for computational social scientists and data researchers who need to validate information diffusion hypotheses without building custom agent infrastructure. It is ideal for PhD candidates running controlled experiments on polarization dynamics or policy analysts modeling crisis communication strategies who need reproducible, auditable simulation logs.

## Quickstart

```bash
# Launch the interactive Gradio interface
python app.py
# Open http://localhost:7860 to configure scenarios and view live logs
```

## Key features

- 4 pre-configured simulation scenarios (misinformation, crisis, market research, polarization)
- Interactive Gradio UI for parameter tuning and live logging
- Automated PDF report generation with network graphs and statistical metrics
- Async simulation runner wrapping `oasis.make()` with SQLite trace collection

## Run tests

```bash
============================= test session starts ==============================
collected 80 items

tests/test_simulation.py ............................................... [ 58%]
.................................                                        [100%]

=============================== warnings summary ===============================
tests/test_simulation.py::TestGradioUI::test_app_module_importable
  /usr/local/lib/python3.12/dist-packages/gradio/routes.py:63: PendingDeprecationWarning: Please use `import python_multipart` instead.
    from multipart.multipart import parse_options_header

tests/test_simulation.py::TestGradioUI::test_app_module_importable
  /usr/local/lib/python3.12/dist-packages/gradio/utils.py:98: DeprecationWarning: There is no current event loop
    asyncio.get_event_loop()

tests/test_simulation.py::TestGradioUI::test_app_module_importable
tests/test_simulation.py::TestGradioUI::test_app_module_importable
  /usr/local/lib/python3.12/dist-packages/gradio/routes.py:1215: DeprecationWarning: 
          on_event is deprecated, use lifespan event handlers instead.
  
          Read more about it in the
          [FastAPI docs for Lifespan Events](https://fastapi.tiangolo.com/advanced/events).
          
    @app.on_event("startup")

tests/test_simulation.py::TestGradioUI::test_app_module_importable
tests/test_simulation.py::TestGradioUI::test_app_module_importable
  /usr/local/lib/python3.12/dist-packages/fastapi/applications.py:4599: DeprecationWarning: 
          on_event is deprecated, use lifespan event handlers instead.
  
          Read more about it in the
          [FastAPI docs for Lifespan Events](https://fastapi.tiangolo.com/advanced/events).
          
    return self.router.on_event(event_type)

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================== 80 passed, 6 warnings in 4.35s ========================
```

## Project structure

```
oasis-social-simulation-lab/
├── oasis_social_simulat/      ← main library (runner, analyzer, reporter)
├── tests/                    ← test suite
├── examples/                 ← demo scripts