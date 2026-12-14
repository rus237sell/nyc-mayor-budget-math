"""Do the mayor's affordability pledges add up? NYC FY2027 edition.

Compares the headline campaign pledges' published cost estimates against the
campaign's own revenue proposals and the city's enacted FY2027 budget.

All inputs are labeled estimates from published reporting (campaign claims and
independent analyst ranges), NOT enacted budget lines. The point is to test the
campaign's arithmetic on its own terms, not to assert what the city will spend.
"""

import csv
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------------------
# Sourced inputs (all $ in millions per year, FY2027 unless noted).
# Sources listed in SOURCES.md.
# ---------------------------------------------------------------------------
ADOPTED_BUDGET_FY27 = 125_800          # enacted FY2027 operating budget, $M
FY27_GAP_BEFORE_CLOSING = 5_400        # two-year gap figure reported at prelim, $M
NYC_HOUSEHOLDS = 3.1e6                 # approx households, for per-household framing

# Pledge costs: (low, high) estimates in $M/yr.
# Low = campaign's own figure; high = top of published analyst range.
# kind: "operating" (recurring budget pressure), "capital" (one-time/infra
# run-rate, not comparable to annual operating revenue), or "none" (no
# direct budget cost).
PLEDGES = [
    # (label, low, high, kind, note)
    ("Fare-free buses", 700, 800, "operating",
     "Campaign cited ~$700M/yr lost fare revenue; analysts up to ~$800M."),
    ("Universal childcare (6wk-5yr)", 5_900, 12_700, "operating",
     "Campaign estimate ~$5.9B; independent analyses range $2.5B-$12.7B."),
    ("City-owned grocery stores", 60, 60, "operating",
     "Campaign pilot: ~$60M/yr."),
    ("Dept. of Community Safety", 1_100, 1_100, "operating",
     "Campaign budgeted ~$1.1B/yr."),
    ("Rent freeze (rent-stabilized)", 0, 0, "none",
     "No direct budget cost; cost borne by landlords via forgone rent."),
    ("200k affordable units / 10 yrs", 10_000, 10_000, "capital",
     "Campaign: $100B over 10 years => ~$10B/yr run rate (mostly capital)."),
]

REVENUE = [
    # (label, estimate $M/yr, albany_required, note)
    ("Corp tax 7.5% -> 11.5%", 5_000, True,
     "Campaign estimate; requires Albany approval."),
    ("2% income tax on $1M+ earners", 4_000, True,
     "Campaign estimate; requires Albany approval."),
    ("Fines/waste collection", 1_000, False,
     "Campaign estimate."),
]


def annual_costs(kind=None):
    """(low, high) $M/yr summed over pledges, optionally filtered by kind."""
    items = [p for p in PLEDGES if kind is None or p[3] == kind]
    low = sum(p[1] for p in items)
    high = sum(p[2] for p in items)
    return low, high


def proposed_revenue(albany_required=None):
    """Total pledged revenue, optionally filtered by Albany-approval need."""
    items = [r for r in REVENUE if albany_required is None or r[2] == albany_required]
    return sum(r[1] for r in items)


def albany_outcome_totals():
    """(label, total pledged revenue $M) for each Albany outcome.

    City-controlled revenue (the fines/waste line) is in every total; the
    Albany lines are added only in the outcomes where Albany approves them.
    """
    city = proposed_revenue(albany_required=False)
    albany = {r[0]: r[1] for r in REVENUE if r[2]}
    corp = next(v for k, v in albany.items() if k.startswith("Corp tax"))
    income = next(v for k, v in albany.items() if "income tax" in k)
    return [
        ("Both Albany taxes approved", city + corp + income),
        ("Corp tax only", city + corp),
        ("Income tax only", city + income),
        ("Neither Albany tax approved", city),
    ]


def joint_sensitivity_rows(realization_cases=(100, 75, 50, 25)):
    """Albany outcome x revenue realization grid, operating-only costs.

    v3 tested Albany approval on its own and v5 tested realization on its
    own; the two risks can land together, so cross them: each Albany
    outcome's pledged total is collected at each realization rate and
    compared with operating-only costs. The break-even realization for an
    outcome is operating cost (campaign figure) over its pledged total --
    above 100% it is unreachable even if the approved taxes collect in
    full.
    """
    op_low, op_high = annual_costs(kind="operating")
    rows = []
    for label, base in albany_outcome_totals():
        breakeven = round(op_low / base * 100, 1)
        for pct in realization_cases:
            realized = base * pct // 100
            rows.append({
                "albany_outcome": label,
                "pledged_revenue_$M": base,
                "realization_%": pct,
                "realized_revenue_$M": realized,
                "coverage_of_operating_low_%": round(realized / op_low * 100, 1),
                "coverage_of_operating_high_%": round(realized / op_high * 100, 1),
                "gap_vs_operating_low_$M": realized - op_low,
                "covers_operating_low": "Yes" if realized >= op_low else "No",
                "breakeven_realization_%": breakeven,
                "note": (f"Break-even realization for this Albany outcome is "
                         f"{breakeven}% of its pledged total"
                         + (" (above 100%, so unreachable)."
                            if breakeven > 100 else ".")),
            })
    return rows


