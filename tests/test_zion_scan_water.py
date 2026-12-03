import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from zion_core import (
    CronicasJsonlSink, LearningIntent, apokrisis, dispatch_mission,
    execution_contexts, receive_apokrisis,
)

from zion_core.scan_water import (
    NEEDS_MORE_LOCATION,
    RESOLVED,
    SCAN_BUSINESS_ID,
    plan_scan_zip_batch,
    validate_scan_zip_result,
)


class ScanWaterContractTests(unittest.TestCase):
    def test_scan_batch_is_fixed_to_scan_business(self):
        plan=plan_scan_zip_batch(("32744","32807"),batch_id="scan-fl-2026q4")
        self.assertEqual(plan.business_id,SCAN_BUSINESS_ID)
        self.assertEqual(tuple(item.item_key for item in plan.items),("32744","32807"))
        self.assertTrue(all(item.mission["business_id"]==SCAN_BUSINESS_ID for item in plan.items))

    def test_synthetic_zip_dispatches_with_scan_scope_and_records_response(self):
        root = Path(__file__).resolve().parents[1]
        config = root / "zmart360"
        mission = plan_scan_zip_batch(("00000",), batch_id="synthetic-scan").items[0].mission
        with TemporaryDirectory() as tmp:
            log = Path(tmp) / "cronicas.jsonl"
            kwargs = dict(biblia_root=root, registry_path=config / "san_pedro_registry.json",
                          cronicas_sink=CronicasJsonlSink(log))
            dispatched = dispatch_mission(mission, routes_path=config / "derekh.yaml", **kwargs)
            self.assertEqual(dispatched.decision.action, "DISPATCH")
            (execution,) = execution_contexts(dispatched)
            self.assertEqual(execution.mission_context.business_id, SCAN_BUSINESS_ID)
            self.assertNotIn("Philadelphia sales, 2026-11-21", execution.knowledge)
            lookup = validate_scan_zip_result(
                zip_code="00000", status=NEEDS_MORE_LOCATION, pwsid=None,
                confidence=0, evidence_refs=(), reason="No evidence in the synthetic fixture",
            )
            self.assertIsNone(lookup.pwsid)
            response = apokrisis(
                angel_id=execution.commission.angel_id, mission_id=mission["mission_id"],
                business_id=SCAN_BUSINESS_ID, status="SUCCESS", summary=lookup.status,
            )
            receive_apokrisis(response, learning=LearningIntent(auto_write=False), **kwargs)
            event_types = [json.loads(line)["event_type"] for line in log.read_text().splitlines()]
            self.assertEqual(event_types, ["MISSION_DECISION", "ANGEL_RESPONSE"])

    def test_scan_zip_route_requires_scan_business(self):
        root = Path(__file__).resolve().parents[1]
        config = root / "zmart360"
        mission = plan_scan_zip_batch(("00000",), batch_id="synthetic-scan").items[0].mission
        dispatch = dispatch_mission(
            dict(mission, business_id="zmart-consumer-rights"),
            biblia_root=root, registry_path=config / "san_pedro_registry.json",
            routes_path=config / "derekh.yaml",
        )
        self.assertEqual(dispatch.decision.action, "REQUIRE_HUMAN_REVIEW")
        self.assertEqual(dispatch.decision.reason, "SCAN_ROUTE_BUSINESS_MISMATCH")
        self.assertFalse(execution_contexts(dispatch))

    def test_invalid_zip_fails_before_batch_dispatch(self):
        with self.assertRaisesRegex(ValueError,"SCAN_ZIP_INVALID"):
            plan_scan_zip_batch(("32744","not-a-zip"),batch_id="scan-fl-2026q4")

    def test_resolved_requires_pwsid_and_evidence(self):
        result=validate_scan_zip_result(
            zip_code="32744",status=RESOLVED,pwsid="FL1234567",confidence=.97,
            evidence_refs=("epa:system:FL1234567","utility:lake-helen"),reason="single supported active CWS",
        )
        self.assertEqual(result.pwsid,"FL1234567")
        with self.assertRaisesRegex(ValueError,"SCAN_RESOLVED_EVIDENCE_REQUIRED"):
            validate_scan_zip_result(
                zip_code="32744",status=RESOLVED,pwsid="FL1234567",confidence=.97,
                evidence_refs=(),reason="unsupported",
            )

    def test_ambiguous_zip_cannot_smuggle_pwsid(self):
        with self.assertRaisesRegex(ValueError,"SCAN_UNRESOLVED_PWSID_FORBIDDEN"):
            validate_scan_zip_result(
                zip_code="32807",status=NEEDS_MORE_LOCATION,pwsid="FL1234567",confidence=.5,
                evidence_refs=("epa:candidate-set",),reason="multiple plausible systems",
            )

    def test_ambiguous_zip_is_valid_without_guessing(self):
        result=validate_scan_zip_result(
            zip_code="32807",status=NEEDS_MORE_LOCATION,pwsid=None,confidence=.5,
            evidence_refs=("epa:candidate-set",),reason="city or address required",
        )
        self.assertEqual(result.status,NEEDS_MORE_LOCATION)
        self.assertIsNone(result.pwsid)


if __name__=="__main__":
    unittest.main()
