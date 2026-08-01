import jinja2
import random
from typing import Dict, Any, Optional, List
import json


class BaseTrigger:
    def __init__(self, app, config, logger):
        self.config = config
        self.logger = logger
        self.app = app
        self.jinja_env = jinja2.Environment()
        self.template_counter = 0

    def log(self, message, level="info"):
        if self.logger:
            self.logger(f"[{self.__class__.__name__}] {message}", level)

    def check_condition(self, args):
        condition_expr = self.config.get("condition")
        if not condition_expr:
            return True

        render_context = args.copy()
        render_context['context'] = self.app.context.get_all()

        try:
            template = self.jinja_env.from_string(condition_expr)
            rendered = template.render(**render_context).strip()
            return rendered.lower() in ("true", "1", "yes", "on")

        except Exception as e:
            self.log(_("Error evaluating condition: {}").format(e), "error")
            return False

    # def _generate_static_content(
    #         self,
    #         context: Dict[str, Any],
    #         fallback_to_llm: bool = True
    # ) -> Optional[Dict[str, str]]:
    #     """
    #     Генерирует статический контент по шаблонам.
    #     Возвращает None, если шаблонов нет (и fallback_to_llm=True) —
    #     или словарь вида {"field1": "text1", "field2": "text2"}.
    #     """
    #     templates = self.config.get("templates", [])
    #
    #     # templates_by_role: поддержка по роли (например, "inventory_item", "reaction", "enemy_sighting")
    #     role = context.get("role")  # или context.get("type"), в зависимости от контекста
    #     if not templates and (templates_by_role := self.config.get("templates_by_role")):
    #         templates = templates_by_role.get(role, templates_by_role.get("default", []))
    #
    #     if not templates:
    #         templates = self.config.get("default_templates", [])
    #
    #     if not templates:
    #         return None if fallback_to_llm else {"error": "No templates found"}
    #
    #     if self.config.get('template_selection','random') == 'random':
    #         selected_template = random.choice(templates)
    #     else:  # rotation
    #         selected_template = templates[self.template_counter]
    #         self.template_counter += 1
    #         if self.template_counter >= templates.count():
    #             self.template_counter = 0
    #
    #     try:
    #         env = jinja2.Environment(loader=jinja2.BaseLoader())
    #         rendered = env.from_string(selected_template).render(**context)
    #         rendered = rendered.strip()
    #
    #         # 🔁 ВАЖНО: Если в config задан `output_format`, используем его для парсинга
    #         # Например:
    #         # output_format: "json" → ожидаем {"field": "value"}
    #         # output_format: "text" → просто строка → {"description": rendered}
    #         output_format = self.config.get("output_format", "text")
    #
    #         if output_format == "json":
    #             # Вариант 1: статический шаблон уже — JSON-строка.
    #             # Но это рискованно: если шаблон не валидный JSON — ошибка.
    #             # Поэтому лучше:
    #             # - шаблон генерирует JSON, или
    #             # - использовать field_map
    #             return self._parse_static_json(rendered)
    #
    #         elif output_format == "text":
    #             # Просто возвращаем текст в поле по умолчанию (например, "description")
    #             field_name = self.config.get("output_field", "description")
    #             return {field_name: rendered}
    #
    #         else:
    #             # Кастомная логика — например, "pair" → {"field1": "a", "field2": "b"}
    #             # Вариант: задать в config field_map
    #             field_map = self.config.get("field_map", {})
    #             if not field_map:
    #                 return {"description": rendered}
    #
    #             # Пример field_map: {"name": "name", "description": "desc"}
    #             # Но для статики лучше — шаблон уже содержит метки, например:
    #             # "Имя: {{ name }}, Описание: {{ description }}"
    #             # → парсим регуляркой или задаём явно
    #
    #             # Проще: просто вернуть как есть
    #             return {"description": rendered}
    #
    #     except Exception as e:
    #         self.log(f"Static template render error: {e}", "warning")
    #         return None if fallback_to_llm else {"error": "Ошибка шаблона"}

    def _parse_static_json(self, text: str) -> Dict[str, Any]:
        """Пытается распарсить JSON из текста (на случай, если шаблон выдает JSON напрямую)."""
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            # Попытка извлечь JSON из текста (между { и })
            import re
            match = re.search(r"{[^{}]*}", text)
            if match:
                try:
                    return json.loads(match.group())
                except json.JSONDecodeError:
                    pass
            return {}

    def execute_action(self, action, args):
        pass