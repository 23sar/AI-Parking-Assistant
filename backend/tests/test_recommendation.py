"""
pytest unit tests for the recommendation engine.
Run with: pytest backend/tests/test_recommendation.py -v
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

import pytest
from backend.recommendation.engine import LotCandidate, rank, recommend


def make_candidate(lot_id, occ, price, dist_from_origin, queue=0):
    """Helper: place candidate at offset from (26.141, 91.731)."""
    # Rough approximation: 0.001 lat ≈ 111m
    lat = 26.141 + dist_from_origin / 111.0
    lon = 91.731
    return LotCandidate(
        lot_id        = lot_id,
        latitude      = lat,
        longitude     = lon,
        capacity      = 100,
        occupancy     = int(occ * 100),
        occupancy_rate= occ,
        queue_length  = queue,
        final_price   = price,
        model1_price  = price,
        model2_price  = price,
    )


USER_LAT, USER_LON = 26.141, 91.731


class TestHardRules:
    def test_full_lot_always_excluded(self):
        full   = make_candidate('FULL', 1.0, 5.0, 0.2)
        normal = make_candidate('OK',   0.5, 10.0, 0.3)
        ranked = rank([full, normal], USER_LAT, USER_LON, 'best_value', 5.0)
        ids = [r.lot_id for r in ranked]
        assert 'FULL' not in ids
        assert 'OK' in ids

    def test_outside_radius_excluded(self):
        far  = make_candidate('FAR',  0.5, 8.0, 10.0)   # 10 km away
        near = make_candidate('NEAR', 0.5, 12.0, 0.5)
        ranked = rank([far, near], USER_LAT, USER_LON, 'best_value', 5.0)
        ids = [r.lot_id for r in ranked]
        assert 'FAR' not in ids
        assert 'NEAR' in ids

    def test_empty_list_returns_empty(self):
        assert rank([], USER_LAT, USER_LON) == []

    def test_all_full_returns_empty(self):
        lots = [make_candidate(f'L{i}', 1.0, 8.0, 0.5) for i in range(3)]
        assert rank(lots, USER_LAT, USER_LON) == []


class TestModes:
    @pytest.fixture
    def three_lots(self):
        return [
            make_candidate('CHEAP',  0.7, 6.0,  0.5, queue=2),
            make_candidate('CLOSE',  0.6, 14.0, 0.2, queue=0),
            make_candidate('FREE',   0.2, 12.0, 1.0, queue=0),
        ]

    def test_cheapest_mode(self, three_lots):
        ranked = rank(three_lots, USER_LAT, USER_LON, 'cheapest', 5.0)
        assert ranked[0].lot_id == 'CHEAP'

    def test_closest_mode(self, three_lots):
        ranked = rank(three_lots, USER_LAT, USER_LON, 'closest', 5.0)
        assert ranked[0].lot_id == 'CLOSE'

    def test_most_available_mode(self, three_lots):
        ranked = rank(three_lots, USER_LAT, USER_LON, 'most_available', 5.0)
        assert ranked[0].lot_id == 'FREE'

    def test_best_value_mode_returns_result(self, three_lots):
        ranked = rank(three_lots, USER_LAT, USER_LON, 'best_value', 5.0)
        assert len(ranked) == 3
        assert ranked[0].score > ranked[-1].score


class TestRankedOutput:
    @pytest.fixture
    def single(self):
        return [make_candidate('A', 0.5, 10.0, 0.3, queue=1)]

    def test_rank_field_starts_at_1(self, single):
        ranked = rank(single, USER_LAT, USER_LON)
        assert ranked[0].rank == 1

    def test_score_in_0_to_1(self, single):
        ranked = rank(single, USER_LAT, USER_LON)
        assert 0.0 <= ranked[0].score <= 1.0

    def test_availability_pct_correct(self, single):
        ranked = rank(single, USER_LAT, USER_LON)
        assert abs(ranked[0].availability_pct - 50.0) < 0.1

    def test_reason_codes_non_empty(self, single):
        ranked = rank(single, USER_LAT, USER_LON)
        assert len(ranked[0].reason_codes) > 0

    def test_recommend_returns_best(self):
        lots = [
            make_candidate('A', 0.8, 14.0, 0.5),
            make_candidate('B', 0.3, 8.0,  0.6),
        ]
        best = recommend(lots, USER_LAT, USER_LON, 'cheapest', 5.0)
        assert best is not None
        assert best.lot_id == 'B'

    def test_recommend_none_when_all_excluded(self):
        lots = [make_candidate('F', 1.0, 5.0, 0.3)]
        best = recommend(lots, USER_LAT, USER_LON)
        assert best is None
