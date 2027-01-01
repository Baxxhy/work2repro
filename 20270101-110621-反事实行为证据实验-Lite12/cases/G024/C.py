import warnings
from mlflow.utils.rest_utils import validate_deployment_timeout_config

target = validate_deployment_timeout_config

def build_cases():
    for timeout, retry in [(None, None), (None, 0), (0, None), (0, 0), (1, 0), (1, 1), (1, 2), (0, 1)]:
        yield {'args': (timeout, retry), 'kwargs': {}}

def check_case(case):
    timeout, retry = case['args']
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        try:
            target(*case['args'], **case['kwargs'])
        except Exception as exc:
            raise AssertionError('validation must not raise for the specified timeout values') from exc
    expected = timeout is not None and retry is not None and retry < timeout
    assert bool(caught) == expected
