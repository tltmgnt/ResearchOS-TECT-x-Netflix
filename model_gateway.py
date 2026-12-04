"""Shared bounded provider transport; no tool execution or redirect following."""
import os
import json
import ssl
import urllib.request
from security_controls import strict_json

ENDPOINT="https://api.openai.com/v1/chat/completions"
MAX_RESPONSE=1024*1024

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        return None

def complete(messages):
    if os.environ.get("RESEARCHOS_ENABLE_MODEL")!="1":
        raise ValueError("External model mode is disabled")
    key,model=os.environ.get("OPENAI_API_KEY"),os.environ.get("OPENAI_MODEL")
    if not key or not model:
        raise ValueError("External model is not configured")
    try:
        request=urllib.request.Request(ENDPOINT,
            data=json.dumps({"model":model,"messages":messages},allow_nan=False).encode("utf-8"),
            headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"},method="POST")
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),
            urllib.request.HTTPSHandler(context=ssl.create_default_context()))
        with opener.open(request,timeout=30) as response:
            if response.status!=200:
                raise ValueError("Unexpected provider status")
            raw=response.read(MAX_RESPONSE+1)
        if len(raw)>MAX_RESPONSE:
            raise ValueError("Oversize model response")
        content=strict_json(raw)["choices"][0]["message"]["content"]
        if not isinstance(content,str) or not content.strip():
            raise ValueError("Empty model response")
        return content
    except Exception:
        raise ValueError("External model request failed; no draft saved") from None
