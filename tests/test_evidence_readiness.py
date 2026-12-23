import unittest
from datetime import date
from math import nan, inf
from fastapi.testclient import TestClient

from app.main import app
from app.scoring import qualify

BASE = {
    "country_state": "Fictional Demo, USA", "available_mw": 20, "required_mw": 15,
    "power_ready_now": True, "utility_interconnection_status": "energized",
    "grid_or_gas_to_power": "grid", "energization_rfs_date": "2026-12-01",
    "power_price_usd_kwh": 0.045, "price_scope": "all_in",
    "land_size_acres": 120, "lease_sale_jv": "lease", "fiber_availability": "on-site",
    "water_availability": "secured", "permitting_status": "approved", "expansion_capacity_mw": 35,
    "intended_use": "both", "as_of": "2026-12-23",
}


class EvidenceReadinessTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def assess(self, **overrides):
        response = self.client.post("/v1/qualify", json=BASE | overrides)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_golden_complete_site(self):
        result = self.assess()
        self.assertEqual(result, self.assess())
        self.assertEqual(result["classification"], "READY")
        self.assertEqual(result["bitcoin_mining_readiness"]["score"], 100)
        self.assertEqual(result["ai_data_center_readiness"]["score"], 100)
        self.assertFalse(result["bitcoin_mining_readiness"]["evidence"]["independently_verified"])

    def test_explicit_unavailable_power_cannot_be_ready_even_when_weighted_score_high(self):
        result = self.assess(power_ready_now=False)
        self.assertGreaterEqual(result["ai_data_center_readiness"]["score"], 80)
        self.assertEqual(result["classification"], "NEEDS DEVELOPMENT")
        self.assertTrue(any(g["field"] == "power_ready" and g["status"] == "FAIL" for g in result["ai_data_center_readiness"]["gates"]))

    def test_unknown_power_is_not_ready(self):
        result = self.assess(power_ready_now=None)
        self.assertNotEqual(result["classification"], "READY")
        self.assertTrue(any(g["field"] == "power_ready" and g["status"] == "UNKNOWN" for g in result["bitcoin_mining_readiness"]["gates"]))

    def test_zero_current_mw_future_expansion_does_not_count_as_deliverable(self):
        result = self.assess(available_mw=0, expansion_capacity_mw=200)
        self.assertEqual(result["classification"], "NEEDS DEVELOPMENT")
        self.assertTrue(any(g["field"] == "available_mw" and g["status"] == "FAIL" for g in result["bitcoin_mining_readiness"]["gates"]))

    def test_current_capacity_less_than_required_cannot_be_ready(self):
        result = self.assess(available_mw=10, required_mw=30, expansion_capacity_mw=100)
        self.assertEqual(result["classification"], "NEEDS DEVELOPMENT")

    def test_interconnection_agreement_is_not_running_supply(self):
        result = self.assess(utility_interconnection_status="executed interconnection agreement")
        self.assertEqual(result["classification"], "NEEDS DEVELOPMENT")
        self.assertTrue(any(g["field"] == "utility_status" and g["status"] == "FAIL" for g in result["bitcoin_mining_readiness"]["gates"]))

    def test_future_date_contradicts_immediate_claim(self):
        result = self.assess(energization_rfs_date="2027-07-01")
        self.assertEqual(result["classification"], "NEEDS DEVELOPMENT")
        self.assertTrue(any("Conflicting inputs" in w for w in result["warnings"]))

    def test_date_reproducibility(self):
        first = self.assess(energization_rfs_date="2026-12-24")
        then = self.assess(energization_rfs_date="2026-12-24", as_of="2026-12-24")
        self.assertNotEqual(first["classification"], "READY")
        self.assertEqual(then["classification"], "READY")

    def test_invalid_date_not_credited_or_ready(self):
        result = self.assess(energization_rfs_date="sometime soon")
        self.assertNotEqual(result["classification"], "READY")
        factor = next(f for f in result["bitcoin_mining_readiness"]["factors"] if f["field"] == "energization_rfs_date")
        self.assertEqual(factor["weighted_points"], 0)

    def test_ai_only_fiber_water_gates_do_not_block_mining(self):
        result = self.assess(fiber_availability="unavailable", water_availability=None, intended_use="Bitcoin mining")
        self.assertEqual(result["classification"], "READY")
        self.assertEqual(result["ai_data_center_readiness"]["classification"], "NEEDS DEVELOPMENT")
        self.assertFalse(any("Fiber" in x for x in result["major_blockers"]))
        self.assertNotEqual(self.assess(fiber_availability="unavailable", water_availability=None)["classification"], "READY")

    def test_gas_not_available_is_critical_for_gas_power(self):
        self.assertEqual(self.assess(grid_or_gas_to_power="gas-to-power", gas_availability="unavailable")["classification"], "NEEDS DEVELOPMENT")
        self.assertEqual(self.assess(grid_or_gas_to_power="gas-to-power", gas_availability="available")["classification"], "READY")

    def test_unknown_status_cannot_score_as_good(self):
        result = self.assess(permitting_status="unknown")
        self.assertNotEqual(result["classification"], "READY")
        self.assertEqual(next(f for f in result["bitcoin_mining_readiness"]["factors"] if f["field"] == "permitting_status")["weighted_points"], 0)

    def test_nonpositive_tariff_not_credited(self):
        r = self.assess(power_price_usd_kwh=0)
        self.assertIsNone(r["economics"]["price_usd_kwh"])
        self.assertEqual(next(f for f in r["bitcoin_mining_readiness"]["factors"] if f["field"] == "power_price")["weighted_points"], 0)
        r = qualify({"power_price": -1, "as_of": "2026-12-23"})
        self.assertEqual(next(f for f in r["bitcoin_mining_readiness"]["factors"] if f["field"] == "power_price")["weighted_points"], 0)

    def test_price_normalization_and_scope(self):
        result = self.assess(power_price_usd_kwh=None, power_price_usd_mwh=45, price_scope="power_only")
        self.assertEqual(result["economics"]["price_usd_kwh"], 0.045)
        self.assertEqual(result["economics"]["price_usd_mwh"], 45)
        self.assertFalse(result["economics"]["is_reported_all_in"])
        self.assertTrue(any("not confirmed all-in" in w for w in result["warnings"]))
        self.assertEqual(self.client.post("/v1/qualify", json=BASE | {"power_price_usd_mwh": 50}).status_code, 422)

    def test_valid_reference_provides_coverage_not_verification(self):
        r = self.assess(evidence=[{"field": "available_mw", "reference": "synthetic utility letter", "claimed_value": 20, "observed_on": "2026-12-20"}])
        self.assertEqual(r["classification"], "READY")
        e = r["bitcoin_mining_readiness"]["evidence"]
        self.assertEqual(e["referenced_input_weight_percent"], 15)
        self.assertFalse(e["independently_verified"])

    def test_future_reference_not_counted(self):
        r = self.assess(evidence=[{"field": "available_mw", "reference": "future reference", "claimed_value": 20, "observed_on": "2027-01-01"}])
        self.assertEqual(r["bitcoin_mining_readiness"]["evidence"]["referenced_input_weight_percent"], 0)

    def test_stale_reference_not_counted(self):
        r = self.assess(evidence=[{"field": "available_mw", "reference": "old reference", "claimed_value": 20, "observed_on": "2025-01-01"}])
        self.assertEqual(r["bitcoin_mining_readiness"]["evidence"]["referenced_input_weight_percent"], 0)

    def test_conflicting_source_withholds_ready_and_keeps_both_values(self):
        r = self.assess(evidence=[{"field": "available_mw", "reference": "synthetic utility letter", "claimed_value": 10, "observed_on": "2026-12-20"}])
        self.assertNotEqual(r["classification"], "READY")
        self.assertTrue(any("20" in x and "10" in x and "Conflicting reported" in x for x in r["major_blockers"]))

    def test_unknown_api_input_rejected(self):
        for extra in ({"unknown": True}, {"available_mw": -1}, {"required_mw": 0}, {"intended_use": "unrecognized"}, {"as_of": "not-a-date"}):
            self.assertEqual(self.client.post("/v1/qualify", json=BASE | extra).status_code, 422, extra)

    def test_nonfinite_internal_input_returns_no_credit(self):
        for value in (nan, inf, True, "not a number"):
            result = qualify({"available_mw": value})
            self.assertEqual(result["bitcoin_mining_readiness"]["score"], 0)

    def test_blank_assessment_abstains(self):
        result = self.client.post("/v1/qualify", json={}).json()
        self.assertEqual(result["classification"], "NOT SUITABLE")
        self.assertEqual(result["bitcoin_mining_readiness"]["score"], 0)
        self.assertTrue(result["recommended_next_questions"])


if __name__ == "__main__":
    unittest.main()
