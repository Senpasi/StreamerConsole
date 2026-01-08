from .extract_name import ExtractName

_SOURCE_MAP = {
    'extract_name': ExtractName,
}

def get_preprocessors(preprocessor_type):
    return _SOURCE_MAP.get(preprocessor_type)