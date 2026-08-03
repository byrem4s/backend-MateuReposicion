import pandas as pd
import numpy as np
import analisis

# =========================
# ETL BÁSICO
# =========================

def load_data():
    paths = {
        "12": "estadVentas/12.xlsx",
        "47": "estadVentas/47.xlsx",
        "49": "estadVentas/49.xlsx",
        "gonnet": "estadVentas/gonnet.xlsx",
        "deposito": "estadVentas/Deposito.xlsx",
        "stock": "estadVentas/Stock.xlsx"
    }

    data = {k: pd.read_excel(v) for k, v in paths.items()}
    data["stock"] = data["stock"].reset_index()
    return data


def clean_df(df):
    df = df.copy()
    df["SUCURSAL"] = df["SUCURSAL"].astype(str).str.strip().str.upper()
    df["COD_BARRA"] = df["COD_BARRA"].astype(str).str.strip()
    df["Talle"] = pd.to_numeric(df["Talle"], errors="coerce")
    return df

nuevoanalisis = []
# =========================
# LÓGICA DE NEGOCIO
# =========================

def calcular_demanda(fila):
    diasVendidos = 0
    total = 0
    x = 0
    reponer = 0
    motivo = ""
    break_type = "NONE"
    replenishment_status = "VACIO"

    if fila["Stock"] > 0:
        dias = sum(1 for i in range(1, 7) if fila[f"Dia {i}"] > 0)

        if 5 < dias <= 7:
            if fila["Stock"] > fila["CANT_VENDIDA"]:
                reponer = fila["CANT_VENDIDA"]
                motivo = "HIGH_DEMAND_&_HIGHT_STOCK"
            else:
                reponer = fila["CANT_VENDIDA"] + int(np.ceil(fila["CANT_VENDIDA"] / 6))
                motivo = "HIGH_DEMAND"

        elif 3 <= dias <= 5:
            if fila["Stock"] > fila["CANT_VENDIDA"]:
                reponer = 0
            else:
                reponer = fila["CANT_VENDIDA"]
            motivo = "MEDIUM_DEMAND"

        elif 1 <= dias < 3:
            if fila["Stock"] >= fila["CANT_VENDIDA"]:
                reponer = 0
            else:
                reponer = fila["CANT_VENDIDA"] - fila["Stock"]
            motivo = "LOW_DEMAND"
        else:
            reponer = 0
            motivo = "NO_REPLENISH"

    else:
        while total < fila["CANT_VENDIDA"] and x < 6:
            x += 1
            if fila[f"Dia {x}"] > 0:
                diasVendidos += 1
            total += fila[f"Dia {x}"]

        Velocidad = fila["CANT_VENDIDA"] / diasVendidos if diasVendidos > 0 else 0

        if (x <= 2) or (diasVendidos >= 5):
            reponer = int(np.ceil(Velocidad)) + fila["CANT_VENDIDA"]
            break_type = "FAST"
            motivo = "BREAK_FAST" #! si se repone de forma parcial, voy a tener una alta probabilidad de quiebre temprano
        else:
            reponer = fila["CANT_VENDIDA"]
            break_type = "NORMAL"
            motivo = "BREAK_NORMAL"

    nuevoanalisis.append({
        "SUCURSAL": fila["SUCURSAL"],
        "CODIGO": fila["COD_BARRA"],
        "TALLE": fila["Talle"],
        "NECESIDAD": reponer,
        "QUIEBRE": break_type,
        "REPOSICION": "",
        "MOTIVO": motivo
    })
    return pd.Series([int(reponer), motivo, break_type, replenishment_status, nuevoanalisis])


def crear_lista_donantes(producto, talle, df_stock, sucursales_que_vendieron):
    df = clean_df(df_stock)
    donantes = df[
        (df["COD_BARRA"] == producto) &
        (df["Talle"] == talle) &
        (~df["SUCURSAL"].isin(sucursales_que_vendieron)) &
        (
            (df["Cantidad"] >= 2) |
            (df["SUCURSAL"] == "DEPOSITO")
        )
    ].copy()

    donantes["prioridad"] = (donantes["SUCURSAL"] != "DEPOSITO")

    return donantes.sort_values(
        by=["prioridad", "Cantidad"],
        ascending=[True, False]
    )


def calcular_capacidad_donacion(df_donantes):
    df = df_donantes.copy()

    df["CantidadDonable"] = np.where(
        df["SUCURSAL"] == "DEPOSITO",
        df["Cantidad"],
        np.maximum(df["Cantidad"] - 2, 0)
    )

    return df


# =========================
# MOTOR DE DISTRIBUCIÓN
# =========================

