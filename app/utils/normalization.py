from app.models.stock_model import StockItem
from app.models.sales_model import SalesItem


def normalize_stock_row(row):

    core_fields = {
        "SUCURSAL",
        "CATEGORIA",
        "COD_BARRA",
        "Talle",
        "Cantidad"
    }

    metadata = {
        key: value
        for key, value in row.items()
        if key not in core_fields
    }

    return StockItem(
        branch=str(row["SUCURSAL"]),
        category=str(row["CATEGORIA"]),
        barcode=str(row["COD_BARRA"]),
        size=str(row["Talle"]),
        stock=int(row["Cantidad"]),
        metadata=metadata
    )


def normalize_sales_row(row):

    core_fields = {
        "SUCURSAL",
        "CATEGORIA",
        "COD_BARRA",
        "CANT_VENDIDA",
        "Dia 1",
        "Dia 2",
        "Dia 3",
        "Dia 4",
        "Dia 5",
        "Dia 6",
        "Talle"
    }

    metadata = {
        key: value
        for key, value in row.items()
        if key not in core_fields
    }

    return SalesItem(
        branch=str(row["SUCURSAL"]),
        category=str(row["CATEGORIA"]),
        barcode=str(row["COD_BARRA"]),
        size=str(row["Talle"]),
        units_sold=int(row["CANT_VENDIDA"]),
        daily_sales=[
            int(row["Dia 1"]),
            int(row["Dia 2"]),
            int(row["Dia 3"]),
            int(row["Dia 4"]),
            int(row["Dia 5"]),
            int(row["Dia 6"])
        ],
        metadata=metadata
    )