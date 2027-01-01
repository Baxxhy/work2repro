from pathlib import Path as SysPath
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from hatch.project.core import Project
from hatch.utils.fs import Path
from hatch.env.internal import is_isolated_environment, get_internal_env_config

target = Project.get_environment

class _Config:
    def __init__(self, name, cfg):
        self.internal_envs = {name: cfg}
        self.envs = {}
        self.matrix_variables = {}
    def finalize_env_overrides(self, option_types):
        pass

class _CaptureEnvironment:
    @classmethod
    def get_option_types(cls):
        return {}
    def __init__(self, *args):
        self.location, self.metadata, self.name, self.config = args[:4]
        self.data_directory, self.isolated_data_directory = args[5:7]

class _EnvironmentManager:
    def get(self, kind):
        return _CaptureEnvironment if kind == "capture" else None

class _App:
    def __init__(self, data_dir, env_dir):
        self.data_dir = data_dir
        self.env_dir = env_dir
        self.env = "probe"
        self.verbosity = 0
        self.platform = object()
    def get_env_directory(self, kind):
        return self.env_dir / kind
    def abort(self, message):
        raise RuntimeError(message)

def _project(location, env_name, config, app):
    p = Project(location, locate=False)
    p._plugin_manager = SimpleNamespace(environment=_EnvironmentManager())
    p._config = _Config(env_name, config)
    p._metadata = object()
    p.set_app(app)
    return p

def build_cases():
    with TemporaryDirectory() as td:
        root = Path(td)
        data, envdir = root / "data", root / "user-env"
        data.mkdir(); envdir.mkdir()
        # A file location forces the type-level data directory, even for a normally isolated env.
        isolated_cfg = get_internal_env_config()["hatch-static-analysis"].copy()
        isolated_cfg["type"] = "capture"
        file_path = root / "project.toml"
        file_path.write_text("")
        app = _App(data, envdir)
        yield {"args": (_project(file_path, "hatch-static-analysis", isolated_cfg, app), "hatch-static-analysis"), "kwargs": {}}
        # A default internal environment is isolated when project location is a directory.
        loc = root / "project"
        loc.mkdir()
        app2 = _App(data, envdir)
        yield {"args": (_project(loc, "hatch-static-analysis", isolated_cfg.copy(), app2), "hatch-static-analysis"), "kwargs": {}}
        # A non-isolated environment uses the configured user environment directory.
        normal_cfg = {"type": "capture", "dependencies": ["example"]}
        app3 = _App(data, envdir)
        yield {"args": (_project(loc, "custom", normal_cfg, app3), "custom"), "kwargs": {}}
        # Exercise the isolation predicate's builder and skip-install gates.
        builder_cfg = isolated_cfg.copy()
        builder_cfg["builder"] = True
        app4 = _App(data, envdir)
        yield {"args": (_project(loc, "hatch-static-analysis", builder_cfg, app4), "hatch-static-analysis"), "kwargs": {}}
        install_cfg = isolated_cfg.copy()
        install_cfg.pop("skip-install", None)
        app5 = _App(data, envdir)
        yield {"args": (_project(loc, "hatch-static-analysis", install_cfg, app5), "hatch-static-analysis"), "kwargs": {}}

def check_case(case):
    project = case["args"][0] if case["args"] else case["kwargs"].get("self")
    try:
        result = target(*case["args"], **case["kwargs"])
    except Exception as exc:
        raise AssertionError("get_environment must determine and return an environment with data directories") from exc
    cfg = project.config.internal_envs.get(result.name, project.config.envs.get(result.name))
    kind = cfg["type"]
    if project.location.is_file():
        expected_data = expected_isolated = project.app.data_dir / "env" / kind
    elif is_isolated_environment(result.name, cfg):
        expected_data = expected_isolated = project.app.data_dir / "env" / ".internal" / result.name
    else:
        expected_data = project.app.get_env_directory(kind)
        expected_isolated = project.app.data_dir / "env" / kind
    assert result.data_directory == expected_data
    assert result.isolated_data_directory == expected_isolated