def distribuir_stock(donantes, pedidos, productos_outlet, suc_outlets):
    movimientos = []
    estados = {}

    for _, pedido in pedidos.iterrows():
        necesidad = pedido["Demanda"]
        necesidad_inicial = necesidad

        # Logica OUTLET
        if pedido["COD_BARRA"] in productos_outlet and pedido["SUCURSAL"] not in suc_outlets:
            continue

        for idx, donante in donantes.iterrows():
            if necesidad <= 0:
                break

            if donante["CantidadDonable"] <= 0:
                continue

            cantidad = min(donante["CantidadDonable"], necesidad)

            if cantidad <= 0:
                continue
            
            movimientos.append({
                "ORIGEN": donante["SUCURSAL"],
                "DESTINO": pedido["SUCURSAL"],
                "CODIGO": pedido["COD_BARRA"],
                "TALLE": pedido["Talle"],
                "CANTIDAD": int(cantidad)
            })

            donantes.at[idx, "CantidadDonable"] -= cantidad # actualizamos el stock del donante
            necesidad -= cantidad

    return movimientos, estados


# =========================
# PIPELINE PRINCIPAL
# =========================

def run():

    data = load_data()

    sucursales = [
        clean_df(data["12"]),
        clean_df(data["47"]),
        clean_df(data["49"])
    ]
    dfanalisis = pd.DataFrame()

    df_pedidos = pd.concat(sucursales, ignore_index=True)

    grouped = df_pedidos.sort_values(
        by=["COD_BARRA", "Talle", "CANT_VENDIDA",
            "Dia 1", "Dia 2", "Dia 3", "Dia 4", "Dia 5", "Dia 6"],
        ascending=False
    )

    stock_total = data["stock"].groupby("COD_BARRA")["Cantidad"].sum()

    productos = grouped["COD_BARRA"].unique()

    productos_outlet = [p for p in productos if stock_total.get(p, 0) < 10]
    suc_outlets = ["14-OUTLET GONNET"]

    movimientos_finales = []

    for (producto, talle), df_group in grouped.groupby(["COD_BARRA", "Talle"]):

        suc_vendieron = df_group["SUCURSAL"].unique()

        df_group = clean_df(df_group) 
        data["stock"] = clean_df(data["stock"])

        df_resultado = df_group.merge(
            data["stock"][["SUCURSAL", "COD_BARRA", "Talle", "Cantidad"]]
            .rename(columns={"Cantidad": "Stock"}),
            on=["SUCURSAL", "COD_BARRA", "Talle"],
            how="left"
        )

        resultado = df_resultado.apply(calcular_demanda, axis=1)
        df_resultado[["Demanda", "Motivo", "Break_type", "Replenishment_status", "Analisis"]] = resultado
        
        donantes = crear_lista_donantes(producto, talle, data["stock"], suc_vendieron)
        donantes = calcular_capacidad_donacion(donantes)

        movimientos, estados = distribuir_stock(
            donantes,
            df_resultado,
            productos_outlet,
            suc_outlets
        )
        movimientos_finales.extend(movimientos)

    return pd.DataFrame(movimientos_finales), pd.DataFrame(nuevoanalisis)

def agregar_reposicion(df_analisis, df_movimientos):

    # 1. agrupar movimientos
    df_mov = df_movimientos.groupby(
        ["DESTINO", "CODIGO", "TALLE"],
        as_index=False
    )["CANTIDAD"].sum()

    # 2. renombrar ANTES del merge (clave 🔥)
    df_mov = df_mov.rename(columns={"CANTIDAD": "REPONER"})

    # 3. merge
    df_final = df_analisis.merge(
        df_mov,
        how="left",
        left_on=["SUCURSAL", "CODIGO", "TALLE"],
        right_on=["DESTINO", "CODIGO", "TALLE"]
    )

    # 4. completar faltantes
    df_final["REPONER"] = df_final["REPONER"].fillna(0) #REPONER

    # 5. limpiar columna extra del merge
    df_final = df_final.drop(columns=["DESTINO"])

    return df_final

def calcular_estado(row):
    if row["REPONER"] == 0:
        return "NONE"
    elif row["REPONER"] < row["NECESIDAD"]:
        return "PARTIAL"
    else:
        return "FULL"


# =========================
# EJECUCIÓN
# =========================

if __name__ == "__main__":
    df_final, analisis_final = run()
    analisis_final = agregar_reposicion(analisis_final, df_final)
    analisis_final["REPOSICION"] = analisis_final.apply(calcular_estado, axis=1)
    columnasdf_final = ["MARCA", "CODIGO", "DESCRIPCION"]

    for col in columnasdf_final:
        if col not in df_final.columns:
            df_final[col] = ''
    analisis.run(df_final, analisis_final)

