from .base_trigger import BaseTrigger
from upstream_templates import load_template


class UpstreamTrigger(BaseTrigger):
    """
    Триггер: при получении события 'battle_started' от игры —
    отправляет данные в Upstream с использованием шаблона.
    """

    def execute_action(self, action, args):
        if not self._is_valid_event(args):
            return

        self.log("Получено событие начала боя", "info")

        # Подготовка контекста для шаблона
        context = {
            "action": action,
            "event": args.get("data", {}),
            "context": self.app.context.get_all(),
            "timestamp": args.get("timestamp", "")
        }

        self.app.send_upstream(context)

    def _is_valid_event(self, args):
        """Проверяем, что это нужное событие"""
        data = args.get("data", {})
        return isinstance(data, dict) and data.get("action") == "battle_started"