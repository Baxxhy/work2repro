from hatch.project.config import ProjectConfig

target = ProjectConfig.matrices.fget

def build_cases():
    for matrix_data in ({}, {"build": {"config": {}, "envs": {}}}, {"test": {"config": {"python": "3.12"}, "envs": {"py312": {"python": "3.12"}}}}):
        project = ProjectConfig(".", {})
        project._matrices = matrix_data
        yield {"args": (project,), "kwargs": {}}

def check_case(case):
    try:
        result = target(*case["args"], **case["kwargs"])
    except Exception as exc:
        raise AssertionError("matrices must provide matrix configuration data as a dictionary") from exc
    assert isinstance(result, dict), "matrices must be a dictionary of matrix configuration data"
