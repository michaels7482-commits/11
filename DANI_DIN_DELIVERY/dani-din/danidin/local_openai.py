"""Local-only OpenAI-compatible protocol for llama.cpp or another local server.

No OpenAI account, API key or hosted OpenAI endpoint is used. Transport bounds
and loopback validation are shared with the Ollama backend.
"""
from dataclasses import replace

import httpx

from .models import (MAX_EMBED_TEXT, MAX_OUTPUT, MAX_PROMPT, MAX_SYSTEM, ModelRouter,
                     _bounded_text, _EndpointError, valid_vector)


class OpenAILocalBackend(ModelRouter):
    def __init__(self,settings,*,transport=None):
        super().__init__(replace(settings,ollama_url=settings.local_model_url),transport=transport)

    async def health(self):
        try:
            data=await self._request("GET","/v1/models")
            if not isinstance(data.get("data"),list): raise _EndpointError("Invalid local models listing")
            installed=[item["id"] for item in data.get("data",[]) if isinstance(item,dict) and isinstance(item.get("id"),str)]
            return dict(available=any(m in installed for m in self.models),server_available=True,models=installed,
                        configured_models=list(self.models),missing_models=[m for m in self.models if m not in installed],
                        embedding_model=self.embedding_model,embedding_available=self.embedding_model in installed,
                        runtime="openai-local",errors=[])
        except (httpx.HTTPError,_EndpointError,OSError,ValueError,TypeError,TimeoutError) as exc:
            return dict(available=False,server_available=False,models=[],configured_models=list(self.models),
                        missing_models=list(self.models),embedding_model=self.embedding_model,embedding_available=False,
                        runtime="openai-local",errors=[self._error(exc)])

    async def generate(self,prompt,role="researcher",system=""):
        _bounded_text(prompt,"prompt",MAX_PROMPT)
        _bounded_text(system,"system",MAX_SYSTEM,empty=True)
        errors=[]
        offset={"critic":1,"verifier":2}.get(role,0)%max(1,len(self.models))
        ordered=self.models[offset:]+self.models[:offset]
        for model in ordered:
            try:
                data=await self._request("POST","/v1/chat/completions",dict(model=model,stream=False,
                    messages=[dict(role="system",content=system),dict(role="user",content=prompt)],
                    max_tokens=1024,temperature=.2))
                choices=data.get("choices")
                if not isinstance(choices,list) or not choices: raise _EndpointError("Missing local completion choices")
                first=choices[0]
                message=first.get("message",{}) if isinstance(first,dict) else {}
                if not isinstance(message,dict): raise _EndpointError("Invalid local completion message")
                response=message.get("content")
                if not isinstance(response,str) or not response.strip() or len(response)>MAX_OUTPUT:
                    raise _EndpointError("Invalid or oversized local completion")
                if first.get("finish_reason") in {"length","content_filter"}:
                    raise _EndpointError("Local completion did not finish normally")
                actual=data.get("model",model)
                if not isinstance(actual,str) or not actual or len(actual)>200: raise _EndpointError("Invalid local model identity")
                return dict(available=True,model=actual,requested_model=model,text=response,errors=errors,
                            runtime="openai-local",role=role)
            except (httpx.HTTPError,_EndpointError,OSError,ValueError,TimeoutError) as exc:
                errors.append(self._error(exc,model))
        return dict(available=False,model=None,text="",errors=errors,runtime="openai-local",role=role)

    async def embed(self,text):
        _bounded_text(text,"embedding input",MAX_EMBED_TEXT)
        if not self.embedding_model:
            return dict(available=False,model=None,vector=[],errors=[dict(kind="UNCONFIGURED",error="No embedding model configured")])
        try:
            data=await self._request("POST","/v1/embeddings",dict(model=self.embedding_model,input=text))
            rows=data.get("data")
            vector=valid_vector(rows[0].get("embedding") if isinstance(rows,list) and len(rows)==1 and isinstance(rows[0],dict) else None)
            if vector is None: raise _EndpointError("Invalid local embedding vector")
            actual=data.get("model",self.embedding_model)
            if not isinstance(actual,str) or not actual or len(actual)>200: raise _EndpointError("Invalid embedding identity")
            return dict(available=True,model=actual,vector=vector,errors=[])
        except (httpx.HTTPError,_EndpointError,OSError,ValueError,TimeoutError) as exc:
            return dict(available=False,model=None,vector=[],errors=[self._error(exc,self.embedding_model)])
