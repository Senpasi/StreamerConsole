from .vosk_recognizer import VoskRecognizer
from .youtube_chat import YoutubeChat
from .rss_feed import RSSFeed

_SOURCE_MAP = {
    'VoskRecognizer': VoskRecognizer,
    'YoutubeChat': YoutubeChat,
    'RSSFeed': RSSFeed,
}

def get_context_sources(source_type):
    return _SOURCE_MAP.get(source_type, None)