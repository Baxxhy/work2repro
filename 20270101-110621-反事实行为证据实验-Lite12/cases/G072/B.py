from hatch.project.config import BuildConfig, BuildTargetConfig

target = BuildTargetConfig.__init__

def build_cases():
    global_config_1 = BuildConfig({})
    config_1 = {'x': 1}
    yield {'args': (object.__new__(BuildTargetConfig), 'wheel', config_1, global_config_1), 'kwargs': {}}

    global_config_2 = BuildConfig({'directory': 'out', 'dependencies': ['a']})
    config_2 = {}
    yield {'args': (object.__new__(BuildTargetConfig), 'custom', config_2, global_config_2), 'kwargs': {}}

def check_case(case):
    args = case['args']
    kwargs = case['kwargs']
    instance, name, config, global_config = args[0], args[1], args[2], args[3]
    result = target(*args, **kwargs)
    if result is not None:
        raise AssertionError('constructor must return None')
    if instance._BuildTargetConfig__name != name:
        raise AssertionError('target name was not initialized correctly')
    if instance._BuildTargetConfig__config is not config:
        raise AssertionError('target config was not retained')
    if instance._BuildTargetConfig__global_config is not global_config:
        raise AssertionError('global config was not retained')