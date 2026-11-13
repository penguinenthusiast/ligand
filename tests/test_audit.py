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
        # 18039983 reports "< 1 nM". Since Plan 03 that is a measured limit in its own class,
        # because the relation was the only check it failed.
        self.assertEqual(by_id[18039983]["disposition"], "include_limit")
        self.assertIn("non_exact_relation", by_id[18039983]["reasons"])
        # A limit from an assay that is out of scope stays excluded: 17669017 is a CDK2 cyclin
        # complex and 18114697 ran a different protocol.
        for activity_id in (17669017, 18114697):
            self.assertEqual(by_id[activity_id]["disposition"], "exclude")
            self.assertIn("non_exact_relation", by_id[activity_id]["reasons"])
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

    def test_a_censored_row_is_kept_only_when_nothing_else_failed(self):
        _, payloads = read_snapshot(PILOT)
        good = payloads["activity-4009506"]["activities"][0]
        assay = payloads["egfr-pilot-assays"]["assays"][0]
        review = AssayReview("include", "reference_protocol", "Reviewed assay")
        for relation in (">", "<"):
            with self.subTest(relation=relation):
                disposition, reasons = classify(
                    {**good, "standard_relation": relation}, assay, review
                )
                self.assertEqual(disposition, "include_limit")
                self.assertIn("non_exact_relation", reasons)
        censored = {**good, "standard_relation": ">"}
        # A second failed check, a possible repeat citation, or an assay that is not in scope each
        # send the same row back to the exclusions.
        for activity, assay_review in (
            ({**censored, "standard_units": "uM"}, review),
            ({**censored, "potential_duplicate": 1}, review),
            (censored, AssayReview("exclude", "different_protocol", "Out of scope")),
        ):
            disposition, _ = classify(activity, assay, assay_review)
            self.assertEqual(disposition, "exclude")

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
