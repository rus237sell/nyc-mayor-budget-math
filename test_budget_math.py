"""Unit tests for budget_math: sourced totals, the v6 joint grid,
the v7 childcare x Albany grid, the v8 horizon cut, the v9
per-household lens, the v10 budget-share lens, and the v11
concentration / uncertainty-attribution lens.

Run: python3 -m unittest test_budget_math -v
"""

import unittest

import budget_math as bm


class TestSourcedTotals(unittest.TestCase):
    def test_operating_costs(self):
        # 700 + 5,900 + 60 + 1,100 campaign; high adds 100 (buses)
        # and 6,800 (childcare).
        self.assertEqual(bm.annual_costs(kind="operating"), (7_760, 14_660))

    def test_total_costs_include_capital(self):
        self.assertEqual(bm.annual_costs(), (17_760, 24_660))

    def test_revenue_split(self):
        self.assertEqual(bm.proposed_revenue(), 10_000)
        self.assertEqual(bm.proposed_revenue(albany_required=True), 9_000)
        self.assertEqual(bm.proposed_revenue(albany_required=False), 1_000)


class TestJointSensitivity(unittest.TestCase):
    def setUp(self):
        self.rows = bm.joint_sensitivity_rows()

    def test_grid_shape(self):
        self.assertEqual(len(self.rows), 16)  # 4 Albany outcomes x 4 rates
        outcomes = {r["albany_outcome"] for r in self.rows}
        self.assertEqual(len(outcomes), 4)

    def test_albany_totals_include_city_line(self):
        totals = dict(bm.albany_outcome_totals())
        self.assertEqual(totals["Both Albany taxes approved"], 10_000)
        self.assertEqual(totals["Corp tax only"], 6_000)
        self.assertEqual(totals["Income tax only"], 5_000)
        self.assertEqual(totals["Neither Albany tax approved"], 1_000)

    def test_only_one_combination_covers_operating_low(self):
        covering = [r for r in self.rows if r["covers_operating_low"] == "Yes"]
        self.assertEqual(len(covering), 1)
        self.assertEqual(covering[0]["albany_outcome"],
                         "Both Albany taxes approved")
        self.assertEqual(covering[0]["realization_%"], 100)

    def test_spot_cell_corp_only_at_75(self):
        cell = next(r for r in self.rows
                    if r["albany_outcome"] == "Corp tax only"
                    and r["realization_%"] == 75)
        self.assertEqual(cell["realized_revenue_$M"], 4_500)
        self.assertEqual(cell["coverage_of_operating_low_%"], 58.0)
        self.assertEqual(cell["gap_vs_operating_low_$M"], -3_260)

    def test_breakeven_realization_by_outcome(self):
        breakevens = {}
        for r in self.rows:
            breakevens.setdefault(r["albany_outcome"],
                                  r["breakeven_realization_%"])
        self.assertEqual(breakevens["Both Albany taxes approved"], 77.6)
        self.assertEqual(breakevens["Corp tax only"], 129.3)
        self.assertEqual(breakevens["Income tax only"], 155.2)
        self.assertEqual(breakevens["Neither Albany tax approved"], 776.0)

    def test_coverage_falls_as_realization_falls(self):
        for label, _ in bm.albany_outcome_totals():
            covs = [r["coverage_of_operating_low_%"] for r in self.rows
                    if r["albany_outcome"] == label]
            self.assertEqual(covs, sorted(covs, reverse=True))

    def test_joint_downside_cell(self):
        cell = self.rows[-1]
        self.assertEqual(cell["albany_outcome"], "Neither Albany tax approved")
        self.assertEqual(cell["realization_%"], 25)
        self.assertEqual(cell["realized_revenue_$M"], 250)
        self.assertEqual(cell["coverage_of_operating_low_%"], 3.2)

    def test_no_combination_covers_operating_high(self):
        self.assertTrue(all(r["coverage_of_operating_high_%"] < 100
                            for r in self.rows))


