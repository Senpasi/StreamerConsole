from .openai_message import OpenAIMessage
from .xcom_soldier_profile_generator import XComSoldierProfileGenerator
from .xcom_soldier_reaction_generator import XComSoldierReactionGenerator
from .upstream_trigger import UpstreamTrigger


def get_trigger(name):
    if name == 'openai_message':
        return OpenAIMessage
    elif name == 'upstream_trigger':
        return UpstreamTrigger
    elif name == 'soldier_profile_generator':
        return XComSoldierProfileGenerator
    elif name == 'soldier_reaction_generator':
        return XComSoldierReactionGenerator
    else:
        return None

__all__ = ['get_trigger']