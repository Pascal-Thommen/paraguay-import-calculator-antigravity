"""Pydantic models for API request/response validation."""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class LineItemIn(BaseModel):
    descripcion: str = ""
    betrag: float = 0.0
    aufteilung: str = "wert"
    impuesto: str = "Exento"
    cantidad: float = 1.0
    peso_volumen: float = 0.0


class LineItemOut(BaseModel):
    descripcion: str
    betrag: float
    aufteilung: str
    impuesto: str
    cantidad: float
    peso_volumen: float
    betrag_sin_iva: float
    costo_gs: float
    iva_gs: float


class CalcInputsIn(BaseModel):
    currency_fob: str = "USD"
    exchange_rate_fob: float = 7000.0
    purchase_unit: str = "kg"
    seguro_percent: float = 2.0
    currency_flete: str = "USD"
    exchange_rate_flete: float = 7000.0
    proveedor: list[LineItemIn] = []
    flete: list[LineItemIn] = []
    importacion: list[LineItemIn] = []
    costo_nacional: list[LineItemIn] = []


class ProveedorSummaryOut(BaseModel):
    descripcion: str
    kosten: float
    steuern: float
    gesamtbetrag: float
    kosten_pro_unidad: float


class CalcResultOut(BaseModel):
    fob_currency: float
    fob_gs: float
    seguro_currency: float
    seguro_gs: float
    flete_total_gs: float
    cif_currency: float
    cif_gs: float
    total_importacion: float
    total_nacional: float
    gran_total: float
    gran_total_per_unit: float
    proveedor: list[LineItemOut]
    flete: list[LineItemOut]
    importacion: list[LineItemOut]
    costo_nacional: list[LineItemOut]
    proveedor_summary: list[ProveedorSummaryOut]


class CalculationBrief(BaseModel):
    id: int
    session_name: str
    created_at: str
    updated_at: str
    language: str
    status: str


class CalculationFull(BaseModel):
    id: int
    session_name: str
    language: str
    status: str
    created_at: str
    updated_at: str
    inputs: CalcInputsIn
    result: Optional[CalcResultOut] = None
