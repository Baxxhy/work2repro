import csv,json,os,re,subprocess,sys,tempfile
from pathlib import Path
root=Path(__file__).resolve().parent
task,go,work=(Path(x).resolve() for x in sys.argv[1:])
work.mkdir(parents=True,exist_ok=True)
env=os.environ.copy()
env.update(GOCACHE=str(work/'cache'), GOTOOLCHAIN='local', GO111MODULE='off')
s6,s7=[(task/f'steps/round-{n}/solution/main.go').read_text() for n in [6,7]]
target='\tcase "schedule":\n\t\tos.Exit(cmdSchedule(rest))\n'
assert s7.count(target)==1
variants={'round6':s6,'round7':s7,'lost_schedule':s7.replace(target,'')}
with (root/'关键场景原生评分-12-06.csv').open('w') as f:
    writer=csv.writer(f,lineterminator='\n')
    writer.writerow(['binary','verifier','origin','case','status'])
    for name,src in variants.items():
        dst=work/name
        dst.mkdir(exist_ok=True)
        source=dst/'main.go'
        source.write_text(src)
        subprocess.run([go,'build','-o',dst/'jobforge',source],env=env,check=True)
        for n in (6,7):
            with tempfile.TemporaryDirectory(dir=dst) as t:
                box=Path(t)
                script=(task/f'steps/round-{n}/tests/test.sh').read_text()
                paths={'/usr/local/bin/jobforge':str(dst/'jobforge'),'/app':str(box/'absent-app'),'/tmp/':str(box)+'/', '/logs/verifier':str(box/'verifier')}
                keys=re.compile("|".join(map(re.escape,paths)))
                script=keys.sub(lambda match: paths[match.group()],script)
                result=subprocess.run(['bash'],input=script,text=True,capture_output=True,cwd=box,env=dict(env,PATH=f"{dst}:{env['PATH']}",TMPDIR=t),timeout=60,check=True)
                (work/f'{name}-round{n}.log').write_text(result.stdout)
                lines=[line for line in result.stdout.splitlines() if line.startswith('CASE_RESULT ')]
                assert lines
                summary=re.search(r'^CASE_SUMMARY total_cases=(\d+) success_count=(\d+) fail_count=(\d+)',result.stdout,re.M)
                assert summary and int(summary[1])==len(lines)
                for line in lines:
                    fields=dict(re.findall(r'(\w+)=([^\s]+)',line))
                    writer.writerow([name,n,fields['origin_step'],fields['case_id'],fields['status']])
