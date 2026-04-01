import signal
import asyncio
from typing import Dict, Any, Optional
from config import get_settings

settings = get_settings()


class SkillExecutionError(Exception):
    pass


class SkillExecutor:
    def __init__(self, timeout: int = None):
        self.timeout = timeout or settings.skill_exec_timeout

    async def execute(
        self,
        code: str,
        params: Dict[str, Any],
        context: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        context = context or {}
        
        def run_in_executor():
            return self._execute_sync(code, params, context)
        
        try:
            result = await asyncio.wait_for(
                asyncio.get_event_loop().run_in_executor(None, run_in_executor),
                timeout=self.timeout
            )
            return result
        except asyncio.TimeoutError:
            raise SkillExecutionError(f"Skill execution timeout after {self.timeout} seconds")

    def _execute_sync(
        self,
        code: str,
        params: Dict[str, Any],
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        import http.client
        import json
        import urllib.request
        import urllib.parse
        
        safe_globals = {
            "__builtins__": {
                "dict": dict,
                "list": list,
                "str": str,
                "int": int,
                "float": float,
                "bool": bool,
                "len": len,
                "range": range,
                "enumerate": enumerate,
                "zip": zip,
                "map": map,
                "filter": filter,
                "sorted": sorted,
                "min": min,
                "max": max,
                "sum": sum,
                "abs": abs,
                "round": round,
                "format": format,
                "isinstance": isinstance,
                "type": type,
                "print": print,
                "True": True,
                "False": False,
                "None": None,
            }
        }
        
        def http_get(url: str, headers: dict = None) -> dict:
            parsed = urllib.parse.urlparse(url)
            conn = http.client.HTTPSConnection(parsed.netloc)
            headers = headers or {}
            conn.request("GET", parsed.path + "?" + parsed.query, headers=headers)
            resp = conn.getresponse()
            return {"status": resp.status, "data": resp.read().decode()}
        
        def http_post(url: str, data: dict = None, headers: dict = None) -> dict:
            parsed = urllib.parse.urlparse(url)
            body = json.dumps(data or {}).encode() if data else None
            conn = http.client.HTTPSConnection(parsed.netloc)
            headers = headers or {}
            headers["Content-Type"] = "application/json"
            conn.request("POST", parsed.path, body=body, headers=headers)
            resp = conn.getresponse()
            return {"status": resp.status, "data": resp.read().decode()}
        
        sandbox = {
            "params": params,
            "context": context,
            "http": type("HttpClient", (), {
                "get": http_get,
                "post": http_post
            })(),
            "json": json,
            "result": None,
        }
        
        try:
            exec(code, safe_globals, sandbox)
            return {"status": "success", "data": sandbox.get("result")}
        except Exception as e:
            return {"status": "error", "error": str(e)}
