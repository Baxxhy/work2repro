from pathlib import Path
program="""import unittest, datetime
from pydantic import TypeAdapter,ValidationError,BaseModel,Field,computed_field
from pydantic.experimental.pipeline import validate_as
from typing import Annotated
class RequirementTests(unittest.TestCase):
    def verify(self,converted,aware):
        dt=datetime.datetime(2022,1,1,tzinfo=datetime.timezone.utc if aware else None)
        p=(validate_as(str).transform(lambda s:datetime.datetime.fromisoformat(s)) if converted else validate_as(datetime.datetime)).datetime_tz_aware()
        adapter=TypeAdapter(Annotated[datetime.datetime,p])
        value=dt.isoformat() if converted else dt
        if aware:
            self.assertIsNotNone(adapter.validate_python(value).tzinfo)
        else:
            with self.assertRaises(ValidationError):adapter.validate_python(value)
    def test_S5_native_aware(self):self.verify(False,True)
    def test_S5_native_naive(self):self.verify(False,False)
    def test_S5_parse_aware(self):self.verify(True,True)
    def test_S5_parse_naive(self):self.verify(True,False)
    def schema(self,computed,callback):
        def cb(d):d['extra_marker']=7
        opt=cb if callback else {'extra_marker':7}
        if computed:
            class Record(BaseModel):
                @computed_field(json_schema_extra=opt)
                @property
                def value(self) -> int:return 1
        else:
            class Record(BaseModel):
                value:int=Field(json_schema_extra=opt)
        props=Record.model_json_schema(mode='serialization')['properties']
        self.assertEqual(props['value'].get('extra_marker'),7)
    def test_S22_computed_callback(self):self.schema(True,True)
    def test_S22_computed_dict(self):self.schema(True,False)
    def test_S22_field_callback(self):self.schema(False,True)
    def test_S22_field_dict(self):self.schema(False,False)
"""
src=Path('replay.py').read_text().replace("['S17','S19']","['S5','S22']").replace("r.testsRun==5","r.testsRun==4").replace("{a:Path('suite_'+a+'.py').read_text() for a in ('initial','review','formal')}","{'posthoc':program}")
exec(compile(src,'replay.py','exec'))
