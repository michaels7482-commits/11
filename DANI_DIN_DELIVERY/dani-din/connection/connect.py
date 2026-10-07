"""Generate machine-specific connector configuration and verify real stdio MCP."""
import argparse,json,os,re,secrets,subprocess,sys
from pathlib import Path

def private_key(data):
    data.mkdir(parents=True,exist_ok=True)
    path=data/'connector.key'
    if path.is_symlink():raise ValueError('Connector key cannot be a symbolic link')
    try:
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'w',encoding='ascii') as s:s.write(secrets.token_hex(32)+'\n')
    except FileExistsError:pass
    if not path.is_file() or path.stat().st_size>100:raise ValueError('Invalid key file')
    key=path.read_text(encoding='ascii').strip()
    if not re.fullmatch('[0-9a-f]{64}',key):raise ValueError('Invalid connector key')
    return key

def configure(root,data):
    root=root.resolve();data=data.resolve()
    python=root/'.venv'/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
    server=root/'scripts/mcp_server.py'
    if not python.is_file() or not server.is_file():raise ValueError('Install the complete engine first')
    config={'mcpServers':{'dani-din-local':{'command':str(python),'args':[str(server)],
      'env':{'DANI_DATA_DIR':str(data),'DANI_MODELS':'','DANI_EMBEDDING_MODEL':'','PYTHONUTF8':'1','PYTHONIOENCODING':'utf-8'}}}}
    entry=config['mcpServers']['dani-din-local']
    messages=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-11-25','capabilities':{},'clientInfo':{'name':'dani-din-connector-check','version':'1'}}},
              {'jsonrpc':'2.0','method':'notifications/initialized'},
              {'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':'manager_status','arguments':{}}}]
    result=subprocess.run([entry['command'],*entry['args']],env={**os.environ,**entry['env']},
      input=''.join(json.dumps(m)+'\n' for m in messages),capture_output=True,text=True,encoding='utf-8',timeout=20,cwd=root)
    if result.returncode or len(result.stdout)>65536:raise RuntimeError('MCP subprocess check failed')
    replies=[json.loads(line) for line in result.stdout.splitlines()]
    if len(replies)!=2 or replies[0].get('id')!=1 or 'error' in replies[0] or replies[1].get('id')!=2:raise RuntimeError('MCP handshake rejected')
    value=replies[1].get('result',{})
    if value.get('isError') or not value.get('content'):raise RuntimeError('Manager read failed')
    manager=json.loads(value['content'][0]['text'])
    if manager.get('manager')!='דני־דין' or manager.get('departments')!=12:raise RuntimeError('Unexpected engine identity')
    private_key(data)
    config_path=data/'mcp-client.json';config_path.write_text(json.dumps(config,ensure_ascii=False,indent=2),encoding='utf-8')
    receipt={'status':'LOCAL_MCP_CONNECTION_VERIFIED','checks':['real initialize handshake','real manager_status read','12 departments'],'config':str(config_path),
      'http_gateway':'127.0.0.1:7476/mcp','http_authentication':'Bearer; key stored locally in connector.key',
      'chatgpt_cloud_connection':'NOT_CONFIGURED','external_https_endpoint':'NOT_CONFIGURED'}
    (data/'CONNECTION_RECEIPT.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8')
    return receipt
def verify_http(data,port=7476):
    import urllib.request
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    headers={'authorization':'Bearer '+private_key(data),'content-type':'application/json'}
    url='http://127.0.0.1:'+str(port)+'/mcp'
    def send(payload):
        req=urllib.request.Request(url,data=json.dumps(payload).encode(),headers=headers)
        with opener.open(req,timeout=5) as r:
            return r.status,r.headers,json.loads(r.read(65536)) if r.status==200 else None
    _,response,body=send({'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-11-25'}})
    headers['mcp-session-id']=response['mcp-session-id'];headers['mcp-protocol-version']='2025-11-25'
    send({'jsonrpc':'2.0','method':'notifications/initialized'})
    _,_,body=send({'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':'manager_status','arguments':{}}})
    status=json.loads(body['result']['content'][0]['text'])
    if body['result'].get('isError') or status.get('departments')!=12:raise RuntimeError('HTTP gateway check failed')
    with opener.open(urllib.request.Request(url,method='DELETE',headers=headers),timeout=5) as r:
        if r.status!=204:raise RuntimeError('Session cleanup failed')
    result={'status':'LOCAL_HTTP_MCP_CONNECTION_VERIFIED','authenticated':True,'read_only':True,'remote_https':'NOT_CONFIGURED','chatgpt_cloud':'NOT_CONFIGURED'}
    (data/'HTTP_CONNECTION_RECEIPT.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--app-dir',type=Path,required=True);p.add_argument('--data-dir',type=Path,required=True);p.add_argument('--http-check',action='store_true');p.add_argument('--port',type=int,default=7476)
    a=p.parse_args()
    try:print(json.dumps(verify_http(a.data_dir,a.port) if a.http_check else configure(a.app_dir,a.data_dir),ensure_ascii=False))
    except Exception as exc:print('CONNECTION_FAILED: '+type(exc).__name__,file=sys.stderr);raise SystemExit(1)
