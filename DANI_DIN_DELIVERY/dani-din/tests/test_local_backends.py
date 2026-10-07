import asyncio
import json
from pathlib import Path
import tempfile
import unittest

import httpx

from danidin.config import Settings
from danidin.local_openai import OpenAILocalBackend
from danidin.memory import Memory
from danidin.models import ModelError
from danidin.storage import Store,now


class LocalBackendTests(unittest.TestCase):
    def test_nonlocal_endpoints_never_receive_inference(self):
        for url in ("https://api.openai.com","http://192.168.1.2:8080","http://user:secret@127.0.0.1:8080"):
            with self.subTest(url=url), self.assertRaises(ModelError):
                OpenAILocalBackend(Settings(Path("/tmp/not-created"),local_model_url=url))

    def test_real_protocol_fallback_identity_embeddings_and_pending_index(self):
        calls=[]
        def handle(request):
            calls.append(request.url.path)
            if request.url.path=="/v1/models": return httpx.Response(200,json={"data":[{"id":"model-b"},{"id":"embed"}]})
            payload=json.loads(request.content)
            if request.url.path=="/v1/embeddings": return httpx.Response(200,json={"model":"embed","data":[{"embedding":[3,4]}]})
            if payload["model"]=="model-a": return httpx.Response(404)
            return httpx.Response(200,json={"model":"actual-local","choices":[{"finish_reason":"stop","message":{"content":"local response"}}]})
        with tempfile.TemporaryDirectory() as temporary:
            settings=Settings(Path(temporary),models=("model-a","model-b"),embedding_model="embed",model_backend="openai-local")
            backend=OpenAILocalBackend(settings,transport=httpx.MockTransport(handle))
            result=asyncio.run(backend.generate("question"))
            self.assertTrue(result["available"]); self.assertEqual(result["model"],"actual-local")
            self.assertEqual(len(result["errors"]),1)
            self.assertTrue(asyncio.run(backend.health())["available"])
            store=Store(settings); memory=Memory(store,backend)
            store.execute("INSERT INTO memories VALUES(?,?,?,?,?,?,?,?,?)",("source-memory","OBSERVED","Evidence about solar batteries","source",.7,None,now(),None,None))
            report=asyncio.run(memory.index_pending())
            self.assertEqual(report["indexed"],1)
            record=store.one("SELECT * FROM memories WHERE id='source-memory'")
            self.assertEqual(record["embedding_model"],"embed")
            self.assertEqual(json.loads(record["embedding_json"]),[.6,.8])
            self.assertIn("/v1/chat/completions",calls); self.assertIn("/v1/embeddings",calls)

    def test_invalid_or_truncated_completion_is_unavailable(self):
        for choices in ([],[{"message":"bad"}],[{"finish_reason":"length","message":{"content":"incomplete"}}]):
            backend=OpenAILocalBackend(Settings(Path("/tmp/not-created"),models=("only",)),transport=httpx.MockTransport(lambda request:httpx.Response(200,json={"choices":choices})))
            result=asyncio.run(backend.generate("test"))
            self.assertFalse(result["available"]); self.assertEqual(result["text"],"")

    def test_failed_index_does_not_create_vectors_and_excludes_expired_memory(self):
        with tempfile.TemporaryDirectory() as temporary:
            settings=Settings(Path(temporary))
            backend=OpenAILocalBackend(settings,transport=httpx.MockTransport(lambda request:httpx.Response(503)))
            store=Store(settings); memory=Memory(store,backend)
            for identity,expiry in (("old",now()-1),("current",None)):
                store.execute("INSERT INTO memories VALUES(?,?,?,?,?,?,?,?,?)",(identity,"HYPOTHESIS","local facts","user",.7,expiry,now(),None,None))
            result=asyncio.run(memory.index_pending())
            self.assertFalse(result["available"]); self.assertEqual(result["indexed"],0); self.assertEqual(result["candidates"],1)
            self.assertIsNone(store.one("SELECT embedding_json FROM memories WHERE id='current'")["embedding_json"])


if __name__=="__main__": unittest.main()
