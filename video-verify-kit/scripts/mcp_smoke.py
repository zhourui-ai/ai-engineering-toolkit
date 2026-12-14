from pathlib import Path
import json,os,subprocess,threading,queue,time,sys
ROOT=Path(__file__).resolve().parents[1]
class Client:
    def __init__(self,config):
        self.p=subprocess.Popen([config['command'],*config.get('args',[])],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf-8',errors='replace',bufsize=1)
        self.q=queue.Queue();self.err=[];self.i=0
        def stdout():
            for line in self.p.stdout:
                try:self.q.put(json.loads(line))
                except ValueError:pass
        def stderr():
            for line in self.p.stderr:self.err.append(line)
        threading.Thread(target=stdout,daemon=True).start();threading.Thread(target=stderr,daemon=True).start()
    def send(self,method,params=None,notification=False):
        self.i+=1;msg={'jsonrpc':'2.0','method':method}
        if params is not None:msg['params']=params
        if not notification:msg['id']=self.i
        self.p.stdin.write(json.dumps(msg)+'\n');self.p.stdin.flush()
        if notification:return
        deadline=time.time()+180
        while time.time()<deadline:
            r=self.q.get(timeout=max(.1,deadline-time.time()))
            if r.get('id')==self.i:
                if 'error' in r:raise RuntimeError(r['error'])
                return r['result']
        raise TimeoutError(method)
    def call(self,name,args):
        r=self.send('tools/call',{'name':name,'arguments':args})
        if r.get('isError'):raise RuntimeError(r)
        return r
    def close(self):
        self.p.stdin.close()
        try:self.p.wait(timeout=5)
        except subprocess.TimeoutExpired:self.p.terminate()
def main():
    servers=json.loads(Path(os.environ.get('MCP_CONFIG_PATH', str(ROOT/'mcp.example.json'))).read_text(encoding='utf-8'))['mcpServers']
    results={}
    for name in ['filmcraft','effectcraft']:
        c=Client(servers[name]);log={};results[name]=log
        try:
            log['initialize']=c.send('initialize',{'protocolVersion':'2024-11-05','capabilities':{},'clientInfo':{'name':'WorkBuddy-video-kit-test','version':'1.0.0'}})
            c.send('notifications/initialized',{},True)
            ts=c.send('tools/list');log['tool_names']=[t['name'] for t in ts['tools']]
            (ROOT/f'tests/{name}-tools.json').write_text(json.dumps(ts,indent=2),encoding='utf-8')
            # Description discovery remains separate from state-changing test.
            log['inspect']=c.call('doc_inspect',{})
            log['status']='connected and inspect passed'
        except Exception as e:log['error']=str(e)
        finally:c.close()
    (ROOT/'tests/mcp-smoke.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({n:{k:v for k,v in d.items() if k in ['status','error','tool_names']} for n,d in results.items()},indent=2))
if __name__=='__main__':main()
