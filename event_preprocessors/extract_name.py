from dataclasses import field

from .base import BasePreprocessor

class ExtractName(BasePreprocessor):
    def process(self, event_data, event_id, context):
        field_name = self.config.get('field_name', 'username')
        name = event_data.get('donation', {}).get('username',{})
        if name:
            event_data[field_name] = name
