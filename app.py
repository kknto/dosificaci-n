#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import json
import os
from typing import Any, Dict, List, TypedDict, cast

import streamlit as st
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

# --- Almacenamiento persistente (DB) para despliegue online ---
@st.cache_resource
def _get_engine():
    db_url = os.getenv("DATABASE_URL", "").strip()
    if not db_url:
        os.makedirs("data", exist_ok=True)
        db_url = "sqlite:///data/app.db"
    if db_url.startswith("postgres://"):
        db_url = db_url.replace("postgres://", "postgresql+psycopg2://", 1)
    return create_engine(db_url, pool_pre_ping=True, future=True)

@st.cache_resource
def _ensure_schema() -> bool:
    eng = _get_engine()
    with eng.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE IF NOT EXISTS designs (\n"
                "  name TEXT PRIMARY KEY,\n"
                "  json TEXT NOT NULL\n"
                ")"
            )
        )
    return True


st.set_page_config(page_title="Dosificación de Concreto", layout="wide")


class Cemento(TypedDict):
    marca: str
    tipo: str
    pesp: float


class Agregado(TypedDict):
    marca: str
    tipo: str
    tma_mm: float
    densidad_kg_l: float
    absorcion_pct: float
    humedad_pct: float


class Aditivo(TypedDict):
    marca: str
    tipo: str
    nombre: str
    dosificacion_ml_kg: float


class Materials(TypedDict):
    cemento: Cemento
    agregado_grueso: Agregado
    agregado_fino_1: Agregado
    agregado_fino_2: Agregado
    aditivo_1: Aditivo
    aditivo_2: Aditivo
    aditivo_3: Aditivo


def default_materials() -> Materials:
    return {
        "cemento": {
            "marca": "",
            "tipo": "",
            # Pesp ~ gravedad específica (adimensional)
            "pesp": 3.15,
        },
        "agregado_grueso": {
            "marca": "",
            "tipo": "Grava",
            "tma_mm": 19.0,
            # Densidad/gravedad específica aparente (kg/L)
            "densidad_kg_l": 2.65,
            "absorcion_pct": 1.0,
            "humedad_pct": 2.0,
        },
        "agregado_fino_1": {
            "marca": "",
            "tipo": "Arena Natural",
            "tma_mm": 4.75,
            "densidad_kg_l": 2.62,
            "absorcion_pct": 1.5,
            "humedad_pct": 3.0,
        },
        "agregado_fino_2": {
            "marca": "",
            "tipo": "Arena Triturada",
            "tma_mm": 4.75,
            "densidad_kg_l": 2.64,
            "absorcion_pct": 1.2,
            "humedad_pct": 2.0,
        },
        "aditivo_1": {
            "marca": "",
            "tipo": "Plastificante",
            "nombre": "",
            "dosificacion_ml_kg": 0.0,
        },
        "aditivo_2": {
            "marca": "",
            "tipo": "Superplastificante",
            "nombre": "",
            "dosificacion_ml_kg": 0.0,
        },
        "aditivo_3": {
            "marca": "",
            "tipo": "Retardante",
            "nombre": "",
            "dosificacion_ml_kg": 0.0,
        },
    }


def material_label(key: str) -> str:
    labels = {
        "cemento": "Cemento",
        "agregado_grueso": "Agregado grueso",
        "agregado_fino_1": "Agregado fino #1",
        "agregado_fino_2": "Agregado fino #2",
        "aditivo_1": "Aditivo #1",
        "aditivo_2": "Aditivo #2",
        "aditivo_3": "Aditivo #3",
    }
    return labels.get(key, key)


