def get_formatter(format_name):
    """Возвращает функцию форматирования по имени формата"""
    if format_name == 'json':
        from .json import format_message
    elif format_name == 'yaml':
        from .yaml import format_message
    elif format_name == 'plain':
        from .plain import format_message
    elif format_name == 'xml':
        from .xml import format_message
    else:
        raise ValueError(_("Неизвестный формат: {}").format(format_name))
    return format_message

def get_parser(format_name):
    """Возвращает функцию парсинга по имени формата"""
    if format_name == 'json':
        from .json import parse_message
    elif format_name == 'yaml':
        from .yaml import parse_message
    elif format_name == 'plain':
        from .plain import parse_message
    elif format_name == 'xml':
        from .xml import parse_message
    else:
        raise ValueError(_("Неизвестный формат парсинга: {}").format(format_name))
    return parse_message
