import json

def format_message(event_id, additional_data=None, options=None):
    data = {
        "event_id": event_id,
        "action": "event"
    }
    if additional_data:
        data.update(additional_data)
    return json.dumps(data , ensure_ascii=False)

def parse_message(message, options=None):
    if message:
        try:
            data = json.loads(message)
            return data
        except json.JSONDecodeError as e:
            raise ValueError(_("Не корректный json: {}").format(e))
    return None