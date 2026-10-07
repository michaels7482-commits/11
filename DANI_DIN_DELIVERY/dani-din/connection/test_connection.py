import asyncio,json,os,sys,tempfile,unittest
from pathlib import Path
import httpx
APP=Path(os.environ.get('DANI_TEST_APP', str(Path(__file__).resolve().parents[1] if (Path(__file__).resolve().parents[1]/'danidin').is_dir() else Path('/workspace/v101-engine'))))
sys.path.insert(0,str(APP))
from danidin.config import Settings
from danidin.storage import Store
from danidin.engine import Engine
from gateway import create_gateway
from connect import configure

class ConnectionTests(unittest.IsolatedAsyncioTestCase):
 async def asyncSetUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  s=Settings(Path(self.tmp.name),models=(),embedding_model='');self.e=Engine(Store(s),s)
  self.c=httpx.AsyncClient(transport=httpx.ASGITransport(app=create_gateway(self.e,'test-key')),base_url='http://localhost')
  self.addAsyncCleanup(self.c.aclose)
 async def init(self):
  self.c.headers['authorization']='Bearer test-key'
  r=await self.c.post('/mcp',json={'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-11-25'}})
  self.assertEqual(r.status_code,200);self.c.headers['mcp-session-id']=r.headers['mcp-session-id'];self.c.headers['mcp-protocol-version']='2025-11-25'
  r=await self.c.post('/mcp',json={'jsonrpc':'2.0','method':'notifications/initialized'});self.assertEqual(r.status_code,202)
 async def test_rejects_missing_or_incorrect_authentication(self):
  self.assertEqual((await self.c.post('/mcp',json={})).status_code,401)
  self.c.headers['authorization']='Bearer incorrect';self.assertEqual((await self.c.post('/mcp',json={})).status_code,401)
 async def test_real_mcp_read_and_no_mutation_tools(self):
  await self.init()
  r=await self.c.post('/mcp',json={'jsonrpc':'2.0','id':2,'method':'tools/list'})
  names={t['name'] for t in r.json()['result']['tools']};self.assertIn('manager_status',names);self.assertNotIn('execute_approved',names)
  r=await self.c.post('/mcp',json={'jsonrpc':'2.0','id':3,'method':'tools/call','params':{'name':'manager_status','arguments':{}}})
  status=json.loads(r.json()['result']['content'][0]['text']);self.assertEqual(status['departments'],12)
  r=await self.c.post('/mcp',json={'jsonrpc':'2.0','id':4,'method':'tools/call','params':{'name':'dispatch_work','arguments':{}}})
  self.assertEqual(r.status_code,403);self.assertEqual(self.e.store.one('SELECT count(*) n FROM missions')['n'],0)
 async def test_browser_origin_and_large_body_rejected(self):
  await self.init();self.c.headers['origin']='https://untrusted.example'
  self.assertEqual((await self.c.post('/mcp',json={'jsonrpc':'2.0','id':3,'method':'ping'})).status_code,403)
  del self.c.headers['origin']
  self.assertEqual((await self.c.post('/mcp',content=b' '*65537,headers={'content-type':'application/json'})).status_code,413)
 async def test_deleted_or_forged_session_cannot_read(self):
  await self.init();self.assertEqual((await self.c.delete('/mcp')).status_code,204)
  self.assertEqual((await self.c.post('/mcp',json={'jsonrpc':'2.0','id':3,'method':'ping'})).status_code,404)
  self.c.headers['mcp-session-id']='forged';self.assertEqual((await self.c.post('/mcp',json={'jsonrpc':'2.0','id':3,'method':'ping'})).status_code,404)
 async def test_real_stdio_configuration_contains_no_key(self):
  result=configure(APP,Path(self.tmp.name))
  self.assertEqual(result['status'],'LOCAL_MCP_CONNECTION_VERIFIED')
  config=json.loads(Path(result['config']).read_text());self.assertEqual(config['mcpServers']['dani-din-local']['env']['DANI_DATA_DIR'],self.tmp.name)
  self.assertNotIn('connector.key',json.dumps(config));self.assertEqual(result['chatgpt_cloud_connection'],'NOT_CONFIGURED')
if __name__=='__main__':unittest.main()
