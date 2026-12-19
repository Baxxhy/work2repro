import unittest
from typing import Annotated
from pydantic import BaseModel, computed_field, TypeAdapter, ValidationError
from pydantic.experimental.pipeline import validate_as

class RequirementTests(unittest.TestCase):
    def test_S17_0(self):
        class Model(BaseModel):
            @computed_field
            @property
            def total(self) -> int:
                return 7
        visible = 'total=' in repr(Model())
        self.assertTrue(visible)

    def test_S17_1(self):
        class Model(BaseModel):
            @computed_field
            @property
            def _total(self) -> int:
                return 7
        visible = '_total=' in repr(Model())
        self.assertFalse(visible)

    def test_S17_2(self):
        class Model(BaseModel):
            @computed_field(repr=False)
            @property
            def total(self) -> int:
                return 7
        visible = 'total=' in repr(Model())
        self.assertFalse(visible)

    def test_S17_3(self):
        class Model(BaseModel):
            @computed_field(repr=True)
            @property
            def _total(self) -> int:
                return 7
        visible = '_total=' in repr(Model())
        self.assertTrue(visible)

    def test_S17_4(self):
        class Model(BaseModel):
            @computed_field(repr=True)
            @property
            def total(self) -> int:
                return 7
        visible = 'total=' in repr(Model())
        self.assertEqual(visible, bool(Model.model_computed_fields['total'].repr))

    def test_S19_0(self):
        p = validate_as(int).not_eq(1)
        adapter = TypeAdapter(Annotated[int, p])
        adapter.validate_python(2)

    def test_S19_1(self):
        p = validate_as(int).not_eq(2)
        adapter = TypeAdapter(Annotated[int, p])
        with self.assertRaises(ValidationError):
            adapter.validate_python(2)

    def test_S19_2(self):
        p = validate_as(int).transform(lambda x: x + (1)).not_eq(2)
        adapter = TypeAdapter(Annotated[int, p])
        with self.assertRaises(ValidationError):
            adapter.validate_python(1)

    def test_S19_3(self):
        p = validate_as(int).not_eq(3)
        adapter = TypeAdapter(Annotated[int, p])
        adapter.validate_python(-3)

    def test_S19_4(self):
        p = validate_as(int).not_eq(0)
        adapter = TypeAdapter(Annotated[int, p])
        with self.assertRaises(ValidationError):
            adapter.validate_python(0)

if __name__ == '__main__':
    unittest.main()