class TestChildcareAlbany(unittest.TestCase):
    def setUp(self):
        self.rows = bm.childcare_albany_rows()

    def test_grid_shape(self):
        self.assertEqual(len(self.rows), 16)  # 4 Albany outcomes x 4 cases
        cases = {r["childcare_case"] for r in self.rows}
        self.assertEqual(len(cases), 4)

    def test_childcare_cases_match_v4_range(self):
        self.assertEqual(bm.childcare_case_list(),
                         [("Analyst low", 2_500),
                          ("Campaign figure", 5_900),
                          ("Midpoint of published range", 7_600),
                          ("Analyst high", 12_700)])

    def test_other_operating_held_constant(self):
        # Operating campaign total 7,760 minus childcare 5,900.
        self.assertTrue(all(r["other_operating_$M"] == 1_860
                            for r in self.rows))
        totals = {r["childcare_case"]: r["total_operating_$M"]
                  for r in self.rows}
        self.assertEqual(totals["Analyst low"], 4_360)
        self.assertEqual(totals["Campaign figure"], 7_760)
        self.assertEqual(totals["Analyst high"], 14_560)

    def test_breakeven_childcare_by_outcome(self):
        breakevens = {}
        for r in self.rows:
            breakevens.setdefault(r["albany_outcome"],
                                  r["breakeven_childcare_$M"])
        self.assertEqual(breakevens["Both Albany taxes approved"], 8_140)
        self.assertEqual(breakevens["Corp tax only"], 4_140)
        self.assertEqual(breakevens["Income tax only"], 3_140)
        # Negative: city-controlled revenue cannot cover even the
        # non-childcare operating pledges ($1,860M vs $1,000M).
        self.assertEqual(breakevens["Neither Albany tax approved"], -860)

    def test_only_five_combinations_cover(self):
        covering = {(r["albany_outcome"], r["childcare_case"])
                    for r in self.rows if r["covers_operating"] == "Yes"}
        self.assertEqual(covering, {
            ("Both Albany taxes approved", "Analyst low"),
            ("Both Albany taxes approved", "Campaign figure"),
            ("Both Albany taxes approved", "Midpoint of published range"),
            ("Corp tax only", "Analyst low"),
            ("Income tax only", "Analyst low"),
        })

    def test_spot_cells(self):
        corp_mid = next(r for r in self.rows
                        if r["albany_outcome"] == "Corp tax only"
                        and r["childcare_case"] == "Midpoint of published range")
        self.assertEqual(corp_mid["coverage_%"], 63.4)
        self.assertEqual(corp_mid["gap_$M"], -3_460)
        neither_low = self.rows[-4]  # first Neither-tax row: analyst low
        self.assertEqual(neither_low["childcare_case"], "Analyst low")
        self.assertEqual(neither_low["coverage_%"], 22.9)

    def test_coverage_falls_as_childcare_cost_rises(self):
        for label, _ in bm.albany_outcome_totals():
            covs = [r["coverage_%"] for r in self.rows
                    if r["albany_outcome"] == label]
            self.assertEqual(covs, sorted(covs, reverse=True))


class TestTermHorizon(unittest.TestCase):
    def setUp(self):
        self.rows = {r["horizon_years"]: r for r in bm.term_rows()}

    def test_capital_capped_at_plan_total(self):
        self.assertEqual(self.rows[4]["cumulative_capital_$M"], 40_000)
        self.assertEqual(self.rows[10]["cumulative_capital_$M"], 100_000)
        self.assertEqual(self.rows[20]["cumulative_capital_$M"], 100_000)
        self.assertEqual(self.rows[50]["cumulative_capital_$M"], 100_000)

    def test_cumulative_totals(self):
        # 4 yrs: operating 7,760 x 4 + capital 40,000.
        self.assertEqual(self.rows[4]["cumulative_total_low_$M"], 71_040)
        self.assertEqual(self.rows[4]["cumulative_pledged_revenue_$M"],
                         40_000)
        # 10 yrs: operating 77,600 + the full 100,000 capital plan.
        self.assertEqual(self.rows[10]["cumulative_total_low_$M"], 177_600)
        self.assertEqual(self.rows[10]["cumulative_total_high_$M"], 246_600)
        self.assertEqual(self.rows[10]["cumulative_gap_vs_total_low_$M"],
                         -77_600)

    def test_coverage_flat_while_capital_runs_then_rises(self):
        self.assertEqual(self.rows[1]["coverage_of_total_low_%"], 56.3)
        self.assertEqual(self.rows[10]["coverage_of_total_low_%"], 56.3)
        self.assertEqual(self.rows[20]["coverage_of_total_low_%"], 78.4)
        self.assertEqual(self.rows[50]["coverage_of_total_low_%"], 102.5)

    def test_gap_peaks_at_year_10_then_shrinks(self):
        gap10 = self.rows[10]["cumulative_gap_vs_total_low_$M"]
        gap20 = self.rows[20]["cumulative_gap_vs_total_low_$M"]
        gap50 = self.rows[50]["cumulative_gap_vs_total_low_$M"]
        self.assertLess(gap10, gap20)
        self.assertEqual(gap20, -55_200)
        self.assertEqual(gap50, 12_000)

    def test_breakeven_horizon(self):
        # 100,000 / (10,000 - 7,760) = 44.64 -> 44.6 years.
        self.assertEqual(bm.breakeven_horizon(), 44.6)
        # Crossover falls between the year-44 and year-45 cumulative rows.
        rows = {r["horizon_years"]: r
                for r in bm.term_rows(horizons=(44, 45))}
        self.assertEqual(rows[44]["cumulative_gap_vs_total_low_$M"], -1_440)
        self.assertEqual(rows[45]["cumulative_gap_vs_total_low_$M"], 800)

    def test_breakeven_horizon_none_at_analyst_high(self):
        # Revenue 10,000 < analyst-high operating 14,660: never breaks even.
        self.assertIsNone(bm.breakeven_horizon(high=True))
        self.assertTrue(all(r["breakeven_horizon_high_years"] is None
                            for r in self.rows.values()))

    def test_city_only_revenue_never_covers_operating(self):
        for r in self.rows.values():
            self.assertLess(r["cumulative_city_only_revenue_$M"],
                            r["cumulative_operating_low_$M"])


