"""
ReportGenerator — produces a PDF summary report for a completed simulation.

Uses reportlab for PDF generation and embeds the network graph PNG.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    HRFlowable,
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


# ─────────────────────────────────────────────────────────────────────────────
#  Colour palette
# ─────────────────────────────────────────────────────────────────────────────
DARK_BG = colors.HexColor("#1a1a2e")
ACCENT = colors.HexColor("#8e44ad")
LIGHT_TEXT = colors.HexColor("#ecf0f1")
DIM_TEXT = colors.HexColor("#95a5a6")
RED = colors.HexColor("#e74c3c")
GREEN = colors.HexColor("#27ae60")
BLUE = colors.HexColor("#2980b9")
YELLOW = colors.HexColor("#f39c12")
WHITE = colors.white
TABLE_HEADER_BG = colors.HexColor("#16213e")
TABLE_ROW_BG = colors.HexColor("#0f3460")
TABLE_ALT_BG = colors.HexColor("#1a1a2e")


def _styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "Title",
            fontName="Helvetica-Bold",
            fontSize=22,
            textColor=WHITE,
            alignment=TA_CENTER,
            spaceAfter=6,
        ),
        "subtitle": ParagraphStyle(
            "Subtitle",
            fontName="Helvetica",
            fontSize=12,
            textColor=DIM_TEXT,
            alignment=TA_CENTER,
            spaceAfter=12,
        ),
        "section": ParagraphStyle(
            "Section",
            fontName="Helvetica-Bold",
            fontSize=14,
            textColor=ACCENT,
            spaceBefore=18,
            spaceAfter=6,
        ),
        "body": ParagraphStyle(
            "Body",
            fontName="Helvetica",
            fontSize=9,
            textColor=LIGHT_TEXT,
            spaceAfter=4,
            leading=13,
        ),
        "bullet": ParagraphStyle(
            "Bullet",
            fontName="Helvetica",
            fontSize=9,
            textColor=LIGHT_TEXT,
            spaceAfter=3,
            leftIndent=12,
            leading=13,
        ),
        "small": ParagraphStyle(
            "Small",
            fontName="Helvetica",
            fontSize=7,
            textColor=DIM_TEXT,
            spaceAfter=2,
        ),
        "code": ParagraphStyle(
            "Code",
            fontName="Courier",
            fontSize=8,
            textColor=LIGHT_TEXT,
            backColor=TABLE_HEADER_BG,
            spaceAfter=4,
            leading=11,
        ),
    }


class ReportGenerator:
    """Generates a multi-page PDF report from simulation results."""

    def __init__(self, outputs_dir: str = "outputs"):
        self.outputs_dir = Path(outputs_dir)
        self.outputs_dir.mkdir(parents=True, exist_ok=True)

    def generate(
        self,
        results: Dict[str, Any],
        graph_image_path: Optional[str] = None,
        filename: str = "report.pdf",
    ) -> str:
        """Generate PDF report and return the output path."""
        out_path = str(self.outputs_dir / filename)
        styles = _styles()

        doc = SimpleDocTemplate(
            out_path,
            pagesize=A4,
            rightMargin=2 * cm,
            leftMargin=2 * cm,
            topMargin=2 * cm,
            bottomMargin=2 * cm,
        )

        story = []
        story += self._cover_page(results, styles)
        story.append(PageBreak())
        story += self._overview_section(results, styles)
        story += self._metrics_section(results, styles)
        story += self._confidence_section(results, styles)
        story += self._timing_section(results, styles)
        story += self._role_breakdown_section(results, styles)
        if graph_image_path and Path(graph_image_path).exists():
            story += self._graph_section(graph_image_path, styles)
        story += self._findings_section(results, styles)
        story += self._footer_section(styles)

        # Build with dark background
        doc.build(
            story,
            onFirstPage=self._draw_bg,
            onLaterPages=self._draw_bg,
        )
        return out_path

    # ─── Background callback ──────────────────────────────────────────────

    @staticmethod
    def _draw_bg(canvas, doc):
        canvas.saveState()
        canvas.setFillColor(DARK_BG)
        canvas.rect(0, 0, A4[0], A4[1], fill=True, stroke=False)
        # Header bar
        canvas.setFillColor(TABLE_HEADER_BG)
        canvas.rect(0, A4[1] - 1.2 * cm, A4[0], 1.2 * cm, fill=True, stroke=False)
        # Footer bar
        canvas.setFillColor(TABLE_HEADER_BG)
        canvas.rect(0, 0, A4[0], 0.9 * cm, fill=True, stroke=False)
        # Footer text
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(DIM_TEXT)
        canvas.drawCentredString(
            A4[0] / 2, 0.3 * cm,
            f"OASIS Social Simulation Lab  •  Generated {datetime.now():%Y-%m-%d %H:%M}  •  Page {doc.page}",
        )
        # Header label
        canvas.setFont("Helvetica-Bold", 8)
        canvas.setFillColor(ACCENT)
        canvas.drawString(2 * cm, A4[1] - 0.85 * cm, "OASIS SOCIAL SIMULATION LAB")
        canvas.setFillColor(DIM_TEXT)
        canvas.setFont("Helvetica", 7)
        canvas.drawRightString(A4[0] - 2 * cm, A4[1] - 0.85 * cm, "Confidential — Research Output")
        canvas.restoreState()

    # ─── Sections ─────────────────────────────────────────────────────────

    def _cover_page(self, results, styles) -> list:
        items = []
        items.append(Spacer(1, 3 * cm))
        items.append(Paragraph("OASIS Social Simulation Lab", styles["title"]))
        items.append(Paragraph("Research Simulation Report", styles["subtitle"]))
        items.append(HRFlowable(width="100%", thickness=1, color=ACCENT, spaceAfter=20))

        scenario_name = results.get("scenario_name", results.get("scenario", "Unknown"))
        items.append(Paragraph(scenario_name, ParagraphStyle(
            "ScenarioTitle",
            fontName="Helvetica-Bold",
            fontSize=18,
            textColor=LIGHT_TEXT,
            alignment=TA_CENTER,
            spaceAfter=8,
        )))

        ts = datetime.now().strftime("%B %d, %Y at %H:%M")
        items.append(Paragraph(f"Simulation run on {ts}", styles["subtitle"]))
        items.append(Spacer(1, 1.5 * cm))

        # Summary stats box
        summary_data = [
            ["Metric", "Value"],
            ["Agents", str(results.get("agent_count", "—"))],
            ["Timesteps", str(results.get("timesteps", "—"))],
            ["Spread Rate", f"{results.get('spread_rate', 0):.1%}"],
            ["Debunk Rate", f"{results.get('debunk_rate', 0):.1%}"],
            ["Report Rate", f"{results.get('report_rate', 0):.1%}"],
            ["Simulation Mode", results.get("mode", "mock").upper()],
        ]
        items.append(self._make_table(summary_data, col_widths=[8 * cm, 8 * cm]))
        items.append(Spacer(1, 1 * cm))

        desc = results.get("scenario_description", "")
        if not desc:
            from .scenarios import SCENARIOS
            sc = SCENARIOS.get(results.get("scenario", ""), None)
            if sc:
                desc = sc.description
        if desc:
            items.append(HRFlowable(width="100%", thickness=0.5, color=DIM_TEXT, spaceAfter=10))
            items.append(Paragraph("Scenario Description", styles["section"]))
            items.append(Paragraph(desc, styles["body"]))

        return items

    def _overview_section(self, results, styles) -> list:
        items = [Spacer(1, 0.5 * cm)]
        items.append(Paragraph("Simulation Overview", styles["section"]))
        items.append(HRFlowable(width="100%", thickness=0.5, color=ACCENT, spaceAfter=8))

        net = results.get("network_stats", {})
        overview_data = [
            ["Parameter", "Value", "Parameter", "Value"],
            ["Total Agents", str(results.get("agent_count", "—")),
             "Network Nodes", str(net.get("nodes", "—"))],
            ["Timesteps Run", str(results.get("timesteps", "—")),
             "Network Edges", str(net.get("edges", "—"))],
            ["Peak Believers", str(results.get("peak_believers", "—")),
             "Avg Degree", str(net.get("avg_degree", "—"))],
            ["Peak Timestep", str(results.get("peak_timestep", "—")),
             "Clustering", f"{net.get('clustering_coefficient', 0):.4f}"],
            ["Network Type", net.get("network_type", "—").replace("_", " ").title(),
             "Density", f"{net.get('density', 0):.5f}"],
        ]
        items.append(self._make_table(overview_data, col_widths=[5*cm, 4*cm, 5*cm, 4*cm]))
        return items

    def _metrics_section(self, results, styles) -> list:
        items = [Spacer(1, 0.4 * cm)]
        items.append(Paragraph("Key Metrics", styles["section"]))
        items.append(HRFlowable(width="100%", thickness=0.5, color=ACCENT, spaceAfter=8))

        metrics = [
            ("Spread Rate", results.get("spread_rate", 0),
             "Fraction of agents that believed and spread the content", RED),
            ("Debunk Rate", results.get("debunk_rate", 0),
             "Fraction of agents that actively debunked content", GREEN),
            ("Report Rate", results.get("report_rate", 0),
             "Fraction of agents that reported content", BLUE),
            ("Exposure Rate", results.get("exposure_rate", 0),
             "Fraction of agents exposed to the content", YELLOW),
        ]

        for label, value, description, bar_color in metrics:
            pct = min(1.0, max(0.0, float(value)))
            row_data = [[
                Paragraph(label, styles["body"]),
                Paragraph(f"{pct:.1%}", ParagraphStyle(
                    "Pct", fontName="Helvetica-Bold", fontSize=10, textColor=bar_color
                )),
                Paragraph(description, styles["small"]),
            ]]
            t = Table(row_data, colWidths=[4*cm, 2.5*cm, 11.5*cm])
            t.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), TABLE_ROW_BG),
                ("TEXTCOLOR", (0, 0), (-1, -1), LIGHT_TEXT),
                ("ROWBACKGROUNDS", (0, 0), (-1, -1), [TABLE_ROW_BG]),
                ("GRID", (0, 0), (-1, -1), 0.3, DIM_TEXT),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]))
            items.append(t)
            items.append(Spacer(1, 0.15 * cm))

        return items

    def _confidence_section(self, results, styles) -> list:
        ci = results.get("confidence_intervals", {})
        sim_stats = results.get("simulation_stats", {})
        if not ci and not sim_stats:
            return []

        items = [Spacer(1, 0.4 * cm)]
        items.append(Paragraph("Statistical Analysis", styles["section"]))
        items.append(HRFlowable(width="100%", thickness=0.5, color=ACCENT, spaceAfter=8))

        sr_ci = ci.get("spread_rate_95ci", [None, None])
        dr_ci = ci.get("debunk_rate_95ci", [None, None])

        ci_data = [["Metric", "Point Estimate", "95% CI Lower", "95% CI Upper"]]
        if sr_ci[0] is not None:
            ci_data.append([
                "Spread Rate",
                f"{results.get('spread_rate', 0):.1%}",
                f"{sr_ci[0]:.3f}",
                f"{sr_ci[1]:.3f}",
            ])
        if dr_ci[0] is not None:
            ci_data.append([
                "Debunk Rate",
                f"{results.get('debunk_rate', 0):.1%}",
                f"{dr_ci[0]:.3f}",
                f"{dr_ci[1]:.3f}",
            ])
        if len(ci_data) > 1:
            items.append(self._make_table(ci_data, col_widths=[5*cm, 4*cm, 4*cm, 4*cm]))
            items.append(Spacer(1, 0.2 * cm))

        if sim_stats:
            items.append(Paragraph("Propagation Curve Statistics", styles["body"]))
            stats_data = [["Statistic", "Value"]]
            for k, v in sim_stats.items():
                stats_data.append([k.replace("_", " ").title(), str(v)])
            items.append(self._make_table(stats_data, col_widths=[9*cm, 9*cm]))

        return items

    def _timing_section(self, results, styles) -> list:
        timing = results.get("timing", {})
        if not timing:
            return []

        items = [Spacer(1, 0.3 * cm)]
        items.append(Paragraph("Simulation Timing", styles["section"]))
        items.append(HRFlowable(width="100%", thickness=0.5, color=ACCENT, spaceAfter=8))

        timing_data = [["Field", "Value"]]
        if timing.get("started_at"):
            timing_data.append(["Started At", str(timing["started_at"])])
        if timing.get("finished_at"):
            timing_data.append(["Finished At", str(timing["finished_at"])])
        if timing.get("duration_seconds") is not None:
            timing_data.append(["Duration", f"{timing['duration_seconds']:.3f} seconds"])

        if len(timing_data) > 1:
            items.append(self._make_table(timing_data, col_widths=[6*cm, 12*cm]))

        return items

    def _role_breakdown_section(self, results, styles) -> list:
        role_data = results.get("role_breakdown", {})
        if not role_data:
            return []

        items = [Spacer(1, 0.4 * cm)]
        items.append(Paragraph("Agent Role Breakdown", styles["section"]))
        items.append(HRFlowable(width="100%", thickness=0.5, color=ACCENT, spaceAfter=8))

        table_data = [["Role", "Count", "Spreads", "Debunks", "Spread %"]]
        total = results.get("agent_count", 1)
        for role, stats in sorted(role_data.items()):
            count = stats.get("count", 0)
            spreads = stats.get("spreads", 0)
            debunks = stats.get("debunks", 0)
            spread_pct = f"{spreads/max(1,count):.0%}"
            table_data.append([
                role.replace("_", " ").title(),
                str(count),
                str(spreads),
                str(debunks),
                spread_pct,
            ])
        items.append(self._make_table(table_data, col_widths=[6*cm, 2.5*cm, 2.5*cm, 2.5*cm, 2.5*cm]))
        return items

    def _graph_section(self, graph_image_path: str, styles) -> list:
        items = [Spacer(1, 0.5 * cm)]
        items.append(Paragraph("Network Visualisation", styles["section"]))
        items.append(HRFlowable(width="100%", thickness=0.5, color=ACCENT, spaceAfter=8))
        try:
            img = Image(graph_image_path, width=17 * cm, height=8 * cm)
            items.append(img)
        except Exception:
            items.append(Paragraph(f"[Graph image: {graph_image_path}]", styles["small"]))
        items.append(Spacer(1, 0.3 * cm))
        return items

    def _findings_section(self, results, styles) -> list:
        findings = results.get("key_findings", [])
        if not findings:
            return []

        items = [Spacer(1, 0.4 * cm)]
        items.append(Paragraph("Key Findings", styles["section"]))
        items.append(HRFlowable(width="100%", thickness=0.5, color=ACCENT, spaceAfter=8))

        for i, finding in enumerate(findings, 1):
            items.append(Paragraph(f"  {i}.  {finding}", styles["bullet"]))

        return items

    def _footer_section(self, styles) -> list:
        items = [
            Spacer(1, 1 * cm),
            HRFlowable(width="100%", thickness=0.5, color=DIM_TEXT, spaceAfter=8),
            Paragraph(
                "Generated by OASIS Social Simulation Lab · Powered by CAMEL-AI OASIS Framework",
                ParagraphStyle(
                    "Footer",
                    fontName="Helvetica",
                    fontSize=7,
                    textColor=DIM_TEXT,
                    alignment=TA_CENTER,
                ),
            ),
        ]
        return items

    # ─── Table helper ─────────────────────────────────────────────────────

    def _make_table(self, data: list, col_widths: Optional[list] = None) -> Table:
        t = Table(data, colWidths=col_widths)
        style_commands = [
            ("BACKGROUND", (0, 0), (-1, 0), TABLE_HEADER_BG),
            ("TEXTCOLOR", (0, 0), (-1, 0), ACCENT),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 9),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [TABLE_ROW_BG, TABLE_ALT_BG]),
            ("TEXTCOLOR", (0, 1), (-1, -1), LIGHT_TEXT),
            ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 1), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.3, DIM_TEXT),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]
        t.setStyle(TableStyle(style_commands))
        return t
