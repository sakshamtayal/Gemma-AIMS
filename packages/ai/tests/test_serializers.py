"""Tests for NyayaBot AI serializers."""

import json
import unittest
from types import MappingProxyType
from pydantic import BaseModel
from packages.ai.serializers import MappingProxyJSONEncoder, freeze_dict, to_serializable


class DummySubSchema(BaseModel):
    name: str


class DummySchema(BaseModel):
    title: str
    sub: DummySubSchema


class CustomObject:

    def to_dict(self):
        return {"custom_key": "custom_value"}


class TestSerializers(unittest.TestCase):

    def test_freeze_dict_recursive(self):
        input_data = {
            "a": 1,
            "b": [2, 3, {"c": 4}],
            "d": {"e": {5, 6}},
            "f": (7, 8),
        }
        frozen = freeze_dict(input_data)

        # Verify type is MappingProxyType
        self.assertIsInstance(frozen, MappingProxyType)
        self.assertEqual(frozen["a"], 1)

        # Verify lists and sets are converted to tuples
        self.assertIsInstance(frozen["b"], tuple)
        self.assertEqual(frozen["b"][0], 2)
        self.assertEqual(frozen["b"][1], 3)
        self.assertIsInstance(frozen["b"][2], MappingProxyType)
        self.assertEqual(frozen["b"][2]["c"], 4)

        self.assertIsInstance(frozen["d"], MappingProxyType)
        self.assertIsInstance(frozen["d"]["e"], tuple)
        # Sets are unordered, so check membership
        self.assertEqual(set(frozen["d"]["e"]), {5, 6})

        self.assertIsInstance(frozen["f"], tuple)
        self.assertEqual(frozen["f"], (7, 8))

    def test_to_serializable(self):
        # Test with nested MappingProxyType, BaseModel instance, BaseModel class, and CustomObject
        frozen = freeze_dict({"x": [1, 2]})
        model_inst = DummySchema(title="test", sub=DummySubSchema(name="sub"))
        custom_obj = CustomObject()

        mixed = {
            "frozen": frozen,
            "model_inst": model_inst,
            "model_class": DummySchema,
            "custom": custom_obj,
        }

        serialized = to_serializable(mixed)

        # Verify normal dict/list structure
        self.assertIsInstance(serialized, dict)
        self.assertIsInstance(serialized["frozen"], dict)
        self.assertEqual(serialized["frozen"]["x"], [1, 2])

        self.assertIsInstance(serialized["model_inst"], dict)
        self.assertEqual(serialized["model_inst"]["title"], "test")
        self.assertEqual(serialized["model_inst"]["sub"]["name"], "sub")

        self.assertEqual(serialized["model_class"], "DummySchema")

        self.assertIsInstance(serialized["custom"], dict)
        self.assertEqual(serialized["custom"]["custom_key"], "custom_value")

    def test_mapping_proxy_json_encoder(self):
        frozen = freeze_dict({"a": [1, 2, {"b": 3}]})
        model_inst = DummySchema(title="test", sub=DummySubSchema(name="sub"))

        data = {
            "frozen": frozen,
            "model_inst": model_inst,
            "model_class": DummySchema,
        }

        json_str = json.dumps(data, cls=MappingProxyJSONEncoder)

        # Verify JSON content
        loaded = json.loads(json_str)
        self.assertEqual(loaded["frozen"]["a"], [1, 2, {"b": 3}])
        self.assertEqual(loaded["model_inst"]["title"], "test")
        self.assertEqual(loaded["model_inst"]["sub"]["name"], "sub")
        self.assertEqual(loaded["model_class"], "DummySchema")
