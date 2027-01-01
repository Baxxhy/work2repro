from mlflow.entities.span import NoOpSpan

target = NoOpSpan.span_id.fget

def build_cases():
    yield {"args": (NoOpSpan(),), "kwargs": {}}


def check_case(case):
    try:
        result = target(*case["args"], **case["kwargs"])
    except Exception as exc:
        raise AssertionError('span_id must return None') from exc
    assert result is None
