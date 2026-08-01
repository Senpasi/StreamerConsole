from .base_trigger import BaseTrigger
from prompts_lib import PromptsLib
from typing import Dict, Any, Optional, List
import json
import re

class OpenAIMessage(BaseTrigger):
    def __init__(self, app, config, logger):
        super().__init__(app, config, logger)
        self.prompts = PromptsLib()
        self.prompt_template = self.config.get("profile", "default")
        self.prompt_data = self.prompts.get_profile(self.prompt_template, {})
        self.model = self.config.get("model") or self.prompt_data.get("model", "tngtech/deepseek-r1t2-chimera:free")

    def execute_action(self, action, args):
        try:

            context = self.make_context_dict(action, args)
            response = self.use_openai(self.get_system_prompt(action, context), self.get_user_prompt(action, context))
            if not response:
                return

            message = response.choices[0].message

            if not message.tool_calls:
                ai_message = self._clean_response(message.content.strip())

                targets = self.config.get("target", "game")
                if isinstance(targets, str):
                    targets = [targets]
                target_key = self.config.get("target_key")  # for context
                for target in targets:
                    if target == "game":
                        self.app.send_message("game", ai_message)
                    elif target == "upstream" and target_key:
                        if data:=self._parse_static_json(ai_message):
                            self.app.send_upstream(data)
                        else:
                            self.log("Skip upstream {ai_message}", "debug")
                    elif target == "context-stream" and target_key:
                        self.app.context.add(target_key, ai_message)
                    elif target == "context":
                        self.app.context.set(target_key, ai_message)
                    else:
                        self.log(f"Invalid target specified in config: {target}\n AI message: {ai_message}", "error")
                        continue
                    self.log(f"AI generated and sent: {ai_message}", "info")
            else:
                for tool_call in message.tool_calls:
                    func_name = tool_call.function.name
                    if func_name not in self.config.get("tools", []):
                        self.log(f"Invalid tool called: {func_name}", "error")
                        continue
                    try:
                        func_args = json.loads(tool_call.function.arguments)

                        result = self._call_tool(func_name, func_args, args)
                        self.log(f"Tool called: {func_name}({func_args}) → {result}", "info")

                    except Exception as e:
                        self.log(f"Error calling tool {func_name}: {e}", "error")
                        result = f"Ошибка выполнения: {e}"

        except Exception as e:
            self.log(f"Error in OpenAIMessage: {e}", "error")

    def make_context_dict(self, action, args):
        return {**self.app.context, **args}

    def get_system_prompt(self, action, context, system_prompt=None):
        if system_prompt is None:
            system_prompt = self.config.get("system_prompt") or self.prompt_data.get("system_prompt", "")
        if self.prompts.has_prompt(system_prompt):
            return self.prompts.get_prompt(system_prompt).render(**context)
        return self.jinja_env.from_string(system_prompt).render(**context)

    def get_user_prompt(self, action, context, user_prompt=None):
        if user_prompt is None:
            user_prompt = self.config.get("user_prompt") or self.prompt_data.get("user_prompt", "")
        if self.prompts.has_prompt(user_prompt):
            return self.prompts.get_prompt(user_prompt).render(**context)
        return self.jinja_env.from_string(user_prompt).render(**context)

    def use_openai(self, system_prompt, user_prompt):
        openai_client = self.app.get_openai_client(self.prompt_data.get('connection'))
        if not openai_client:
            self.log("OpenAI client not initialized, skipping action", "info")
            return None
        params = self.prompt_data.get('params', {}).copy()
        params.setdefault("max_tokens", 8000)
        params.setdefault("temperature", 0.2)
        params.setdefault("top_p", 0.9)
        params.update(self.config.get('openai',{}))
        # tool_choice = self.config.get("tool_choice") or self.prompt_data.get("tool_choice", "auto")
        if not self.prompt_data.get('disable_tools'):
            params.setdefault('tools', self._get_tools())

        return openai_client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            **params
        )

    # def _generate_content(
    #         self,
    #         context: Dict[str, Any],
    #         fallback_to_llm: bool = True
    # ) -> Dict[str, Any]:
    #     """
    #     Генерирует контент: сначала статику, потом LLM.
    #     Возвращает словарь ключей → строк.
    #     """
    #     # 🔁 Статика
    #     static_result = self._generate_static_content(context, fallback_to_llm=fallback_to_llm)
    #     if static_result:
    #         return {"source": "static", **static_result}
    #
    #     # 🔁 LLM
    #     result = self._generate_llm_content(context)
    #     return {"source": "llm", **result} if result else {"source": "llm", "error": "LLM failure"}

    # def _generate_llm_content(self, context: Dict[str, Any]) -> Optional[Dict[str, str]]:
    #     """
    #     Генерирует контент через LLM.
    #     Можно расширить: поддержка tool calling, формат выхода и т.д.
    #     """
    #     try:
    #         # Формируем prompt
    #         system_prompt = self._build_system_prompt(context)
    #         user_prompt = self._build_user_prompt(context)
    #
    #         openai_client = self.app.get_openai_client()
    #         if not openai_client:
    #             self.log("OpenAI client not available", "error")
    #             return None
    #
    #         response = self.use_openai(system_prompt, user_prompt)
    #         if not response:
    #             return None
    #
    #         message = response.choices[0].message
    #
    #         # Вариант 1: tool_call → извлекаем структуру
    #         if message.tool_calls:
    #             for tool_call in message.tool_calls:
    #                 if tool_call.function.name == "generate_content":
    #                     try:
    #                         args = json.loads(tool_call.function.arguments)
    #                         return args  # {"name": "Ключ", "description": "..."}
    #                     except json.JSONDecodeError:
    #                         pass
    #
    #         # Вариант 2: plain text → парсим по шаблону или возвращаем как description
    #         content = self._clean_response(message.content.strip()) if message.content else ""
    #         output_field = self.config.get("output_field", "description")
    #         return {output_field: content}
    #
    #     except Exception as e:
    #         self.log(f"LLM content generation error: {e}", "error")
    #         return None

    def _clean_response(self, text: str) -> str:
        """
        Удаляет блоки рассуждений, которые не должны попадать в вывод.
        """
        if not text:
            return ""

        # Список паттернов для удаления
        patterns = [
            r"\[THINKING\].*?\[\/THINKING\]",          # [THINKING]...[/THINKING]
            r"\[REASONING\].*?\[\/REASONING\]",        # [REASONING]...[/REASONING]
            r"<\|im_start\|>tool_call.*?<\|im_end\|>", # <|im_start|>tool_call...<|im_end|>
            r"\<think\>.*?\<\/think\>",                # <think>...</think>
            r"\<reason\>.*?\<\/reason\>",              # <reason>...</reason>
            r"```reasoning.*?```",                     # ```reasoning``` блоки
            r"```thinking.*?```",                      # ```thinking```
            r"```analysis.*?```",                      # ```analysis```
        ]

        for pattern in patterns:
            text = re.sub(pattern, "", text, flags=re.DOTALL | re.IGNORECASE)

        text = re.sub(r"\n\s*\n", "\n", text)  # множественные пустые строки
        return text.strip()

    def _get_tools(self):
        if self.config.get("disable_tools"):
            return []
        tools = [
            {
                "type": "function",
                "function": {
                    "name": "send_event",
                    "description": "Run event by ID",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "event_id": {
                                "type": "string",
                                "description": "Event ID"
                            },
                            "data": {
                                "type": "object",
                                "description": "Additional data for event",
                                "additionalProperties": True
                            }
                        },
                        "required": ["event_id"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "set_context",
                    "description": "Save value of context",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "key": {
                                "type": "string",
                                "description": "Context key"
                            },
                            "value": {
                                "type": "string",
                                "description": "Value"
                            }
                        },
                        "required": ["key", "value"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "append_context",
                    "description": "Append value to context (for lists)",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "key": {
                                "type": "string",
                                "description": "Context key"
                            },
                            "value": {
                                "type": "string",
                                "description": "Value"
                            }
                        },
                        "required": ["key", "value"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "send_upstream",
                    "description": "Send JSON data upstream",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "data": {
                                "type": "object",
                                "description": "Data to send upstream",
                                "additionalProperties": True
                            }
                        },
                        "required": ["data"]
                    }
                }
            }
        ]
        available_tools = self.config.get("tools", [])
        result = []
        if available_tools:
            for tool in tools:
                if tool["function"]["name"] in available_tools:
                    result.append(tool)
        return result

    def _call_tool(self, name, args, trigger_args):
        """Вызывает внутреннюю функцию бота"""
        context = {**self.app.context, **trigger_args}

        try:
            if name == "send_event":
                event_id = args["event_id"]
                data = args.get("data", {})
                event_id = self.jinja_env.from_string(event_id).render(**context)
                self.app.send_event(event_id, data)
                return f"Event '{event_id}' triggered."

            elif name == "set_context":
                key = args["key"]
                value = args["value"]
                key = self.jinja_env.from_string(key).render(**context)
                value = self.jinja_env.from_string(value).render(**context)
                self.app.context.set(key, value)
                return f"Context '{key}' set to '{value}'."

            elif name == "append_context":
                key = args["key"]
                value = args["value"]
                key = self.jinja_env.from_string(key).render(**context)
                value = self.jinja_env.from_string(value).render(**context)
                self.app.context.add(key, value)
                return f"Context '{key}' appended with '{value}'."

            elif name == "send_upstream":
                data = args["data"]
                rendered_data = {}
                for k, v in data.items():
                    if isinstance(v, str):
                        rendered_data[k] = self.jinja_env.from_string(v).render(**context)
                    else:
                        rendered_data[k] = v
                self.app.send_upstream(rendered_data)
                return f"Data sent upstream: {rendered_data}"

            else:
                return f"Unknown function: {name}"

        except Exception as e:
            return f"Error in {name}: {str(e)}"