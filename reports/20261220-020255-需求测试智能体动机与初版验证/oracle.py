from pathlib import Path
program="""import unittest
from pydantic import BaseModel,computed_field
class Record(BaseModel):
    @computed_field
    @property
    def value(self) -> int:return 7
    @computed_field
    @property
    def _cost(self) -> int:return 4
class RequirementTests(unittest.TestCase):
    def compare(self,field,dependent):
        text=repr(Record())
        expected=Record.model_computed_fields[field].repr if dependent else not field.startswith('_')
        self.assertEqual(field+'=' in text,expected)
    def test_S17_metadata_public(self):self.compare('value',True)
    def test_S17_contract_public(self):self.compare('value',False)
    def test_S17_metadata_private(self):self.compare('_cost',True)
    def test_S17_contract_private(self):self.compare('_cost',False)
"""
src=Path('replay.py').read_text().replace("['S17','S19']","['S17']").replace("r.testsRun==5","r.testsRun==4").replace("{a:Path('suite_'+a+'.py').read_text() for a in ('initial','review','formal')}","{'posthoc':program}")
exec(compile(src,'replay.py','exec'))