class TestPerHousehold(unittest.TestCase):
    def setUp(self):
        self.rows = bm.per_household_rows()
        self.by_item = {r["item"]: r for r in self.rows}

    def test_conversion(self):
        # $3,100M over 3.1M households is exactly $1,000/household.
        self.assertEqual(bm.dollars_per_household(3_100), 1000.0)
        self.assertEqual(bm.dollars_per_household(0), 0.0)

    def test_shape(self):
        pledges = [r for r in self.rows if r["category"] == "pledge"]
        self.assertEqual(len(pledges), 6)
        self.assertEqual(len(self.rows), 11)  # 6 pledges + 5 aggregates

    def test_childcare_mid_is_3000_and_93pct_of_revenue(self):
        cc = next(r for r in self.rows
                  if r["item"].startswith("Universal childcare"))
        # Mid $9,300M / 3.1M households = exactly $3,000.
        self.assertEqual(cc["mid_$_per_household"], 3000.0)
        rev = self.by_item["Pledged revenue (total)"]["mid_$_per_household"]
        self.assertEqual(rev, 3225.81)
        self.assertEqual(round(cc["mid_$_per_household"] / rev * 100), 93)

    def test_housing_equals_pledged_revenue_per_household(self):
        housing = next(r for r in self.rows
                       if r["item"].startswith("200k affordable"))
        rev = self.by_item["Pledged revenue (total)"]["mid_$_per_household"]
        self.assertEqual(housing["mid_$_per_household"], rev)

    def test_operating_and_total_per_household(self):
        op = self.by_item["Operating pledges (total)"]
        self.assertEqual(op["low_$_per_household"], 2503.23)
        self.assertEqual(op["high_$_per_household"], 4729.03)
        total = self.by_item["All pledges (total)"]
        self.assertEqual(total["low_$_per_household"], 5729.03)
        self.assertEqual(total["high_$_per_household"], 7954.84)

    def test_shortfall_per_household(self):
        rev = self.by_item["Pledged revenue (total)"]["mid_$_per_household"]
        total = self.by_item["All pledges (total)"]
        self.assertEqual(round(total["low_$_per_household"] - rev, 2),
                         2503.22)
        self.assertEqual(round(total["high_$_per_household"] - rev, 2),
                         4729.03)

    def test_revenue_split_sums_to_total_within_rounding(self):
        albany = self.by_item["Albany-dependent revenue"][
            "mid_$_per_household"]
        city = self.by_item["City-controlled revenue"][
            "mid_$_per_household"]
        rev = self.by_item["Pledged revenue (total)"]["mid_$_per_household"]
        self.assertAlmostEqual(albany + city, rev, places=1)
        self.assertEqual(city, 322.58)

    def test_pledge_rows_sum_to_totals_within_rounding(self):
        for col, kind in (("low_$_per_household", "low"),
                          ("high_$_per_household", "high")):
            pledge_sum = sum(r[col] for r in self.rows
                             if r["category"] == "pledge")
            total = self.by_item["All pledges (total)"][col]
            self.assertAlmostEqual(pledge_sum, total, delta=0.05)


