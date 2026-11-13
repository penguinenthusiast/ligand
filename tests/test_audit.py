import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from ligand.audit import AssayReview, audit, classify, index_activities, read_snapshot

PILOT = Path(__file__).resolve().parents[1] / "data" / "pilot"


class AuditTests(unittest.TestCase):
    def test_snapshot_has_expected_examples_and_is_deterministic(self):
        report, rows = audit(PILOT)
        self.assertEqual(audit(PILOT), (report, rows))
        self.assertEqual(len(rows), 64)
        by_id = {row["activity_id"]: row for row in rows}
        self.assertEqual(by_id[18039980]["disposition"], "include")
        self.assertEqual(by_id[18039983]["disposition"], "exclude")
        self.assertIn("non_exact_relation", by_id[18039983]["reasons"])
        for activity_id in (6230435, 6230436):
            self.assertEqual(by_id[activity_id]["disposition"], "needs_review")
            self.assertIn(
                "wild_type_protocol_unconfirmed", by_id[activity_id]["reasons"]
            )

    def test_invalid_activity_fields_fail_eligibility(self):
        _, payloads = read_snapshot(PILOT)
        good = payloads["activity-4009506"]["activities"][0]
        assay = payloads["egfr-pilot-assays"]["assays"][0]
        review = AssayReview("include", "reference_protocol", "Reviewed assay")
        cases = [
            ("standard_value", "0", "missing_or_nonpositive_value"),
            ("standard_value", "NaN", "missing_or_nonpositive_value"),
            ("standard_type", "Ki", "incompatible_endpoint"),
            ("standard_units", "uM", "incompatible_units"),
            ("canonical_smiles", None, "missing_compound_or_structure"),
        ]
        for field, value, reason in cases:
            with self.subTest(field=field, value=value):
                activity = {**good, field: value}
                disposition, reasons = classify(activity, assay, review)
                self.assertEqual(disposition, "exclude")
                self.assertIn(reason, reasons)
        disposition, reasons = classify(
            {**good, "potential_duplicate": 1}, assay, review
        )
        self.assertEqual(disposition, "needs_review")
        self.assertIn("potential_duplicate", reasons)

    def test_duplicate_activity_ids_must_agree(self):
        row = {"activity_id": 1, "standard_value": "10"}
        pages = [{"activities": [row]}, {"activities": [row]}]
        self.assertEqual(index_activities(pages), {1: row})
        pages[1]["activities"] = [{**row, "standard_value": "11"}]
        with self.assertRaisesRegex(ValueError, "conflicting records for activity 1"):
            index_activities(pages)

    def test_changed_raw_payload_fails_checksum(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)
            (path / "manifest.json").write_text(
                '{"files": {"sample": {"path": "sample.json", "sha256": "wrong"}}}'
            )
            (path / "sample.json").write_text("{}")
            with self.assertRaisesRegex(
                ValueError, "checksum mismatch for sample.json"
            ):
                read_snapshot(path)
