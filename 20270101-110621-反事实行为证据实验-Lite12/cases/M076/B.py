from hatch.project.config import ProjectConfig

target = ProjectConfig.matrices.fget

def build_cases():
    for matrix_data in ({}, {"build": {"config": {}, "envs": {}}}, {"test": {"config": {"python": "3.12"}, "envs": {"py312": {"python": "3.12"}}}}):
        project = ProjectConfig(".", {})
        project._matrices = matrix_data
        yield {"args": (project,), "kwargs": {}, "expected": matrix_data}

def check_case(case):
    result = target(*case["args"], **case["kwargs"])
    assert result is case["expected"], "matrices must return the configured dictionary unchanged"