def render_material_form(key: str, data: Dict[str, Any]) -> Dict[str, Any]:
    col1, col2, col3, col4 = st.columns([1.2, 1, 1, 1])

    with col1:
        data["marca"] = st.text_input(
            "Marca",
            value=data.get("marca", ""),
            key=f"{key}_marca",
            help="Identificador comercial o proveedor.",
        )
        data["tipo"] = st.text_input(
            "Tipo",
            value=data.get("tipo", ""),
            key=f"{key}_tipo",
            help="Ej.: CPC, CPO, Grava, Arena Natural, Superplastificante, etc.",
        )

    is_agg = key.startswith("agregado_")
    is_cem = key == "cemento"
    is_adit = key.startswith("aditivo_")

    if is_adit:
        with col1:
            data["nombre"] = st.text_input(
                "Nombre",
                value=data.get("nombre", ""),
                key=f"{key}_nombre",
                help="Nombre comercial del aditivo (según hoja original).",
            )

    # Entradas de densidad según material
    with col2:
        if is_cem:
            # Cemento: Pesp y Densidad (kg/m³)
            data["pesp"] = st.number_input(
                "Pesp",
                min_value=2.0,
                max_value=4.0,
                step=0.01,
                format="%.2f",
                value=float(data.get("pesp", 3.15)),
                key=f"{key}_pesp",
                help="Peso específico del cemento (≈ 3.15).",
            )
        elif is_agg:
            # Agregados: Densidad (kg/L)
            data["densidad_kg_l"] = st.number_input(
                "Densidad",
                min_value=0.5,
                max_value=5.0,
                step=0.01,
                format="%.2f",
                value=float(data.get("densidad_kg_l", 2.60)),
                key=f"{key}_densidad",
                help=(
                    "Para agregados: gravedad específica aparente (p. ej. 2.60–2.70).\n"
                    "Para aditivos: 1.03–1.15 kg/L."
                ),
            )

    # Campos específicos por material
    if is_agg:
        with col3:
            data["tma_mm"] = st.number_input(
                "Tamaño máx. nominal (mm)",
                min_value=1.0,
                max_value=100.0,
                step=0.5,
                value=float(data.get("tma_mm", 19.0)),
                key=f"{key}_tma",
                help="TMA del agregado (criba nominal).",
            )
        with col4:
            data["absorcion_pct"] = st.number_input(
                "Absorción (%)",
                min_value=0.0,
                max_value=20.0,
                step=0.001,
                format="%.3f",
                value=min(max(float(data.get("absorcion_pct", 1.0)), 0.0), 20.0),
                key=f"{key}_absorcion",
                help="Absorción en porcentaje (base masa seca).",
            )
        # Segunda fila para humedad
        col_h1, col_h2 = st.columns([1, 3])
        with col_h1:
            data["humedad_pct"] = st.number_input(
                "Humedad (%)",
                min_value=0.0,
                max_value=20.0,
                step=0.001,
                format="%.3f",
                value=min(max(float(data.get("humedad_pct", 2.0)), 0.0), 20.0),
                key=f"{key}_humedad",
                help="Contenido de humedad superficial del agregado.",
            )
        with col_h2:
            st.caption(
                "Nota: Absorción y humedad se usarán para corrección de agua y masa."
            )
        # Acción rápida para corregir valores invertidos
        swap_col = st.columns(4)[0]
        with swap_col:
            if st.button("Invertir humedad/absorción", key=f"{key}_swap_ha"):
                h = float(data.get("humedad_pct", 0.0))
                a = float(data.get("absorcion_pct", 0.0))
                data["humedad_pct"], data["absorcion_pct"] = a, h
                st.success("Valores de humedad y absorción invertidos.")
    elif is_adit:
        with col3:
            data["dosificacion_ml_kg"] = st.number_input(
                "Dosificación (mL/kg cemento)",
                min_value=0.0,
                max_value=10000.0,
                step=10.0,
                value=float(data.get("dosificacion_ml_kg", 0.0)),
                key=f"{key}_dosificacion",
                help=(
                    "Dosificación del aditivo referida al cemento.\n"
                    "En el Excel corresponde a P13/P14/P15 (p. ej., Interfaz C37/C43/C49)."
                ),
            )

    # Cemento y aditivos no muestran absorción/humedad ni TMA
    if is_cem or is_adit:
        st.caption(
            "Este material no requiere TMA, absorción ni humedad para la dosificación."
        )

    return data


# ---- Diseño por m3 ----
class DesignInputs(TypedDict):
    cemento_kg_m3: float
    agua_kg_m3: float
    agregado_grueso_kg_m3: float
    agregado_fino_1_kg_m3: float
    agregado_fino_2_kg_m3: float
    aire_pct: float


def default_design_inputs() -> DesignInputs:
    return {
        "cemento_kg_m3": 300.0,
        "agua_kg_m3": 180.0,
        "agregado_grueso_kg_m3": 1000.0,
        "agregado_fino_1_kg_m3": 500.0,
        "agregado_fino_2_kg_m3": 300.0,
        "aire_pct": 0.0,
    }


def render_design_inputs() -> DesignInputs:
    st.subheader("Diseño por m3 (entradas)")
    d: DesignInputs = cast(DesignInputs, st.session_state.get("design", default_design_inputs()))
    c1, c2, c3 = st.columns(3)
    with c1:
        d["cemento_kg_m3"] = float(
            st.number_input(
                "Cemento (kg/m3)",
                min_value=0.0,
                max_value=1000.0,
                step=1.0,
                value=float(d.get("cemento_kg_m3", 300.0)),
                key="dis_cem_kgm3",
            )
        )
        d["agua_kg_m3"] = float(
            st.number_input(
                "Agua (kg/m3)",
                min_value=0.0,
                max_value=500.0,
                step=1.0,
                value=float(d.get("agua_kg_m3", 180.0)),
                key="dis_agua_kgm3",
            )
        )
    with c2:
        d["agregado_grueso_kg_m3"] = float(
            st.number_input(
                "Agregado grueso (kg/m3)",
                min_value=0.0,
                max_value=2000.0,
                step=1.0,
                value=float(d.get("agregado_grueso_kg_m3", 1000.0)),
                key="dis_grueso_kgm3",
            )
        )
        d["agregado_fino_1_kg_m3"] = float(
            st.number_input(
                "Agregado fino #1 (kg/m3)",
                min_value=0.0,
                max_value=2000.0,
                step=1.0,
                value=float(d.get("agregado_fino_1_kg_m3", 500.0)),
                key="dis_fino1_kgm3",
            )
        )
    with c3:
        d["agregado_fino_2_kg_m3"] = float(
            st.number_input(
                "Agregado fino #2 (kg/m3)",
                min_value=0.0,
                max_value=2000.0,
                step=1.0,
                value=float(d.get("agregado_fino_2_kg_m3", 300.0)),
                key="dis_fino2_kgm3",
            )
        )
        d["aire_pct"] = float(
            st.number_input(
                "Aire (%)",
                min_value=0.0,
                max_value=10.0,
                step=0.1,
                value=float(d.get("aire_pct", 0.0)),
                key="dis_aire_pct",
                help="Contenido de aire (litros por m3 = % * 10).",
            )
        )

    st.session_state["design"] = d
    return d


