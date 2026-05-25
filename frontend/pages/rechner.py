"""
Rechner Page — Vollständige Import-Kalkulation mit allen Paraguay-Tabellen.
Layout folgt exakt Pascals Spezifikation.
"""
import streamlit as st
import requests
import json
from copy import deepcopy


def show(api_base: str, lang: str):
    # ── T: Simple translation helper ────────────────────────────────────────
    TR = {
        "de": {
            "currency_fob": "Währung (FOB)", "exchange_fob": "Wechselkurs (Währung/PYG)",
            "purchase_unit": "Einkaufsmaßeinheit (m², kg, t, ...)",
            "proveedor": "📦 Proveedor (Lieferant)",
            "descripcion": "Beschreibung", "betrag": "Betrag", "cantidad": "Cantidad",
            "peso_volumen": "Gewicht/Volumen", "fob_currency": "FOB (Währung)",
            "fob_gs": "FOB (Gs)", "seguro_pct": "Seguro % auf FOB",
            "flete_internacional": "🚢 Flete Internacional",
            "cif_usd": "CIF USD", "cif_gs": "CIF Gs",
            "importacion": "🏛️ Importación (Zollabgaben)",
            "costo_nacional": "🚛 Costo Nacional",
            "waehrung": "Flete-Währung", "wechselkurs": "Wechselkurs (Flete)",
            "compute": "🔄 Berechnen", "reset": "🗑️ Alle Felder zurücksetzen",
            "new_calc": "➕ Neue Berechnung", "load_calc": "📂 Berechnung laden",
            "ergebnis": "📊 ERGEBNIS — Kosten pro Unidad",
            "kosten": "Kosten", "steuern": "Steuern", "gesamt": "Gesamt",
            "kosten_pro_unidad": "Kosten / Unidad",
            "summe": "SUMME", "gran_total": "Gran Total",
        },
        "en": {
            "currency_fob": "Currency (FOB)", "exchange_fob": "Exchange Rate (Currency/PYG)",
            "purchase_unit": "Purchase Unit (m², kg, t, ...)",
            "proveedor": "📦 Proveedor (Supplier)",
            "descripcion": "Description", "betrag": "Amount", "cantidad": "Quantity",
            "peso_volumen": "Weight/Volume", "fob_currency": "FOB (Currency)",
            "fob_gs": "FOB (Gs)", "seguro_pct": "Insurance % on FOB",
            "flete_internacional": "🚢 International Freight",
            "cif_usd": "CIF USD", "cif_gs": "CIF Gs",
            "importacion": "🏛️ Import Duties",
            "costo_nacional": "🚛 National Costs",
            "waehrung": "Freight Currency", "wechselkurs": "Exchange Rate (Freight)",
            "compute": "🔄 Calculate", "reset": "🗑️ Reset All",
            "new_calc": "➕ New Calculation", "load_calc": "📂 Load Calculation",
            "ergebnis": "📊 RESULT — Cost per Unit",
            "kosten": "Cost", "steuern": "Taxes", "gesamt": "Total",
            "kosten_pro_unidad": "Cost / Unit",
            "summe": "TOTAL", "gran_total": "Grand Total",
        },
        "es": {
            "currency_fob": "Moneda (FOB)", "exchange_fob": "Tipo de Cambio (Moneda/PYG)",
            "purchase_unit": "Unidad de Compra (m², kg, t, ...)",
            "proveedor": "📦 Proveedor",
            "descripcion": "Descripción", "betrag": "Importe", "cantidad": "Cantidad",
            "peso_volumen": "Peso/Volumen", "fob_currency": "FOB (Moneda)",
            "fob_gs": "FOB (Gs)", "seguro_pct": "Seguro % sobre FOB",
            "flete_internacional": "🚢 Flete Internacional",
            "cif_usd": "CIF USD", "cif_gs": "CIF Gs",
            "importacion": "🏛️ Importación (Aranceles)",
            "costo_nacional": "🚛 Costo Nacional",
            "waehrung": "Moneda Flete", "wechselkurs": "Tipo de Cambio (Flete)",
            "compute": "🔄 Calcular", "reset": "🗑️ Reiniciar Todo",
            "new_calc": "➕ Nuevo Cálculo", "load_calc": "📂 Cargar Cálculo",
            "ergebnis": "📊 RESULTADO — Costo por Unidad",
            "kosten": "Costo", "steuern": "Impuestos", "gesamt": "Total",
            "kosten_pro_unidad": "Costo / Unidad",
            "summe": "TOTAL", "gran_total": "Gran Total",
        },
    }
    t = lambda k: TR.get(lang, TR["de"]).get(k, k)

    # ── Session State Init ──────────────────────────────────────────────────
    defaults = {
        "calc_id": None, "calc_name": "",
        "currency_fob": "USD", "exchange_rate_fob": 7500.0, "purchase_unit": "kg",
        "currency_flete": "USD", "exchange_rate_flete": 7500.0, "seguro_pct": 2.0,
        "result": None, "proveedor_items": [], "flete_items": [],
        "importacion_items": [], "nacional_items": [],
        "list_refresh": 0,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

    # ── Top Bar: Load / New Calculation ─────────────────────────────────────
    col_top1, col_top2 = st.columns([3, 1])
    with col_top1:
        try:
            resp = requests.get(f"{api_base}/api/calculations?status=draft&limit=20", timeout=5)
            calcs = resp.json() if resp.ok else []
        except Exception:
            calcs = []

        calc_options = ["— Neue Berechnung —"] + [
            f"#{c['id']}: {c['session_name'] or 'Unbenannt'} ({c['updated_at'][:16]})"
            for c in calcs
        ]
        selected = st.selectbox(t("load_calc"), calc_options, key="calc_loader",
                                on_change=_load_calculation, args=(api_base, calcs, calc_options))
    with col_top2:
        if st.button(t("new_calc"), use_container_width=True):
            _create_calculation(api_base, lang)

    if st.session_state.calc_id:
        st.caption(f"Berechnung #{st.session_state.calc_id} — {st.session_state.calc_name or 'Unbenannt'}")

    # ═══════════════════════════════════════════════════════════════════════
    # OBERER BEREICH: EINGABEN
    # ═══════════════════════════════════════════════════════════════════════

    # ── Eingabefelder: Währung + Wechselkurs (FOB) ────────────────────────
    col1, col2, col3 = st.columns(3)
    with col1:
        currency_fob = st.text_input(t("currency_fob"), value=st.session_state.currency_fob, key="inp_currency_fob")
    with col2:
        exchange_rate_fob = st.number_input(t("exchange_fob"), value=st.session_state.exchange_rate_fob,
                                            min_value=1.0, step=100.0, key="inp_exchange_fob")
    with col3:
        purchase_unit = st.text_input(t("purchase_unit"), value=st.session_state.purchase_unit, key="inp_purchase_unit")

    # ── Tabelle PROVEEDOR ─────────────────────────────────────────────────
    st.subheader(t("proveedor"))
    _editable_table("proveedor", t, api_base, show_aufteilung=False, show_impuesto=False)

    # ── FOB Anzeigefelder ─────────────────────────────────────────────────
    if st.session_state.result:
        r = st.session_state.result
        col_f1, col_f2 = st.columns(2)
        with col_f1:
            st.markdown(f'<div class="value-box fob">FOB ({st.session_state.currency_fob})<br><b>{_fmt(r["fob_currency"])}</b></div>', unsafe_allow_html=True)
        with col_f2:
            st.markdown(f'<div class="value-box fob">FOB (Gs)<br><b>{_fmt(r["fob_gs"])}</b></div>', unsafe_allow_html=True)

    # ── Eingabefelder: Flete-Währung + Wechselkurs ────────────────────────
    col_fw1, col_fw2, col_fw3 = st.columns(3)
    with col_fw1:
        currency_flete = st.text_input(t("waehrung"), value=st.session_state.currency_flete, key="inp_currency_flete")
    with col_fw2:
        exchange_rate_flete = st.number_input(t("wechselkurs"), value=st.session_state.exchange_rate_flete,
                                              min_value=1.0, step=100.0, key="inp_exchange_flete")
    with col_fw3:
        seguro_pct = st.number_input(t("seguro_pct"), value=st.session_state.seguro_pct,
                                     min_value=0.0, max_value=100.0, step=0.5, key="inp_seguro_pct")

    # ── Tabelle FLETE INTERNACIONAL ──────────────────────────────────────
    st.subheader(t("flete_internacional"))
    _editable_table("flete", t, api_base, show_aufteilung=True, show_impuesto=False, show_peso=False)

    # ── CIF Anzeigefelder ─────────────────────────────────────────────────
    if st.session_state.result:
        col_c1, col_c2 = st.columns(2)
        with col_c1:
            st.markdown(f'<div class="value-box cif">CIF USD<br><b>{_fmt(r["cif_currency"])}</b></div>', unsafe_allow_html=True)
        with col_c2:
            st.markdown(f'<div class="value-box cif">CIF Gs<br><b>{_fmt(r["cif_gs"])}</b></div>', unsafe_allow_html=True)

    # ── Tabelle IMPORTACIÓN ──────────────────────────────────────────────
    st.subheader(t("importacion"))
    _editable_table("importacion", t, api_base, show_aufteilung=True, show_impuesto=True, show_cantidad=False, show_peso=False)

    # ── Tabelle COSTO NACIONAL ───────────────────────────────────────────
    st.subheader(t("costo_nacional"))
    _editable_table("nacional", t, api_base, show_aufteilung=True, show_impuesto=True, show_cantidad=False, show_peso=False)

    # ── Action Buttons ────────────────────────────────────────────────────
    col_act1, col_act2 = st.columns(2)
    with col_act1:
        if st.button(t("compute"), type="primary", use_container_width=True):
            _compute(api_base)
    with col_act2:
        if st.button(t("reset"), use_container_width=True):
            _reset()

    # ═══════════════════════════════════════════════════════════════════════
    # VISUELLE TRENNUNG — UNTERER BEREICH: ERGEBNIS
    # ═══════════════════════════════════════════════════════════════════════
    st.markdown('<hr class="section-divider">', unsafe_allow_html=True)

    if st.session_state.result:
        st.subheader(t("ergebnis"))
        r = st.session_state.result

        # Proveedor Ergebnis-Tabelle
        summary = r.get("proveedor_summary", [])
        if summary:
            rows_data = []
            total_kosten = 0.0
            total_steuern = 0.0
            total_gesamt = 0.0
            for s in summary:
                rows_data.append({
                    t("descripcion"): s["descripcion"],
                    t("kosten"): f"{s['kosten']:,.0f} Gs",
                    t("steuern"): f"{s['steuern']:,.0f} Gs",
                    t("gesamt"): f"{s['gesamtbetrag']:,.0f} Gs",
                    t("kosten_pro_unidad"): f"{s['kosten_pro_unidad']:,.0f} Gs",
                })
                total_kosten += s["kosten"]
                total_steuern += s["steuern"]
                total_gesamt += s["gesamtbetrag"]

            # Summenzeile
            if len(summary) > 1:
                rows_data.append({
                    t("descripcion"): f"**{t('summe')}**",
                    t("kosten"): f"**{total_kosten:,.0f} Gs**",
                    t("steuern"): f"**{total_steuern:,.0f} Gs**",
                    t("gesamt"): f"**{total_gesamt:,.0f} Gs**",
                    t("kosten_pro_unidad"): "",
                })

            st.dataframe(rows_data, use_container_width=True, hide_index=True)

        # Gran Total Box
        col_gt1, col_gt2, col_gt3 = st.columns(3)
        with col_gt1:
            st.markdown(f'<div class="value-box total">{t("gran_total")}<br><b>{_fmt(r["gran_total"])} Gs</b></div>', unsafe_allow_html=True)
        with col_gt2:
            st.markdown(f'<div class="value-box total">{t("kosten_pro_unidad")}<br><b>{_fmt(r["gran_total_per_unit"])} Gs</b></div>', unsafe_allow_html=True)
        with col_gt3:
            st.markdown(f'<div class="value-box">CIF + Importación<br><b>{_fmt(r["gran_total"])} Gs</b></div>', unsafe_allow_html=True)

        # Detail-Aufschlüsselung in Expander
        with st.expander("📋 Detail-Aufschlüsselung"):
            for section, title, items in [
                ("importacion", t("importacion"), r.get("importacion", [])),
                ("nacional", t("costo_nacional"), r.get("costo_nacional", [])),
            ]:
                st.markdown(f"**{title}**")
                detail_rows = []
                for item in items:
                    detail_rows.append({
                        "Beschreibung": item["descripcion"],
                        "Betrag (Gs)": f"{item['costo_gs']:,.0f}",
                        "IVA (Gs)": f"{item['iva_gs']:,.0f}",
                        "Netto (Gs)": f"{item['betrag_sin_iva']:,.0f}",
                    })
                st.dataframe(detail_rows, use_container_width=True, hide_index=True)


# ── Helper: Editable Table (data_editor-based) ──────────────────────────────
def _editable_table(section: str, t, api_base: str, show_aufteilung=True, show_impuesto=True,
                    show_cantidad=True, show_peso=True):
    """Render an editable data_editor for a section (proveedor, flete, importacion, nacional)."""
    key = f"{section}_items"

    # Ensure it's a list
    if not isinstance(st.session_state[key], list):
        st.session_state[key] = []

    # Prepare DataFrame-compatible dict
    items = st.session_state[key]
    if not items:
        # Empty placeholder row
        row = {"descripcion": "", "betrag": 0.0, "aufteilung": "wert", "impuesto": "Exento",
               "cantidad": 1.0, "peso_volumen": 0.0}
        items = [row]
        st.session_state[key] = items

    # Build column config
    column_config = {
        "descripcion": st.column_config.TextColumn(t("descripcion"), width="medium"),
        "betrag": st.column_config.NumberColumn(t("betrag"), format="%.2f"),
    }
    if show_cantidad:
        column_config["cantidad"] = st.column_config.NumberColumn(t("cantidad"), format="%.2f")
    if show_peso:
        column_config["peso_volumen"] = st.column_config.NumberColumn(t("peso_volumen"), format="%.2f")
    if show_aufteilung:
        column_config["aufteilung"] = st.column_config.SelectboxColumn(
            "Aufteilung", options=["wert", "masseinheit", "cantidad"], width="small")
    if show_impuesto:
        column_config["impuesto"] = st.column_config.SelectboxColumn(
            "Impuesto", options=["Exento", "IVA CF", "Anticipo IRE", "10%"], width="small")

    # Hide columns that shouldn't be shown
    hidden = []
    if not show_aufteilung:
        hidden.append("aufteilung")
    if not show_impuesto:
        hidden.append("impuesto")
    if not show_cantidad:
        hidden.append("cantidad")
    if not show_peso:
        hidden.append("peso_volumen")

    edited = st.data_editor(
        items,
        column_config=column_config,
        num_rows="dynamic",
        use_container_width=True,
        hide_index=True,
        key=f"editor_{section}",
        column_order=[c for c in ["descripcion", "betrag", "aufteilung", "impuesto", "cantidad", "peso_volumen"]
                       if c in column_config and c not in hidden],
    )

    # Persist changes
    if edited != items:
        st.session_state[key] = edited
        # Auto-save to backend
        if st.session_state.calc_id:
            _save_to_backend(api_base)


def _save_to_backend(api_base: str):
    """Save current state to backend."""
    try:
        payload = {
            "currency_fob": st.session_state.currency_fob,
            "exchange_rate_fob": st.session_state.exchange_rate_fob,
            "purchase_unit": st.session_state.purchase_unit,
            "seguro_percent": st.session_state.seguro_pct,
            "currency_flete": st.session_state.currency_flete,
            "exchange_rate_flete": st.session_state.exchange_rate_flete,
            "proveedor": st.session_state.proveedor_items,
            "flete": st.session_state.flete_items,
            "importacion": st.session_state.importacion_items,
            "costo_nacional": st.session_state.nacional_items,
        }
        requests.put(
            f"{api_base}/api/calculations/{st.session_state.calc_id}/inputs",
            json=payload, timeout=10,
        )
    except Exception:
        pass  # Silent fail on auto-save


def _compute(api_base: str):
    """Trigger backend calculation and update result."""
    if not st.session_state.calc_id:
        st.warning("Bitte erst eine Berechnung erstellen oder laden.")
        return

    # Sync inputs first
    _save_to_backend(api_base)

    try:
        resp = requests.post(
            f"{api_base}/api/calculations/{st.session_state.calc_id}/compute",
            timeout=30,
        )
        if resp.ok:
            data = resp.json()
            st.session_state.result = data.get("result")
            st.rerun()
        else:
            st.error(f"Berechnungsfehler: {resp.text}")
    except requests.ConnectionError:
        st.error("Backend nicht erreichbar. Läuft der API-Server auf Port 8000?")


def _load_calculation(api_base: str, calcs: list, options: list):
    """Callback when user selects a calculation from the dropdown."""
    idx = st.session_state.get("calc_loader", 0)
    if idx is None or idx == 0:
        return

    calc = calcs[idx - 1]  # offset by "Neue Berechnung"
    try:
        resp = requests.get(f"{api_base}/api/calculations/{calc['id']}", timeout=10)
        if resp.ok:
            data = resp.json()
            _apply_calculation(data)
    except Exception:
        pass


def _apply_calculation(data: dict):
    """Populate session state from API response."""
    st.session_state.calc_id = data["id"]
    st.session_state.calc_name = data.get("session_name", "")
    st.session_state.language = data.get("language", "de")

    inp = data.get("inputs", {})
    if inp:
        st.session_state.currency_fob = inp.get("currency_fob", "USD")
        st.session_state.exchange_rate_fob = inp.get("exchange_rate_fob", 7500.0)
        st.session_state.purchase_unit = inp.get("purchase_unit", "kg")
        st.session_state.seguro_pct = inp.get("seguro_percent", 2.0)
        st.session_state.currency_flete = inp.get("currency_flete", "USD")
        st.session_state.exchange_rate_flete = inp.get("exchange_rate_flete", 7500.0)
        st.session_state.proveedor_items = inp.get("proveedor", [])
        st.session_state.flete_items = inp.get("flete", [])
        st.session_state.importacion_items = inp.get("importacion", [])
        st.session_state.nacional_items = inp.get("costo_nacional", [])

    st.session_state.result = data.get("result")
    st.rerun()


def _create_calculation(api_base: str, lang: str):
    """Create a new calculation on the backend."""
    try:
        resp = requests.post(
            f"{api_base}/api/calculations",
            params={"session_name": "", "language": lang},
            timeout=10,
        )
        if resp.ok:
            data = resp.json()
            _apply_calculation(data)
    except Exception:
        st.error("Backend nicht erreichbar.")


def _reset():
    """Reset all input fields."""
    for k in ("proveedor_items", "flete_items", "importacion_items", "nacional_items", "result"):
        st.session_state[k] = [] if k.endswith("_items") else None
    st.rerun()


def _fmt(val) -> str:
    """Format number with thousand separators."""
    try:
        return f"{float(val):,.0f}"
    except (ValueError, TypeError):
        return "0"