class TestBudgetShare(unittest.TestCase):
    def setUp(self):
        self.rows = bm.budget_share_rows()
        self.by_item = {r["item"]: r for r in self.rows}

    def test_conversions(self):
        # $12,580M is exactly 10% of the $125,800M budget; $5,400M
        # is exactly 1.0x the FY27 gap.
        self.assertEqual(bm.share_of_budget(12_580), 10.0)
        self.assertEqual(bm.share_of_budget(0), 0.0)
        self.assertEqual(bm.gap_multiple(5_400), 1.0)
        self.assertEqual(bm.gap_multiple(2_700), 0.5)

    def test_shape(self):
        pledges = [r for r in self.rows if r["category"] == "pledge"]
        self.assertEqual(len(pledges), 6)
        self.assertEqual(len(self.rows), 12)  # 6 pledges + 6 aggregates

    def test_total_and_operating_shares(self):
        total = self.by_item["All pledges (total)"]
        self.assertEqual(total["low_share_of_FY27_budget_%"], 14.12)
        self.assertEqual(total["high_share_of_FY27_budget_%"], 19.6)
        self.assertEqual(total["mid_share_of_FY27_budget_%"], 16.86)
        op = self.by_item["Operating pledges (total)"]
        self.assertEqual(op["low_share_of_FY27_budget_%"], 6.17)
        self.assertEqual(op["high_share_of_FY27_budget_%"], 11.65)

    def test_revenue_share_and_housing_equality(self):
        rev = self.by_item["Pledged revenue (total)"]
        self.assertEqual(rev["mid_share_of_FY27_budget_%"], 7.95)
        housing = self.by_item["200k affordable units / 10 yrs"]
        self.assertEqual(housing["mid_share_of_FY27_budget_%"],
                         rev["mid_share_of_FY27_budget_%"])

    def test_childcare_high_exceeds_revenue_share(self):
        cc = self.by_item["Universal childcare (6wk-5yr)"]
        self.assertEqual(cc["low_share_of_FY27_budget_%"], 4.69)
        self.assertEqual(cc["high_share_of_FY27_budget_%"], 10.1)
        self.assertEqual(cc["mid_share_of_FY27_budget_%"], 7.39)
        rev = self.by_item["Pledged revenue (total)"]
        self.assertGreater(cc["high_share_of_FY27_budget_%"],
                           rev["mid_share_of_FY27_budget_%"])

    def test_shortfall_shares_and_gap_multiples(self):
        shortfall = self.by_item[
            "All-pledge shortfall vs pledged revenue"]
        self.assertEqual(shortfall["low_$M"], 7_760)
        self.assertEqual(shortfall["high_$M"], 14_660)
        self.assertEqual(shortfall["low_share_of_FY27_budget_%"], 6.17)
        self.assertEqual(shortfall["high_share_of_FY27_budget_%"], 11.65)
        self.assertEqual(bm.gap_multiple(shortfall["low_$M"]), 1.44)
        self.assertEqual(bm.gap_multiple(shortfall["high_$M"]), 2.71)

    def test_gap_multiples(self):
        total = self.by_item["All pledges (total)"]
        self.assertEqual(total["mid_multiple_of_FY27_gap"], 3.93)
        rev = self.by_item["Pledged revenue (total)"]
        self.assertEqual(rev["mid_multiple_of_FY27_gap"], 1.85)
        city = self.by_item["City-controlled revenue"]
        self.assertEqual(city["mid_share_of_FY27_budget_%"], 0.79)
        self.assertEqual(city["mid_multiple_of_FY27_gap"], 0.19)

    def test_pledge_shares_sum_to_total_within_rounding(self):
        for col in ("low_share_of_FY27_budget_%",
                    "high_share_of_FY27_budget_%"):
            pledge_sum = sum(r[col] for r in self.rows
                             if r["category"] == "pledge")
            total = self.by_item["All pledges (total)"][col]
            self.assertAlmostEqual(pledge_sum, total, delta=0.05)


