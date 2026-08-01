import xml.etree.ElementTree as ET
from xml.dom import minidom

def format_message(event_id, additional_data=None, options=None):
    # Создаём корневой элемент
    root = ET.Element("event")

    # Добавляем поля
    ET.SubElement(root, "event_id").text = str(event_id)
    ET.SubElement(root, "action").text = "event"

    # Обрабатываем additional_data, если оно передано
    if additional_data:
        for key, value in additional_data.items():
            ET.SubElement(root, str(key)).text = str(value)

    # Преобразуем в строку с декларацией и форматированием
    rough_string = ET.tostring(root, encoding='utf-8')
    parsed = minidom.parseString(rough_string)

    # Добавляем XML-декларацию и форматируем с отступами
    formatted = parsed.toprettyxml(indent="  ", encoding=None)

    # Убираем лишнюю пустую строку после декларации, которую добавляет toprettyxml
    lines = formatted.splitlines()
    if lines[0].startswith('<?xml'):
        return '\n'.join(lines)
    else:
        return '\n'.join(lines)

def parse_message(message, options=None):
    """
    Парсит XML-сообщение в словарь.
    """
    try:
        root = ET.fromstring(message.strip())
    except ET.ParseError as e:
        raise ValueError(_("Не корректный XML: {}").format(e))

    result = {}

    # Собираем атрибуты корневого элемента
    if root.attrib:
        result.update(root.attrib)

    def parse_element(element):
        if len(element) == 0:
            return element.text.strip() if element.text else ""
        # Проверяем, есть ли одинаковые теги — это будет список
        child_names = [child.tag for child in element]
        if len(child_names) != len(set(child_names)):
            # Есть повторяющиеся теги — делаем список
            return [parse_element(child) for child in element]
        # Иначе — словарь
        return {child.tag: parse_element(child) for child in element}

    # Обрабатываем дочерние элементы
    child_data = parse_element(root)
    if isinstance(child_data, dict):
        result.update(child_data)
    else:
        # Если root содержит только текст — маловероятно, но на всякий случай
        pass

    return result
