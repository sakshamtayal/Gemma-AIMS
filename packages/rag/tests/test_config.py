"""Unit tests for the clean configuration contracts and query validation."""

import unittest
from packages.rag.interfaces import RAGQuery
from packages.domain.value_objects import Jurisdiction


class TestRAGConfig(unittest.TestCase):

    def test_query_schema_validation(self):
        query = RAGQuery(
            text="BNS Section 302",
            jurisdiction=Jurisdiction.IN_DL.value,
            max_results=5
        )
        self.assertEqual(query.max_results, 5)
        self.assertEqual(query.jurisdiction, "IN-DL")
        self.assertEqual(query.language, "en")

    def test_invalid_parameters_raised(self):
        with self.assertRaises(TypeError):
            # Missing mandatory positional field `text`
            RAGQuery()

if __name__ == "__main__":
    unittest.main()
