"""
Paraguay Import Cost Calculator — Core Engine.
Pure business logic, no framework dependencies.
Implements IAS 2, Ley 6380/19: IVA and IRE are excluded from acquisition cost.
"""
from dataclasses import dataclass, field
from typing import Optional


# ── Paraguay Tax Rates (from settings table, with defaults) ──────────────────

IVA_RATE = 0.10           # 10% IVA
DAI_DEFAULT = 0.14        # 14% Derecho Aduanero (outside Mercosur)
INDI_RATE = 0.005         # 0.5% Impuesto Nacional de Importación
ISC_RATE = 0.01           # 1% Impuesto Selectivo al Consumo
IRE_PERCEPCION = 0.004    # 0.4% Percepción IRE (Standard)


@dataclass
class LineItem:
    """A single line in any cost table (Proveedor, Flete, Importación, Nacional)."""
    descripcion: str = ""
    betrag: float = 0.0           # Bruttobetrag in der angegebenen Währung
    aufteilung: str = "wert"      # wert | maseinheit | cantidad
    impuesto: str = "Exento"      # Exento | IVA CF | Anticipo IRE | 10%
    cantidad: float = 1.0
    peso_volumen: float = 0.0     # kg oder m3

    # Computed by engine
    betrag_sin_iva: float = 0.0
    costo_gs: float = 0.0
    iva_gs: float = 0.0


@dataclass
class CalcInputs:
    """All top-level inputs for a calculation."""
    currency_fob: str = "USD"
    exchange_rate_fob: float = 7000.0
    purchase_unit: str = "kg"
    seguro_percent: float = 2.0
    currency_flete: str = "USD"
    exchange_rate_flete: float = 7000.0

    proveedor: list[LineItem] = field(default_factory=list)
    flete: list[LineItem] = field(default_factory=list)
    importacion: list[LineItem] = field(default_factory=list)
    costo_nacional: list[LineItem] = field(default_factory=list)


@dataclass
class CalcResult:
    """Complete calculation result."""
    # FOB
    fob_currency: float = 0.0
    fob_gs: float = 0.0

    # Seguro
    seguro_currency: float = 0.0
    seguro_gs: float = 0.0

    # CIF
    flete_total_gs: float = 0.0
    cif_currency: float = 0.0
    cif_gs: float = 0.0

    # Subtotals
    total_importacion: float = 0.0
    total_nacional: float = 0.0
    gran_total: float = 0.0
    gran_total_per_unit: float = 0.0

    # Detailed line items (with computed values filled in)
    proveedor: list[LineItem] = field(default_factory=list)
    flete: list[LineItem] = field(default_factory=list)
    importacion: list[LineItem] = field(default_factory=list)
    costo_nacional: list[LineItem] = field(default_factory=list)

    # Summary for frontend Ergebnis-Tabelle
    proveedor_summary: list[dict] = field(default_factory=list)


