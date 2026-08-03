import pandas as pd
import numpy as np
import shutil
from openpyxl import load_workbook
"HIGH_DEMAND"
MENSAJE1 = "Alta demanda y stock insuficiente. Se incrementa la reposición."

"MEDIUM_DEMAND"
MENSAJE2 = "Demanda estable. Se repone lo vendido."

"LOW_DEMAND"
MENSAJE3 = "Baja demanda. Reposición mínima."

"BREAK_FAST"
MENSAJE4 = "Quiebre rápido. Se ajusta reposición por velocidad de venta."

"BREAK_NORMAL"
MENSAJE5 = "Quiebre con baja demanda. Se repone lo necesario."

"PARTIAL_STOCK"
MENSAJE6 = "Reposición parcial por falta de stock."

"NO_REPLENISH_OUT_OF_STOCK"
MENSAJE7 = "Sin reposición por falta de stock."

"HIGH_DEMAND_&_HIGHT_STOCK"
MENSAJE8 = "Alta demanda con stock suficiente. Reposición mínima."

"PARTIAL_STOCK_BREAK_FAST"
MENSAJE9 = "Reposición parcial con quiebre rápido. Riesgo alto."

"NO_REPLENISH_BREAK_FAST"
MENSAJE10 = "Sin reposición con quiebre rápido. Riesgo crítico."

"NO_REPLENISH_STOCK_HIGHT"
MENSAJE11 = "Stock actual suficiente"

PHIGHT = "RIESGO"
PMEDIUM = "MODERADO"
PLOW = "BAJO"


def load_data():
    paths = {
        "analisis": "estadVentas/plantilla_analisis.xlsx",
        "reporte": "estadVentas/plantilla_f8.xlsx",
        "stock": "estadVentas/Stock.xlsx"
    }
    data = {k: pd.read_excel(v) for k, v in paths.items()}
    return data

def exportarExcel(df, plantilla, ruta_salida, nombre_hoja, fila_inicio=2):
    #copiamos la plantilla
    shutil.copy(plantilla, ruta_salida)

    # abrimos y trabajamos con una copia
    wb = load_workbook(ruta_salida)
    ws = wb[nombre_hoja] if nombre_hoja else wb.active

    if nombre_hoja:
        ws = wb.active

    # Leer encabezados de la plantilla (fila 1)
    headers = [cell.value for cell in ws[1]]

    # escribimos datos en la copia
    for i, (_, row) in enumerate(df.iterrows(), start=fila_inicio):
        for col_name, value in row.items():
            if col_name in headers:
                col_index = headers.index(col_name) + 1
                ws.cell(row=i, column=col_index, value=value)

    #guardar
    wb.save(ruta_salida)

def concatenandoDetalle(row):
    if row["REPONER"] > 0 and row["NECESIDAD"] > 0:
        if row["MOTIVO"] == "HIGH_DEMAND":
            if row["REPOSICION"] == "FULL":
                return pd.Series([MENSAJE1, PLOW])
            elif row["REPOSICION"] == "PARTIAL":
                return pd.Series([MENSAJE9, PHIGHT])
            elif row["REPOSICION"] == "NONE":
                return pd.Series([MENSAJE10, PHIGHT])
        if row["MOTIVO"] == "BREAK_FAST":
            if row["REPOSICION"] == "FULL":
                return pd.Series([MENSAJE4, PLOW])
            elif row["REPOSICION"] == "PARTIAL":
                return pd.Series([MENSAJE9, PHIGHT])
            elif row["REPOSICION"] == "NONE":
                return pd.Series([MENSAJE10, PHIGHT])
        if row["MOTIVO"] == "BREAK_NORMAL":
            if row["REPOSICION"] == "FULL":
                return pd.Series([MENSAJE5, PLOW])
            if row["REPOSICION"] == "PARTIAL":
                return pd.Series([MENSAJE9, PMEDIUM])
        if row["MOTIVO"] == "LOW_DEMAND":
            if row["REPOSICION"] == "FULL":
                return pd.Series([MENSAJE3, PLOW])
            if row["REPOSICION"] == "PARTIAL":
                return pd.Series([MENSAJE6, PMEDIUM])
        if row["MOTIVO"] == "MEDIUM_DEMAND":
            if row["REPOSICION"] == "FULL":
                return pd.Series([MENSAJE2, PLOW])
            if row["REPOSICION"] == "PARTIAL":
                return pd.Series([MENSAJE6, PMEDIUM])
        if row["MOTIVO"] == "MEDIUM_DEMAND":
            if row["REPOSICION"] == "FULL":
                return pd.Series([MENSAJE3, PLOW])
            if row["REPOSICION"] == "PARTIAL":
                return pd.Series([MENSAJE6, PMEDIUM])
        if row["MOTIVO"] == "HIGH_DEMAND_&_HIGHT_STOCK":
            return pd.Series([MENSAJE8, PLOW])
            
    else:
        if row["NECESIDAD"] == 0:
            return pd.Series([MENSAJE11, PLOW])
        else:
            return pd.Series([MENSAJE7, PHIGHT])