class TestConcentration(unittest.TestCase):
    def setUp(self):
        self.rows = bm.concentration_rows()
        self.by_item = {r["item"]: r for r in self.rows}
        self.summary = bm.concentration_summary()

    def test_shape(self):
        self.assertEqual(len(self.rows), 6)

    def test_childcare_operating_shares(self):
        cc = self.by_item["Universal childcare (6wk-5yr)"]
        self.assertEqual(cc["share_of_operating_low_%"], 76.03)
        self.assertEqual(cc["share_of_operating_high_%"], 86.63)
        self.assertEqual(cc["share_of_operating_mid_%"], 82.96)
        self.assertEqual(cc["share_of_all_mid_%"], 43.85)

    def test_childcare_owns_the_swing(self):
        cc = self.by_item["Universal childcare (6wk-5yr)"]
        self.assertEqual(cc["swing_$M"], 6_800)
        self.assertEqual(cc["swing_share_of_operating_range_%"], 98.55)
        self.assertEqual(cc["swing_share_of_total_range_%"], 98.55)
        buses = self.by_item["Fare-free buses"]
        self.assertEqual(buses["swing_share_of_operating_range_%"], 1.45)

    def test_swing_shares_sum_to_100(self):
        total = sum(r["swing_share_of_operating_range_%"] for r in self.rows)
        self.assertAlmostEqual(total, 100.0, delta=0.02)
        self.assertEqual(self.summary["pledges_with_a_published_range"], 2)

    def test_operating_shares_sum_to_100_and_nonoperating_is_none(self):
        op = [r for r in self.rows if r["kind"] == "operating"]
        self.assertAlmostEqual(
            sum(r["share_of_operating_mid_%"] for r in op), 100.0, delta=0.02)
        housing = self.by_item["200k affordable units / 10 yrs"]
        self.assertIsNone(housing["share_of_operating_mid_%"])
        self.assertEqual(housing["share_of_all_mid_%"], 47.15)

    def test_all_shares_sum_to_100(self):
        self.assertAlmostEqual(
            sum(r["share_of_all_mid_%"] for r in self.rows), 100.0, delta=0.02)

    def test_hhi_and_top_shares(self):
        self.assertEqual(self.summary["operating_hhi_mid"], 7024.0)
        self.assertEqual(self.summary["all_hhi_mid"], 4185.0)
        self.assertEqual(self.summary["operating_top1_share_%"], 82.96)
        self.assertEqual(self.summary["operating_top2_share_%"], 92.77)
        self.assertEqual(self.summary["all_top1_share_%"], 47.15)
        self.assertEqual(self.summary["all_top2_share_%"], 90.99)

    def test_fixed_pledges_have_zero_swing(self):
        for label in ("City-owned grocery stores",
                      "Dept. of Community Safety",
                      "200k affordable units / 10 yrs"):
            self.assertEqual(self.by_item[label]["swing_$M"], 0)


class TestUplift(unittest.TestCase):
    def setUp(self):
        self.rows = bm.uplift_rows()
        self.by_key = {(r["albany_outcome"], r["cost_case"]): r
                       for r in self.rows}

    def test_shape(self):
        self.assertEqual(len(self.rows), 12)  # 4 outcomes x 3 cost cases

    def test_only_one_cell_needs_no_uplift(self):
        covered = [r for r in self.rows if r["covers_operating"] == "Yes"]
        self.assertEqual(len(covered), 1)
        self.assertEqual(covered[0]["albany_outcome"],
                         "Both Albany taxes approved")
        self.assertEqual(covered[0]["cost_case"], "campaign")
        self.assertEqual(covered[0]["operating_shortfall_$M"], -2240)
        self.assertEqual(covered[0]["operating_uplift_%"], -22.4)
        self.assertFalse(any(r["covers_all_pledges"] == "Yes"
                             for r in self.rows))

    def test_both_taxes_mid(self):
        r = self.by_key[("Both Albany taxes approved", "mid")]
        self.assertEqual(r["operating_uplift_%"], 12.1)
        self.assertEqual(r["operating_multiple"], 1.12)
        self.assertEqual(r["all_pledge_uplift_%"], 112.1)
        self.assertEqual(r["all_pledge_multiple"], 2.12)

    def test_partial_outcomes_mid(self):
        corp = self.by_key[("Corp tax only", "mid")]
        self.assertEqual(corp["operating_uplift_%"], 86.83)
        self.assertEqual(corp["all_pledge_uplift_%"], 253.5)
        income = self.by_key[("Income tax only", "mid")]
        self.assertEqual(income["operating_uplift_%"], 124.2)
        self.assertEqual(income["all_pledge_uplift_%"], 324.2)

    def test_neither_mid_multiples(self):
        r = self.by_key[("Neither Albany tax approved", "mid")]
        self.assertEqual(r["operating_multiple"], 11.21)
        self.assertEqual(r["all_pledge_multiple"], 21.21)
        self.assertEqual(r["operating_shortfall_$M"], 10210.0)

    def test_uplift_grows_as_base_shrinks_and_costs_rise(self):
        for case in ("campaign", "mid", "analyst_high"):
            ups = [r["operating_uplift_%"] for r in self.rows
                   if r["cost_case"] == case]
            self.assertEqual(ups, sorted(ups))
        for label, _ in bm.albany_outcome_totals():
            ups = [self.by_key[(label, c)]["operating_uplift_%"]
                   for c in ("campaign", "mid", "analyst_high")]
            self.assertEqual(ups, sorted(ups))

    def test_multiple_is_one_plus_uplift(self):
        for r in self.rows:
            self.assertAlmostEqual(
                r["operating_multiple"],
                1 + r["operating_uplift_%"] / 100, delta=0.011)
            self.assertAlmostEqual(
                r["all_pledge_multiple"],
                1 + r["all_pledge_uplift_%"] / 100, delta=0.011)

    def test_shortfall_is_cost_minus_base(self):
        for r in self.rows:
            self.assertEqual(r["operating_shortfall_$M"],
                             r["operating_cost_$M"] - r["revenue_base_$M"])
            self.assertEqual(r["all_pledge_shortfall_$M"],
                             r["all_pledge_cost_$M"] - r["revenue_base_$M"])


