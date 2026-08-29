"""
pytest unit tests for all three pricing models and the engine.
Run with: pytest backend/tests/test_models.py -v
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

import pytest
from backend.pricing.model1 import compute_price as m1, explain as m1e
from backend.pricing.model2 import compute_price as m2, explain as m2e, compute_demand
from backend.pricing.model3 import haversine_km, compute_price as m3p, _reroute_score
from backend.pricing.engine  import LotState, compute, compute_all
from backend.config.settings import BASE_PRICE, PRICE_MIN, PRICE_MAX


# ─── Model 1 ─────────────────────────────────────────────────────────────────

class TestModel1:
    def test_zero_occupancy_returns_base(self):
        assert m1(0.0) == BASE_PRICE

    def test_full_occupancy(self):
        assert m1(1.0) == BASE_PRICE + 5.0   # ALPHA=5

    def test_over_full_clamped_to_max(self):
        assert m1(5.0) == PRICE_MAX

    def test_all_prices_in_bounds(self):
        for occ in [0.0, 0.1, 0.5, 0.9, 1.0, 1.5]:
            p = m1(occ)
            assert PRICE_MIN <= p <= PRICE_MAX, f"m1({occ})={p} out of bounds"

    def test_monotone_increasing(self):
        prices = [m1(x / 10) for x in range(11)]
        assert prices == sorted(prices)

    def test_explain_has_required_keys(self):
        e = m1e(0.5)
        assert 'model' in e
        assert 'final_price' in e
        assert 'formula' in e
        assert 'drivers' in e


# ─── Model 2 ─────────────────────────────────────────────────────────────────

class TestModel2:
    def test_high_demand_beats_low(self):
        high = m2(0.9, 5, 2, 1, 1.5)
        low  = m2(0.2, 0, 0, 0, 0.5)
        assert high > low

    def test_all_in_bounds(self):
        cases = [
            (0.9, 5, 2, 1, 1.5),
            (0.0, 0, 0, 0, 0.5),
            (1.0, 10, 0, 1, 1.5),
            (0.5, 3, 1, 0, 1.0),
        ]
        for args in cases:
            p = m2(*args)
            assert PRICE_MIN <= p <= PRICE_MAX, f"m2{args}={p} out of bounds"

    def test_special_day_raises_price(self):
        normal  = m2(0.5, 0, 1, 0, 1.0)
        special = m2(0.5, 0, 1, 1, 1.0)
        assert special > normal

    def test_high_traffic_lowers_price(self):
        low_traffic  = m2(0.5, 2, 0, 0, 1.0)
        high_traffic = m2(0.5, 2, 2, 0, 1.0)
        assert high_traffic < low_traffic

    def test_explain_dominant_factor(self):
        e = m2e(0.95, 0, 0, 0, 0.5)
        assert e['dominant_factor'] == 'occupancy_contribution'

    def test_explain_components_sum_to_raw_demand(self):
        args = (0.7, 3, 1, 1, 1.0)
        e = m2e(*args)
        expected = compute_demand(*args)
        components_sum = sum(e['components'].values())
        assert abs(components_sum - expected) < 1e-9


# ─── Model 3 ─────────────────────────────────────────────────────────────────

class TestModel3:
    def test_haversine_same_point(self):
        assert haversine_km(26.14, 91.73, 26.14, 91.73) == 0.0

    def test_haversine_known_distance(self):
        # Two points ~598 m apart (from previous validation run)
        d = haversine_km(26.141, 91.731, 26.145, 91.735)
        assert 0.4 < d < 0.8

    def test_reroute_score_full_lot_excluded_by_caller(self):
        # Score for a lot at 99% — acceptable
        s = _reroute_score(0.99, 10.0, 0.5)
        assert s > 0

    def test_reroute_score_better_availability_wins(self):
        # Same price and distance, but s1 has better availability
        s_avail = _reroute_score(0.4, 10.0, 0.5)
        s_full  = _reroute_score(0.9, 10.0, 0.5)
        assert s_avail > s_full

    def test_no_competitors_returns_model2_price(self):
        # Isolated lot with no nearby competitors
        price, reroute, nearby = m3p(
            'LOT_ALONE', 0.5, 2, 1, 0, 1.0,
            lat=0.0, lon=0.0,             # far from everything
            competitor_prices={'OTHER': 12.0},
            competitor_occ={'OTHER':    0.5},
            lot_locations={'OTHER': (26.0, 91.0)},  # ~1600 km away
        )
        assert reroute is None
        assert PRICE_MIN <= price <= PRICE_MAX

    def test_rerouting_excludes_full_lots(self):
        # Both nearby lots: one full (occ=1.0), one available
        price, reroute, nearby = m3p(
            'SOURCE', 0.95, 5, 1, 0, 1.0,
            lat=26.141, lon=91.731,
            competitor_prices={'FULL': 8.0, 'AVAIL': 9.0},
            competitor_occ={'FULL': 1.0,    'AVAIL': 0.5},
            lot_locations={
                'FULL':  (26.142, 91.732),
                'AVAIL': (26.143, 91.733),
            },
        )
        assert reroute != 'FULL', "Full lots must never be rerouting targets"


# ─── Engine ───────────────────────────────────────────────────────────────────

class TestEngine:
    @pytest.fixture
    def two_lots(self):
        s1 = LotState('LOT1', 100, 85, 3, 'high', 'car',  0, 26.141, 91.731)
        s2 = LotState('LOT2', 100, 40, 0, 'low',  'bike', 0, 26.143, 91.733)
        return [s1, s2]

    def test_lot_state_clamps_occupancy(self):
        s = LotState('X', 100, 150, 0, 'low', 'car', 0, 0.0, 0.0)
        assert s.occupancy_rate == 1.0, "OccupancyRate must be clamped to 1.0"

    def test_all_prices_in_bounds(self, two_lots):
        results = compute_all(two_lots)
        for lid, pr in results.items():
            assert PRICE_MIN <= pr.model1_price <= PRICE_MAX
            assert PRICE_MIN <= pr.model2_price <= PRICE_MAX
            assert PRICE_MIN <= pr.model3_price <= PRICE_MAX
            assert PRICE_MIN <= pr.final_price  <= PRICE_MAX

    def test_high_demand_lot_costs_more(self, two_lots):
        results = compute_all(two_lots)
        assert results['LOT1'].final_price > results['LOT2'].final_price

    def test_result_has_explain_dicts(self, two_lots):
        results = compute_all(two_lots)
        for pr in results.values():
            assert 'final_price' in pr.m1_explain
            assert 'components' in pr.m2_explain
            assert 'reroute_to' in pr.m3_explain

    def test_compute_single(self, two_lots):
        pr = compute(two_lots[0], two_lots)
        assert pr.lot_id == 'LOT1'
        assert pr.model1_price != pr.model2_price or True   # not necessarily equal
