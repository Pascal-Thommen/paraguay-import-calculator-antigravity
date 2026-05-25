"""
FastAPI Backend — Paraguay Import Cost Calculator v3.0
REST API for CRUD operations on calculations and settings.
"""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from typing import Optional

from database import get_connection, init_db
from models import (
    CalcInputsIn, CalcResultOut, CalculationBrief, CalculationFull,
    LineItemIn,
)
from calculator import calculate, CalcInputs, LineItem
from calculator import (
    DAI_DEFAULT, IVA_RATE, INDI_RATE, ISC_RATE, IRE_PERCEPCION,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Paraguay Import Cost Calculator API",
    version="3.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Helpers ──────────────────────────────────────────────────────────────────

DEFAULT_IMPORTACION = [
    {"descripcion": "Derecho Aduanero",        "betrag": DAI_DEFAULT * 100, "aufteilung": "wert", "impuesto": "Exento", "cantidad": 1, "peso_volumen": 0},
    {"descripcion": "Servicio de Valoración Aduanera", "betrag": 0,         "aufteilung": "wert", "impuesto": "Exento", "cantidad": 1, "peso_volumen": 0},
    {"descripcion": "INDI",                    "betrag": INDI_RATE * 100,   "aufteilung": "wert", "impuesto": "Exento", "cantidad": 1, "peso_volumen": 0},
    {"descripcion": "Percepción de IRE",       "betrag": IRE_PERCEPCION * 100, "aufteilung": "wert", "impuesto": "Anticipo IRE", "cantidad": 1, "peso_volumen": 0},
    {"descripcion": "Impuesto Selectivo al Consumo", "betrag": ISC_RATE * 100, "aufteilung": "wert", "impuesto": "Exento", "cantidad": 1, "peso_volumen": 0},
    {"descripcion": "IVA",                     "betrag": IVA_RATE * 100,    "aufteilung": "wert", "impuesto": "IVA CF", "cantidad": 1, "peso_volumen": 0},
    {"descripcion": "Canon Informático por uso del sistema Sofía", "betrag": 50000, "aufteilung": "wert", "impuesto": "Exento", "cantidad": 1, "peso_volumen": 0},
    {"descripcion": "Visación consular según comprobante", "betrag": 30000,  "aufteilung": "wert", "impuesto": "Exento", "cantidad": 1, "peso_volumen": 0},
    {"descripcion": "Tasa Portuaria según comprobante", "betrag": 0,         "aufteilung": "masseinheit", "impuesto": "10%", "cantidad": 1, "peso_volumen": 0},
    {"descripcion": "Fotocopias según comprobante", "betrag": 5000,          "aufteilung": "wert", "impuesto": "10%", "cantidad": 1, "peso_volumen": 0},
    {"descripcion": "Gastos de Estiba / Desestiba", "betrag": 25000,         "aufteilung": "masseinheit", "impuesto": "10%", "cantidad": 1, "peso_volumen": 0},
    {"descripcion": "Honorarios del Despachante", "betrag": 150000,          "aufteilung": "wert", "impuesto": "10%", "cantidad": 1, "peso_volumen": 0},
]

DEFAULT_FLETE = [
    {"descripcion": "Flete internacional", "betrag": 0, "aufteilung": "masseinheit", "impuesto": "Exento", "cantidad": 1, "peso_volumen": 0},
    {"descripcion": "Seguro",              "betrag": 0, "aufteilung": "wert",        "impuesto": "Exento", "cantidad": 1, "peso_volumen": 0},
]

DEFAULT_NACIONAL = [
    {"descripcion": "Flete", "betrag": 0, "aufteilung": "masseinheit", "impuesto": "10%", "cantidad": 1, "peso_volumen": 0},
]


# ── Calculation CRUD ────────────────────────────────────────────────────────

@app.get("/api/calculations", response_model=list[CalculationBrief])
def list_calculations(status: Optional[str] = None, limit: int = 50):
    conn = get_connection()
    try:
        if status:
            rows = conn.execute(
                "SELECT * FROM calculations WHERE status=? ORDER BY updated_at DESC LIMIT ?",
                (status, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM calculations ORDER BY updated_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@app.post("/api/calculations", response_model=CalculationFull)
def create_calculation(session_name: str = "", language: str = "de"):
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO calculations (session_name, language) VALUES (?, ?)",
            (session_name, language),
        )
        calc_id = cur.lastrowid
        # Insert calc_inputs defaults
        conn.execute(
            "INSERT INTO calc_inputs (calculation_id) VALUES (?)", (calc_id,)
        )
        conn.commit()
        return _get_calculation_full(conn, calc_id)
    finally:
        conn.close()


@app.get("/api/calculations/{calc_id}", response_model=CalculationFull)
def get_calculation(calc_id: int):
    conn = get_connection()
    try:
        calc = conn.execute("SELECT * FROM calculations WHERE id=?", (calc_id,)).fetchone()
        if not calc:
            raise HTTPException(404, "Calculation not found")
        return _get_calculation_full(conn, calc_id)
    finally:
        conn.close()


@app.delete("/api/calculations/{calc_id}")
def delete_calculation(calc_id: int):
    conn = get_connection()
    try:
        conn.execute("DELETE FROM calculations WHERE id=?", (calc_id,))
        conn.commit()
        return {"status": "deleted", "id": calc_id}
    finally:
        conn.close()


# ── Calculation Inputs ──────────────────────────────────────────────────────

@app.put("/api/calculations/{calc_id}/inputs")
def update_inputs(calc_id: int, inputs: CalcInputsIn):
    conn = get_connection()
    try:
        calc = conn.execute("SELECT id FROM calculations WHERE id=?", (calc_id,)).fetchone()
        if not calc:
            raise HTTPException(404, "Calculation not found")

        # Upsert calc_inputs
        ci = dict(conn.execute(
            "SELECT * FROM calc_inputs WHERE calculation_id=?", (calc_id,)
        ).fetchone())
        if ci:
            conn.execute("""
                UPDATE calc_inputs SET
                    currency_fob=?, exchange_rate_fob=?,
                    purchase_unit=?, seguro_percent=?,
                    currency_flete=?, exchange_rate_flete=?
                WHERE calculation_id=?
            """, (
                inputs.currency_fob, inputs.exchange_rate_fob,
                inputs.purchase_unit, inputs.seguro_percent,
                inputs.currency_flete, inputs.exchange_rate_flete,
                calc_id,
            ))
        else:
            conn.execute("""
                INSERT INTO calc_inputs
                    (calculation_id, currency_fob, exchange_rate_fob,
                     purchase_unit, seguro_percent,
                     currency_flete, exchange_rate_flete)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                calc_id, inputs.currency_fob, inputs.exchange_rate_fob,
                inputs.purchase_unit, inputs.seguro_percent,
                inputs.currency_flete, inputs.exchange_rate_flete,
            ))

        # Replace all line items
        _replace_items(conn, calc_id, "proveedor_items", inputs.proveedor)
        _replace_items(conn, calc_id, "flete_items", inputs.flete)
        _replace_items(conn, calc_id, "importacion_items", inputs.importacion)
        _replace_items(conn, calc_id, "costo_nacional_items", inputs.costo_nacional)

        conn.execute("UPDATE calculations SET updated_at=datetime('now') WHERE id=?", (calc_id,))
        conn.commit()
        return _get_calculation_full(conn, calc_id)
    finally:
        conn.close()


# ── Calculation Engine ──────────────────────────────────────────────────────

@app.post("/api/calculations/{calc_id}/compute", response_model=CalculationFull)
def compute_calculation(calc_id: int):
    """Run the full calculation engine and persist results."""
    conn = get_connection()
    try:
        calc = conn.execute("SELECT * FROM calculations WHERE id=?", (calc_id,)).fetchone()
        if not calc:
            raise HTTPException(404, "Calculation not found")

        ci = dict(conn.execute(
            "SELECT * FROM calc_inputs WHERE calculation_id=?", (calc_id,)
        ).fetchone())

        # Load all line items
        proveedor = _load_items(conn, calc_id, "proveedor_items")
        flete = _load_items(conn, calc_id, "flete_items")
        importacion = _load_items(conn, calc_id, "importacion_items")
        nacional = _load_items(conn, calc_id, "costo_nacional_items")

        # Build CalcInputs
        engine_inputs = CalcInputs(
            currency_fob=ci.get("currency_fob", "USD"),
            exchange_rate_fob=ci.get("exchange_rate_fob", 7000.0),
            purchase_unit=ci.get("purchase_unit", "kg"),
            seguro_percent=ci.get("seguro_percent", 2.0),
            currency_flete=ci.get("currency_flete", "USD"),
            exchange_rate_flete=ci.get("exchange_rate_flete", 7000.0),
            proveedor=[_to_line_item(r) for r in proveedor],
            flete=[_to_line_item(r) for r in flete] if flete else [_to_line_item(f) for f in DEFAULT_FLETE],
            importacion=[_to_line_item(r) for r in importacion] if importacion else [_to_line_item(i) for i in DEFAULT_IMPORTACION],
            costo_nacional=[_to_line_item(r) for r in nacional] if nacional else [_to_line_item(n) for n in DEFAULT_NACIONAL],
        )

        # Run engine
        result = calculate(engine_inputs)

        # Persist computed results to calc_inputs
        conn.execute("""
            UPDATE calc_inputs SET
                fob_currency=?, fob_gs=?,
                seguro_currency=?, seguro_gs=?,
                cif_currency=?, cif_gs=?,
                total_importacion=?, total_nacional=?,
                gran_total=?, gran_total_per_unit=?
            WHERE calculation_id=?
        """, (
            result.fob_currency, result.fob_gs,
            result.seguro_currency, result.seguro_gs,
            result.cif_currency, result.cif_gs,
            result.total_importacion, result.total_nacional,
            result.gran_total, result.gran_total_per_unit,
            calc_id,
        ))

        conn.execute("UPDATE calculations SET updated_at=datetime('now') WHERE id=?", (calc_id,))
        conn.commit()

        # Build response
        full = _get_calculation_full(conn, calc_id)
        full["result"] = _result_to_dict(result)
        return full
    finally:
        conn.close()


# ── Settings ────────────────────────────────────────────────────────────────

@app.get("/api/settings")
def get_settings():
    conn = get_connection()
    try:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
        return {r["key"]: r["value"] for r in rows}
    finally:
        conn.close()


@app.put("/api/settings/{key}")
def update_settings(key: str, value: str):
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO settings (key, value, updated_at) VALUES (?, ?, datetime('now')) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=datetime('now')",
            (key, value),
        )
        conn.commit()
        return {"key": key, "value": value}
    finally:
        conn.close()


@app.get("/api/health")
def health():
    return {"status": "ok"}


# ── Internal Helpers ────────────────────────────────────────────────────────

def _get_calculation_full(conn, calc_id: int) -> dict:
    calc = dict(conn.execute("SELECT * FROM calculations WHERE id=?", (calc_id,)).fetchone())
    ci = dict(conn.execute("SELECT * FROM calc_inputs WHERE calculation_id=?", (calc_id,)).fetchone())

    inputs = CalcInputsIn(
        currency_fob=ci.get("currency_fob", "USD"),
        exchange_rate_fob=ci.get("exchange_rate_fob", 7000.0),
        purchase_unit=ci.get("purchase_unit", "kg"),
        seguro_percent=ci.get("seguro_percent", 2.0),
        currency_flete=ci.get("currency_flete", "USD"),
        exchange_rate_flete=ci.get("exchange_rate_flete", 7000.0),
        proveedor=_load_item_inputs(conn, calc_id, "proveedor_items"),
        flete=_load_item_inputs(conn, calc_id, "flete_items"),
        importacion=_load_item_inputs(conn, calc_id, "importacion_items"),
        costo_nacional=_load_item_inputs(conn, calc_id, "costo_nacional_items"),
    )

    return {
        "id": calc["id"],
        "session_name": calc["session_name"],
        "language": calc["language"],
        "status": calc["status"],
        "created_at": calc["created_at"],
        "updated_at": calc["updated_at"],
        "inputs": inputs,
        "result": None,
    }


def _load_items(conn, calc_id: int, table: str) -> list[dict]:
    return [
        dict(r) for r in conn.execute(
            f"SELECT * FROM {table} WHERE calculation_id=? ORDER BY sort_order",
            (calc_id,),
        ).fetchall()
    ]


def _load_item_inputs(conn, calc_id: int, table: str) -> list[LineItemIn]:
    rows = conn.execute(
        f"SELECT descripcion, betrag, aufteilung, impuesto, cantidad, peso_volumen "
        f"FROM {table} WHERE calculation_id=? ORDER BY sort_order",
        (calc_id,),
    ).fetchall()
    return [
        LineItemIn(
            descripcion=r["descripcion"], betrag=r["betrag"],
            aufteilung=r["aufteilung"], impuesto=r["impuesto"],
            cantidad=r["cantidad"], peso_volumen=r["peso_volumen"],
        )
        for r in rows
    ]


def _replace_items(conn, calc_id: int, table: str, items: list[LineItemIn]):
    conn.execute(f"DELETE FROM {table} WHERE calculation_id=?", (calc_id,))
    for i, item in enumerate(items):
        conn.execute(
            f"INSERT INTO {table} (calculation_id, sort_order, descripcion, betrag, aufteilung, impuesto, cantidad, peso_volumen) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (calc_id, i, item.descripcion, item.betrag, item.aufteilung, item.impuesto, item.cantidad, item.peso_volumen),
        )


def _to_line_item(row: dict) -> LineItem:
    return LineItem(
        descripcion=row.get("descripcion", ""),
        betrag=row.get("betrag", 0.0),
        aufteilung=row.get("aufteilung", "wert"),
        impuesto=row.get("impuesto", "Exento"),
        cantidad=row.get("cantidad", 1.0),
        peso_volumen=row.get("peso_volumen", 0.0),
    )


def _result_to_dict(result) -> dict:
    return {
        "fob_currency": result.fob_currency,
        "fob_gs": result.fob_gs,
        "seguro_currency": result.seguro_currency,
        "seguro_gs": result.seguro_gs,
        "flete_total_gs": result.flete_total_gs,
        "cif_currency": result.cif_currency,
        "cif_gs": result.cif_gs,
        "total_importacion": result.total_importacion,
        "total_nacional": result.total_nacional,
        "gran_total": result.gran_total,
        "gran_total_per_unit": result.gran_total_per_unit,
        "proveedor": [_li_to_dict(x) for x in result.proveedor],
        "flete": [_li_to_dict(x) for x in result.flete],
        "importacion": [_li_to_dict(x) for x in result.importacion],
        "costo_nacional": [_li_to_dict(x) for x in result.costo_nacional],
        "proveedor_summary": result.proveedor_summary,
    }


def _li_to_dict(li):
    return {
        "descripcion": li.descripcion,
        "betrag": li.betrag,
        "aufteilung": li.aufteilung,
        "impuesto": li.impuesto,
        "cantidad": li.cantidad,
        "peso_volumen": li.peso_volumen,
        "betrag_sin_iva": li.betrag_sin_iva,
        "costo_gs": li.costo_gs,
        "iva_gs": li.iva_gs,
    }
