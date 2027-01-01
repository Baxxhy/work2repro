from hatch.project.config import BuildConfig, BuildTargetConfig

target = BuildTargetConfig.__init__

def build_cases():
    g = BuildConfig({})
    yield {'args': (object.__new__(BuildTargetConfig), 'wheel', {'x': 1}, g), 'kwargs': {}}
    g = BuildConfig({'directory': 'out', 'dependencies': ['a']})
    yield {'args': (object.__new__(BuildTargetConfig), 'custom', {}, g), 'kwargs': {}}

def check_case(case):
    try:
        result = target(*case['args'], **case['kwargs'])
    except Exception as exc:
        raise AssertionError('constructor must initialize successfully for valid arguments') from exc
    assert result is None
