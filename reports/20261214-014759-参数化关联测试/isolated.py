import json, os, re, subprocess, tempfile
from pathlib import Path

def ask(cli, model, instruction, data):
    with tempfile.TemporaryDirectory(prefix='spec-fv-') as tmp:
        out=Path(tmp)/'result'
        cmd=[str(cli),'exec','--ignore-user-config','--ephemeral','--skip-git-repo-check','-s','read-only','-m',model,'-c','web_search="disabled"']
        for tool in ('shell_tool','unified_exec','plugins','multi_agent'):
            cmd+=['--disable',tool]
        cmd+=['-C',tmp,'-o',str(out),'-']
        # A fresh mount/PID namespace contains only the CLI, system libraries,
        # its login credential and this request's empty temporary directory.
        binary=Path(cli).resolve()
        isolated=['bwrap','--die-with-parent','--new-session','--unshare-pid',
                  '--unshare-ipc','--unshare-uts','--proc','/proc','--dev','/dev',
                  '--tmpfs','/tmp','--dir','/home/model/.codex','--dir','/runtime',
                  '--ro-bind',str(binary),'/runtime/codex',
                  '--ro-bind',str(Path.home()/'.codex/auth.json'),'/home/model/.codex/auth.json',
                  '--bind',tmp,tmp,'--chdir',tmp,'--setenv','HOME','/home/model',
                  '--setenv','CODEX_HOME','/home/model/.codex']
        for folder in ('/etc/ssl/certs','/etc/resolv.conf','/etc/hosts','/etc/nsswitch.conf'):
            if Path(folder).exists(): isolated+=['--ro-bind',folder,folder]
        env={k:v for k,v in os.environ.items() if k.lower() in
             {'path','lang','http_proxy','https_proxy','all_proxy','no_proxy'}}
        subprocess.run(isolated+['--','/runtime/codex',*cmd[1:]],env=env,input=instruction+'\n'+json.dumps(data,ensure_ascii=False),cwd=tmp,
                       text=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=180,check=True)
        return re.sub(r'^\x60{3}(?:json|python)?\s*|\s*\x60{3}$','',out.read_text().strip())
