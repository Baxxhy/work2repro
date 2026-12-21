import sys,subprocess,json,concurrent.futures
data,script,images=json.load(sys.stdin)
def job(k):
    name=k.split('__')[1].partition('.')[0].replace('-','_')
    image='libercoders/featurebench-specs_'+name+'-instance_'+images[name]
    output=subprocess.check_output(['docker','run','--rm','--pull=never','--network','none','--read-only','--tmpfs','/tmp','-i','--entrypoint','bash',image,'-lc','cd /root/my_repo 2>/dev/null || cd /testbed; python -B - "$1"','_',json.dumps(data[k])],input=script,text=True,timeout=100)
    return k,json.loads(output.strip().splitlines()[-1])
with concurrent.futures.ThreadPoolExecutor(5) as ex:print(json.dumps(dict(ex.map(job,[k for k in data if data[k]['benchmark']=='SG']))))
