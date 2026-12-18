import re

def format_message(event_id, additional_data=None, options=None):
    """Форматирует сообщение
    # По умолчанию
    format_message(123)  # → "123"

    # С дополнительными данными
    format_message(123, {"user": "Alice"})  # → "123"

    # С кастомным форматом
    format_message(123, {"user": "Alice"}, {"format": "Event {event_id} by {user}"})
    # → "Event 123 by Alice"

    # С частичной подстановкой
    format_message(123, {}, {"format": "Action: {action}, ID: {event_id}"})
    # → "Action: event, ID: 123"
    """

    # Установим значения по умолчанию
    if additional_data is None:
        additional_data = {}
    if options is None:
        options = {}

    # Шаблон по умолчанию
    default_format = "{event_id}"
    template = options.get("string_format", default_format)
    if event_template := additional_data.get('string_format'):
        template = event_template

    # Подготавливаем контекст для подстановки
    context = {
        "event_id": event_id,
        "action": "event",
        **additional_data  # распаковываем дополнительные данные
    }

    # Подставляем значения в шаблон, игнорируя отсутствующие ключи
    try:
        return template.format(**context)
    except KeyError:
        # Если в шаблоне есть неизвестные ключи — просто игнорируем, заменяем на пустоту или оставляем как есть?
        # Вариант: заменить только известные ключи вручную
        result = template
        for key, value in context.items():
            placeholder = f"{{{key}}}"
            result = result.replace(placeholder, str(value))
        return result

def parse_message(message, options=None):
    """
    Парсит plain text сообщение с помощью регулярного выражения из options.
    Возвращает словарь с извлечёнными данными.

    Пример:
    parse_message("Event 123 by Alice", {
        "regex": r"Event (?P<event_id>\\d+) by (?P<user>\\w+)"
    }) → {"event_id": "123", "user": "Alice"}
    """
    if options is None:
        options = {}

    pattern = options.get("regex")
    if not pattern:
        # Если регулярки нет — возвращаем только message как всю строку
        return {
            "message": message.strip()
        }
    match = re.search(pattern, message, re.DOTALL)
    if not match:
        return {
            "message": message.strip()
        }

    return match.groupdict()