def childcare_case_list():
    """(label, childcare cost $M) across the full published range.

    Same four cases as the v4 sensitivity: analyst low ($2.5B, SOURCES.md),
    the campaign figure, the midpoint of the published range, and the
    analyst high.
    """
    childcare = next(p for p in PLEDGES if p[0].startswith("Universal childcare"))
    return [
        ("Analyst low", 2_500),
        ("Campaign figure", childcare[1]),
        ("Midpoint of published range", (2_500 + childcare[2]) // 2),
        ("Analyst high", childcare[2]),
    ]


def childcare_albany_rows():
    """Childcare cost x Albany outcome grid, operating-only costs.

    v4 varied childcare against the full pledged revenue and v3 varied
    Albany approval at campaign-figure costs; cross them: each childcare
    case's total operating cost (other operating pledges held at campaign
    figures) against each Albany outcome's revenue total. The break-even
    childcare cost for an outcome is its revenue minus the other operating
    pledges -- it can go negative, meaning that outcome cannot cover even
    the non-childcare operating pledges on its own.
    """
    op_low, _ = annual_costs(kind="operating")
    childcare = next(p for p in PLEDGES if p[0].startswith("Universal childcare"))
    other_operating = op_low - childcare[1]
    rows = []
    for label, total_rev in albany_outcome_totals():
        breakeven = total_rev - other_operating
        for case_label, cc_cost in childcare_case_list():
            total_op = other_operating + cc_cost
            rows.append({
                "albany_outcome": label,
                "total_revenue_$M": total_rev,
                "childcare_case": case_label,
                "childcare_cost_$M": cc_cost,
                "other_operating_$M": other_operating,
                "total_operating_$M": total_op,
                "coverage_%": round(total_rev / total_op * 100, 1),
                "gap_$M": total_rev - total_op,
                "covers_operating": "Yes" if total_rev >= total_op else "No",
                "breakeven_childcare_$M": breakeven,
                "note": (f"Break-even childcare cost for this Albany outcome "
                         f"is ${breakeven/1000:.2f}B"
                         + (" (negative: this revenue cannot cover even the "
                            "non-childcare operating pledges)."
                            if breakeven < 0 else ".")),
            })
    return rows


HOUSING_CAPITAL_TOTAL = 100_000  # $100B over 10 years, then the plan is done


def breakeven_horizon(high=False):
    """Years until cumulative pledged revenue catches cumulative total
    costs (operating pledges at campaign figures, or analyst high when
    high=True), or None if it never does.

    Every earlier cut is a single-year snapshot, but the pieces are not
    all the same kind of number: operating pledges and pledged revenue
    are recurring flows, while the housing plan is a finite $100B stock
    spent over 10 years. While the capital plan runs, total costs exceed
    revenue by $7.76B/yr on campaign figures even though operating costs
    alone are covered; after year 10 the annual operating surplus
    ($2.24B/yr) starts paying that down, and cumulative break-even
    arrives at 100,000 / (10,000 - 7,760) = 44.6 years. At analyst-high
    operating costs revenue never even covers the operating flows, so
    there is no break-even.
    """
    op_low, op_high = annual_costs(kind="operating")
    op = op_high if high else op_low
    surplus = proposed_revenue() - op
    if surplus <= 0:
        return None
    return round(HOUSING_CAPITAL_TOTAL / surplus, 1)


def term_rows(horizons=(1, 4, 10, 20, 50)):
    """Cumulative costs and revenue over multi-year horizons.

    Capital is capped at the $100B plan total (its $10B/yr run rate
    stops after year 10); operating costs and pledged revenue recur
    every year. Coverage of total costs is flat at the single-year
    figure while capital runs, then rises as the finished capital
    stock is spread over more years of revenue.
    """
    op_low, op_high = annual_costs(kind="operating")
    revenue = proposed_revenue()
    revenue_city = proposed_revenue(albany_required=False)
    capital_rate = next(p[1] for p in PLEDGES if p[3] == "capital")
    rows = []
    for years in horizons:
        capital = min(capital_rate * years, HOUSING_CAPITAL_TOTAL)
        total_low = op_low * years + capital
        total_high = op_high * years + capital
        cum_rev = revenue * years
        rows.append({
            "horizon_years": years,
            "cumulative_operating_low_$M": op_low * years,
            "cumulative_operating_high_$M": op_high * years,
            "cumulative_capital_$M": capital,
            "cumulative_total_low_$M": total_low,
            "cumulative_total_high_$M": total_high,
            "cumulative_pledged_revenue_$M": cum_rev,
            "cumulative_city_only_revenue_$M": revenue_city * years,
            "coverage_of_total_low_%": round(cum_rev / total_low * 100, 1),
            "coverage_of_total_high_%": round(cum_rev / total_high * 100, 1),
            "cumulative_gap_vs_total_low_$M": cum_rev - total_low,
            "breakeven_horizon_low_years": breakeven_horizon(),
            "breakeven_horizon_high_years": breakeven_horizon(high=True),
            "note": ("Capital is the finite $100B/10-yr housing plan "
                     "(capped at $100B); operating costs and pledged "
                     "revenue recur annually. Break-even horizon at "
                     "campaign figures is 44.6 years; at analyst-high "
                     "operating costs there is none."),
        })
    return rows


def dollars_per_household(amount_m):
    """$ per NYC household per year for an annual $M figure."""
    return round(amount_m * 1e6 / NYC_HOUSEHOLDS, 2)


def per_household_rows():
    """Per-household lens: every pledge, total and revenue line in
    $/household/yr (annual $M divided by ~3.1M households, SOURCES.md).

    Every earlier cut works in $B, which hides the scale for a resident.
    On this lens childcare alone (mid estimate $3,000/household) is 93%
    of all pledged revenue per household ($3,226), the housing run rate
    ($3,226) equals that revenue exactly, and city-controlled revenue
    is just $323/household against $2,503 of campaign-figure operating
    costs. Single-point lines (revenue, fixed-cost pledges) have
    low == high == mid.
    """
    rows = []
    for label, low, high, kind, _note in PLEDGES:
        rows.append({
            "item": label,
            "category": "pledge",
            "kind": kind,
            "low_$_per_household": dollars_per_household(low),
            "high_$_per_household": dollars_per_household(high),
            "mid_$_per_household": dollars_per_household((low + high) / 2),
        })
    op_low, op_high = annual_costs(kind="operating")
    cost_low, cost_high = annual_costs()
    aggregates = [
        ("Operating pledges (total)", "total", "operating", op_low, op_high),
        ("All pledges (total)", "total", "all", cost_low, cost_high),
        ("Pledged revenue (total)", "revenue", "all",
         proposed_revenue(), proposed_revenue()),
        ("Albany-dependent revenue", "revenue", "albany",
         proposed_revenue(albany_required=True),
         proposed_revenue(albany_required=True)),
        ("City-controlled revenue", "revenue", "city",
         proposed_revenue(albany_required=False),
         proposed_revenue(albany_required=False)),
    ]
    for label, category, kind, low, high in aggregates:
        rows.append({
            "item": label,
            "category": category,
            "kind": kind,
            "low_$_per_household": dollars_per_household(low),
            "high_$_per_household": dollars_per_household(high),
            "mid_$_per_household": dollars_per_household((low + high) / 2),
        })
    return rows


def share_of_budget(amount_m):
    """Percent of the enacted FY2027 budget ($125.8B) for a $M figure."""
    return round(amount_m / ADOPTED_BUDGET_FY27 * 100, 2)


def gap_multiple(amount_m):
    """Multiple of the $5.4B FY27 gap the city just closed, for a $M figure."""
    return round(amount_m / FY27_GAP_BEFORE_CLOSING, 2)


def budget_share_rows():
    """Budget-share lens: every pledge, total, shortfall and revenue
    line as a share of the enacted FY2027 budget, plus its mid estimate
    as a multiple of the $5.4B gap that budget had to close.

    Earlier cuts work in $B or $/household; neither says how big the
    pledges are next to the budget they would land in. On this lens
    all pledges at mid estimates are 16.86% of the $125.8B budget
    (14.12% at campaign figures, 19.60% at analyst high), pledged
    revenue is just 7.95%, and the housing run rate alone (7.95%)
    equals that entire revenue share. The campaign-figure shortfall
    ($7.76B) is 6.17% of the budget and 1.44x the $5.4B gap the
    enacted budget just closed; at analyst high it is 11.65% and
    2.71x that gap. Childcare's high estimate alone (10.10%) exceeds
    the whole pledged-revenue share.
    """
    rows = []
    for label, low, high, kind, _note in PLEDGES:
        mid = (low + high) / 2
        rows.append({
            "item": label,
            "category": "pledge",
            "kind": kind,
            "low_$M": low,
            "high_$M": high,
            "mid_$M": mid,
            "low_share_of_FY27_budget_%": share_of_budget(low),
            "high_share_of_FY27_budget_%": share_of_budget(high),
            "mid_share_of_FY27_budget_%": share_of_budget(mid),
            "mid_multiple_of_FY27_gap": gap_multiple(mid),
        })
    op_low, op_high = annual_costs(kind="operating")
    cost_low, cost_high = annual_costs()
    revenue = proposed_revenue()
    aggregates = [
        ("Operating pledges (total)", "total", "operating", op_low, op_high),
        ("All pledges (total)", "total", "all", cost_low, cost_high),
        ("All-pledge shortfall vs pledged revenue", "shortfall", "all",
         cost_low - revenue, cost_high - revenue),
        ("Pledged revenue (total)", "revenue", "all", revenue, revenue),
        ("Albany-dependent revenue", "revenue", "albany",
         proposed_revenue(albany_required=True),
         proposed_revenue(albany_required=True)),
        ("City-controlled revenue", "revenue", "city",
         proposed_revenue(albany_required=False),
         proposed_revenue(albany_required=False)),
    ]
    for label, category, kind, low, high in aggregates:
        mid = (low + high) / 2
        rows.append({
            "item": label,
            "category": category,
            "kind": kind,
            "low_$M": low,
            "high_$M": high,
            "mid_$M": mid,
            "low_share_of_FY27_budget_%": share_of_budget(low),
            "high_share_of_FY27_budget_%": share_of_budget(high),
            "mid_share_of_FY27_budget_%": share_of_budget(mid),
            "mid_multiple_of_FY27_gap": gap_multiple(mid),
        })
    return rows


def concentration_rows():
    """Concentration / uncertainty-attribution lens (v11).

    Every earlier cut totals the pledges; none asks how concentrated
    the total is, or which pledge owns the uncertainty. On mid
    estimates childcare is 82.96% of operating costs (76.03% at
    campaign figures, 86.63% at analyst high) and the top two
    operating pledges are 92.77%; the operating HHI is 7,024 (of
    10,000), far above the 2,500 'highly concentrated' threshold used
    for market concentration. The uncertainty is even more
    concentrated than the level: childcare's $6,800M low-to-high
    swing is 98.55% of both the operating and the total cost range,
    and fare-free buses supply the other 1.45% -- every other pledge
    is a single point estimate with no published range. All-pledge
    concentration is lower (HHI 4,185) only because the $10B/yr
    housing run rate (47.15% of the mid total) balances childcare
    (43.85%); the top two pledges are still 90.99% of all pledges.
    Non-operating pledges have no operating share (None).
    """
    op_low, op_high = annual_costs(kind="operating")
    cost_low, cost_high = annual_costs()
    op_mid = (op_low + op_high) / 2
    cost_mid = (cost_low + cost_high) / 2
    op_swing = op_high - op_low
    cost_swing = cost_high - cost_low
    rows = []
    for label, low, high, kind, _note in PLEDGES:
        mid = (low + high) / 2
        swing = high - low
        is_op = kind == "operating"
        rows.append({
            "item": label,
            "kind": kind,
            "low_$M": low,
            "high_$M": high,
            "mid_$M": mid,
            "swing_$M": swing,
            "share_of_operating_low_%": round(low / op_low * 100, 2) if is_op else None,
            "share_of_operating_high_%": round(high / op_high * 100, 2) if is_op else None,
            "share_of_operating_mid_%": round(mid / op_mid * 100, 2) if is_op else None,
            "share_of_all_mid_%": round(mid / cost_mid * 100, 2),
            "swing_share_of_operating_range_%": round(swing / op_swing * 100, 2),
            "swing_share_of_total_range_%": round(swing / cost_swing * 100, 2),
        })
    return rows


def concentration_summary():
    """HHI and top-N shares on mid estimates, operating and all pledges."""
    rows = concentration_rows()
    op = [r for r in rows if r["kind"] == "operating"]
    # HHI and top shares from unrounded mid shares, so they do not drift with the
    # 2-decimal rounding used for display in concentration.csv.
    op_mid_total = sum(r["mid_$M"] for r in op)
    all_mid_total = sum(r["mid_$M"] for r in rows)
    op_raw = sorted((r["mid_$M"] / op_mid_total * 100 for r in op),
                    reverse=True)
    all_raw = sorted((r["mid_$M"] / all_mid_total * 100 for r in rows),
                     reverse=True)
    return {
        "operating_hhi_mid": round(sum(s * s for s in op_raw), 1),
        "all_hhi_mid": round(sum(s * s for s in all_raw), 1),
        "operating_top1_share_%": round(op_raw[0], 2),
        "operating_top2_share_%": round(sum(op_raw[:2]), 2),
        "all_top1_share_%": round(all_raw[0], 2),
        "all_top2_share_%": round(sum(all_raw[:2]), 2),
        "pledges_with_a_published_range": sum(1 for r in rows if r["swing_$M"] > 0),
    }


def uplift_rows():
    """Required-revenue-uplift lens (v12).

    Earlier cuts ask whether pledged revenue covers the pledges
    (coverage, realization, Albany outcomes). None asks the inverse:
    by how much would each Albany outcome's revenue base have to grow
    -- beyond what was pledged -- to actually cover the costs? At mid
    estimates even full Albany approval needs a +12.1% uplift for
    operating pledges and +112.1% for all pledges; corp-only needs
    +86.8% / +253.5%, income-only +124.2% / +324.2%, and with neither
    tax the base would have to grow 11.2x for operating costs alone
    (21.2x for all pledges). Only one cell needs no uplift at all:
    both taxes approved against campaign-figure operating costs,
    which has a $2,240M surplus (-22.4%). A negative uplift is that
    surplus, expressed as a share of the outcome's base.
    """
    op_low, op_high = annual_costs(kind="operating")
    cost_low, cost_high = annual_costs()
    cases = [
        ("campaign", op_low, cost_low),
        ("mid", (op_low + op_high) / 2, (cost_low + cost_high) / 2),
        ("analyst_high", op_high, cost_high),
    ]
    rows = []
    for label, base in albany_outcome_totals():
        for case, op_cost, all_cost in cases:
            rows.append({
                "albany_outcome": label,
                "cost_case": case,
                "revenue_base_$M": base,
                "operating_cost_$M": op_cost,
                "operating_shortfall_$M": op_cost - base,
                "operating_uplift_%": round((op_cost - base) / base * 100, 2),
                "operating_multiple": round(op_cost / base, 2),
                "covers_operating": "Yes" if base >= op_cost else "No",
                "all_pledge_cost_$M": all_cost,
                "all_pledge_shortfall_$M": all_cost - base,
                "all_pledge_uplift_%": round((all_cost - base) / base * 100, 2),
                "all_pledge_multiple": round(all_cost / base, 2),
                "covers_all_pledges": "Yes" if base >= all_cost else "No",
            })
    return rows


def revenue_waterfall_rows():
    """Revenue waterfall / dependency lens (v13).

    Earlier cuts total the revenue or vary it by Albany outcome and
    realization; none shows the funding build step by step, or how
    concentrated the revenue side itself is. Adding the lines largest
    first: the corp tax alone ($5,000M) covers 44.60% of mid-estimate
    operating costs, corp + income ($9,000M) covers 80.29%, and even
    all three lines ($10,000M) reach only 89.21% of operating costs
    at mid estimates (47.15% of all pledges) -- a $1,210M operating
    residual remains after every pledged line is in. The revenue is
    as concentrated as the costs: three lines, shares 50/40/10, an
    HHI of 4,200, the top two (both Albany-dependent) at 90.00%, and
    the only city-controlled line at 10.00%. So the plan does not
    fail for lack of lines; it fails because the full stack still
    falls short at mid costs and 90% of the stack is one decision
    in Albany away.
    """
    op_low, op_high = annual_costs(kind="operating")
    cost_low, cost_high = annual_costs()
    op_mid = (op_low + op_high) / 2
    cost_mid = (cost_low + cost_high) / 2
    total = proposed_revenue()
    rows = [{
        "step": 0,
        "revenue_line": "No pledged revenue",
        "albany_required": "n/a",
        "amount_$M": 0,
        "cumulative_$M": 0,
        "share_of_pledged_%": 0.0,
        "cumulative_coverage_operating_mid_%": 0.0,
        "cumulative_coverage_all_mid_%": 0.0,
        "residual_operating_mid_$M": op_mid,
        "residual_all_mid_$M": cost_mid,
    }]
    cumulative = 0
    ordered = sorted(REVENUE, key=lambda r: r[1], reverse=True)
    for i, (label, amount, albany_required, _note) in enumerate(ordered, 1):
        cumulative += amount
        rows.append({
            "step": i,
            "revenue_line": label,
            "albany_required": "Yes" if albany_required else "No",
            "amount_$M": amount,
            "cumulative_$M": cumulative,
            "share_of_pledged_%": round(amount / total * 100, 2),
            "cumulative_coverage_operating_mid_%": round(cumulative / op_mid * 100, 2),
            "cumulative_coverage_all_mid_%": round(cumulative / cost_mid * 100, 2),
            "residual_operating_mid_$M": op_mid - cumulative,
            "residual_all_mid_$M": cost_mid - cumulative,
        })
    return rows


def revenue_concentration_summary():
    """HHI and top shares for the revenue lines, plus Albany split."""
    total = proposed_revenue()
    shares = sorted((r[1] / total * 100 for r in REVENUE), reverse=True)
    return {
        "revenue_hhi": round(sum(s * s for s in shares), 1),
        "revenue_top1_share_%": round(shares[0], 2),
        "revenue_top2_share_%": round(sum(shares[:2]), 2),
        "albany_share_%": round(proposed_revenue(albany_required=True) / total * 100, 2),
        "city_share_%": round(proposed_revenue(albany_required=False) / total * 100, 2),
        "revenue_lines": len(REVENUE),
    }


def main():
    cost_low, cost_high = annual_costs()
    revenue = proposed_revenue()

    # ---- new cut: operating-only costs vs Albany-dependency of revenue ----
    op_low, op_high = annual_costs(kind="operating")
    revenue_albany = proposed_revenue(albany_required=True)
    revenue_city = proposed_revenue(albany_required=False)

    scenario_rows = [
        {"scenario": "All pledges, campaign-figure costs",
         "cost_low_$M": cost_low, "cost_high_$M": cost_high,
         "revenue_$M": revenue,
         "coverage_low_%": round(revenue / cost_low * 100, 1),
         "coverage_high_%": round(revenue / cost_high * 100, 1),
         "note": "Baseline comparison."},
        {"scenario": "Operating-only pledges, campaign-figure costs",
         "cost_low_$M": op_low, "cost_high_$M": op_high,
         "revenue_$M": revenue,
         "coverage_low_%": round(revenue / op_low * 100, 1),
         "coverage_high_%": round(revenue / op_high * 100, 1),
         "note": "Excludes $100B/10-yr housing capital plan (not operating)."},
        {"scenario": "Operating-only pledges vs Albany-independent revenue only",
         "cost_low_$M": op_low, "cost_high_$M": op_high,
         "revenue_$M": revenue_city,
         "coverage_low_%": round(revenue_city / op_low * 100, 1),
         "coverage_high_%": round(revenue_city / op_high * 100, 1),
         "note": (f"City-controlled revenue is only the fines/waste line "
                   f"(${revenue_city/1000:.0f}B); the other "
                   f"${revenue_albany/1000:.0f}B needs Albany approval.")},
    ]
    scenario_path = os.path.join(HERE, "scenarios.csv")
    with open(scenario_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(scenario_rows[0].keys()))
        w.writeheader()
        w.writerows(scenario_rows)

    # ---- v3 cut: Albany partial-approval sensitivity (operating-only) ----
    # v2 treated Albany as all-or-nothing. In practice Albany could approve
    # one tax and not the other, so test each combination against the
    # operating-only cost range. City-controlled revenue is in every case.
    albany_items = {r[0]: r[1] for r in REVENUE if r[2]}
    corp_tax = next(v for k, v in albany_items.items() if k.startswith("Corp tax"))
    income_tax = next(v for k, v in albany_items.items() if "income tax" in k)
    albany_outcomes = [
        ("Both Albany taxes approved", corp_tax + income_tax),
        ("Corp tax only", corp_tax),
        ("Income tax only", income_tax),
        ("Neither Albany tax approved", 0),
    ]
    sensitivity_rows = []
    for label, albany_rev in albany_outcomes:
        total_rev = revenue_city + albany_rev
        sensitivity_rows.append({
            "albany_outcome": label,
            "albany_revenue_$M": albany_rev,
            "total_revenue_$M": total_rev,
            "coverage_of_operating_low_%": round(total_rev / op_low * 100, 1),
            "coverage_of_operating_high_%": round(total_rev / op_high * 100, 1),
            "gap_vs_operating_low_$M": total_rev - op_low,
            "gap_vs_operating_high_$M": total_rev - op_high,
            "note": ("Operating-only costs only; housing capital plan excluded."
                     if label != "Both Albany taxes approved" else
                     "Baseline Albany outcome from scenarios.csv."),
        })
    sensitivity_path = os.path.join(HERE, "sensitivity.csv")
    with open(sensitivity_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(sensitivity_rows[0].keys()))
        w.writeheader()
        w.writerows(sensitivity_rows)

    # Childcare is the swing item: its low-high range alone is almost the
    # entire width of the operating cost range.
    childcare = next(p for p in PLEDGES if p[0].startswith("Universal childcare"))
    childcare_swing = childcare[2] - childcare[1]
    operating_swing = op_high - op_low

    # ---- v4 cut: childcare cost sensitivity (operating-only) ----
    # v3 showed childcare drives the operating range, so test it across its
    # full published range ($2.5B analyst low in SOURCES.md to $12.7B high),
    # holding the other operating pledges at their campaign figures. The
    # break-even childcare cost is pledged revenue minus those other costs:
    # above it, even full pledged revenue cannot cover operating pledges.
    other_operating = op_low - childcare[1]
    childcare_cases = [
        ("Analyst low", 2_500),
        ("Campaign figure", childcare[1]),
        ("Midpoint of published range", (2_500 + childcare[2]) // 2),
        ("Analyst high", childcare[2]),
    ]
    breakeven_childcare = revenue - other_operating
    childcare_rows = []
    for label, cc_cost in childcare_cases:
        total_op = other_operating + cc_cost
        childcare_rows.append({
            "childcare_case": label,
            "childcare_cost_$M": cc_cost,
            "other_operating_$M": other_operating,
            "total_operating_$M": total_op,
            "coverage_full_pledged_%": round(revenue / total_op * 100, 1),
            "coverage_city_only_%": round(revenue_city / total_op * 100, 1),
            "gap_vs_full_pledged_$M": revenue - total_op,
            "childcare_share_of_operating_%": round(cc_cost / total_op * 100, 1),
            "note": (f"Other operating pledges held at campaign figures "
                     f"(${other_operating/1000:.2f}B); full pledged revenue "
                     f"${revenue/1000:.0f}B, city-controlled ${revenue_city/1000:.0f}B."),
        })
    childcare_path = os.path.join(HERE, "childcare_sensitivity.csv")
    with open(childcare_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(childcare_rows[0].keys()))
        w.writeheader()
        w.writerows(childcare_rows)

    # ---- v5 cut: revenue realization sensitivity ----
    # Costs carry a low-high range in this model but revenue is a single
    # campaign point estimate ($10B). Test what happens if the pledged
    # taxes collect less than estimated: realized revenue at 100/75/50/25%
    # of the campaign figure, against operating-only and total costs. The
    # break-even realization rate is the share of pledged revenue that
    # must actually materialize to cover a given cost level.
    realization_cases = [100, 75, 50, 25]
    breakeven_op_low = round(op_low / revenue * 100, 1)
    breakeven_op_high = round(op_high / revenue * 100, 1)
    breakeven_total_low = round(cost_low / revenue * 100, 1)
    revenue_rows = []
    for pct in realization_cases:
        realized = revenue * pct // 100
        revenue_rows.append({
            "realization_%": pct,
            "realized_revenue_$M": realized,
            "coverage_of_operating_low_%": round(realized / op_low * 100, 1),
            "coverage_of_operating_high_%": round(realized / op_high * 100, 1),
            "coverage_of_total_low_%": round(realized / cost_low * 100, 1),
            "gap_vs_operating_low_$M": realized - op_low,
            "note": (f"Break-even realization: {breakeven_op_low}% of pledged "
                     f"revenue covers operating costs at campaign figures; "
                     f"{breakeven_op_high}% would be needed at analyst high "
                     f"and {breakeven_total_low}% for all pledges at "
                     f"campaign figures (both above 100%, so unreachable)."),
        })
    revenue_path = os.path.join(HERE, "revenue_sensitivity.csv")
    with open(revenue_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(revenue_rows[0].keys()))
        w.writeheader()
        w.writerows(revenue_rows)

    # ---- v6 cut: joint Albany x realization sensitivity ----
    # v3 and v5 each varied one revenue risk at a time. Cross them: a
    # partial Albany approval that also under-collects is the realistic
    # downside, and no single-axis table shows how few combinations cover
    # even campaign-figure operating costs.
    joint_rows = joint_sensitivity_rows(realization_cases)
    joint_path = os.path.join(HERE, "joint_sensitivity.csv")
    with open(joint_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(joint_rows[0].keys()))
        w.writeheader()
        w.writerows(joint_rows)
    joint_covering = [r for r in joint_rows
                      if r["covers_operating_low"] == "Yes"]

    # ---- v7 cut: childcare cost x Albany outcome sensitivity ----
    # v6 crossed the two revenue risks; this crosses the biggest cost
    # risk (childcare's $2.5B-$12.7B range) against the revenue risk
    # (Albany approval). A partial Albany win that looks workable at
    # campaign-figure childcare may fail at the midpoint of the range.
    cc_albany_rows = childcare_albany_rows()
    cc_albany_path = os.path.join(HERE, "childcare_albany.csv")
    with open(cc_albany_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(cc_albany_rows[0].keys()))
        w.writeheader()
        w.writerows(cc_albany_rows)
    cc_albany_covering = [r for r in cc_albany_rows
                          if r["covers_operating"] == "Yes"]

    # ---- v8 cut: multi-year horizon (cumulative) ----
    # Every earlier cut is one year. Cumulate: operating costs and
    # revenue recur, but the housing plan is a finite $100B stock that
    # finishes after year 10, so the cumulative picture changes with
    # the horizon even though each single year looks the same.
    horizon_rows = term_rows()
    horizon_path = os.path.join(HERE, "horizon.csv")
    with open(horizon_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(horizon_rows[0].keys()))
        w.writeheader()
        w.writerows(horizon_rows)
    be_low = breakeven_horizon()
    be_high = breakeven_horizon(high=True)

    # ---- v9 cut: per-household lens ----
    # Every earlier cut is in $B. Divide pledges, totals and revenue by
    # the ~3.1M NYC households (SOURCES.md) so the scale reads per
    # resident household per year.
    hh_rows = per_household_rows()
    hh_path = os.path.join(HERE, "per_household.csv")
    with open(hh_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(hh_rows[0].keys()))
        w.writeheader()
        w.writerows(hh_rows)
    hh_by_item = {r["item"]: r for r in hh_rows}
    rev_hh = hh_by_item["Pledged revenue (total)"]["mid_$_per_household"]
    childcare_hh = next(r for r in hh_rows
                        if r["item"].startswith("Universal childcare"))
    housing_hh = next(r for r in hh_rows
                      if r["item"].startswith("200k affordable"))
    shortfall_low_hh = round(
        hh_by_item["All pledges (total)"]["low_$_per_household"] - rev_hh, 2)
    shortfall_high_hh = round(
        hh_by_item["All pledges (total)"]["high_$_per_household"] - rev_hh, 2)

    # ---- v10 cut: budget-share lens ----
    # Every earlier cut is in $B or $/household. Scale pledges, totals,
    # the shortfall and revenue against the enacted $125.8B FY2027
    # budget they would land in, and against the $5.4B gap that budget
    # had to close.
    bs_rows = budget_share_rows()
    bs_path = os.path.join(HERE, "budget_share.csv")
    with open(bs_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(bs_rows[0].keys()))
        w.writeheader()
        w.writerows(bs_rows)
    bs_by_item = {r["item"]: r for r in bs_rows}
    rev_share = bs_by_item["Pledged revenue (total)"][
        "mid_share_of_FY27_budget_%"]
    gap_share = share_of_budget(FY27_GAP_BEFORE_CLOSING)

    # ---- v11 cut: concentration / uncertainty attribution ----
    conc_rows = concentration_rows()
    conc_path = os.path.join(HERE, "concentration.csv")
    with open(conc_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(conc_rows[0].keys()))
        w.writeheader()
        w.writerows(conc_rows)
    conc = concentration_summary()
    conc_by_item = {r["item"]: r for r in conc_rows}
    cc_conc = conc_by_item["Universal childcare (6wk-5yr)"]

    # ---- v12 cut: required revenue uplift per Albany outcome ----
    up_rows = uplift_rows()
    up_path = os.path.join(HERE, "uplift.csv")
    with open(up_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(up_rows[0].keys()))
        w.writeheader()
        w.writerows(up_rows)
    up_mid = {r["albany_outcome"]: r for r in up_rows
              if r["cost_case"] == "mid"}

    # ---- v13 cut: revenue waterfall, largest line first ----
    wf_rows = revenue_waterfall_rows()
    wf_path = os.path.join(HERE, "waterfall.csv")
    with open(wf_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(wf_rows[0].keys()))
        w.writeheader()
        w.writerows(wf_rows)
    rev_conc = revenue_concentration_summary()

    fig5, ax5 = plt.subplots(figsize=(8, 3.8))
    rev_labels = [f"{r['realization_%']}%" for r in revenue_rows]
    rev_vals = [r["realized_revenue_$M"] / 1000 for r in revenue_rows]
    bars = ax5.bar(rev_labels, rev_vals, color="#1f4e79")
    for b, v in zip(bars, rev_vals):
        ax5.text(b.get_x() + b.get_width() / 2, v + 0.3, f"${v:.1f}B",
                 ha="center", va="bottom", fontsize=10)
    ax5.axhline(op_low / 1000, color="#b00020", linestyle="--", linewidth=1.5,
                label=f"Operating costs, campaign figure: ${op_low/1000:.1f}B")
    ax5.axhline(op_high / 1000, color="#7fa8c9", linestyle="--",
                linewidth=1.5,
                label=f"Operating costs, analyst high: ${op_high/1000:.1f}B")
    ax5.set_ylim(0, max(op_high / 1000, max(rev_vals)) * 1.18)
    ax5.set_xlabel("Share of pledged revenue actually collected")
    ax5.set_ylabel("Realized revenue ($B)")
    ax5.set_title("Pledged revenue at 100/75/50/25% realization\n"
                  "vs. operating-only pledge costs")
    ax5.legend(loc="upper right", fontsize=8)
    fig5.tight_layout()
    fig5.savefig(os.path.join(HERE, "results_revenue.png"), dpi=120)
    plt.close(fig5)

    # Heatmap of the joint grid: coverage of campaign-figure operating
    # costs (%) by Albany outcome (rows) x realization rate (columns).
    outcome_labels = [label for label, _ in albany_outcome_totals()]
    grid = [[next(r["coverage_of_operating_low_%"] for r in joint_rows
                  if r["albany_outcome"] == label
                  and r["realization_%"] == pct)
             for pct in realization_cases]
            for label in outcome_labels]
    fig6, ax6 = plt.subplots(figsize=(8, 4.2))
    im = ax6.imshow(grid, cmap="RdYlGn", vmin=0, vmax=130)
    ax6.set_xticks(range(len(realization_cases)))
    ax6.set_xticklabels([f"{p}% realized" for p in realization_cases])
    ax6.set_yticks(range(len(outcome_labels)))
    ax6.set_yticklabels([label.replace(" approved", "")
                         for label in outcome_labels], fontsize=9)
    for i, row in enumerate(grid):
        for j, v in enumerate(row):
            ax6.text(j, i, f"{v:.1f}%", ha="center", va="center",
                     fontsize=10, color="black" if v < 115 else "white")
    ax6.set_title("Coverage of campaign-figure operating costs ($7.8B)\n"
                  "by Albany outcome and revenue realization")
    fig6.colorbar(im, ax=ax6, label="Coverage (%)")
    fig6.tight_layout()
    fig6.savefig(os.path.join(HERE, "results_joint.png"), dpi=120)
    plt.close(fig6)

    # Heatmap of the childcare x Albany grid: coverage (%) of total
    # operating costs by Albany outcome (rows) x childcare case (columns).
    cc_case_labels = [label for label, _ in childcare_case_list()]
    cc_grid = [[next(r["coverage_%"] for r in cc_albany_rows
                     if r["albany_outcome"] == label
                     and r["childcare_case"] == case)
                for case in cc_case_labels]
               for label in outcome_labels]
    fig7, ax7 = plt.subplots(figsize=(8, 4.2))
    im7 = ax7.imshow(cc_grid, cmap="RdYlGn", vmin=0, vmax=230)
    ax7.set_xticks(range(len(cc_case_labels)))
    ax7.set_xticklabels([f"{label}\n(${cost/1000:.1f}B)"
                         for label, cost in childcare_case_list()], fontsize=9)
    ax7.set_yticks(range(len(outcome_labels)))
    ax7.set_yticklabels([label.replace(" approved", "")
                         for label in outcome_labels], fontsize=9)
    for i, row in enumerate(cc_grid):
        for j, v in enumerate(row):
            ax7.text(j, i, f"{v:.1f}%", ha="center", va="center",
                     fontsize=10, color="black" if v < 200 else "white")
    ax7.set_title("Coverage of operating costs by Albany outcome\n"
                  "and childcare cost case (other pledges at campaign figures)")
    fig7.colorbar(im7, ax=ax7, label="Coverage (%)")
    fig7.tight_layout()
    fig7.savefig(os.path.join(HERE, "results_childcare_albany.png"), dpi=120)
    plt.close(fig7)

    # Cumulative lines over 50 years: total costs (campaign and analyst
    # high) vs pledged revenue. The cost lines kink at year 10 when the
    # $100B housing plan finishes; the campaign line then converges on
    # revenue and crosses it at the 44.6-year break-even.
    years_x = list(range(0, 51))
    cap_series = [min(10_000 * y, HOUSING_CAPITAL_TOTAL) / 1000
                  for y in years_x]
    cum_cost_low = [(op_low * y) / 1000 + c
                    for y, c in zip(years_x, cap_series)]
    cum_cost_high = [(op_high * y) / 1000 + c
                     for y, c in zip(years_x, cap_series)]
    cum_rev_line = [revenue * y / 1000 for y in years_x]
    fig8, ax8 = plt.subplots(figsize=(8, 4.2))
    ax8.plot(years_x, cum_rev_line, color="#1f4e79", linewidth=2,
             label="Cumulative pledged revenue ($10B/yr)")
    ax8.plot(years_x, cum_cost_low, color="#b00020", linewidth=2,
             label="Cumulative total costs, campaign figures")
    ax8.plot(years_x, cum_cost_high, color="#7fa8c9", linewidth=2,
             label="Cumulative total costs, analyst high")
    ax8.axvline(10, color="gray", linestyle=":", linewidth=1.2)
    ax8.annotate("Housing plan complete\n(year 10)", (10, 60),
                 fontsize=8, color="gray")
    ax8.annotate(f"Break-even: year {be_low:.1f}", (be_low, revenue * be_low / 1000),
                 textcoords="offset points", xytext=(-92, 14), fontsize=9,
                 color="#b00020")
    ax8.set_xlabel("Years")
    ax8.set_ylabel("Cumulative $B")
    ax8.set_title("Cumulative pledged revenue vs total pledge costs\n"
                  "(capital plan finishes at year 10; operating flows recur)")
    ax8.legend(loc="upper left", fontsize=8)
    fig8.tight_layout()
    fig8.savefig(os.path.join(HERE, "results_horizon.png"), dpi=120)
    plt.close(fig8)

    # Per-household range chart: pledge low-high in $/household vs the
    # pledged-revenue line (also $/household).
    pledge_hh = [r for r in hh_rows if r["category"] == "pledge"]
    fig9, ax9 = plt.subplots(figsize=(9, 4.6))
    y9 = range(len(pledge_hh))
    ax9.barh(list(y9), [r["high_$_per_household"] for r in pledge_hh],
             color="#c9c9c9", label="High estimate")
    ax9.barh(list(y9), [r["low_$_per_household"] for r in pledge_hh],
             color="#1f4e79", label="Campaign figure")
    for i, r in enumerate(pledge_hh):
        ax9.text(r["high_$_per_household"] + 90, i,
                 f"${r['high_$_per_household']:,.0f}", va="center",
                 ha="left", fontsize=9)
    ax9.axvline(rev_hh, color="#b00020", linestyle="--", linewidth=1.5,
                label=f"Pledged revenue: ${rev_hh:,.0f}/household")
    ax9.set_xlim(0, max(r["high_$_per_household"] for r in pledge_hh) * 1.22)
    ax9.set_yticks(list(y9))
    ax9.set_yticklabels([r["item"].split(" (")[0] for r in pledge_hh],
                        fontsize=10)
    ax9.set_xlabel("Annual cost ($ per NYC household)")
    ax9.set_title("Pledge costs per household vs pledged revenue per household\n"
                  "(~3.1M households; estimates, not enacted spending)")
    ax9.legend(loc="lower right", fontsize=9)
    fig9.tight_layout()
    fig9.savefig(os.path.join(HERE, "results_per_household.png"), dpi=120)
    plt.close(fig9)

    # Budget-share chart: pledge low-high ranges as % of the FY27
    # budget, against the pledged-revenue share and the closed gap.
    pledge_bs = [r for r in bs_rows if r["category"] == "pledge"]
    fig10, ax10 = plt.subplots(figsize=(9, 4.6))
    y10 = range(len(pledge_bs))
    ax10.barh(list(y10),
              [r["high_share_of_FY27_budget_%"] for r in pledge_bs],
              color="#c9c9c9", label="High estimate")
    ax10.barh(list(y10),
              [r["low_share_of_FY27_budget_%"] for r in pledge_bs],
              color="#1f4e79", label="Campaign figure")
    for i, r in enumerate(pledge_bs):
        ax10.text(r["high_share_of_FY27_budget_%"] + 0.25, i,
                  f"{r['high_share_of_FY27_budget_%']:.2f}%", va="center",
                  ha="left", fontsize=9)
    ax10.axvline(rev_share, color="#b00020", linestyle="--", linewidth=1.5,
                 label=f"Pledged revenue: {rev_share:.2f}% of budget")
    ax10.axvline(gap_share, color="#555555", linestyle=":", linewidth=1.5,
                 label=f"FY27 gap just closed: {gap_share:.2f}% of budget")
    ax10.set_xlim(0, max(r["high_share_of_FY27_budget_%"]
                         for r in pledge_bs) * 1.22)
    ax10.set_yticks(list(y10))
    ax10.set_yticklabels([r["item"].split(" (")[0] for r in pledge_bs],
                         fontsize=10)
    ax10.set_xlabel("Annual cost (% of enacted FY2027 budget, $125.8B)")
    ax10.set_title("Pledge costs as a share of the FY2027 budget\n"
                   "(estimates, not enacted spending)")
    ax10.legend(loc="lower right", fontsize=9)
    fig10.tight_layout()
    fig10.savefig(os.path.join(HERE, "results_budget_share.png"), dpi=120)
    plt.close(fig10)

    # Concentration chart: operating pledges' mid share of operating
    # costs vs their share of the operating cost range (the swing).
    op_conc = [r for r in conc_rows if r["kind"] == "operating"]
    fig11, ax11 = plt.subplots(figsize=(9, 4.4))
    y11 = range(len(op_conc))
    ax11.barh(list(y11),
              [r["share_of_operating_mid_%"] for r in op_conc],
              color="#1f4e79", label="Share of operating costs (mid)")
    ax11.barh([i + 0.0 for i in y11],
              [r["swing_share_of_operating_range_%"] for r in op_conc],
              color="#b00020", alpha=0.45,
              label="Share of operating cost range")
    for i, r in enumerate(op_conc):
        ax11.text(max(r["share_of_operating_mid_%"],
                      r["swing_share_of_operating_range_%"]) + 2, i,
                  f"{r['share_of_operating_mid_%']:.1f}% / "
                  f"{r['swing_share_of_operating_range_%']:.1f}%",
                  va="center", ha="left", fontsize=9)
    ax11.set_xlim(0, 118)
    ax11.set_yticks(list(y11))
    ax11.set_yticklabels([r["item"].split(" (")[0] for r in op_conc],
                         fontsize=10)
    ax11.set_xlabel("Share (%) — level (mid) / uncertainty (low-to-high range)")
    ax11.set_title("Operating pledges are concentrated in one item\n"
                   "and so is their uncertainty (childcare, both times)")
    ax11.legend(loc="lower right", fontsize=9)
    fig11.tight_layout()
    fig11.savefig(os.path.join(HERE, "results_concentration.png"), dpi=120)
    plt.close(fig11)

    # Uplift chart: mid-case shortfall ($B) per Albany outcome for
    # operating and all pledges; negative is a surplus.
    fig12, ax12 = plt.subplots(figsize=(9, 4.4))
    labels12 = [label.replace(" approved", "").replace(" Albany tax", "")
                for label, _ in albany_outcome_totals()]
    x12 = range(len(labels12))
    op_short = [up_mid[label]["operating_shortfall_$M"] / 1000
                for label, _ in albany_outcome_totals()]
    all_short = [up_mid[label]["all_pledge_shortfall_$M"] / 1000
                 for label, _ in albany_outcome_totals()]
    ax12.bar([i - 0.2 for i in x12], op_short, width=0.4,
             color="#1f4e79", label="Operating pledges (mid)")
    ax12.bar([i + 0.2 for i in x12], all_short, width=0.4,
             color="#b00020", alpha=0.6, label="All pledges (mid)")
    ax12.axhline(0, color="black", linewidth=0.8)
    for i, v in enumerate(op_short):
        ax12.text(i - 0.2, v + (0.5 if v >= 0 else -1.2), f"${v:.1f}B",
                  ha="center", fontsize=8)
    for i, v in enumerate(all_short):
        ax12.text(i + 0.2, v + 0.5, f"${v:.1f}B", ha="center", fontsize=8)
    ax12.set_xticks(list(x12))
    ax12.set_xticklabels(labels12, fontsize=9)
    ax12.set_ylabel("Revenue shortfall at mid estimates ($B; <0 = surplus)")
    ax12.set_title("How much more revenue each Albany outcome needs\n"
                   "beyond what was pledged (mid cost estimates)")
    ax12.legend(loc="upper left", fontsize=9)
    fig12.tight_layout()
    fig12.savefig(os.path.join(HERE, "results_uplift.png"), dpi=120)
    plt.close(fig12)

    # Waterfall chart: cumulative revenue as each line is added,
    # against mid-estimate operating and all-pledge costs.
    fig13, ax13 = plt.subplots(figsize=(9, 4.4))
    wf_steps = [r["revenue_line"].split(" (")[0] for r in wf_rows]
    wf_cum = [r["cumulative_$M"] / 1000 for r in wf_rows]
    bars13 = ax13.bar(wf_steps, wf_cum, color="#1f4e79")
    for b, v in zip(bars13, wf_cum):
        ax13.text(b.get_x() + b.get_width() / 2, v + 0.4, f"${v:.1f}B",
                  ha="center", va="bottom", fontsize=9)
    op_mid_val = (op_low + op_high) / 2 / 1000
    all_mid_val = (cost_low + cost_high) / 2 / 1000
    ax13.axhline(op_mid_val, color="#b00020", linestyle="--", linewidth=1.5,
                 label=f"Operating pledges (mid): ${op_mid_val:.1f}B")
    ax13.axhline(all_mid_val, color="#555555", linestyle=":", linewidth=1.5,
                 label=f"All pledges (mid): ${all_mid_val:.1f}B")
    ax13.set_ylabel("Cumulative pledged revenue ($B)")
    ax13.set_title("The revenue stack, largest line first, still falls short\n"
                   "at mid cost estimates (residual $1.2B operating)")
    ax13.legend(loc="upper left", fontsize=9)
    fig13.tight_layout()
    fig13.savefig(os.path.join(HERE, "results_waterfall.png"), dpi=120)
    plt.close(fig13)

    fig4, ax4 = plt.subplots(figsize=(8, 3.8))
    cc_labels = [r["childcare_case"] for r in childcare_rows]
    cc_totals = [r["total_operating_$M"] / 1000 for r in childcare_rows]
    bars = ax4.bar(cc_labels, cc_totals, color="#1f4e79")
    for b, v in zip(bars, cc_totals):
        ax4.text(b.get_x() + b.get_width() / 2, v + 0.3, f"${v:.1f}B",
                 ha="center", va="bottom", fontsize=10)
    ax4.axhline(revenue / 1000, color="#b00020", linestyle="--", linewidth=1.5,
                label=f"Full pledged revenue: ${revenue/1000:.0f}B")
    ax4.axhline(revenue_city / 1000, color="#7fa8c9", linestyle="--",
                linewidth=1.5,
                label=f"City-controlled revenue only: ${revenue_city/1000:.0f}B")
    ax4.set_ylim(0, max(cc_totals) * 1.22)
    ax4.set_ylabel("Total operating pledge costs ($B)")
    ax4.set_title("Operating costs by childcare cost case\n"
                  "(other operating pledges at campaign figures)")
    ax4.legend(loc="upper left", fontsize=8)
    fig4.tight_layout()
    fig4.savefig(os.path.join(HERE, "results_childcare.png"), dpi=120)
    plt.close(fig4)

    fig3, ax3 = plt.subplots(figsize=(8, 3.8))
    sens_labels = [r["albany_outcome"].replace(" approved", "")
                   for r in sensitivity_rows]
    sens_rev = [r["total_revenue_$M"] / 1000 for r in sensitivity_rows]
    bars = ax3.barh(sens_labels[::-1], sens_rev[::-1], color="#1f4e79")
    for b, v in zip(bars, sens_rev[::-1]):
        ax3.text(v + 0.15, b.get_y() + b.get_height() / 2, f"${v:.0f}B",
                 va="center", fontsize=10)
    ax3.axvline(op_low / 1000, color="#b00020", linestyle="--", linewidth=1.5,
                label=f"Operating costs, campaign figure: ${op_low/1000:.1f}B")
    ax3.axvline(op_high / 1000, color="#7fa8c9", linestyle="--", linewidth=1.5,
                label=f"Operating costs, analyst high: ${op_high/1000:.1f}B")
    ax3.set_xlim(0, max(op_high / 1000, max(sens_rev)) * 1.18)
    ax3.set_xlabel("Annual revenue ($B)")
    ax3.set_title("Operating-only pledges: revenue by Albany outcome\n"
                  "(city-controlled $1B included in every bar)")
    ax3.legend(loc="lower right", fontsize=8)
    fig3.tight_layout()
    fig3.savefig(os.path.join(HERE, "results_sensitivity.png"), dpi=120)
    plt.close(fig3)

    # ---- new chart: operating-only costs vs city-controlled revenue ----
    fig2, ax2 = plt.subplots(figsize=(8, 3.4))
    cats = ["Operating pledge costs\n(campaign figure)", "Operating pledge costs\n(analyst high)",
            "City-controlled revenue\n(fines/waste)"]
    vals = [op_low / 1000, op_high / 1000, revenue_city / 1000]
    colors = ["#1f4e79", "#7fa8c9", "#b00020"]
    bars = ax2.bar(cats, vals, color=colors)
    for b, v in zip(bars, vals):
        ax2.text(b.get_x() + b.get_width() / 2, v + 0.15, f"${v:.1f}B",
                 ha="center", va="bottom", fontsize=10)
    ax2.set_ylim(0, max(vals) * 1.25)
    ax2.set_ylabel("Annual $B")
    ax2.set_title("Operating-only pledges vs revenue the city can control\n"
                  "(estimates, not enacted spending)")
    fig2.tight_layout()
    fig2.savefig(os.path.join(HERE, "results_operating.png"), dpi=120)
    plt.close(fig2)

    rows = []
    for label, low, high, kind, note in PLEDGES:
        rows.append({
            "item": label,
            "kind": kind,
            "cost_low_$M": low,
            "cost_high_$M": high,
            "mid_$M": (low + high) / 2,
            "share_of_FY27_budget_%": round(((low + high) / 2) / ADOPTED_BUDGET_FY27 * 100, 2),
            "note": note,
        })

    os.makedirs(HERE, exist_ok=True)
    csv_path = os.path.join(HERE, "results.csv")
    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    # ---- chart: pledge costs (low-high range) vs pledged revenue ----
    labels = [p[0].split(" (")[0] for p in PLEDGES]
    lows = [p[1] / 1000 for p in PLEDGES]          # $B
    highs = [p[2] / 1000 for p in PLEDGES]
    mids = [(p[1] + p[2]) / 2 / 1000 for p in PLEDGES]

    fig, ax = plt.subplots(figsize=(10, 5.2))
    y = range(len(labels))
    ax.barh(list(y), highs, color="#c9c9c9", label="High estimate")
    ax.barh(list(y), lows, color="#1f4e79", label="Campaign figure")
    for i, h in enumerate(highs):
        ax.text(h + 0.3, i, f"${h:.1f}B", va="center", ha="left", fontsize=9)
    ax.axvline(revenue / 1000, color="#b00020", linestyle="--", linewidth=1.5,
               label=f"Pledged new revenue: ${revenue/1000:.0f}B/yr")
    ax.set_xlim(0, max(highs) * 1.18)
    ax.set_yticks(list(y))
    ax.set_yticklabels(labels, fontsize=10)
    ax.set_xlabel("Annual cost ($B)")
    ax.set_title("NYC: pledged program costs (campaign figure vs analyst high)\n"
                 "vs. pledged new revenue — estimates, not enacted spending")
    ax.legend(loc="lower right", fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(HERE, "results.png"), dpi=120)
    plt.close(fig)

    # ---- printed findings ----
    print(f"Adopted FY2027 NYC budget:        ${ADOPTED_BUDGET_FY27/1000:.1f}B")
    print(f"Total pledged program cost range: ${cost_low/1000:.1f}B - ${cost_high/1000:.1f}B/yr")
    print(f"Pledged new revenue:             ${revenue/1000:.0f}B/yr")
    print()
    for scenario, cost in (("campaign-figure costs", cost_low),
                           ("analyst-high costs", cost_high)):
        gap = revenue - cost
        print(f"{scenario}: revenue {'covers' if gap >= 0 else 'short by'} "
              f"${abs(gap)/1000:.1f}B "
              f"({'surplus' if gap >= 0 else 'deficit'} {abs(gap)/revenue*100:.0f}% of pledged revenue)")
    print()
    print(f"Pledges as share of FY27 budget: {cost_low/ADOPTED_BUDGET_FY27*100:.1f}% - "
          f"{cost_high/ADOPTED_BUDGET_FY27*100:.1f}%")
    print(f"Reported gap being closed (FY27): ${FY27_GAP_BEFORE_CLOSING/1000:.1f}B "
          f"({FY27_GAP_BEFORE_CLOSING/ADOPTED_BUDGET_FY27*100:.1f}% of budget)")
    print(f"Mid-estimate pledge cost per NYC household: "
          f"${(cost_low + cost_high)/2*1e6/NYC_HOUSEHOLDS:,.0f}/yr")
    print()
    print("Albany dependency: the two biggest revenue items (corp tax + income surcharge,")
    print(f"${(5000+4000)/1000:.0f}B of the ${revenue/1000:.0f}B) require state approval.")
    print()
    print("--- Operating-only cut (excludes $100B/10-yr housing capital plan) ---")
    print(f"Operating pledge costs:              ${op_low/1000:.1f}B - ${op_high/1000:.1f}B/yr")
    print(f"City-controlled revenue (no Albany): ${revenue_city/1000:.0f}B/yr")
    op_gap = revenue_city - op_low
    print(f"Operating programs vs city-controlled revenue alone: short by "
          f"${abs(op_gap)/1000:.1f}B on campaign figures "
          f"(covers {revenue_city/op_low*100:.0f}% of operating costs)")
    print(f"Albany-dependent share of pledged revenue: "
          f"{revenue_albany/revenue*100:.0f}% "
          f"(${revenue_albany/1000:.0f}B of ${revenue/1000:.0f}B)")
    print(f"Operating cost per NYC household: "
          f"${(op_low + op_high)/2*1e6/NYC_HOUSEHOLDS:,.0f}/yr (mid estimate)")
    print()
    print("--- Albany partial-approval sensitivity (operating-only) ---")
    for r in sensitivity_rows:
        print(f"{r['albany_outcome']}: ${r['total_revenue_$M']/1000:.0f}B revenue "
              f"covers {r['coverage_of_operating_low_%']:.0f}% of campaign-figure "
              f"operating costs, {r['coverage_of_operating_high_%']:.0f}% at analyst high")
    print(f"Childcare swing: ${childcare_swing/1000:.1f}B low-to-high is "
          f"{childcare_swing/operating_swing*100:.0f}% of the "
          f"${operating_swing/1000:.1f}B operating cost range — "
          f"one pledge drives nearly all the uncertainty.")
    print()
    print("--- Childcare cost sensitivity (operating-only) ---")
    for r in childcare_rows:
        print(f"{r['childcare_case']}: childcare ${r['childcare_cost_$M']/1000:.1f}B "
              f"-> operating ${r['total_operating_$M']/1000:.1f}B; full pledged "
              f"revenue covers {r['coverage_full_pledged_%']:.0f}%, "
              f"city-controlled only {r['coverage_city_only_%']:.0f}%")
    print(f"Break-even childcare cost: ${breakeven_childcare/1000:.2f}B — above "
          f"that, even the full ${revenue/1000:.0f}B pledged revenue cannot "
          f"cover the operating pledges.")
    print()
    print("--- Revenue realization sensitivity ---")
    for r in revenue_rows:
        print(f"{r['realization_%']}% realized: ${r['realized_revenue_$M']/1000:.1f}B "
              f"covers {r['coverage_of_operating_low_%']:.0f}% of campaign-figure "
              f"operating costs, {r['coverage_of_operating_high_%']:.0f}% at "
              f"analyst high, {r['coverage_of_total_low_%']:.0f}% of all pledges")
    print(f"Break-even realization: {breakeven_op_low:.1f}% of pledged revenue "
          f"must materialize to cover operating costs at campaign figures; "
          f"at 75% realization the operating surplus flips to a "
          f"${abs(revenue_rows[1]['gap_vs_operating_low_$M'])/1000:.2f}B gap. "
          f"Analyst-high operating costs need {breakeven_op_high:.1f}% and "
          f"all pledges need {breakeven_total_low:.1f}% — both unreachable.")
    print()
    print("--- Joint Albany x realization sensitivity (operating-only) ---")
    for label, base in albany_outcome_totals():
        cells = [r for r in joint_rows if r["albany_outcome"] == label]
        covers = ", ".join(
            f"{r['realization_%']}% -> {r['coverage_of_operating_low_%']:.1f}%"
            for r in cells)
        print(f"{label} (pledged ${base/1000:.0f}B, break-even "
              f"realization {cells[0]['breakeven_realization_%']:.1f}%): {covers}")
    print(f"Only {len(joint_covering)} of {len(joint_rows)} combinations cover "
          f"campaign-figure operating costs: both taxes approved and "
          f"collected in full. Every partial-approval outcome needs more "
          f"than 100% realization to break even, and the joint downside "
          f"(neither tax, 25% realized) collects "
          f"${joint_rows[-1]['realized_revenue_$M']/1000:.2f}B against "
          f"${op_low/1000:.1f}B of operating costs "
          f"({joint_rows[-1]['coverage_of_operating_low_%']:.1f}% coverage).")
    print()
    print("--- Childcare cost x Albany outcome sensitivity (operating-only) ---")
    for label, total_rev in albany_outcome_totals():
        cells = [r for r in cc_albany_rows if r["albany_outcome"] == label]
        covers = ", ".join(
            f"{r['childcare_case']} -> {r['coverage_%']:.1f}%"
            for r in cells)
        print(f"{label} (revenue ${total_rev/1000:.0f}B, break-even "
              f"childcare ${cells[0]['breakeven_childcare_$M']/1000:.2f}B): "
              f"{covers}")
    print(f"Only {len(cc_albany_covering)} of {len(cc_albany_rows)} "
          f"combinations cover operating costs. Partial Albany wins cover "
          f"only at the analyst-low childcare cost, and with neither tax "
          f"the break-even childcare cost is negative "
          f"(${cc_albany_rows[-1]['breakeven_childcare_$M']/1000:.2f}B): "
          f"city-controlled revenue cannot cover even the "
          f"${other_operating/1000:.2f}B of non-childcare operating pledges.")
    print()
    print("--- Multi-year horizon (cumulative; capital capped at $100B) ---")
    for r in horizon_rows:
        print(f"{r['horizon_years']:>2} yrs: total costs "
              f"${r['cumulative_total_low_$M']/1000:.1f}B-"
              f"${r['cumulative_total_high_$M']/1000:.1f}B vs pledged "
              f"revenue ${r['cumulative_pledged_revenue_$M']/1000:.1f}B "
              f"(covers {r['coverage_of_total_low_%']:.1f}% at campaign "
              f"figures; cumulative gap "
              f"${r['cumulative_gap_vs_total_low_$M']/1000:.1f}B)")
    print(f"Break-even horizon: cumulative revenue catches cumulative "
          f"total costs only in year {be_low:.1f} on campaign figures -- "
          f"the cumulative gap peaks at $77.6B in year 10 when the "
          f"housing plan finishes, then the $2.2B/yr operating surplus "
          f"pays it down. At analyst-high operating costs there is no "
          f"break-even horizon (revenue never covers even the "
          f"operating flows, so the gap grows every year). City-only "
          f"revenue never covers cumulative operating costs at any "
          f"horizon ($10.0B over 10 years vs $77.6B).")
    print()
    print("--- Per-household lens (~3.1M households) ---")
    for r in hh_rows:
        print(f"{r['item']}: ${r['low_$_per_household']:,.2f}-"
              f"${r['high_$_per_household']:,.2f}/household/yr "
              f"(mid ${r['mid_$_per_household']:,.2f})")
    print(f"Childcare alone at its mid estimate "
          f"(${childcare_hh['mid_$_per_household']:,.0f}/household) is "
          f"{childcare_hh['mid_$_per_household']/rev_hh*100:.0f}% of all "
          f"pledged revenue per household (${rev_hh:,.0f}), and the "
          f"housing run rate (${housing_hh['mid_$_per_household']:,.0f}) "
          f"equals that revenue line exactly. The all-pledge shortfall "
          f"is ${shortfall_low_hh:,.0f}/household/yr on campaign figures "
          f"and ${shortfall_high_hh:,.0f} at analyst high; city-controlled "
          f"revenue is just "
          f"${hh_by_item['City-controlled revenue']['mid_$_per_household']:,.0f}"
          f"/household against "
          f"${hh_by_item['Operating pledges (total)']['low_$_per_household']:,.0f} "
          f"of campaign-figure operating costs.")
    print()
    print("--- Budget-share lens (enacted FY27 budget $125.8B; gap $5.4B) ---")
    for r in bs_rows:
        print(f"{r['item']}: {r['low_share_of_FY27_budget_%']:.2f}%-"
              f"{r['high_share_of_FY27_budget_%']:.2f}% of FY27 budget "
              f"(mid {r['mid_share_of_FY27_budget_%']:.2f}%, "
              f"{r['mid_multiple_of_FY27_gap']:.2f}x the FY27 gap)")
    print(f"All pledges at mid estimates are "
          f"{bs_by_item['All pledges (total)']['mid_share_of_FY27_budget_%']:.2f}% "
          f"of the budget against pledged revenue at {rev_share:.2f}%; the "
          f"housing run rate alone ({bs_by_item['200k affordable units / 10 yrs']['mid_share_of_FY27_budget_%']:.2f}%) "
          f"equals that entire revenue share, and childcare at analyst "
          f"high ({bs_by_item['Universal childcare (6wk-5yr)']['high_share_of_FY27_budget_%']:.2f}%) "
          f"exceeds it. The campaign-figure shortfall is "
          f"{bs_by_item['All-pledge shortfall vs pledged revenue']['low_share_of_FY27_budget_%']:.2f}% "
          f"of the budget, "
          f"{gap_multiple(bs_by_item['All-pledge shortfall vs pledged revenue']['low_$M']):.2f}x "
          f"the $5.4B gap the enacted budget just closed.")
    print()
    print("--- Concentration / uncertainty attribution (mid estimates) ---")
    for r in conc_rows:
        op_share = r["share_of_operating_mid_%"]
        print(f"{r['item']}: {r['share_of_all_mid_%']:.2f}% of all pledges, "
              f"{'%.2f' % op_share if op_share is not None else 'n/a'}% of "
              f"operating costs, swing ${r['swing_$M']/1000:.1f}B "
              f"({r['swing_share_of_operating_range_%']:.2f}% of the "
              f"operating range)")
    print(f"Childcare is {cc_conc['share_of_operating_mid_%']:.2f}% of "
          f"operating costs at mid estimates "
          f"({cc_conc['share_of_operating_low_%']:.2f}% at campaign "
          f"figures, {cc_conc['share_of_operating_high_%']:.2f}% at "
          f"analyst high) and owns "
          f"{cc_conc['swing_share_of_operating_range_%']:.2f}% of the "
          f"operating cost range; operating HHI is "
          f"{conc['operating_hhi_mid']:,.1f} and the top two operating "
          f"pledges are {conc['operating_top2_share_%']:.2f}% of "
          f"operating costs. Only "
          f"{conc['pledges_with_a_published_range']} of 6 pledges carry "
          f"a published low-to-high range at all.")
    print()
    print("--- Required revenue uplift (mid cost estimates) ---")
    for label, _base in albany_outcome_totals():
        r = up_mid[label]
        print(f"{label}: operating shortfall "
              f"${r['operating_shortfall_$M']/1000:.2f}B "
              f"({r['operating_uplift_%']:+.1f}% uplift, "
              f"{r['operating_multiple']:.2f}x the base); all pledges "
              f"${r['all_pledge_shortfall_$M']/1000:.2f}B "
              f"({r['all_pledge_uplift_%']:+.1f}%, "
              f"{r['all_pledge_multiple']:.2f}x)")
    print(f"Even with both taxes approved, mid-estimate operating "
          f"costs need "
          f"{up_mid['Both Albany taxes approved']['operating_uplift_%']:+.1f}% "
          f"more revenue than pledged, and all pledges need "
          f"{up_mid['Both Albany taxes approved']['all_pledge_uplift_%']:+.1f}%. "
          f"The only no-uplift cell in the grid is both taxes against "
          f"campaign-figure operating costs.")
    print()
    print("--- Revenue waterfall / dependency (mid cost estimates) ---")
    for r in wf_rows[1:]:
        print(f"Step {r['step']}: +{r['revenue_line']} "
              f"${r['amount_$M']/1000:.1f}B -> cumulative "
              f"${r['cumulative_$M']/1000:.1f}B covers "
              f"{r['cumulative_coverage_operating_mid_%']:.2f}% of "
              f"operating (mid), "
              f"{r['cumulative_coverage_all_mid_%']:.2f}% of all pledges; "
              f"residual operating "
              f"${r['residual_operating_mid_$M']/1000:.2f}B")
    print(f"Revenue concentration: {rev_conc['revenue_lines']} lines, "
          f"HHI {rev_conc['revenue_hhi']:,.1f}, top line "
          f"{rev_conc['revenue_top1_share_%']:.2f}%, top two "
          f"{rev_conc['revenue_top2_share_%']:.2f}% (both Albany), "
          f"city-controlled just {rev_conc['city_share_%']:.2f}%. Even "
          f"the full stack leaves a "
          f"${wf_rows[-1]['residual_operating_mid_$M']/1000:.2f}B "
          f"operating residual at mid estimates.")
    print("Sources: SOURCES.md (results.csv, scenarios.csv, sensitivity.csv,")
    print("childcare_sensitivity.csv, revenue_sensitivity.csv,")
    print("joint_sensitivity.csv, childcare_albany.csv, horizon.csv,")
    print("per_household.csv, budget_share.csv, concentration.csv, uplift.csv, waterfall.csv, results.png, results_operating.png,")
    print("results_sensitivity.png,")
    print("results_childcare.png, results_revenue.png, results_joint.png,")
    print("results_childcare_albany.png, results_horizon.png,")
    print("results_per_household.png, results_budget_share.png,")
    print("results_concentration.png, results_uplift.png, results_waterfall.png written).")


if __name__ == "__main__":
    main()
