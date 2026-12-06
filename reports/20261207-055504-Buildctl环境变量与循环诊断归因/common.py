import hashlib
import re
import subprocess


def sha(data):
    return hashlib.sha256(data).hexdigest()


def scoped(work, sdk, deps, argv):
    cmd = ["/usr/bin/bwrap", "--unshare-all", "--die-with-parent",
           "--ro-bind", "/usr", "/usr", "--ro-bind", "/bin", "/bin", "--ro-bind", "/lib", "/lib",
           "--ro-bind", "/lib64", "/lib64", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
           "--ro-bind", str(sdk), "/go", "--ro-bind", str(deps), "/gomod",
           "--bind", str(work), "/app", "--chdir", "/app"]
    for k, v in {"PATH": "/go/bin:/usr/bin:/bin", "HOME": "/tmp", "GOROOT": "/go",
                 "GOPROXY": "off", "GOSUMDB": "off", "GOTOOLCHAIN": "local",
                 "CGO_ENABLED": "0", "GOENV": "off", "GOCACHE": "/app/.cache",
                 "GOMODCACHE": "/gomod", "LANG": "C"}.items():
        cmd.extend(("--setenv", k, v))
    return subprocess.run(cmd + argv, text=True, capture_output=True, timeout=40, env={})


def command(trace, step, ordinal):
    s = next(x for x in trace["steps"] if x["step_id"] == step)
    return s["tool_calls"][ordinal]["arguments"]["keystrokes"]


def heredoc(text, marker):
    return re.search(rf"(?ms)^[^\n]+<<[ ]*'{marker}'\n(.*?)^{marker}$", text)[1]


def replace_once(source, a, b):
    assert source.count(a) == 1, a
    return source.replace(a, b)
