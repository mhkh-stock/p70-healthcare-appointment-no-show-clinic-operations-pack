"""Charts for P70 (SAMPLE). Reads outputs written by metrics.py."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"
TEAL, AMBER, GREY = "#0f766e", "#d97706", "#64748b"


def _save(fig, name):
    fig.tight_layout()
    fig.savefig(OUT / name, dpi=150)
    plt.close(fig)
    return name


def build():
    seg = pd.read_csv(OUT / "no_show_by_segment_SAMPLE.csv")
    monthly = pd.read_csv(OUT / "monthly_trend_SAMPLE.csv")
    ob = pd.read_csv(OUT / "overbooking_simulation_SAMPLE.csv")
    summary = json.loads(
        (OUT / "clinic_operations_summary_SAMPLE.json").read_text())
    names = []

    lead = seg[seg["segment_type"] == "lead_band"]
    rem = summary["reminder_analysis"]
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    axes[0].bar(lead["segment"], lead["no_show_rate_pct"], color=TEAL)
    axes[0].set_title("No-show rate by lead time (SAMPLE)")
    axes[0].set_ylabel("% of attended + no-show")
    axes[0].tick_params(axis="x", rotation=30)
    labels = ["Reminder sent", "No reminder"]
    vals = [rem["reminder"]["no_show_rate_pct"],
            rem["no_reminder"]["no_show_rate_pct"]]
    axes[1].bar(labels, vals, color=[TEAL, AMBER])
    axes[1].set_title("Reminder vs none, booked >=1 day ahead\n"
                      "(raw gap is confounded - see method)")
    axes[1].set_ylabel("No-show %")
    for ax in axes:
        for bar in ax.patches:
            ax.annotate(f"{bar.get_height():.1f}%",
                        (bar.get_x() + bar.get_width() / 2,
                         bar.get_height()), ha="center", va="bottom")
    names.append(_save(fig, "no_show_lead_reminder_SAMPLE.png"))

    dept = seg[seg["segment_type"] == "department"].sort_values(
        "no_show_rate_pct")
    chan = seg[seg["segment_type"] == "channel"].sort_values(
        "no_show_rate_pct")
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    axes[0].barh(dept["segment"], dept["no_show_rate_pct"], color=TEAL)
    axes[0].set_title("No-show rate by department (SAMPLE)")
    axes[0].set_xlabel("%")
    axes[1].barh(chan["segment"], chan["no_show_rate_pct"], color=AMBER)
    axes[1].set_title("No-show rate by booking channel (SAMPLE)")
    axes[1].set_xlabel("%")
    names.append(_save(fig, "no_show_department_channel_SAMPLE.png"))

    fig, ax1 = plt.subplots(figsize=(9, 4))
    ax1.plot(monthly["segment"], monthly["no_show_rate_pct"],
             marker="o", color=TEAL, label="No-show %")
    ax1.set_ylabel("No-show %", color=TEAL)
    ax1.set_title("Monthly no-show rate and revenue lost (SAMPLE)")
    ax2 = ax1.twinx()
    ax2.bar(monthly["segment"], monthly["revenue_lost_pkr"] / 1000,
            color=GREY, alpha=0.35, label="Revenue lost (PKR 000)")
    ax2.set_ylabel("Revenue lost (PKR thousands)", color=GREY)
    names.append(_save(fig, "monthly_trend_SAMPLE.png"))

    fig, ax1 = plt.subplots(figsize=(9, 4))
    ax1.plot(ob["overbook_slots"], ob["expected_filled_slots"],
             marker="o", color=TEAL, label="Expected filled slots")
    ax1.plot(ob["overbook_slots"], ob["expected_idle_slots"],
             marker="s", color=GREY, label="Expected idle slots")
    ax1.set_xlabel("Extra slots overbooked per 20-slot session")
    ax1.set_ylabel("Slots")
    ax2 = ax1.twinx()
    ax2.plot(ob["overbook_slots"], ob["prob_overflow_2plus_pct"],
             marker="^", color=AMBER, label="P(overflow >= 2) %")
    ax2.axhline(10, color=AMBER, linestyle="--", linewidth=1)
    ax2.set_ylabel("P(overflow >= 2 patients) %", color=AMBER)
    ax1.set_title("Overbooking simulation, binomial model (SAMPLE)\n"
                  "dashed line = 10% risk rule")
    h1, l1 = ax1.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax1.legend(h1 + h2, l1 + l2, loc="center right", fontsize=8)
    names.append(_save(fig, "overbooking_simulation_SAMPLE.png"))
    return names


if __name__ == "__main__":
    print(build())
