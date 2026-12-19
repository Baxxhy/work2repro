"""Provision already-pinned cached-image dependencies without network access."""
from __future__ import annotations

import io
from pathlib import Path
import tarfile


ROMAN_WHEEL = Path(__file__).parent / "wheels" / "roman-3.3-py2.py3-none-any.whl"


def ensure_cached_dependencies(container, *, repo: str, env_name: str = "testbed", instance_id: str = "") -> dict:
    """Honor the existing Sphinx roman==3.3 recipe in offline cached images.

    Do not upgrade installed packages, edit source, or change test commands.
    Failure to provision is infrastructure failure, never a test verdict.
    """
    module = "roman"
    wheel = ROMAN_WHEEL
    requirement = "roman==3.3"
    if instance_id == "matplotlib__matplotlib-23299":
        py = "/opt/miniconda3/envs/testbed/bin/python"
        rc, out = container.exec_run([py, "-c", "import pytest;print(pytest.__version__)"])
        if rc:
            raise RuntimeError("Cannot identify pytest version")
        if int(out.strip().split(b".")[0]) < 9:
            return {"status":"ALREADY_AVAILABLE","changes":[]}
        import hashlib
        module = "pytest"
        wheel = ROMAN_WHEEL.parent / "pytest-8.4.2-py3-none-any.whl"
        if hashlib.sha256(wheel.read_bytes()).hexdigest() != "872f880de3fc3a5bdc88a11b39c9710c3497a547cfa9320bc3c5e62fbf272e79":
            raise RuntimeError("Unexpected pytest wheel digest")
        requirement = "pytest==8.4.2"
    elif instance_id == "pylint-dev__pylint-4661":
        import hashlib
        module = "appdirs"
        wheel = ROMAN_WHEEL.parent / "appdirs-1.4.4-py2.py3-none-any.whl"
        if hashlib.sha256(wheel.read_bytes()).hexdigest() != "a841dacd6b99318a741b166adb07e19ee71a274450e68237b4650ca1055ab128":
            raise RuntimeError("Unexpected appdirs wheel digest")
        requirement = "appdirs==1.4.4"
    elif repo == "django/django" and instance_id == "django__django-17087":
        module = "psycopg2"
        requirement = "psycopg2-binary==2.9.10"
        matches = list(ROMAN_WHEEL.parent.glob("psycopg2_binary-2.9.10-cp311-cp311-*.whl"))
        if len(matches) != 1:
            raise RuntimeError("Expected one offline psycopg2 wheel for Django 17087")
        wheel = matches[0]
    elif repo != "sphinx-doc/sphinx":
        return {"status": "NOT_REQUIRED", "changes": []}
    if not env_name or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for c in env_name):
        raise ValueError("Invalid conda environment name")
    python = f"/opt/miniconda3/envs/{env_name}/bin/python"
    check = container.exec_run([python, "-c", f"import {module}"])
    if check.exit_code == 0 and module != "pytest":
        return {"status": "ALREADY_AVAILABLE", "changes": []}
    if not wheel.is_file():
        raise RuntimeError(f"Offline dependency wheel missing: {wheel}")
    archive = io.BytesIO()
    with tarfile.open(fileobj=archive, mode="w") as bundle:
        bundle.add(wheel, arcname=wheel.name)
    if not container.put_archive("/root", archive.getvalue()):
        raise RuntimeError(f"Could not stage the pinned {requirement} wheel")
    installed = container.exec_run([
        python, "-m", "pip", "install", "--no-index", "--no-deps",
        "--disable-pip-version-check", f"/root/{wheel.name}",
    ])
    if installed.exit_code != 0:
        output = installed.output.decode("utf-8", errors="replace")
        raise RuntimeError(f"Offline {requirement} installation failed: {output[-2000:]}")
    verified = container.exec_run([python, "-c", f"import {module}" + (";assert pytest.__version__ == '8.4.2'" if module=="pytest" else "")])
    if verified.exit_code != 0:
        raise RuntimeError(f"{module} import still fails after offline installation")
    return {"status": "REPAIRED", "changes": [f"installed {requirement} from bundled wheel"]}
