"""Validation script — tests all pricing and recommendation logic."""
import sys
sys.path.insert(0, r'C:\Users\23sar\Desktop\project\one')

from backend.config.settings import BASE_PRICE, PRICE_MIN, PRICE_MAX, LLM_PROVIDER
print(f'Settings OK: BASE={BASE_PRICE}, MIN={PRICE_MIN}, MAX={PRICE_MAX}, LLM={LLM_PROVIDER}')

from backend.pricing.model1 import compute_price as m1, explain as m1e
assert round(m1(0.0), 2) == 10.0, 'M1 baseline'
assert round(m1(1.0), 2) == 15.0, 'M1 full'
assert round(m1(2.0), 2) == 20.0, 'M1 clamped'
e = m1e(0.9)
assert 'final_price' in e and 'formula' in e
print(f'Model 1 OK: occ=0.9 -> ${m1(0.9):.2f}')

from backend.pricing.model2 import compute_price as m2, explain as m2e
p = m2(0.9, 5, 2, 1, 1.5)
assert 5 <= p <= 20, f'M2 out of range: {p}'
e2 = m2e(0.9, 5, 2, 1, 1.5)
assert 'components' in e2 and 'dominant_factor' in e2
print(f'Model 2 OK: high demand -> ${p:.2f}')

from backend.pricing.model3 import haversine_km, compute_price as m3
d = haversine_km(26.141, 91.731, 26.145, 91.735)
assert 0.3 < d < 1.0, f'Haversine unexpected: {d}'
print(f'Haversine OK: {d:.3f} km')

from backend.pricing.engine import LotState, compute_all
s1 = LotState('LOT1', 100, 85, 3, 'high', 'car',  0, 26.141, 91.731)
s2 = LotState('LOT2', 100, 40, 0, 'low',  'bike', 0, 26.143, 91.733)
results = compute_all([s1, s2])
for lid, pr in results.items():
    assert 5 <= pr.final_price <= 20, f'{lid} price out of bounds: {pr.final_price}'
p1 = results['LOT1'].final_price
p2 = results['LOT2'].final_price
print(f'Engine OK. LOT1=${p1:.2f}  LOT2=${p2:.2f}')
assert p1 > p2, 'LOT1 (85% full, high traffic) should cost more than LOT2 (40% full, low traffic)'

from backend.recommendation.engine import LotCandidate, rank
c1 = LotCandidate('LOT1', 26.141, 91.731, 100, 85, 0.85, 3, 13.5, 10.0, 12.0)
c2 = LotCandidate('LOT2', 26.143, 91.733, 100, 40, 0.40, 0, 7.0,  10.0, 8.0)
c3 = LotCandidate('FULL', 26.145, 91.735, 100, 100, 1.0, 8, 5.0,  10.0, 5.0)
ranked = rank([c1, c2, c3], 26.141, 91.731, 'best_value', 5.0)
lot_ids = [r.lot_id for r in ranked]
assert 'FULL' not in lot_ids, 'Full lot (occ=1.0) must be excluded by hard rule'
assert ranked[0].lot_id == 'LOT2', f'Best value should be LOT2, got {ranked[0].lot_id}'
assert len(ranked[0].reason_codes) > 0
print(f'Recommendation OK. Best: {ranked[0].lot_id} score={ranked[0].score:.3f}')
print(f'  Reason codes: {ranked[0].reason_codes}')
print(f'  FULL lot correctly excluded: {"FULL" not in lot_ids}')

ranked_cheap = rank([c1, c2, c3], 26.141, 91.731, 'cheapest', 5.0)
assert ranked_cheap[0].lot_id == 'LOT2', 'Cheapest mode: LOT2 ($7) should win'
print(f'Cheapest mode OK: {ranked_cheap[0].lot_id} at ${ranked_cheap[0].final_price:.2f}')

from backend.services.llm.factory import get_llm
from backend.services.llm.base import BaseLLMAdapter
print('LLM factory imports OK')

from backend.services.state_manager import state_manager
assert not state_manager.is_ready()
print('State manager OK (empty on init)')

from backend.schemas.models import (
    LotStatusResponse, PricingResponse, RecommendationRequest,
    AssistantRequest, AssistantResponse
)
print('Pydantic schemas import OK')

print()
print('='*50)
print('ALL TESTS PASSED')
print('='*50)
