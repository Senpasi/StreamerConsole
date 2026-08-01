import yaml

def format_message(event_id, additional_data=None, options=None):
    data = {
        "event_id": event_id,
        "action": "event"
    }
    if additional_data:
        data.update(additional_data)
    return yaml.dump(data, allow_unicode=True)

def parse_message(message, options=None):
    if message:
        try:
            data = yaml.safe_load(message)
            if data and isinstance(data, dict):
                return data
        except yaml.YAMLError as e:
            raise ValueError(_("Не корректный yaml: {}").format(e))
    return None