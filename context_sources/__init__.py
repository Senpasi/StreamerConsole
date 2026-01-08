from .vosk_recognizer import VoskRecognizer
from .youtube_chat import YoutubeChat

_SOURCE_MAP = {
    'VoskRecognizer': VoskRecognizer,
    'YoutubeChat': YoutubeChat,
}

def get_context_sources(source_type):
    return _SOURCE_MAP.get(source_type, None)