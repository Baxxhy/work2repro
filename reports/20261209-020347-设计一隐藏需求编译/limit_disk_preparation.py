"""Limit concurrent disk-heavy worktree preparation inside this experiment."""
from pathlib import Path

runner = Path("run_hidden.py")
code = runner.read_text()
old = """_original_run_cmd = task_state._run_cmd
def _run_task_state_cmd(container, command, timeout=60):
    if command == "cd /testbed && git add -A":
        timeout = max(timeout, 300)
    return _original_run_cmd(container, command, timeout=timeout)
task_state._run_cmd = _run_task_state_cmd
"""
new = """from mutation_pipeline.docker_runner import MutationDockerRunner
from threading import BoundedSemaphore
_disk_slots = BoundedSemaphore(3)
_docker_setup = MutationDockerRunner.setup_instance
def _limited_setup(self, pipeline_input):
    with _disk_slots:
        return _docker_setup(self, pipeline_input)
MutationDockerRunner.setup_instance = _limited_setup

_original_run_cmd = task_state._run_cmd
def _run_task_state_cmd(container, command, timeout=60):
    if command != "cd /testbed && git add -A":
        return _original_run_cmd(container, command, timeout=timeout)
    with _disk_slots:
        return _original_run_cmd(container, command, timeout=max(timeout, 600))
task_state._run_cmd = _run_task_state_cmd
"""
assert code.count(old) == 1
import_line = "from mutation_pipeline.docker_runner import MutationDockerRunner\n"
assert code.count(import_line) == 1
fixed = code.replace(import_line, "").replace(old, new)
compile(fixed,str(runner),"exec")
runner.write_text(fixed)