def compute_per_m3(materials: Materials, d: DesignInputs) -> Dict[str, Dict[str, float]]:
    # Helper para agregados
    def agg_calc(base_kg_m3: float, dens_kg_l: float, hum_pct: float, abs_pct: float) -> Dict[str, float]:
        hum = hum_pct / 100.0
        ab = abs_pct / 100.0
        F = base_kg_m3
        I = F + (F * hum)
        K = (ab - hum) * I
        L = I / dens_kg_l if dens_kg_l > 0 else 0.0
        M = I + K
        return {"F": F, "I": I, "K": K, "L": L, "M": M}

    res: Dict[str, Dict[str, float]] = {}

    # Cemento
    cem_F = float(d["cemento_kg_m3"])
    pesp = float(materials["cemento"].get("pesp", 3.15))
    cem_I = cem_F
    cem_K = 0.0
    cem_L = cem_I / pesp if pesp > 0 else 0.0
    cem_M = cem_I
    res["cemento"] = {"F": cem_F, "I": cem_I, "K": cem_K, "L": cem_L, "M": cem_M}

    # Agregados
    ag = materials["agregado_grueso"]
    res["agregado_grueso"] = agg_calc(
        d["agregado_grueso_kg_m3"], ag["densidad_kg_l"], ag["humedad_pct"], ag["absorcion_pct"]
    )
    af1 = materials["agregado_fino_1"]
    res["agregado_fino_1"] = agg_calc(
        d["agregado_fino_1_kg_m3"], af1["densidad_kg_l"], af1["humedad_pct"], af1["absorcion_pct"]
    )
    af2 = materials["agregado_fino_2"]
    res["agregado_fino_2"] = agg_calc(
        d["agregado_fino_2_kg_m3"], af2["densidad_kg_l"], af2["humedad_pct"], af2["absorcion_pct"]
    )

    # Agua
    w_F = float(d["agua_kg_m3"])
    w_from_moist = (
        d["agregado_grueso_kg_m3"] * ag["humedad_pct"] / 100.0
        + d["agregado_fino_1_kg_m3"] * af1["humedad_pct"] / 100.0
        + d["agregado_fino_2_kg_m3"] * af2["humedad_pct"] / 100.0
    )
    w_I = w_F - w_from_moist
    K_sum = res["agregado_grueso"]["K"] + res["agregado_fino_1"]["K"] + res["agregado_fino_2"]["K"]
    w_K = K_sum
    w_M = w_I - w_K
    res["agua"] = {"F": w_F, "I": w_I, "K": w_K, "L": w_I, "M": w_M}

    # Aditivos (L/m3 y mL/m3)
    def adit_vol_ml_per_m3(dosif_ml_kg: float) -> Dict[str, float]:
        ml_m3 = cem_F * max(dosif_ml_kg, 0.0)
        l_m3 = ml_m3 / 1000.0
        return {"ml_m3": ml_m3, "l_m3": l_m3}

    a1 = materials["aditivo_1"]
    a2 = materials["aditivo_2"]
    a3 = materials["aditivo_3"]
    res["aditivo_1"] = adit_vol_ml_per_m3(float(a1.get("dosificacion_ml_kg", 0.0)))
    res["aditivo_2"] = adit_vol_ml_per_m3(float(a2.get("dosificacion_ml_kg", 0.0)))
    res["aditivo_3"] = adit_vol_ml_per_m3(float(a3.get("dosificacion_ml_kg", 0.0)))

    # Relación a/c (como en Excel: I_agua / I_cemento)
    # Índices útiles
    a_c = (w_I / cem_I) if cem_I > 0 else 0.0
    # Proporción grueso/finos con base en I (masa húmeda)
    coarse_I = res["agregado_grueso"].get("I", 0.0)
    fines_I = res["agregado_fino_1"].get("I", 0.0) + res["agregado_fino_2"].get("I", 0.0)
    prop_grueso_finos = (float(coarse_I) / float(fines_I)) if float(fines_I) > 0 else 0.0
    res["indices"] = {"a_c": a_c, "grueso_finos_I": prop_grueso_finos}

    # Totales por m3
    def getM(k: str) -> float:
        return float(res.get(k, {}).get("M", 0.0))

    def getL(k: str) -> float:
        return float(res.get(k, {}).get("L", 0.0))

    total_M_kg_m3 = getM("cemento") + getM("agregado_grueso") + getM("agregado_fino_1") + getM("agregado_fino_2") + getM("agua")
    total_L_solid_l_m3 = getL("cemento") + getL("agregado_grueso") + getL("agregado_fino_1") + getL("agregado_fino_2")
    # Litros de agua por m3 según Excel: usan I_agua como litros
    total_L_agua_l_m3 = float(res.get("agua", {}).get("I", 0.0))
    # Litros de aire por m3 (si se define aire_pct)
    aire_pct = float(d.get("aire_pct", 0.0))
    total_L_aire_l_m3 = max(aire_pct, 0.0) / 100.0 * 1000.0
    total_L_all_l_m3 = total_L_solid_l_m3 + total_L_agua_l_m3 + total_L_aire_l_m3
    total_aditivos_l_m3 = float(res.get("aditivo_1", {}).get("l_m3", 0.0)) + float(res.get("aditivo_2", {}).get("l_m3", 0.0)) + float(res.get("aditivo_3", {}).get("l_m3", 0.0))
    res["totales_m3"] = {
        "M_total_kg_m3": total_M_kg_m3,
        "L_solidos_total_l_m3": total_L_solid_l_m3,
        "L_agua_l_m3": total_L_agua_l_m3,
        "L_aire_l_m3": total_L_aire_l_m3,
        "L_total_l_m3": total_L_all_l_m3,
        "aditivos_total_l_m3": total_aditivos_l_m3,
    }

    return res


