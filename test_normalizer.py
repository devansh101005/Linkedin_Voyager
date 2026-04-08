"""Unit tests for the LinkedIn Voyager profile normalizer."""

import json
import os
import shutil
import tempfile
import unittest

from normalizer import (
    build_linkedin_url,
    build_profile_text,
    clean_string,
    extract_public_identifier_from_url,
    is_current_position,
    normalize_education,
    normalize_position,
    normalize_profile,
    process_folder,
    split_full_name,
)


class TestHelpers(unittest.TestCase):
    def test_clean_string_collapses_whitespace(self):
        self.assertEqual(clean_string("  hello   world  "), "hello world")
        self.assertEqual(clean_string("\tfoo\n\nbar  "), "foo bar")

    def test_clean_string_handles_none_and_non_string(self):
        self.assertEqual(clean_string(None), "")
        self.assertEqual(clean_string(123), "123")
        self.assertEqual(clean_string(""), "")

    def test_split_full_name(self):
        self.assertEqual(split_full_name("Alice Smith"), ("Alice", "Smith"))
        self.assertEqual(split_full_name("Raj   Patel"), ("Raj", "Patel"))
        self.assertEqual(split_full_name("Madonna"), ("Madonna", ""))
        self.assertEqual(
            split_full_name("Mary Jane Watson"), ("Mary", "Jane Watson")
        )
        self.assertEqual(split_full_name(""), ("", ""))
        self.assertEqual(split_full_name(None), ("", ""))

    def test_build_linkedin_url(self):
        self.assertEqual(
            build_linkedin_url("alice-smith"),
            "https://www.linkedin.com/in/alice-smith/",
        )
        self.assertEqual(build_linkedin_url(""), "")
        self.assertEqual(build_linkedin_url(None), "")

    def test_extract_public_identifier_from_url(self):
        self.assertEqual(
            extract_public_identifier_from_url(
                "https://www.linkedin.com/in/maria-garcia-77/"
            ),
            "maria-garcia-77",
        )
        self.assertEqual(
            extract_public_identifier_from_url("linkedin.com/in/foo"), "foo"
        )
        self.assertEqual(extract_public_identifier_from_url(""), "")
        self.assertEqual(extract_public_identifier_from_url(None), "")
        self.assertEqual(
            extract_public_identifier_from_url("https://example.com/in/x/"), ""
        )

    def test_is_current_position(self):
        self.assertTrue(
            is_current_position({"date_range": {"start": {"year": 2024}, "end": None}})
        )
        self.assertFalse(
            is_current_position(
                {"date_range": {"start": {"year": 2020}, "end": {"year": 2022}}}
            )
        )
        # Missing date_range entirely => not current
        self.assertFalse(is_current_position({"title": "x"}))
        self.assertFalse(is_current_position(None))
        self.assertFalse(is_current_position("not a dict"))

    def test_normalize_position_strips_extra_keys(self):
        raw = {
            "title": " VP  Growth ",
            "company_name": " Acme ",
            "location": None,
            "date_range": {"start": {"year": 2023}, "end": None},
        }
        self.assertEqual(
            normalize_position(raw),
            {"title": "VP Growth", "company_name": "Acme", "location": ""},
        )

    def test_normalize_position_handles_garbage(self):
        self.assertEqual(
            normalize_position(None),
            {"title": "", "company_name": "", "location": ""},
        )

    def test_normalize_education_strips_extra_keys(self):
        raw = {
            "school_name": " IIT Delhi ",
            "degree_name": None,
            "field_of_study": " Computer Science ",
            "extra": "ignored",
        }
        self.assertEqual(
            normalize_education(raw),
            {
                "school_name": "IIT Delhi",
                "degree_name": "",
                "field_of_study": "Computer Science",
            },
        )

    def test_build_profile_text_lowercase_and_skips_empty(self):
        positions = [
            {"title": "VP Growth", "company_name": "Acme", "location": "New York"},
            {"title": "Head of Demand Gen", "company_name": "OldCo", "location": ""},
        ]
        text = build_profile_text(
            "VP Growth", "", "New York, NY", positions, []
        )
        self.assertEqual(
            text,
            "vp growth new york, ny vp growth acme new york head of demand gen oldco",
        )


