from .named_pipe import PipeSender, PipeReceiver
from .tcp import TCPSender, TCPReceiver
from .websocket import WebSocketSender, WebSocketReceiver
# from .http import HTTPSender, HTTPReceiver
# from .redis import RedisSender, RedisReceiver

def get_sender(protocol='pipe'):
    # if protocol == 'tcp':
    #     return TCPSender
    # elif protocol == 'redis':
    #     return RedisSender
    # else:
        return {
            'pipe': PipeSender,
            'tcp': TCPSender,
            'websocket': WebSocketSender,
            # 'http': HTTPSender,
        }.get(protocol)

def get_receiver(protocol='pipe'):
    return {
        'pipe': PipeReceiver,
        'tcp': TCPReceiver,
        'websocket': WebSocketReceiver,
        # 'http': HTTPReceiver,
    }.get(protocol)

__all__ = ['get_sender', 'get_receiver']