# ---- Parámetros de carga y cálculo por carga ----
class LoadParams(TypedDict):
    volumen_carga_l: float


def default_load_params() -> LoadParams:
    return {"volumen_carga_l": 6000.0}


def render_load_inputs() -> LoadParams:
    st.subheader("Parámetros de carga")
    load: LoadParams = cast(LoadParams, st.session_state.get("load", default_load_params()))
    col_a, col_b = st.columns([1, 1])
    with col_a:
        load["volumen_carga_l"] = float(
            st.number_input(
                "Volumen por carga (L)",
                min_value=100.0,
                max_value=20000.0,
                step=50.0,
                value=float(load.get("volumen_carga_l", 6000.0)),
                key="load_volumen_l",
            )
        )
    with col_b:
        st.metric("Volumen por carga (m³)", round(load["volumen_carga_l"] / 1000.0, 3))
    st.session_state["load"] = load
    return load


def compute_per_load(per_m3: Dict[str, Dict[str, float]], load: LoadParams) -> Dict[str, Dict[str, float]]:
    m3_per_load = load["volumen_carga_l"] / 1000.0
    out: Dict[str, Dict[str, float]] = {}
    for key in ["cemento", "agregado_grueso", "agregado_fino_1", "agregado_fino_2", "agua"]:
        row = per_m3.get(key, {})
        kg_per_load = float(row.get("M", 0.0)) * m3_per_load
        entry: Dict[str, float] = {"kg_carga": kg_per_load}
        # Incluir litros por carga si hay L en el cálculo por m3 (agua usa L=I)
        if "L" in row:
            entry["L_carga"] = float(row.get("L", 0.0)) * m3_per_load
        out[key] = entry
    # Aditivos: litros y mililitros por carga
    for key in ["aditivo_1", "aditivo_2", "aditivo_3"]:
        ad = per_m3.get(key, {})
        l_carga = float(ad.get("l_m3", 0.0)) * m3_per_load
        ml_carga = l_carga * 1000.0
        out[key] = {"L_carga": l_carga, "mL_carga": ml_carga}
    # Totales por carga
    def kg_load(k: str) -> float:
        return float(out.get(k, {}).get("kg_carga", 0.0))

    def l_load(k: str) -> float:
        return float(out.get(k, {}).get("L_carga", 0.0))

    total_kg_carga = kg_load("cemento") + kg_load("agregado_grueso") + kg_load("agregado_fino_1") + kg_load("agregado_fino_2") + kg_load("agua")
    total_l_solidos_carga = l_load("cemento") + l_load("agregado_grueso") + l_load("agregado_fino_1") + l_load("agregado_fino_2")
    # Volumen total por carga (como Excel: L23:L29 + L35)
    totals_m3 = per_m3.get("totales_m3", {})
    l_agua_l_m3 = float(totals_m3.get("L_agua_l_m3", 0.0))
    l_aire_l_m3 = float(totals_m3.get("L_aire_l_m3", 0.0))
    total_l_total_carga = (total_l_solidos_carga + l_agua_l_m3 * m3_per_load + l_aire_l_m3 * m3_per_load)
    total_aditivos_l_carga = l_load("aditivo_1") + l_load("aditivo_2") + l_load("aditivo_3")
    total_aditivos_ml_carga = float(out.get("aditivo_1", {}).get("mL_carga", 0.0)) + float(out.get("aditivo_2", {}).get("mL_carga", 0.0)) + float(out.get("aditivo_3", {}).get("mL_carga", 0.0))
    out["totales_carga"] = {
        "kg_totales_carga": total_kg_carga,
        "L_solidos_totales_carga": total_l_solidos_carga,
        "L_totales_carga": total_l_total_carga,
        "aditivos_totales_l_carga": total_aditivos_l_carga,
        "aditivos_totales_ml_carga": total_aditivos_ml_carga,
        "rendimiento_m3_carga": m3_per_load,
    }
    return out


# ---- Persistencia de diseños ----
class DesignProfile(TypedDict):
    name: str
    materials: Materials
    design: DesignInputs
    load: LoadParams


def _designs_store_path() -> str:
    # Ruta legacy (no usada en despliegue con DB). Se mantiene por compatibilidad.
    return "designs_store.json"


def _read_designs_store() -> Dict[str, DesignProfile]:
    try:
        _ensure_schema()
        eng = _get_engine()
        out: Dict[str, DesignProfile] = {}
        with eng.begin() as conn:
            rows = conn.execute(text("SELECT name, json FROM designs")).all()
            for name, js in rows:
                try:
                    data = json.loads(js)
                    if isinstance(data, dict):
                        out[name] = cast(DesignProfile, data)
                except Exception:
                    # Ignora filas corruptas
                    pass
        return out
    except SQLAlchemyError:
        return {}
    except Exception:
        return {}


