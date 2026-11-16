#!/usr/bin/env python3
"""Draw midpoint figures from Milestone 3 CSVs. Values are household-weighted."""

import csv
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
CITY_ORDER = ["boston", "chicago", "los_angeles", "nyc", "seattle"]
CITY_LABELS = ["Boston", "Chicago", "Los Angeles", "New York City", "Seattle"]


def load_csv(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def main():
    summary = load_csv(HERE / "city_summary.csv")
    equity = load_csv(HERE / "equity_gaps.csv")

    scheduled = []
    static = []
    for city in CITY_ORDER:
        row = next(
            r
            for r in summary
            if r["city"] == city and r["scenario"] == "weekday_0800"
        )
        scheduled.append(100 * float(row["household_weighted_reachability"]))
        static.append(100 * float(row["household_weighted_static_reachability"]))

    income = []
    novehicle = []
    for city in CITY_ORDER:
        inc = next(
            r
            for r in equity
            if r["city"] == city
            and r["scenario"] == "weekday_0800"
            and r["variable"] == "median_household_income"
        )
        veh = next(
            r
            for r in equity
            if r["city"] == city
            and r["scenario"] == "weekday_0800"
            and r["variable"] == "no_vehicle_pct"
        )
        income.append(float(inc["high_minus_low_pp"]))
        novehicle.append(float(veh["high_minus_low_pp"]))

    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Helvetica", "Arial", "DejaVu Sans"],
            "font.size": 10,
            "axes.labelsize": 11,
            "axes.titlesize": 11,
            "xtick.labelsize": 9.5,
            "ytick.labelsize": 9.5,
            "legend.fontsize": 9.5,
            "axes.linewidth": 0.8,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
        }
    )

    x = np.arange(len(CITY_LABELS))
    width = 0.36
    color_a = "#3C6EAA"
    color_b = "#C47A3A"

    fig, ax = plt.subplots(figsize=(7.4, 4.2))
    ax.bar(x - width / 2, scheduled, width, label="Scheduled weekday 8 AM", color=color_a, edgecolor="none")
    ax.bar(x + width / 2, static, width, label="Static weekday", color=color_b, edgecolor="none")
    ax.set_ylabel("Reachable stops (%)")
    ax.set_xticks(x, CITY_LABELS)
    ax.set_ylim(0, 55)
    ax.yaxis.grid(True, linestyle=":", linewidth=0.7, alpha=0.8)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=False, loc="upper right")
    fig.tight_layout()
    fig.savefig(HERE / "reachability_comparison.pdf")
    fig.savefig(HERE / "reachability_comparison.png", dpi=300)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.4, 4.2))
    ax.bar(x - width / 2, income, width, label="Higher minus lower income", color=color_a, edgecolor="none")
    ax.bar(
        x + width / 2,
        novehicle,
        width,
        label="Higher minus lower no-vehicle share",
        color=color_b,
        edgecolor="none",
    )
    ax.axhline(0, color="0.35", linewidth=0.8)
    ax.set_ylabel("Reachability gap (percentage points)")
    ax.set_xticks(x, CITY_LABELS)
    ax.set_ylim(-15, 20)
    ax.yaxis.grid(True, linestyle=":", linewidth=0.7, alpha=0.8)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=False, loc="upper right")
    fig.tight_layout()
    fig.savefig(HERE / "equity_gaps.pdf")
    fig.savefig(HERE / "equity_gaps.png", dpi=300)
    plt.close(fig)

    print("scheduled 8am", [round(v, 2) for v in scheduled])
    print("static weekday", [round(v, 2) for v in static])
    print("income gap", [round(v, 2) for v in income])
    print("no-vehicle gap", [round(v, 2) for v in novehicle])


if __name__ == "__main__":
    main()
