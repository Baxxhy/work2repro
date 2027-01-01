from mlflow.entities.span import NoOpSpan

target = NoOpSpan.span_id.fget

def build_cases():
    yield {"args": (NoOpSpan(),), "kwargs": {}}

def check_case(case):
    result = target(*case["args"], **case["kwargs"])
    if result is not None:
        raise AssertionError("span_id must return None")
