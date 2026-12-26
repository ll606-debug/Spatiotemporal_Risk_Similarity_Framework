"""
Batch What-If Agent: peer-risk benchmark
========================================
Runs the Group-Level What-If & Intervention analysis for every Campus Type x Year
combination. Scenario targets are the best value of each metric among *similar
schools*: schools in the same year, in a campus type with the same first digit (11, 12 and
13 together), whose risk_score is within +/- BAND of the group's average risk_score
(default 0.10 risk points on the 0-100 scale).

Data: phase3_predictions_ST_LLM_SIM_WGHTS_ST_FEATURE_IMP2.xlsx, sheet full_dataset.
Reuses batch_whatif_agent_similarity_scores_v2.py (LLM, validation, output layout) and
writes to Batch_results_PeerRisk/. Each group folder also gets peers.csv, and the batch
root gets peer_summary.csv (peer count and risk range per group).

Peer pool rules
---------------
- Reference risk: mean risk_score of the campus-type x year group.
- Peers: all campuses in the same year whose campus type has the same first digit as the
  group's (unless --any-type) with |risk_score - reference| <= band. Group members inside
  the band are included.
- If fewer than --min-peers fall inside the band, the band widens to the smallest width that
  holds --min-peers campuses (the nearest ones by risk distance). The width actually used is
  logged as band_used in peer_summary.csv, with expanded_to_nearest=True.
- Best value: max for higher-is-better metrics, min for dropout / retention / equity gap.

Usage
-----
    $env:GEMINI_API_KEY = Read-Host "Gemini API key"
    python batch_whatif_agent_peer_risk.py
    python batch_whatif_agent_peer_risk.py --types 11 12 --years 2023 --band 0.10
    python batch_whatif_agent_peer_risk.py --any-type --resume
All other options (--llm, --model, --outdir, --types, --years, --resume) are those of the v2 script.
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import batch_whatif_agent_similarity_scores_v2 as v2

PROJECT_DIR = Path(__file__).resolve().parent
DEFAULT_DATA = PROJECT_DIR / "phase3_predictions_ST_LLM_SIM_WGHTS_ST_FEATURE_IMP2.xlsx"
DEFAULT_SHEET = "full_dataset"
RISK_COL, YEAR_COL, TYPE_COL, CAMPUS_COL = "risk_score", "year", "Campus_Type", "Campus"


def type_family(campus_type):
    """First digit of a campus type code (11.0 -> '1'); None when missing."""
    return None if pd.isna(campus_type) else str(int(campus_type))[0]


def find_peers(df, year, reference_risk, band=0.10, family=None, min_peers=3):
    """Return (peers, expanded): campuses in `year` whose risk is within +/- band of the reference.

    `family` limits the pool to campus types whose first digit matches.
    """
    pool = df[(df[YEAR_COL] == year) & df[RISK_COL].notna()]
    if family is not None:
        pool = pool[pool[TYPE_COL].map(type_family) == family]
    gap = (pool[RISK_COL] - reference_risk).abs()
    inside = pool[gap <= band + 1e-9]
    if len(inside) >= min_peers or len(pool) <= len(inside):
        return inside.assign(risk_gap=gap[inside.index]), False
    nearest = gap.nsmallest(min_peers).index
    return pool.loc[nearest].assign(risk_gap=gap[nearest]), True


def group_reference(group):
    return float(pd.to_numeric(group[RISK_COL], errors="coerce").mean())


def make_mode(df, band=0.10, same_family=True, min_peers=5):
    """Build the v2 TargetMode whose targets are the best peer values."""

    def peer_risk_targets(group):
        reference = group_reference(group)
        if not np.isfinite(reference):
            return v2.best_group_targets(group)
        family = type_family(group[TYPE_COL].iloc[0]) if same_family else None
        peers, _ = find_peers(df, group[YEAR_COL].iloc[0], reference, band, family, min_peers)
        targets = v2.best_group_targets(peers)
        return targets or v2.best_group_targets(group)

    scope = "campus types with the same first digit" if same_family else "any campus type"
    widening = f"widened to the nearest {min_peers} peers when fewer fall inside"
    return v2.TargetMode(
        name=f"peer_risk_pm{band:g}_min{min_peers}_{'type_digit' if same_family else 'any_type'}",
        target_fn=peer_risk_targets,
        benchmark_label="best among risk-similar peers",
        benchmark_header=(
            f"Best value per metric among peer schools in the same year ({scope}) whose risk_score is within "
            f"+/-{band:g} of this group's average risk_score ({widening}); each may come from a different campus"
        ),
        scenario_note=(
            f"independent best values among peer schools with risk_score within +/-{band:g} of the group average "
            f"(same year; {widening}); they may come from different campuses"
        ),
        strategy=(
            f"Best value per metric among same-year peer schools ({scope}) with risk_score within "
            f"+/-{band:g} of the group average ({widening})"
        ),
    )


def write_peer_logs(df, out_root, band, same_family, min_peers):
    """Write peers.csv into each completed group folder and peer_summary.csv at the batch root."""
    rows = []
    for summary_path in sorted(Path(out_root).glob("CampusType_*/summary.json")):
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        if summary.get("status") != "ok":
            continue
        type_code, year = summary["campus_type_code"], int(summary["year"])
        group = df[(df[TYPE_COL] == type_code) & (df[YEAR_COL] == year)]
        reference = group_reference(group)
        peers, expanded = find_peers(df, year, reference, band, type_family(type_code) if same_family else None, min_peers)
        peers[[CAMPUS_COL, TYPE_COL, YEAR_COL, RISK_COL, "risk_gap"]].sort_values("risk_gap").to_csv(
            summary_path.parent / "peers.csv", index=False
        )
        rows.append({
            "campus_type_code": type_code,
            "year": year,
            "group_campuses": len(group),
            "reference_risk": round(reference, 4),
            "peer_count": len(peers),
            "band_used": round(float(peers["risk_gap"].max()), 4) if len(peers) else None,
            "peer_risk_min": peers[RISK_COL].min() if len(peers) else None,
            "peer_risk_max": peers[RISK_COL].max() if len(peers) else None,
            "expanded_to_nearest": expanded,
        })
    if rows:
        pd.DataFrame(rows).to_csv(Path(out_root) / "peer_summary.csv", index=False)
    return rows


def main():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--data", default=str(DEFAULT_DATA), help="Workbook with the risk index")
    parser.add_argument("--sheet", default=DEFAULT_SHEET, help="Sheet to read. Default: full_dataset")
    parser.add_argument("--band", type=float, default=0.10, help="Peer risk_score half-width. Default: 0.10")
    parser.add_argument("--any-type", action="store_true",
                        help="Do not restrict peers to campus types sharing the group's first digit")
    parser.add_argument("--min-peers", type=int, default=5, help="Minimum peers before widening. Default: 5")
    own, rest = parser.parse_known_args()
    outdir_parser = argparse.ArgumentParser(add_help=False)
    outdir_parser.add_argument("--outdir", default=str(PROJECT_DIR / "Batch_results_PeerRisk"))
    outdir = outdir_parser.parse_known_args(rest)[0].outdir

    if "-h" in rest or "--help" in rest:
        print(__doc__)
        sys.argv = [sys.argv[0], "--help"]
        v2.main()
    df = pd.read_excel(own.data, sheet_name=own.sheet)
    df[RISK_COL] = pd.to_numeric(df[RISK_COL], errors="coerce")
    print(f"Peer-risk benchmark: band=+/-{own.band:g}, scope={'any type' if own.any_type else 'same first digit'}, "
          f"min_peers={own.min_peers}")

    sys.argv = [sys.argv[0]] + rest
    v2.main(
        mode=make_mode(df, own.band, not own.any_type, own.min_peers),
        default_outdir=PROJECT_DIR / "Batch_results_PeerRisk",
        description="Batch What-If Agent: best values among risk-similar peer schools",
        dataset=df,
    )
    rows = write_peer_logs(df, outdir, own.band, not own.any_type, own.min_peers)
    expanded = sum(r["expanded_to_nearest"] for r in rows)
    print(f"Peer logs: {len(rows)} groups, {expanded} widened to nearest {own.min_peers} peers -> {outdir}")


if __name__ == "__main__":
    main()
