import sys,os
current=None
def run():
    global current
    states={}
    if os.getenv('FORMAT')=='factory':
        import test_replay as t
        for i,c in enumerate(t.build_cases()):
            current='case'+str(i)
            try:t.check_case(c);states[current]='pass'
            except AssertionError:states[current]='reject'
            except Exception as e:states[current]=type(e).__name__
            current=None
    else:
        import pytest
        class Recorder:
            @pytest.hookimpl(tryfirst=True)
            def pytest_runtest_call(self,item):
                global current
                current=item.nodeid
            def pytest_runtest_logreport(self,report):
                global current
                if report.when=='call':
                    states[report.nodeid]='pass' if report.passed else ('reject' if report.failed and ('AssertionError' in str(report.longrepr) or 'DID NOT RAISE' in str(report.longrepr) or 'E       assert' in str(report.longrepr)) else 'unknown')
                    current=None
        pytest.main(['-q','/tmp/test_replay.py'],plugins=[Recorder()])
    return states