def calculate(inputs: CalcInputs) -> CalcResult:
    """
    Main calculation engine.
    1. Compute proveedor FOB total
    2. Compute seguro
    3. Compute flete internacional → CIF
    4. Compute importación duties
    5. Compute costo nacional
    6. Gran total and per-unit cost
    """

    # ── 1. Proveedor: FOB ──────────────────────────────────────────────────
    proveedor_out = []
    fob_currency = 0.0
    total_cantidad = 0.0
    total_peso_volumen = 0.0
    total_proveedor_iva = 0.0
    total_proveedor_sin_iva = 0.0

    for item in inputs.proveedor:
        out = _copy_item(item)

        # Determine IVA treatment
        iva_factor = _get_iva_factor(item.impuesto)

        # Betrag in Fremdwährung → PYG
        betrag_pyg = item.betrag * inputs.exchange_rate_fob

        # Split into IVA and net
        if iva_factor > 0:
            out.betrag_sin_iva = round(betrag_pyg / (1 + iva_factor), 2)
            out.iva_gs = round(betrag_pyg - out.betrag_sin_iva, 2)
            out.costo_gs = betrag_pyg
        else:
            out.betrag_sin_iva = betrag_pyg
            out.iva_gs = 0.0
            out.costo_gs = betrag_pyg

        fob_currency += item.betrag
        total_cantidad += item.cantidad
        total_peso_volumen += item.peso_volumen
        total_proveedor_iva += out.iva_gs
        total_proveedor_sin_iva += out.betrag_sin_iva

        proveedor_out.append(out)

    fob_gs = round(fob_currency * inputs.exchange_rate_fob, 2)

    # ── 2. Seguro ───────────────────────────────────────────────────────────
    seguro_currency = round(fob_currency * inputs.seguro_percent / 100, 2)
    seguro_gs = round(seguro_currency * inputs.exchange_rate_fob, 2)

    # ── 3. Flete Internacional → CIF ───────────────────────────────────────┐
    flete_out = []
    flete_total_gs = 0.0

    for item in inputs.flete:
        out = _copy_item(item)
        iva_factor = _get_iva_factor(item.impuesto)

        if item.descripcion.lower().startswith("seguro"):
            # Seguro-Zeile: overwrite with calculated seguro
            betrag_pyg = seguro_gs
            out.betrag = seguro_currency
        elif item.aufteilung == "masseinheit":
            betrag_pyg = item.betrag * inputs.exchange_rate_flete * total_peso_volumen
        elif item.aufteilung == "cantidad":
            betrag_pyg = item.betrag * inputs.exchange_rate_flete * total_cantidad
        else:
            betrag_pyg = item.betrag * inputs.exchange_rate_flete

        if iva_factor > 0:
            out.betrag_sin_iva = round(betrag_pyg / (1 + iva_factor), 2)
            out.iva_gs = round(betrag_pyg - out.betrag_sin_iva, 2)
            out.costo_gs = betrag_pyg
        else:
            out.betrag_sin_iva = betrag_pyg
            out.iva_gs = 0.0
            out.costo_gs = betrag_pyg

        flete_total_gs += out.costo_gs
        flete_out.append(out)

    cif_currency = round(fob_currency + seguro_currency
                         + (flete_total_gs / inputs.exchange_rate_flete if inputs.exchange_rate_flete else 0), 2)
    cif_gs = round(fob_gs + seguro_gs + flete_total_gs, 2)

    # ── 4. Importación ─────────────────────────────────────────────────────┤
    importacion_out = []
    total_importacion = 0.0

    for item in inputs.importacion:
        out = _copy_item(item)
        iva_factor = _get_iva_factor(item.impuesto)

        # Compute base amount based on aufteilung
        if item.aufteilung == "masseinheit":
            base = item.betrag * total_peso_volumen
        elif item.aufteilung == "cantidad":
            base = item.betrag * total_cantidad
        else:
            # Use betrag directly (some are percentages of CIF/FOB)
            base = item.betrag

        # For percentage-based duties, compute from CIF
        if "derecho aduanero" in item.descripcion.lower():
            base = cif_gs * (item.betrag / 100)
        elif "indi" in item.descripcion.lower():
            base = cif_gs * (INDI_RATE)
        elif "percepci" in item.descripcion.lower() and "ire" in item.descripcion.lower():
            base = cif_gs * IRE_PERCEPCION
        elif "iva" == item.descripcion.strip().lower() or item.descripcion.lower().startswith("iva"):
            base = cif_gs * IVA_RATE
        elif "isc" in item.descripcion.lower() or "consumo" in item.descripcion.lower():
            base = cif_gs * ISC_RATE

        if iva_factor > 0:
            out.betrag_sin_iva = round(base / (1 + iva_factor), 2)
            out.iva_gs = round(base - out.betrag_sin_iva, 2)
            out.costo_gs = base
        else:
            out.betrag_sin_iva = base
            out.iva_gs = 0.0
            out.costo_gs = base

        total_importacion += out.costo_gs
        importacion_out.append(out)

    # ── 5. Costo Nacional ──────────────────────────────────────────────────┤
    nacional_out = []
    total_nacional = 0.0

    for item in inputs.costo_nacional:
        out = _copy_item(item)
        iva_factor = _get_iva_factor(item.impuesto)

        if item.aufteilung == "masseinheit":
            base = item.betrag * total_peso_volumen
        elif item.aufteilung == "cantidad":
            base = item.betrag * total_cantidad
        else:
            base = item.betrag

        if iva_factor > 0:
            out.betrag_sin_iva = round(base / (1 + iva_factor), 2)
            out.iva_gs = round(base - out.betrag_sin_iva, 2)
            out.costo_gs = base
        else:
            out.betrag_sin_iva = base
            out.iva_gs = 0.0
            out.costo_gs = base

        total_nacional += out.costo_gs
        nacional_out.append(out)

    # ── 6. Gran Total & Per Unit ───────────────────────────────────────────
    gran_total = round(cif_gs + total_importacion + total_nacional, 2)
    gran_total_per_unit = round(gran_total / total_cantidad, 2) if total_cantidad > 0 else 0.0

    # ── 7. Proveedor Summary (Ergebnis-Tabelle) ────────────────────────────
    proveedor_summary = []
    for item in proveedor_out:
        costo_neto = item.betrag_sin_iva  # ohne Steuern
        steuern = item.iva_gs
        gesamt = item.costo_gs
        per_unit = round(costo_neto / item.cantidad, 2) if item.cantidad > 0 else 0.0
        proveedor_summary.append({
            "descripcion": item.descripcion,
            "kosten": costo_neto,
            "steuern": steuern,
            "gesamtbetrag": gesamt,
            "kosten_pro_unidad": per_unit,
        })

    return CalcResult(
        fob_currency=fob_currency,
        fob_gs=fob_gs,
        seguro_currency=seguro_currency,
        seguro_gs=seguro_gs,
        flete_total_gs=flete_total_gs,
        cif_currency=cif_currency,
        cif_gs=cif_gs,
        total_importacion=total_importacion,
        total_nacional=total_nacional,
        gran_total=gran_total,
        gran_total_per_unit=gran_total_per_unit,
        proveedor=proveedor_out,
        flete=flete_out,
        importacion=importacion_out,
        costo_nacional=nacional_out,
        proveedor_summary=proveedor_summary,
    )


def _copy_item(src: LineItem) -> LineItem:
    """Shallow-copy a LineItem (enough for primitive fields)."""
    return LineItem(
        descripcion=src.descripcion,
        betrag=src.betrag,
        aufteilung=src.aufteilung,
        impuesto=src.impuesto,
        cantidad=src.cantidad,
        peso_volumen=src.peso_volumen,
    )


def _get_iva_factor(impuesto: str) -> float:
    """Return IVA factor for a given impuesto classification."""
    imp = impuesto.strip().upper()
    if imp in ("IVA CF", "IVA", "10%"):
        return IVA_RATE
    if imp == "ANTICIPO IRE":
        return 0.0  # IRE is not IVA
    return 0.0  # Exento or unknown → no IVA
