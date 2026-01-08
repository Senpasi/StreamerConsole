from .donatepay import DonatePaySource
from .donatepay_centrifuge import DonatePayCentrifuge

_SOURCE_MAP = {
    'donatepay': DonatePaySource,
    'donatepay-centrifuge': DonatePayCentrifuge,
}

def get_donate_sources(source_type):
    return _SOURCE_MAP.get(source_type, DonatePaySource)