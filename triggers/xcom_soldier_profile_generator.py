from .openai_message import OpenAIMessage
import json


class XComSoldierProfileGenerator(OpenAIMessage):
    def execute_action(self, action, args):
        if args.get("source") != "xcom" or "soldiers" not in args:
            return

        soldiers = args["soldiers"]
        for soldier in soldiers:
            name = soldier["name"]
            profile_key = f"soldiers_profiles.{name}"

            if self._has_profile(profile_key):
                continue

            self.log(f"Generating profile for soldier: {name}", "info")
            self._generate_profile(name, soldier, args)

    def _has_profile(self, profile_key):
        keys = profile_key.split(".")
        ctx = self.app.context
        for k in keys:
            if isinstance(ctx, dict) and k in ctx:
                ctx = ctx[k]
            else:
                return False
        return True

    def _generate_profile(self, name, soldier_data, trigger_args):
        system_prompt_name = self.config.get("system_prompt", "soldier_system.j2")
        system_prompt = self.prompts.get_prompt(system_prompt_name).render()
        user_prompt_name = self.config.get("user_prompt", "soldier_user.j2")
        user_prompt = self.prompts.get_prompt(user_prompt_name).render(
            name=name,
            armor=soldier_data.get("armor", {}),
            context=self.app.context
        )

        tools = self._get_tools()

        try:
            response = self.openai_client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                tools=tools,
                tool_choice={
                    "type": "function",
                    "function": {"name": "set_soldier_profile"}
                },
                max_tokens=300,
                temperature=0.8
            )

            message = response.choices[0].message
            if message.tool_calls:
                for tool_call in message.tool_calls:
                    if tool_call.function.name == "set_soldier_profile":
                        args = json.loads(tool_call.function.arguments)
                        self._set_soldier_profile(args, name)
                        return

            # Резерв: если не вызвана функция — сохранить как текст
            if message.content:
                cleared_content = self._clean_response(message.content.strip())
                self._set_soldier_profile({"bio": cleared_content}, name)

        except Exception as e:
            self.log(f"Error generating profile for {name}: {e}", "error")

    def _set_soldier_profile(self, profile_data, name):
        key = f"soldiers_profiles.{name}"
        # Сохраняем в контекст
        ctx = self.app.context
        keys = key.split(".")
        for k in keys[:-1]:
            ctx = ctx.setdefault(k, {})
        ctx[keys[-1]] = profile_data

        self.log(f"Saved profile for {name}: {profile_data}", "info")
        self.app.save_context()  # Сохраняем контекст на диск, если нужно

    def _get_tools(self):
        tools = super()._get_tools()  # если наследуемся
        tools.append({
            "type": "function",
            "function": {
                "name": "set_soldier_profile",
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