def productWithoutReposicion(data, stock, reporte):
    listAlert1 = []
    newdf = data[data["PRIORIDAD"] == "RIESGO"][["CODIGO", "TALLE", "PRIORIDAD"]] 
    df = newdf.drop_duplicates() # Eliminamos duplicados
    for _, products in df.iterrows():
        totales = data[(data["CODIGO"] == products["CODIGO"]) & (data["TALLE"] == products["TALLE"])][["REPONER", "NECESIDAD"]].sum()
        abastecimiento = int(100 - (totales["REPONER"] * 100) / totales["NECESIDAD"])
        if (abastecimiento >= 80):
            lista= [products['CODIGO'], products['TALLE'], abastecimiento]
            listAlert1.append(lista)
            # print(f"Producto {products['CODIGO']} en Talle {products['TALLE']}, tiene un {abastecimiento}% sin reposicion")
        
        donado = (
            reporte
            .groupby(["CODIGO", "TALLE", "ORIGEN"], as_index=False)["CANTIDAD"]
            .sum()
        )

        data_unique = data[["CODIGO", "TALLE", "SUCURSAL"]].drop_duplicates()

        sucursales = (
            stock[
                (stock["Cantidad"] > 0) &
                (stock["COD_BARRA"] == products["CODIGO"]) &
                (stock["Talle"] == products["TALLE"])
            ]
            # 🔹 Merge con donado
            .merge(
                donado,
                left_on=["COD_BARRA", "Talle", "SUCURSAL"],
                right_on=["CODIGO", "TALLE", "ORIGEN"],
                how="left"
            )
            # 🔹 Reemplazar NaN (sin donaciones)
            .assign(CANTIDAD_DONADA=lambda df: df["CANTIDAD"].fillna(0))
            # 🔹 Restar
            .assign(Cantidad_final=lambda df: df["Cantidad"] - df["CANTIDAD_DONADA"])
            # 🔹 Ahora sí, tu lógica original
            .merge(
                data_unique,
                left_on=["COD_BARRA", "Talle", "SUCURSAL"],
                right_on=["CODIGO", "TALLE", "SUCURSAL"],
                how="left",
                indicator=True
            )
            .query('_merge == "left_only"')
            # 🔹 Limpiar columnas
            .drop(columns=["_merge", "CODIGO_x", "CODIGO_y", "TALLE_x", "ORIGEN", "TALLE_y"], errors="ignore")
        )
        sucursales_filtradas = sucursales[sucursales["Cantidad_final"] > 0]
        # print(f"producto: {products["CODIGO"]} en talle: {products["TALLE"]} con alta demanda y stock parcial")
        # print(f"Posibles donantes: {sucursales_filtradas}")
        # print(f"Sucursales: \n {sucursales}")

def run(dfreporte, dfanalisis):
    data = load_data()
    analisis = data["analisis"].copy()
    reporte = data["reporte"].copy()
    dfStock = data["stock"]
    dfanalisis[["DETALLE", "PRIORIDAD"]] = dfanalisis.apply(concatenandoDetalle, axis=1)
    
    # Normalizar stock
    dfStock["SUCURSAL"] = dfStock["SUCURSAL"].astype(str).str.strip().str.upper()
    dfStock["COD_BARRA"] = dfStock["COD_BARRA"].astype(str).str.strip()
    dfStock["Talle"] = pd.to_numeric(dfStock["Talle"], errors="coerce")

    # Normalizar data
    dfanalisis["SUCURSAL"] = dfanalisis["SUCURSAL"].astype(str).str.strip().str.upper()
    dfanalisis["CODIGO"] = dfanalisis["CODIGO"].astype(str).str.strip()
    dfanalisis["TALLE"] = pd.to_numeric(dfanalisis["TALLE"], errors="coerce")
    alerta1 = productWithoutReposicion(dfanalisis, dfStock, dfreporte)
    # exportarExcel(dfanalisis, "estadVentas/plantilla_analisis.xlsx", "analisis2-05-2026.xlsx", nombre_hoja="Analisis")

    imprimir = dfanalisis.groupby("REPONER").agg({"REPONER":"sum"})
    print(imprimir)