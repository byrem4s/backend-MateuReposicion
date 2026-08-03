import os

from app.utils.normalization import (
    normalize_stock_row,
    normalize_sales_row
)

from app.validation.file_validator import (
    validate_excel_file
)

from app.validation.schema_validator import (
    validate_required_columns
)

from app.validation.business_validator import (
    validate_stock_value,
    normalize_sales_value,
    validate_barcode,
    validate_size
)

from app.core.product_rules import (
    apply_product_metadata
)

from app.core.branch_rules import (
    enrich_item_with_branch_profile
)


def load_stock_file(
    path: str
):
    import pandas as pd

    validate_excel_file(
        path
    )

    dataframe = pd.read_excel(
        path
    )

    validate_required_columns(

        dataframe,

        [
            "SUCURSAL",
            "CATEGORIA",
            "GENERO",
            "COD_BARRA",
            "Talle",
            "Cantidad"
        ]
    )

    stock_items = []

    for _, row in dataframe.iterrows():

        item = normalize_stock_row(
            row
        )

        item = apply_product_metadata(
            item,
            row
        )

        item = enrich_item_with_branch_profile(
            item
        )

        validate_stock_value(
            item.stock
        )

        validate_barcode(
            item.barcode
        )

        validate_size(
            item.size
        )

        stock_items.append(
            item
        )

    return stock_items


def load_deposito_file(
    path: str
):
    import pandas as pd

    validate_excel_file(
        path
    )

    dataframe = pd.read_excel(
        path
    )

    validate_required_columns(

        dataframe,

        [
            "SUCURSAL",
            "CATEGORIA",
            "GENERO",
            "COD_BARRA",
            "Talle",
            "Cantidad"
        ]
    )

    deposito_items = []

    for _, row in dataframe.iterrows():

        item = normalize_stock_row(
            row
        )

        item = apply_product_metadata(
            item,
            row
        )

        item = enrich_item_with_branch_profile(
            item
        )

        validate_stock_value(
            item.stock
        )

        validate_barcode(
            item.barcode
        )

        validate_size(
            item.size
        )

        deposito_items.append(
            item
        )

    return deposito_items


def load_sales_files(
    folder_path: str
):
    import pandas as pd

    sales_items = []

    files = [

        file

        for file in os.listdir(
            folder_path
        )

        if file.endswith(
            ".xlsx"
        )
    ]

    for file in files:

        full_path = os.path.join(
            folder_path,
            file
        )

        validate_excel_file(
            full_path
        )

        dataframe = pd.read_excel(
            full_path
        )

        validate_required_columns(

            dataframe,

            [
                "SUCURSAL",
                "CATEGORIA",
                "GENERO",
                "COD_BARRA",
                "CANT_VENDIDA",
                "Talle"
            ]
        )

        for _, row in dataframe.iterrows():

            item = normalize_sales_row(
                row
            )

            item = apply_product_metadata(
                item,
                row
            )

            item = enrich_item_with_branch_profile(
                item
            )

            item.units_sold = normalize_sales_value(
                item.units_sold
            )

            validate_barcode(
                item.barcode
            )

            validate_size(
                item.size
            )

            sales_items.append(
                item
            )

    return sales_items
