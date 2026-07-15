"""Tests for the structural citation regex parser."""

import unittest
from packages.rag.parser.citation_regex import parse_citation, STATUTES_ABBREVIATIONS


class TestStatuteAbbreviations(unittest.TestCase):
    def test_all_present(self):
        self.assertEqual(STATUTES_ABBREVIATIONS["bns"], "BNS")
        self.assertEqual(STATUTES_ABBREVIATIONS["bnss"], "BNSS")
        self.assertEqual(STATUTES_ABBREVIATIONS["bsa"], "BSA")
        self.assertEqual(STATUTES_ABBREVIATIONS["rti"], "RTI")


class TestParseCitation(unittest.TestCase):
    def test_bns_section(self):
        r = parse_citation("BNS Section 302")
        self.assertIsNotNone(r)
        if r:
            self.assertEqual(r["statute"], "BNS")
            self.assertEqual(r["section"], "Section 302")
            self.assertEqual(r["section_num"], "302")

    def test_section_of_statute(self):
        r = parse_citation("Section 302 of the BNS")
        self.assertIsNotNone(r)
        if r:
            self.assertEqual(r["statute"], "BNS")

    def test_sec_abbreviated(self):
        r = parse_citation("Sec. 8 of RTI Act")
        self.assertIsNotNone(r)
        if r:
            self.assertEqual(r["statute"], "RTI")
            self.assertEqual(r["section_num"], "8")

    def test_loose_digit(self):
        r = parse_citation("RTI 8")
        self.assertIsNotNone(r)
        if r:
            self.assertEqual(r["statute"], "RTI")

    def test_bnss_not_bns(self):
        r = parse_citation("BNSS 438")
        self.assertIsNotNone(r)
        if r:
            self.assertEqual(r["statute"], "BNSS")
            self.assertNotEqual(r["statute"], "BNS")

    def test_subsection(self):
        r = parse_citation("BNS Section 302(4)")
        self.assertIsNotNone(r)
        if r:
            self.assertEqual(r["subsection"], "4")

    def test_case_insensitive(self):
        r = parse_citation("bns section 302")
        self.assertIsNotNone(r)
        if r:
            self.assertEqual(r["statute"], "BNS")

    def test_empty_returns_none(self):
        self.assertIsNone(parse_citation(""))
        self.assertIsNone(parse_citation("   "))

    def test_no_statute_returns_none(self):
        self.assertIsNone(parse_citation("My landlord threw me out."))

    def test_deterministic(self):
        self.assertEqual(parse_citation("BNS Section 302"), parse_citation("BNS Section 302"))


if __name__ == "__main__":
    unittest.main()
