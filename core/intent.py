from typing import List, Optional
from core.llm import LLMService


class IntentResult:
    def __init__(self, intent: str, entities: dict = None, confidence: float = 0.0):
        self.intent = intent
        self.entities = entities or {}
        self.confidence = confidence


class IntentClassifier:
    def __init__(self, llm: LLMService):
        self.llm = llm
        self.intent_prompt = """你是一个意图识别助手。用户可能会说各种话来判断他们的意图。

可用意图：
- chat: 普通对话
- skill: 需要执行技能
- knowledge: 需要查询知识库
- memory: 记忆相关操作
- mixed: 混合意图

请分析用户消息，返回JSON格式：
{"intent": "意图名", "entities": {"key": "value"}, "confidence": 0.0-1.0}

只返回JSON，不要其他内容。
"""

    async def classify(self, message: str, context: dict = None) -> IntentResult:
        messages = [{"role": "user", "content": f"用户消息: {message}\n上下文: {context or {}}"}]
        
        try:
            response = await self.llm.chat(messages, system_prompt=self.intent_prompt)
            
            import json
            result = json.loads(response)
            return IntentResult(
                intent=result.get("intent", "chat"),
                entities=result.get("entities", {}),
                confidence=result.get("confidence", 0.5)
            )
        except Exception as e:
            return IntentResult(intent="chat", confidence=0.0)

    async def match_skill_triggers(self, message: str, triggers: List[str]) -> Optional[str]:
        if not triggers:
            return None
        
        trigger_list = "\n".join([f"- {t}" for t in triggers])
        prompt = f"""用户消息: {message}

请判断用户消息是否匹配以下触发词之一：
{trigger_list}

只返回匹配到的触发词，如果不匹配返回"none"。
只返回触发词文字，不要其他内容。"""
        
        messages = [{"role": "user", "content": prompt}]
        
        try:
            response = await self.llm.chat(messages)
            response = response.strip().lower()
            if response != "none":
                for t in triggers:
                    if t.lower() in response or response in t.lower():
                        return t
            return None
        except Exception:
            return None