class TestRevenueWaterfall(unittest.TestCase):
    def setUp(self):
        self.rows = bm.revenue_waterfall_rows()
        self.summary = bm.revenue_concentration_summary()

    def test_shape(self):
        # baseline + one step per revenue line, largest first
        self.assertEqual(len(self.rows), 4)
        self.assertEqual([r["amount_$M"] for r in self.rows],
                         [0, 5000, 4000, 1000])

    def test_cumulative_and_shares_sum_to_total(self):
        self.assertEqual(self.rows[-1]["cumulative_$M"], 10000)
        self.assertEqual(sum(r["share_of_pledged_%"] for r in self.rows), 100.0)

    def test_coverage_steps_mid(self):
        cov_op = [r["cumulative_coverage_operating_mid_%"] for r in self.rows]
        self.assertEqual(cov_op, [0.0, 44.6, 80.29, 89.21])
        cov_all = [r["cumulative_coverage_all_mid_%"] for r in self.rows]
        self.assertEqual(cov_all, [0.0, 23.57, 42.43, 47.15])

    def test_full_stack_still_falls_short_at_mid(self):
        last = self.rows[-1]
        self.assertEqual(last["residual_operating_mid_$M"], 1210.0)
        self.assertEqual(last["residual_all_mid_$M"], 11210.0)
        self.assertLess(last["cumulative_coverage_operating_mid_%"], 100)

    def test_residual_is_cost_minus_cumulative(self):
        for r in self.rows:
            self.assertEqual(r["residual_operating_mid_$M"],
                             11210.0 - r["cumulative_$M"])
            self.assertEqual(r["residual_all_mid_$M"],
                             21210.0 - r["cumulative_$M"])

    def test_coverage_rises_and_residual_falls_each_step(self):
        cov = [r["cumulative_coverage_operating_mid_%"] for r in self.rows]
        self.assertEqual(cov, sorted(cov))
        res = [r["residual_operating_mid_$M"] for r in self.rows]
        self.assertEqual(res, sorted(res, reverse=True))

    def test_albany_flags(self):
        flags = {r["revenue_line"]: r["albany_required"] for r in self.rows[1:]}
        self.assertEqual(flags["Corp tax 7.5% -> 11.5%"], "Yes")
        self.assertEqual(flags["2% income tax on $1M+ earners"], "Yes")
        self.assertEqual(flags["Fines/waste collection"], "No")

    def test_revenue_concentration_summary(self):
        self.assertEqual(self.summary["revenue_hhi"], 4200.0)
        self.assertEqual(self.summary["revenue_top1_share_%"], 50.0)
        self.assertEqual(self.summary["revenue_top2_share_%"], 90.0)
        self.assertEqual(self.summary["albany_share_%"], 90.0)
        self.assertEqual(self.summary["city_share_%"], 10.0)
        self.assertEqual(self.summary["revenue_lines"], 3)


if __name__ == "__main__":

    unittest.main()
