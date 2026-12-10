"""Synthetic catalog fixtures for tests."""

from bemfarma.modules.catalog.dtos import ProductInput


def product_input(**overrides: str | bool) -> ProductInput:
    fields: dict[str, str | bool] = {
        'sku_code': 'syn-0001',
        'name': 'Analgesix',
        'active_ingredient': 'synthetic-ingredient-a',
        'concentration': '500 mg',
        'presentation': '20 tablets',
        'manufacturer': 'Synthetic Labs',
        'anvisa_registration': 'SYN-REG-0001',
        'ean': '0000000000017',
        'label_classification': 'otc',
        'product_type': 'generic',
        'continuous_use': False,
    }
    fields.update(overrides)
    return ProductInput(
        sku_code=str(fields['sku_code']),
        name=str(fields['name']),
        active_ingredient=str(fields['active_ingredient']),
        concentration=str(fields['concentration']),
        presentation=str(fields['presentation']),
        manufacturer=str(fields['manufacturer']),
        anvisa_registration=str(fields['anvisa_registration']),
        ean=str(fields['ean']),
        label_classification=str(fields['label_classification']),
        product_type=str(fields['product_type']),
        continuous_use=bool(fields['continuous_use']),
    )
