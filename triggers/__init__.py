from .openai_message import OpenAIMessage
from .xcom_soldier_profile_generator import XComSoldierProfileGenerator


def get_trigger(name):
    if name == 'openai_message':
        return OpenAIMessage
    elif name == 'soldier_profile_generator':
        return XComSoldierProfileGenerator
    else:
        return None

__all__ = ['get_trigger']