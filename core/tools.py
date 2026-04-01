from typing import Dict, Any
import httpx


class BuiltInTools:
    @staticmethod
    async def get_weather(city: str) -> Dict[str, Any]:
        return {
            "status": "success",
            "data": {
                "city": city,
                "weather": "sunny",
                "temperature": 25
            }
        }

    @staticmethod
    async def search_web(query: str) -> Dict[str, Any]:
        return {
            "status": "success",
            "data": {
                "query": query,
                "results": []
            }
        }

    @staticmethod
    async def get_current_time() -> Dict[str, Any]:
        from datetime import datetime
        return {
            "status": "success",
            "data": {
                "datetime": datetime.now().isoformat()
            }
        }


TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "获取指定城市的天气信息",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {
                        "type": "string",
                        "description": "城市名称"
                    }
                },
                "required": ["city"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "search_web",
            "description": "搜索网页获取信息",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "搜索关键词"
                    }
                },
                "required": ["query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_current_time",
            "description": "获取当前日期时间",
            "parameters": {
                "type": "object",
                "properties": {}
            }
        }
    }
]


async def execute_builtin_tool(tool_name: str, arguments: dict) -> dict:
    tools = BuiltInTools()
    method = getattr(tools, tool_name, None)
    
    if method and callable(method):
        return await method(**arguments)
    
    return {"status": "error", "error": f"Unknown tool: {tool_name}"}