def _write_designs_store(store: Dict[str, DesignProfile]) -> None:
    _ensure_schema()
    eng = _get_engine()
    with eng.begin() as conn:
        existing = {name for (name,) in conn.execute(text("SELECT name FROM designs")).all()}
        new_names = set(store.keys())
        to_delete = existing - new_names
        for name in to_delete:
            conn.execute(text("DELETE FROM designs WHERE name = :name"), {"name": name})
        for name, profile in store.items():
            js = json.dumps(profile, ensure_ascii=False)
            conn.execute(
                text(
                    "INSERT INTO designs(name, json) VALUES(:name, :json)\n"
                    "ON CONFLICT(name) DO UPDATE SET json = excluded.json"
                ),
                {"name": name, "json": js},
            )


def ensure_state() -> None:
    if "materials" not in st.session_state:
        st.session_state["materials"] = default_materials()


def sidebar_config_io() -> None:
    with st.sidebar:
        st.header("Configuración")
        st.caption(
            "Guarda o carga un perfil de materiales (JSON) para reutilizar valores."
        )
        materials = st.session_state.get("materials", {})
        materials = cast(Materials, materials)
        json_text = json.dumps(materials, ensure_ascii=False, indent=2)
        st.download_button(
            label="Descargar configuración",
            data=json_text,
            file_name="materiales_config.json",
            mime="application/json",
        )

        up = st.file_uploader("Cargar configuración (JSON)", type=["json"])
        if up is not None:
            try:
                loaded = json.loads(up.read().decode("utf-8"))
                loaded = cast(Any, loaded)
                if isinstance(loaded, dict):
                    # Conserva claves conocidas, mezcla valores
                    current = default_materials()
                    current = cast(Materials, current)
                    for k, v in loaded.items():
                        v = cast(Dict[str, Any], v)
                        if k in current and isinstance(v, dict):
                            current[k].update(v)
                    st.session_state["materials"] = current
                    st.success("Configuración cargada")
                else:
                    st.error("El archivo debe contener un objeto JSON de materiales.")
            except Exception as e:
                st.error(f"No se pudo cargar el JSON: {e}")

        # Gestor de Diseños (perfil completo)
        st.markdown("---")
        st.header("Diseños")
        store = _read_designs_store()
        existentes = sorted(list(store.keys()))
        sel = st.selectbox("Seleccionar diseño", existentes) if existentes else None
        nombre_dis = st.text_input("Nombre del diseño", value=sel or "")
        c1, c2, c3 = st.columns(3)
        with c1:
            if st.button("Guardar/Actualizar") and nombre_dis.strip():
                perfil: DesignProfile = {
                    "name": nombre_dis.strip(),
                    "materials": cast(Materials, st.session_state.get("materials", default_materials())),
                    "design": cast(DesignInputs, st.session_state.get("design", default_design_inputs())),
                    "load": cast(LoadParams, st.session_state.get("load", default_load_params())),
                }
                store[nombre_dis.strip()] = perfil
                _write_designs_store(store)
                st.success("Diseño guardado")
        with c2:
            if st.button("Cargar", disabled=sel is None) and sel:
                perfil = store.get(sel)
                if perfil:
                    st.session_state["materials"] = perfil["materials"]
                    st.session_state["design"] = perfil["design"]
                    st.session_state["load"] = perfil["load"]
                    st.success("Diseño cargado")
        with c3:
            if st.button("Eliminar", disabled=sel is None) and sel:
                if sel in store:
                    del store[sel]
                    _write_designs_store(store)
                    st.success("Diseño eliminado")

        # Importación desde Excel (beta)
        st.markdown("---")
        st.header("Cargar desde Excel (beta)")
        st.caption("Intenta leer parámetros de la hoja 'Interfaz' de tu Excel original.")
        up_xlsx = st.file_uploader("Archivo Excel (.xlsx)", type=["xlsx"], key="xlsx_uploader")

        # Mapeo por defecto basado en fórmulas observadas
        default_map = {
            "sheet": "Interfaz",
            # Diseño por m3 (aprox)
            "design": {
                "cemento_kg_m3": "H10",
                "agregado_grueso_kg_m3": "H11",
                "agregado_fino_1_kg_m3": "H12",
                "agregado_fino_2_kg_m3": "H13",
                "agua_kg_m3": "H14",
            },
            # Agregados: densidad, humedad (%), absorción (%)
            "agregado_grueso": {"densidad": "C13", "absorcion": "C14", "humedad": "C15"},
            "agregado_fino_1": {"densidad": "C21", "absorcion": "C22", "humedad": "C23"},
            "agregado_fino_2": {"densidad": "C29", "absorcion": "C30", "humedad": "C31"},
            # Aditivos: nombre y dosificación (mL/kg)
            "aditivo_1": {"nombre": "C36", "dosificacion_ml_kg": "C37"},
            "aditivo_2": {"nombre": "C42", "dosificacion_ml_kg": "C43"},
            "aditivo_3": {"nombre": "C48", "dosificacion_ml_kg": "C49"},
        }

        with st.expander("Ver/editar mapeo por defecto"):
            st.write(default_map)
        swap_import = st.checkbox("Intercambiar humedad y absorción al importar", value=False)

        def _parse_percent(v: Any) -> float:
            try:
                x = float(v)
            except Exception:
                return 0.0
            # Si viene como fracción (<=1), pásalo a %
            if -1.0 <= x <= 1.0:
                return x * 100.0
            return x

        if st.button("Importar del Excel", disabled=up_xlsx is None):
            if up_xlsx is None:
                st.warning("Sube un archivo .xlsx primero.")
            else:
                try:
                    try:
                        import openpyxl  # type: ignore
                    except Exception as ie:
                        st.error("Falta dependencia 'openpyxl'. Instala con: pip install openpyxl")
                        raise ie
                    wb = openpyxl.load_workbook(up_xlsx, data_only=True)
                    sh_name = default_map["sheet"]
                    if sh_name not in wb.sheetnames:
                        st.error(f"La hoja '{sh_name}' no existe en el Excel.")
                    else:
                        ws = wb[sh_name]
                        # Actualiza diseño
                        design = cast(DesignInputs, st.session_state.get("design", default_design_inputs()))
                        for k, cell in default_map["design"].items():
                            try:
                                v = ws[cell].value
                                if v is not None:
                                    design[k] = float(v)  # type: ignore
                            except Exception:
                                pass
                        st.session_state["design"] = design

                        # Actualiza materiales
                        materials = cast(Materials, st.session_state.get("materials", default_materials()))
                        # Mapeo extra: celdas directas para marca/tipo/TMA/nombre
                        extra_map = {
                            # Cemento
                            "cemento": {"marca": "C5", "tipo": "C6"},
                            # Agregados
                            "agregado_grueso": {"marca": "C10", "tipo": "C11", "tma": "C12"},
                            "agregado_fino_1": {"marca": "C18", "tipo": "C19", "tma": "C20"},
                            "agregado_fino_2": {"marca": "C26", "tipo": "C27", "tma": "C28"},
                            # Aditivos
                            "aditivo_1": {"marca": "C34", "tipo": "C35", "nombre": "C36"},
                            "aditivo_2": {"marca": "C40", "tipo": "C41", "nombre": "C42"},
                            "aditivo_3": {"marca": "C46", "tipo": "C47", "nombre": "C48"},
                        }
                        # Cemento: marca y tipo (si existen en el Excel)
                        try:
                            cemap = extra_map.get("cemento", {})
                            c_marca = ws[cemap.get("marca", "")].value if cemap.get("marca") else None
                            c_tipo = ws[cemap.get("tipo", "")].value if cemap.get("tipo") else None
                            if isinstance(c_marca, str):
                                materials["cemento"]["marca"] = c_marca  # type: ignore
                            if isinstance(c_tipo, str):
                                materials["cemento"]["tipo"] = c_tipo  # type: ignore
                        except Exception:
                            pass
                        # Agregados
                        for agg_key in ["agregado_grueso", "agregado_fino_1", "agregado_fino_2"]:
                            mp = default_map[agg_key]
                            try:
                                # Marca/Tipo/TMA (si existen) vía extra_map
                                xmp = extra_map.get(agg_key, {})
                                try:
                                    marca_v = ws[xmp.get("marca", "")].value if xmp.get("marca") else None
                                    if isinstance(marca_v, str):
                                        materials[agg_key]["marca"] = marca_v  # type: ignore
                                except Exception:
                                    pass
                                try:
                                    tipo_v = ws[xmp.get("tipo", "")].value if xmp.get("tipo") else None
                                    if isinstance(tipo_v, str):
                                        materials[agg_key]["tipo"] = tipo_v  # type: ignore
                                except Exception:
                                    pass
                                # TMA: si existe y es numérico
                                try:
                                    tma_cell = xmp.get("tma")
                                    if tma_cell:
                                        tma_v = ws[tma_cell].value
                                        if isinstance(tma_v, (int, float)):
                                            materials[agg_key]["tma_mm"] = float(tma_v)  # type: ignore
                                except Exception:
                                    pass
                                dens = ws[mp["densidad"]].value
                                hum = ws[mp["humedad"]].value
                                absor = ws[mp["absorcion"]].value
                                if swap_import:
                                    hum, absor = absor, hum
                                if dens is not None:
                                    materials[agg_key]["densidad_kg_l"] = float(dens)  # type: ignore
                                if hum is not None:
                                    materials[agg_key]["humedad_pct"] = _parse_percent(hum)  # type: ignore
                                if absor is not None:
                                    materials[agg_key]["absorcion_pct"] = _parse_percent(absor)  # type: ignore
                            except Exception:
                                pass
                        # Aditivos
                        for akey in ["aditivo_1", "aditivo_2", "aditivo_3"]:
                            mp = default_map[akey]
                            try:
                                xmpa = extra_map.get(akey, {})
                                marca = ws[xmpa.get("marca", "")].value if xmpa.get("marca") else None
                                tipoa = ws[xmpa.get("tipo", "")].value if xmpa.get("tipo") else None
                                # Preferimos nombre por extra_map si está, si no, por default_map
                                nombre = None
                                if xmpa.get("nombre"):
                                    nombre = ws[xmpa.get("nombre", "")].value
                                if nombre is None:
                                    nombre = ws[mp.get("nombre", "")].value
                                dosif = ws[mp["dosificacion_ml_kg"]].value
                                if isinstance(marca, str):
                                    materials[akey]["marca"] = marca  # type: ignore
                                if isinstance(tipoa, str):
                                    materials[akey]["tipo"] = tipoa  # type: ignore
                                if isinstance(nombre, str):
                                    materials[akey]["nombre"] = nombre  # type: ignore
                                if dosif is not None:
                                    materials[akey]["dosificacion_ml_kg"] = float(dosif)  # type: ignore
                            except Exception:
                                pass
                        st.session_state["materials"] = materials
                        st.success("Parámetros importados desde Excel.")
                except Exception as e:
                    st.error(f"No se pudo importar: {e}")