class TestNormalizeProfile(unittest.TestCase):
    def test_profile_1_full_normal_case(self):
        # Mirrors candidate_pack/fixtures/profile_1.json shape:
        # full_name=null, has educations, current role appears first.
        raw = {
            "public_identifier": " alice-smith ",
            "first_name": " Alice ",
            "last_name": " Smith ",
            "full_name": None,
            "headline": " VP   Growth  ",
            "summary": None,
            "location_name": " New York,  NY ",
            "positions": [
                {
                    "title": " VP Growth ",
                    "company_name": " Acme ",
                    "location": " New York ",
                    "date_range": {"start": {"year": 2024}, "end": None},
                },
                {
                    "title": " Head of Demand Gen ",
                    "company_name": " OldCo ",
                    "location": None,
                    "date_range": {
                        "start": {"year": 2021},
                        "end": {"year": 2023},
                    },
                },
            ],
            "educations": [
                {
                    "school_name": " Wharton ",
                    "degree_name": None,
                    "field_of_study": " Marketing ",
                }
            ],
        }
        out = normalize_profile(raw)
        self.assertEqual(out["public_identifier"], "alice-smith")
        self.assertEqual(
            out["linkedin_url"], "https://www.linkedin.com/in/alice-smith/"
        )
        self.assertEqual(out["first_name"], "Alice")
        self.assertEqual(out["last_name"], "Smith")
        self.assertEqual(out["full_name"], "Alice Smith")
        self.assertEqual(out["headline"], "VP Growth")
        self.assertEqual(out["location_name"], "New York, NY")
        self.assertEqual(out["summary"], "")
        self.assertEqual(out["current_role_title"], "VP Growth")
        self.assertEqual(out["company_name"], "Acme")
        self.assertEqual(len(out["positions"]), 2)
        self.assertEqual(out["positions"][1]["location"], "")
        self.assertEqual(len(out["educations"]), 1)
        self.assertEqual(out["educations"][0]["degree_name"], "")
        self.assertEqual(
            out["profile_text"],
            "vp growth new york, ny vp growth acme new york head of demand gen oldco wharton marketing",
        )

    def test_full_name_split_when_first_last_missing(self):
        raw = {
            "public_identifier": "raj-patel-123",
            "full_name": " Raj   Patel ",
            "positions": [],
            "educations": [],
        }
        out = normalize_profile(raw)
        self.assertEqual(out["first_name"], "Raj")
        self.assertEqual(out["last_name"], "Patel")
        self.assertEqual(out["full_name"], "Raj Patel")

    def test_url_extraction_when_public_identifier_missing(self):
        raw = {
            "linkedin_url": "https://www.linkedin.com/in/maria-garcia-77/",
            "first_name": "",
            "last_name": "",
            "headline": " Founder | GTM ",
            "summary": "",
            "location_name": " Madrid ",
            "positions": [],
            "educations": [],
        }
        out = normalize_profile(raw)
        self.assertEqual(out["public_identifier"], "maria-garcia-77")
        self.assertEqual(
            out["linkedin_url"], "https://www.linkedin.com/in/maria-garcia-77/"
        )
        self.assertEqual(out["first_name"], "")
        self.assertEqual(out["last_name"], "")
        self.assertEqual(out["full_name"], "")
        self.assertEqual(out["headline"], "Founder | GTM")
        self.assertEqual(out["positions"], [])
        self.assertEqual(out["educations"], [])

    def test_completely_null_payload(self):
        raw = {
            "public_identifier": None,
            "first_name": None,
            "last_name": None,
            "headline": None,
            "summary": None,
            "location_name": None,
            "positions": None,
            "educations": None,
        }
        out = normalize_profile(raw)
        self.assertEqual(out["public_identifier"], "")
        self.assertEqual(out["linkedin_url"], "")
        self.assertEqual(out["first_name"], "")
        self.assertEqual(out["last_name"], "")
        self.assertEqual(out["full_name"], "")
        self.assertEqual(out["current_role_title"], "")
        self.assertEqual(out["company_name"], "")
        self.assertEqual(out["positions"], [])
        self.assertEqual(out["educations"], [])
        self.assertEqual(out["profile_text"], "")

    def test_empty_dict_does_not_crash(self):
        out = normalize_profile({})
        self.assertEqual(out["full_name"], "")
        self.assertEqual(out["positions"], [])

    def test_non_dict_input_does_not_crash(self):
        # The function should tolerate completely wrong types
        out = normalize_profile(None)
        self.assertEqual(out["public_identifier"], "")
        self.assertEqual(out["positions"], [])
        out2 = normalize_profile("garbage")
        self.assertEqual(out2["positions"], [])

    def test_multiple_current_positions_first_wins(self):
        raw = {
            "public_identifier": "sam-jones",
            "first_name": "Sam",
            "last_name": "Jones",
            "positions": [
                {
                    "title": "CTO",
                    "company_name": "DevToolsCo",
                    "location": "SF",
                    "date_range": {"start": {"year": 2022}, "end": None},
                },
                {
                    "title": "Advisor",
                    "company_name": "StartupX",
                    "location": "Remote",
                    "date_range": {"start": {"year": 2023}, "end": None},
                },
            ],
            "educations": [],
        }
        out = normalize_profile(raw)
        self.assertEqual(out["current_role_title"], "CTO")
        self.assertEqual(out["company_name"], "DevToolsCo")

    def test_whitespace_collapsing_everywhere(self):
        raw = {
            "public_identifier": "  sam-jones  ",
            "first_name": "  Sam  ",
            "last_name": "  Jones  ",
            "headline": "  CTO  &  Co-Founder  ",
            "summary": "  Building   the   future   of   dev   tools.  ",
            "location_name": "  San Francisco,   CA  ",
            "positions": [],
            "educations": [],
        }
        out = normalize_profile(raw)
        self.assertEqual(out["public_identifier"], "sam-jones")
        self.assertEqual(out["first_name"], "Sam")
        self.assertEqual(out["last_name"], "Jones")
        self.assertEqual(out["headline"], "CTO & Co-Founder")
        self.assertEqual(
            out["summary"], "Building the future of dev tools."
        )
        self.assertEqual(out["location_name"], "San Francisco, CA")

    def test_profile_text_lowercase_and_includes_education(self):
        raw = {
            "public_identifier": "x",
            "first_name": "X",
            "last_name": "Y",
            "headline": "Engineer",
            "summary": "Builds Things",
            "location_name": "Berlin",
            "positions": [
                {
                    "title": "Senior Engineer",
                    "company_name": "Acme",
                    "location": "Berlin",
                    "date_range": {"end": None},
                }
            ],
            "educations": [
                {
                    "school_name": "MIT",
                    "degree_name": "BS",
                    "field_of_study": "CS",
                }
            ],
        }
        out = normalize_profile(raw)
        self.assertEqual(out["profile_text"].lower(), out["profile_text"])
        self.assertIn("engineer", out["profile_text"])
        self.assertIn("mit", out["profile_text"])
        self.assertIn("cs", out["profile_text"])

    def test_empty_positions_and_educations_stay_empty(self):
        raw = {"positions": [], "educations": []}
        out = normalize_profile(raw)
        self.assertEqual(out["positions"], [])
        self.assertEqual(out["educations"], [])

    def test_garbage_position_objects_do_not_crash(self):
        raw = {
            "positions": [None, "not a dict", 42, {"title": "Real"}],
            "educations": [None, {"school_name": "S"}],
        }
        out = normalize_profile(raw)
        self.assertEqual(len(out["positions"]), 4)
        self.assertEqual(out["positions"][3]["title"], "Real")
        self.assertEqual(len(out["educations"]), 2)
        self.assertEqual(out["educations"][1]["school_name"], "S")


