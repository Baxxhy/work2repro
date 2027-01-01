from hatch.project.config import BuildConfig, BuildTargetConfig

target = BuildTargetConfig.__init__

def build_cases():
    g = BuildConfig({})
    yield {'args': (object.__new__(BuildTargetConfig), 'wheel', {'x': 1}, g), 'kwargs': {}}
    g = BuildConfig({'directory': 'out', 'dependencies': ['a']})
    yield {'args': (object.__new__(BuildTargetConfig), 'custom', {}, g), 'kwargs': {}}

def check_case(case):
    obj, name, config, global_config = case['args']
    result = target(*case['args'], **case['kwargs'])
    if result is not None:
        raise AssertionError('constructor must return None')
    if obj._BuildTargetConfig__name != name:
        raise AssertionError('target name was not stored')
    if obj._BuildTargetConfig__config is not config:
        raise AssertionError('target configuration was not stored')
    if obj._BuildTargetConfig__global_config is not global_config:
        raise AssertionError('global configuration was not stored')