from .simple_chose_pool import SimpleChosePool

_SOURCE_MAP = {
    'SimpleChosePool': SimpleChosePool,
}

def get_pool_class(pool_type):
    return _SOURCE_MAP.get(pool_type, None)