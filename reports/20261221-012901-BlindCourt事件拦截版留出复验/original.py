"""Compatibility shim. An accidental access to this unused symbol must fail."""
import runpy
import blindcourt.referee as referee
def unused(*args,**kwargs):
 raise AssertionError("obsolete import was called")
assert not hasattr(referee,'_extract_test_bodies')
referee._extract_test_bodies=unused
runpy.run_path('challenge.py',run_name='__main__')
