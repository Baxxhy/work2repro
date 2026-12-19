"""After seeing the mutation, diagnose the boundary of the integer abstraction."""
from pathlib import Path
src=Path('replay.py').read_text()
program="""import unittest
from pydantic import TypeAdapter, ValidationError
from pydantic.experimental.pipeline import validate_as
from typing import Annotated,Any
class Probe:
    def __init__(self,eq,ne):
        self.eq,self.ne=eq,ne
    def __eq__(self,other):
        return self.eq
    def __ne__(self,other):
        return self.ne
class RequirementTests(unittest.TestCase):
    def verify(self,eq,ne):
        adapter=TypeAdapter(Annotated[Any,validate_as(Any).not_eq(13)])
        value=Probe(eq,ne)
        if ne:
            try: result=adapter.validate_python(value)
            except ValidationError: self.fail('accepted by != but rejected')
            self.assertIs(result,value)
        else:
            with self.assertRaises(ValidationError):adapter.validate_python(value)
    def test_S19_FF(self):self.verify(False,False)
    def test_S19_FT(self):self.verify(False,True)
    def test_S19_TF(self):self.verify(True,False)
    def test_S19_TT(self):self.verify(True,True)
"""
src=src.replace("['S17','S19']","['S19']").replace("r.testsRun==5","r.testsRun==4").replace("{a:Path('suite_'+a+'.py').read_text() for a in ('initial','review','formal')}","{'posthoc':program}")
exec(compile(src,'replay.py','exec'))
