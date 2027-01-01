from metaflow.cmd.develop.stub_generator import StubGenerator

target = StubGenerator._reset


def build_cases():
    for seed in (
        set(),
        {('alpha', 'Beta')},
        {('pkg.mod', 'Thing'), ('other', 'Sub')},
    ):
        obj = StubGenerator('/tmp/s6-stub-output')
        obj._sub_module_imports = set(seed)
        yield {'args': (obj,), 'kwargs': {}}


def check_case(case):
    obj = case['args'][0] if case['args'] else case['kwargs'].get('self')
    try:
        target(*case['args'], **case['kwargs'])
    except Exception as exc:
        raise AssertionError('reset must complete normally') from exc
    assert len(obj._sub_module_imports) == 0
