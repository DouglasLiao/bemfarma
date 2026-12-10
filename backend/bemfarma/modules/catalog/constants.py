"""Constants and enumerations of the catalog context."""

from enum import StrEnum

SCHEMA = 'catalog'

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100

REQUIRED_PRODUCT_TEXT_FIELDS = (
    'sku_code',
    'name',
    'active_ingredient',
    'concentration',
    'presentation',
    'manufacturer',
    'anvisa_registration',
)


class LabelClassification(StrEnum):
    """Package label classification (tarja). It does not decide prescription rules by itself."""

    OTC = 'OTC'
    RED = 'RED'
    BLACK = 'BLACK'


class ProductType(StrEnum):
    GENERIC = 'GENERIC'
    SIMILAR = 'SIMILAR'
    REFERENCE = 'REFERENCE'
