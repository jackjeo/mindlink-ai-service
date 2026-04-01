from openai import AsyncOpenAI
from typing import List, Optional, Callable
from config import get_settings

settings = get_settings()


class LLMService:
    def __init__(
        self,
        provider: str = None,
        model: str = None,
        api_key: str = None,
        base_url: str = None
    ):
        self.provider = provider or settings.llm_provider
        self.model = model or settings.llm_model
        self.api_key = api_key or settings.llm_api_key
        self.base_url = base_url or settings.llm_base_url
        self.embed_model = settings.llm_embed_model
        
        self.client = AsyncOpenAI(
            api_key=self.api_key,
            base_url=self.base_url
        )

    async def chat(
        self,
        messages: List[dict],
        system_prompt: str = "",
        tools: Optional[List[dict]] = None
    ) -> str:
        if system_prompt:
            full_messages = [{"role": "system", "content": system_prompt}] + messages
        else:
            full_messages = messages
        
        params = {
            "model": self.model,
            "messages": full_messages
        }
        
        if tools:
            params["tools"] = tools
            params["tool_choice"] = "auto"
        
        response = await self.client.chat.completions.create(**params)
        
        if response.choices[0].finish_reason == "tool_calls":
            return response.choices[0].message.tool_calls[0].function.arguments
        
        return response.choices[0].message.content

    async def stream_chat(
        self,
        messages: List[dict],
        system_prompt: str = "",
        callback: Callable[[str], None] = None
    ):
        if system_prompt:
            full_messages = [{"role": "system", "content": system_prompt}] + messages
        else:
            full_messages = messages
        
        response = await self.client.chat.completions.create(
            model=self.model,
            messages=full_messages,
            stream=True
        )
        
        full_content = ""
        async for chunk in response:
            if chunk.choices[0].delta.content:
                content = chunk.choices[0].delta.content
                full_content += content
                if callback:
                    callback(content)
        
        return full_content

    async def embed(self, text: str) -> List[float]:
        response = await self.client.embeddings.create(
            model=self.embed_model,
            input=text
        )
        return response.data[0].embedding

    async def embed_batch(self, texts: List[str]) -> List[List[float]]:
        response = await self.client.embeddings.create(
            model=self.embed_model,
            input=texts
        )
        return [item.embedding for item in response.data]
