"""Authenticated read-only MCP HTTP gateway. Defaults to loopback only."""
from __future__ import annotations
import argparse,hashlib,hmac,json,os,secrets,sys,time
from pathlib import Path
from fastapi import FastAPI,Request,HTTPException
from fastapi.responses import JSONResponse,Response

READ_ONLY={'health','manager_status','list_departments','automation_status','list_missions','search_memory'}
PROTOCOL='2025-11-25'

def create_gateway(engine,key):
    from danidin.mcp import MCPServer
    app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
    sessions={}
    def authorized(request):
        supplied=request.headers.get('authorization','')
        if not hmac.compare_digest(supplied.encode('utf-8'),('Bearer '+key).encode('utf-8')):
            raise HTTPException(401,'Authentication required',headers={'WWW-Authenticate':'Bearer'})
        if request.headers.get('origin'):
            raise HTTPException(403,'Browser-origin access is not supported')
    @app.post('/mcp')
    async def post(request:Request):
        authorized(request)
        if request.headers.get('content-type','').split(';')[0].strip()!='application/json':raise HTTPException(415,'JSON required')
        chunks=[];size=0
        async for chunk in request.stream():
            size+=len(chunk)
            if size>65536:raise HTTPException(413,'Request too large')
            chunks.append(chunk)
        try:message=json.loads(b''.join(chunks))
        except (ValueError,RecursionError):raise HTTPException(400,'Invalid JSON')
        if not isinstance(message,dict) or message.get('jsonrpc')!='2.0':raise HTTPException(400,'JSON-RPC object required')
        method=message.get('method');stamp=time.monotonic()
        for identity,(_,expires) in list(sessions.items()):
            if expires<stamp:sessions.pop(identity,None)
        if method=='initialize':
            if not isinstance(message.get('params'),dict) or message['params'].get('protocolVersion')!=PROTOCOL:raise HTTPException(400,'Use protocol version '+PROTOCOL)
            if request.headers.get('mcp-session-id'):raise HTTPException(400,'Initialize requires a new session')
            if len(sessions)>=32:raise HTTPException(429,'Session capacity reached')
            server=MCPServer(engine);result=await server.handle(message)
            if result is None or 'error' in result:raise HTTPException(400,'Initialization rejected')
            identity=secrets.token_hex(32);sessions[identity]=(server,stamp+600)
            return JSONResponse(result,headers={'Mcp-Session-Id':identity})
        identity=request.headers.get('mcp-session-id','')
        if identity not in sessions:raise HTTPException(404,'Session not found; initialize first')
        if request.headers.get('mcp-protocol-version')!=PROTOCOL:raise HTTPException(400,'MCP protocol version required')
        server,_=sessions[identity]
        if method not in {'notifications/initialized','ping','tools/list','tools/call'}:raise HTTPException(405,'Method unavailable')
        if method=='tools/call':
            params=message.get('params')
            if not isinstance(params,dict) or params.get('name') not in READ_ONLY:raise HTTPException(403,'Read-only tools only')
        result=await server.handle(message)
        if result is None:return Response(status_code=202)
        if method=='tools/list' and 'result' in result:
            result['result']['tools']=[t for t in result['result']['tools'] if t['name'] in READ_ONLY]
        return JSONResponse(result)
    @app.delete('/mcp')
    async def delete(request:Request):
        authorized(request)
        identity=request.headers.get('mcp-session-id','')
        if identity not in sessions:raise HTTPException(404,'Unknown session')
        sessions.pop(identity);return Response(status_code=204)
    return app

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--app-dir',type=Path,required=True);p.add_argument('--data-dir',type=Path,required=True)
    p.add_argument('--port',type=int,default=7476);args=p.parse_args()
    if not 1024<=args.port<=65535:p.error('Invalid port')
    root=args.app_dir.resolve();sys.path.insert(0,str(root))
    from danidin.config import Settings
    from danidin.storage import Store
    from danidin.engine import Engine
    from connect import private_key
    settings=Settings(args.data_dir.resolve(),models=(),embedding_model='')
    key=private_key(settings.data_dir)
    import uvicorn
    uvicorn.run(create_gateway(Engine(Store(settings),settings),key),host='127.0.0.1',port=args.port,
                access_log=False,server_header=False,proxy_headers=False)
if __name__=='__main__':main()
