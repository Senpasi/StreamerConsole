from .base_trigger import BaseTrigger
from prompts_lib import PromptsLib
import openai
import jinja2
import re

class OpenAIMessage(BaseTrigger):
    def __init__(self, app, config, logger):
        super().__init__(app, config, logger)
        self.prompts = PromptsLib()
        self.model = self.config.get("model", self.app.config_data.get("openai", {}).get("model", "tngtech/deepseek-r1t2-chimera:free"))
        self.prompt_template = self.config.get("prompt_template")
        self.jinja_env = jinja2.Environment()

    def check_condition(self, args):
        # Можно добавить фильтрацию по ключевым словам, событиям и т.д.
        condition = self.config.get("condition", {})
        for key, expected in condition.items():
            if key not in args:
                return False
            actual = args[key]
            if isinstance(expected, str) and expected.startswith("{{"):
                # Поддержка простых шаблонов в условии
                template = self.jinja_env.from_string(expected)
                expected = template.render(**args)
            if actual != expected:
                return False
        return True

    def execute_action(self, action, args):
        try:
            openai_client = self.app.get_openai_client()
            if not openai_client:
                self.log("OpenAI client not initialized, skipping action", "info")
                return
            # Загружаем промпт из файла профиля
            if not self.prompt_template:
                self.log("No prompt_template specified", "error")
                return

            prompt_data = self.prompts.get_profile(self.prompt_template)
            if not prompt_data:
                self.log(f"Prompt '{self.prompt_template}' not found", "error")
                return

            system_prompt = prompt_data.get("system", "")
            user_prompt = prompt_data.get("user", "")

            # Рендерим промпты с учётом контекста и аргументов
            context = {**self.app.context, **args}
            system_rendered = self.jinja_env.from_string(system_prompt).render(**context)
            user_rendered = self.jinja_env.from_string(user_prompt).render(**context)

            # Вызов OpenAI
            response = self.openai_client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_rendered},
                    {"role": "user", "content": user_rendered}
                ],
                tools=self._get_tools(),
                tool_choice="auto",  # даем модели право выбирать
                max_tokens=300,
                temperature=0.7
            )

            message = response.choices[0].message

            if not message.tool_calls:
                ai_message = self._clean_response(message.content.strip())

                target = self.config.get("target", "game")
                target_key = self.config.get("target_key")  # for context
                if target == "game":
                    self.app.send_message("game", ai_message)
                elif target == "context-stream" and target_key:
                    self.app.context.add(target_key, ai_message)
                elif target == "context":
                    self.app.context.set(target_key, ai_message)
                else:
                    self.log(f"Invalid target specified in config: {target}\n AI message: {ai_message}", "error")
                    return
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

        # Удаляем лишние пустые строки и обрезаем
        text = re.sub(r"\n\s*\n", "\n", text)  # множественные пустые строки
        return text.strip()

    def _get_tools(self):
        tools = [
            {
                "type": "function",
                "function": {
                    "name": "send_event",
                    "description": "Запускает событие по ID",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "event_id": {
                                "type": "string",
                                "description": "ID события"
                            },
                            "data": {
                                "type": "object",
                                "description": "Доп. данные для события",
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
                    "description": "Сохраняет значение в контекст",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "key": {
                                "type": "string",
                                "description": "Ключ контекста"
                            },
                            "value": {
                                "type": "string",
                                "description": "Значение"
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
                    "description": "Добавляет значение в контекст (для списков)",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "key": {
                                "type": "string",
                                "description": "Ключ контекста"
                            },
                            "value": {
                                "type": "string",
                                "description": "Значение"
                            }
                        },
                        "required": ["key", "value"]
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

            else:
                return f"Unknown function: {name}"

        except Exception as e:
            return f"Error in {name}: {str(e)}"