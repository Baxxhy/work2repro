"""Build or run a command in an offline temporary workspace."""
import subprocess


def run(work, compiler, argv):
    cmd = ["/usr/bin/bwrap", "--unshare-all", "--die-with-parent",
           "--ro-bind", "/usr", "/usr", "--ro-bind", "/bin", "/bin", "--ro-bind", "/lib", "/lib",
           "--ro-bind", "/lib64", "/lib64", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
           "--ro-bind", str(compiler), "/go", "--bind", str(work), "/app", "--chdir", "/app"]
    for k, v in {"PATH": "/go/bin:/usr/bin:/bin", "HOME": "/tmp", "GOROOT": "/go",
                 "GOPROXY": "off", "GOSUMDB": "off", "GOTOOLCHAIN": "local",
                 "CGO_ENABLED": "0", "GOENV": "off", "GOCACHE": "/app/.cache"}.items():
        cmd.extend(("--setenv", k, v))
    return subprocess.run(cmd + argv, text=True, capture_output=True, timeout=120, env={})