REQUIRED_TOP_LEVEL_KEYS = {
    "public_identifier",
    "linkedin_url",
    "first_name",
    "last_name",
    "full_name",
    "headline",
    "current_role_title",
    "company_name",
    "location_name",
    "summary",
    "positions",
    "educations",
    "profile_text",
}

ALLOWED_POSITION_KEYS = {"title", "company_name", "location"}
ALLOWED_EDUCATION_KEYS = {"school_name", "degree_name", "field_of_study"}


class TestOutputContract(unittest.TestCase):
    """Every normalized profile must conform to the output contract shape."""

    def _assert_contract(self, normalized):
        self.assertEqual(set(normalized.keys()), REQUIRED_TOP_LEVEL_KEYS)
        for k in REQUIRED_TOP_LEVEL_KEYS - {"positions", "educations"}:
            self.assertIsInstance(normalized[k], str, f"{k} must be a string")
        self.assertIsInstance(normalized["positions"], list)
        self.assertIsInstance(normalized["educations"], list)
        for pos in normalized["positions"]:
            self.assertEqual(set(pos.keys()), ALLOWED_POSITION_KEYS)
            for v in pos.values():
                self.assertIsInstance(v, str)
        for edu in normalized["educations"]:
            self.assertEqual(set(edu.keys()), ALLOWED_EDUCATION_KEYS)
            for v in edu.values():
                self.assertIsInstance(v, str)
        self.assertEqual(
            normalized["profile_text"], normalized["profile_text"].lower()
        )

    def test_every_fixture_in_output_dir_matches_contract(self):
        """Run the script-equivalent path on every fixture and verify shape."""
        fixtures_dir = os.path.join(os.path.dirname(__file__), "fixtures")
        if not os.path.isdir(fixtures_dir):
            self.skipTest("no fixtures/ directory")
        names = [n for n in os.listdir(fixtures_dir) if n.lower().endswith(".json")]
        self.assertGreater(len(names), 0, "expected at least one fixture")
        for name in names:
            with open(os.path.join(fixtures_dir, name), encoding="utf-8") as f:
                raw = json.load(f)
            with self.subTest(fixture=name):
                self._assert_contract(normalize_profile(raw))

    def test_null_payload_meets_contract(self):
        self._assert_contract(normalize_profile({"positions": None, "educations": None}))

    def test_garbage_payload_meets_contract(self):
        self._assert_contract(normalize_profile(None))


class TestProcessFolder(unittest.TestCase):
    """End-to-end test of read-fixtures-write-output."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.in_dir = os.path.join(self.tmp, "in")
        self.out_dir = os.path.join(self.tmp, "out")
        os.makedirs(self.in_dir)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _write(self, name, payload):
        with open(os.path.join(self.in_dir, name), "w", encoding="utf-8") as f:
            f.write(payload)

    def test_processes_valid_and_malformed_files(self):
        self._write("good.json", json.dumps({"first_name": "A", "last_name": "B"}))
        self._write("broken.json", "{not valid json")  # must not crash
        results = process_folder(self.in_dir, self.out_dir)
        self.assertEqual(len(results), 2)
        with open(os.path.join(self.out_dir, "good.json"), encoding="utf-8") as f:
            data = json.load(f)
        self.assertEqual(data["full_name"], "A B")
        with open(os.path.join(self.out_dir, "broken.json"), encoding="utf-8") as f:
            data = json.load(f)
        self.assertEqual(data["full_name"], "")


if __name__ == "__main__":
    unittest.main()
