from .openai_message import OpenAIMessage
import json


class XComSoldierProfileGenerator(OpenAIMessage):
    def execute_action(self, action, args):
        if "data" not in args:
            return

        soldiers = args.get("data", {}).get("soldiers", [])
        for soldier in soldiers:
            name = soldier["name"]
            profile_key = f"soldiers_profiles.{name}"

            if self._has_profile(profile_key):
                continue

            self.log(f"Generating profile for soldier: {name}", "info")
            self._generate_profile(name, soldier, args)

    def _has_profile(self, profile_key):
        return self.app.context.has_nested(profile_key)

    def _generate_profile(self, name, soldier_data, trigger_args):
        context = {**self.app.context.get_all(), **trigger_args, "character": soldier_data, "name": name}

        system_prompt = self.get_system_prompt("generate_character_profile", context)
        user_prompt = self.get_user_prompt("generate_character_profile", context)

        message = None

        try:
            response = self.use_openai(system_prompt, user_prompt)
            if not response:
                return

            message = response.choices[0].message
            self.log(f"Tokens usage: {response.usage.total_tokens}", "info")
            tool_used = False
            if message.tool_calls:
                for tool_call in message.tool_calls:
                    if tool_call.function.name == "set_character_profile":
                        args = json.loads(tool_call.function.arguments)
                        self._set_soldier_profile(args, name)
                        tool_used = True

            # Резерв: если не вызвана функция — сохранить как текст
            if message.content:
                if parsed := self._parse_static_json(message.content):
                    self._set_soldier_profile(parsed, name)
                else:
                    cleared_content = self._clean_response(message.content.strip())
                    if tool_used:
                        self.log(f"Soldier generation returned as tool call: {cleared_content}", "info")
                    else:
                        self._set_soldier_profile({"bio": cleared_content}, name)
                        self.log(f"Profile for {name} saved as text", "info")

        except Exception as e:
            self.log(f"Error generating profile for {name}: {e}\n{message}", "error")

    def _set_soldier_profile(self, profile_data, name):
        key = f"soldiers_profiles.{name}"
        self.app.context.set_nested(key, profile_data)
        self.log(f"Saved profile for {name}: {profile_data}", "info")

    def _get_tools(self):
        tools = super()._get_tools()
        if self.config.get("disable_tools"):
            return []
        tools.append({
            "type": "function",
            "function": {
                "name": "set_character_profile",
                "description": "Сохраняет профиль солдата: характер, речь, био",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "character": {
                            "type": "string",
                            "description": "Характер: например, циничный, хладнокровный, ироничный"
                        },
                        "speech_style": {
                            "type": "string",
                            "description": "Манера речи: кратко, с жаргоном, поэтично и т.п."
                        },
                        "background": {
                            "type": "string",
                            "description": "Краткое происхождение"
                        },
                        "bio": {
                            "type": "string",
                            "description": "Общее описание, если другие поля не заполнены"
                        }
                    },
                    "required": []
                }
            }
        })
        return tools