def main() -> None:
    ensure_state()
    sidebar_config_io()

    st.title("Dosificación de Concreto – Entrada de Materiales")
    st.markdown(
        "Ingresa los parámetros base de cada material. Estas entradas alimentarán el cálculo para replicar las fórmulas de la hoja de Excel."
    )

    tabs = st.tabs(
        [
            material_label("cemento"),
            material_label("agregado_grueso"),
            material_label("agregado_fino_1"),
            material_label("agregado_fino_2"),
            material_label("aditivo_1"),
            material_label("aditivo_2"),
            material_label("aditivo_3"),
        ]
    )

    keys: List[str] = [
        "cemento",
        "agregado_grueso",
        "agregado_fino_1",
        "agregado_fino_2",
        "aditivo_1",
        "aditivo_2",
        "aditivo_3",
    ]

    for tab, key in zip(tabs, keys):
        with tab:
            st.subheader(material_label(key))
            materials: Materials = cast(
                Materials, st.session_state.get("materials", default_materials())
            )
            if key == "cemento":
                inp: Dict[str, Any] = cast(Dict[str, Any], materials["cemento"])
                updated = render_material_form(key, inp)
                materials["cemento"] = cast(Cemento, updated)
            elif key == "agregado_grueso":
                inp = cast(Dict[str, Any], materials["agregado_grueso"])
                updated = render_material_form(key, inp)
                materials["agregado_grueso"] = cast(Agregado, updated)
            elif key == "agregado_fino_1":
                inp = cast(Dict[str, Any], materials["agregado_fino_1"])
                updated = render_material_form(key, inp)
                materials["agregado_fino_1"] = cast(Agregado, updated)
            elif key == "agregado_fino_2":
                inp = cast(Dict[str, Any], materials["agregado_fino_2"])
                updated = render_material_form(key, inp)
                materials["agregado_fino_2"] = cast(Agregado, updated)
            elif key == "aditivo_1":
                inp = cast(Dict[str, Any], materials["aditivo_1"])
                updated = render_material_form(key, inp)
                materials["aditivo_1"] = cast(Aditivo, updated)
            elif key == "aditivo_2":
                inp = cast(Dict[str, Any], materials["aditivo_2"])
                updated = render_material_form(key, inp)
                materials["aditivo_2"] = cast(Aditivo, updated)
            elif key == "aditivo_3":
                inp = cast(Dict[str, Any], materials["aditivo_3"])
                updated = render_material_form(key, inp)
                materials["aditivo_3"] = cast(Aditivo, updated)
            st.session_state["materials"] = materials

    st.divider()
    st.subheader("Resumen rápido")
    # Vista compacta
    rows: List[Dict[str, Any]] = []
    materials: Materials = cast(
        Materials, st.session_state.get("materials", default_materials())
    )
    for k in keys:
        if k == "cemento":
            d: Dict[str, Any] = cast(Dict[str, Any], materials["cemento"])
        elif k == "agregado_grueso":
            d = cast(Dict[str, Any], materials["agregado_grueso"])
        elif k == "agregado_fino_1":
            d = cast(Dict[str, Any], materials["agregado_fino_1"])
        elif k == "agregado_fino_2":
            d = cast(Dict[str, Any], materials["agregado_fino_2"])
        elif k == "aditivo_1":
            d = cast(Dict[str, Any], materials["aditivo_1"])
        elif k == "aditivo_2":
            d = cast(Dict[str, Any], materials["aditivo_2"])
        else:  # aditivo_3
            d = cast(Dict[str, Any], materials["aditivo_3"])
        row = {
            "Material": material_label(k),
            "Marca": d.get("marca", ""),
            "Tipo": d.get("tipo", ""),
            "TMA (mm)": d.get("tma_mm", ""),
            "Absorción (%)": d.get("absorcion_pct", ""),
            "Humedad (%)": d.get("humedad_pct", ""),
        }
        if k.startswith("aditivo_"):
            row["Nombre"] = d.get("nombre", "")
            row["Dosificación (mL/kg)"] = d.get("dosificacion_ml_kg", "")
            rows.append(row)
            continue
        if k == "cemento":
            row.update({
                "Pesp": d.get("pesp", ""),
            })
        elif k.startswith("agregado_"):
            row.update({
                "Densidad (kg/L)": d.get("densidad_kg_l", ""),
            })
        rows.append(row)
    st.table(rows)

    # Cálculo por m3 (fórmulas base)
    st.divider()
    st.header("Cálculo por m3")
    design = render_design_inputs()
    materials_t: Materials = cast(Materials, st.session_state.get("materials", default_materials()))
    calc = compute_per_m3(materials_t, design)

    st.subheader("Resultados por m3 (kg y L)")
    table_rows: List[Dict[str, Any]] = []
    for key, label in [
        ("cemento", "Cemento"),
        ("agregado_grueso", "Agregado grueso"),
        ("agregado_fino_1", "Agregado fino #1"),
        ("agregado_fino_2", "Agregado fino #2"),
        ("agua", "Agua"),
    ]:
        row_calc = calc.get(key, {})
        r: Dict[str, Any] = {
            "Material": label,
            "F (kg/m3)": round(float(row_calc.get("F", 0.0)), 3),
            "I (kg/m3)": round(float(row_calc.get("I", row_calc.get("F", 0.0))), 3),
            "K (kg/m3)": round(float(row_calc.get("K", 0.0)), 3),
            "M (kg/m3)": round(float(row_calc.get("M", row_calc.get("I", 0.0))), 3),
        }
        if key != "agua":
            r["L (L/m3)"] = round(float(row_calc.get("L", 0.0)), 3)
        table_rows.append(r)
    st.table(table_rows)

    # Descarga como CSV
    import csv
    from io import StringIO

    def to_csv(rows: List[Dict[str, Any]]) -> bytes:
        if not rows:
            return b""
        buf = StringIO()
        writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
        return buf.getvalue().encode("utf-8")

    st.download_button(
        label="Descargar resultados por m3 (CSV)",
        data=to_csv(table_rows),
        file_name="resultados_por_m3.csv",
        mime="text/csv",
    )

    # Totales por m3
    totals_m3 = calc.get("totales_m3", {})
    col_t1, col_t2, col_t3 = st.columns(3)
    with col_t1:
        st.metric("M total (kg/m3)", round(float(totals_m3.get("M_total_kg_m3", 0.0)), 2))
    with col_t2:
        st.metric("Vol. sólidos (L/m3)", round(float(totals_m3.get("L_solidos_total_l_m3", 0.0)), 2))
    with col_t3:
        st.metric("Aditivos (L/m3)", round(float(totals_m3.get("aditivos_total_l_m3", 0.0)), 3))

    st.subheader("Aditivos (volumen por m3)")
    adit_rows: List[Dict[str, Any]] = []
    for k, label in [
        ("aditivo_1", materials_t["aditivo_1"].get("nombre", "Aditivo #1")),
        ("aditivo_2", materials_t["aditivo_2"].get("nombre", "Aditivo #2")),
        ("aditivo_3", materials_t["aditivo_3"].get("nombre", "Aditivo #3")),
    ]:
        c = calc.get(k, {})
        adit_rows.append(
            {
                "Aditivo": label,
                "mL/m3": round(float(c.get("ml_m3", 0.0)), 2),
                "L/m3": round(float(c.get("l_m3", 0.0)), 3),
                "Dosif (mL/kg cto)": float(materials_t[k].get("dosificacion_ml_kg", 0.0)),
            }
        )
    st.table(adit_rows)

    st.subheader("Índices")
    idx = calc.get("indices", {})
    ac = round(float(idx.get("a_c", 0.0)), 3)
    gf = round(float(idx.get("grueso_finos_I", 0.0)), 3)
    col_i1, col_i2 = st.columns(2)
    with col_i1:
        st.metric("Relación a/c", ac)
    with col_i2:
        st.metric("Proporción grueso/finos (I)", gf)
    # Validaciones simples
    if ac < 0.3 or ac > 0.8:
        st.warning("Revisar relación a/c: fuera de rangos típicos (≈0.35–0.70).")

    # Por carga
    st.divider()
    st.header("Cantidades por carga")
    load = render_load_inputs()
    per_load = compute_per_load(calc, load)

    # Tabla unificada por carga (materiales + aditivos)
    combined_rows: List[Dict[str, Any]] = []
    # Materiales principales
    for key, label in [
        ("cemento", "Cemento"),
        ("agregado_grueso", "Agregado grueso"),
        ("agregado_fino_1", "Agregado fino #1"),
        ("agregado_fino_2", "Agregado fino #2"),
        ("agua", "Agua"),
    ]:
        r = per_load.get(key, {})
        combined_rows.append(
            {
                "Elemento": label,
                "kg/carga": round(float(r.get("kg_carga", 0.0)), 3),
                "L/carga": round(float(r.get("L_carga", 0.0)), 3),
                "mL/carga": "",
            }
        )
    # Aditivos
    for k, label in [
        ("aditivo_1", materials_t["aditivo_1"].get("nombre", "Aditivo #1")),
        ("aditivo_2", materials_t["aditivo_2"].get("nombre", "Aditivo #2")),
        ("aditivo_3", materials_t["aditivo_3"].get("nombre", "Aditivo #3")),
    ]:
        r = per_load.get(k, {})
        combined_rows.append(
            {
                "Elemento": label,
                "kg/carga": "",
                "L/carga": round(float(r.get("L_carga", 0.0)), 3),
                "mL/carga": round(float(r.get("mL_carga", 0.0)), 0),
            }
        )
    st.table(combined_rows)

    # CSV unificado por carga
    st.download_button(
        label="Descargar por carga (CSV)",
        data=to_csv(combined_rows),
        file_name="cantidades_por_carga.csv",
        mime="text/csv",
    )

    # Fin de tablas por carga

    # Totales por carga
    totals_load = per_load.get("totales_carga", {})
    col_l1, col_l2, col_l3 = st.columns(3)
    with col_l1:
        st.metric("kg totales/carga", round(float(totals_load.get("kg_totales_carga", 0.0)), 2))
    with col_l2:
        st.metric("Vol. sólidos (L/carga)", round(float(totals_load.get("L_solidos_totales_carga", 0.0)), 2))
    with col_l3:
        st.metric("Aditivos (L/carga)", round(float(totals_load.get("aditivos_totales_l_carga", 0.0)), 3))

    st.info(
        "Tip: valida resultados con tu hoja original y ajusta densidades/humedades para reflejar materiales reales."
    )


if __name__ == "__main__":
    main()
