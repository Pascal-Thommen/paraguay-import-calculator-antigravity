"""
Verlauf Page — Browse, search, and restore past calculations.
"""
import streamlit as st
import requests


def show(api_base: str, lang: str):
    st.header("📋 Verlauf / Historial")

    TR = {
        "de": {"search": "Suchen...", "restore": "↩️ Laden", "delete": "🗑️ Löschen",
               "no_results": "Keine Berechnungen gefunden.", "confirm_delete": "Wirklich löschen?"},
        "en": {"search": "Search...", "restore": "↩️ Load", "delete": "🗑️ Delete",
               "no_results": "No calculations found.", "confirm_delete": "Really delete?"},
        "es": {"search": "Buscar...", "restore": "↩️ Cargar", "delete": "🗑️ Eliminar",
               "no_results": "No se encontraron cálculos.", "confirm_delete": "¿Eliminar realmente?"},
    }
    t = lambda k: TR.get(lang, TR["de"]).get(k, k)

    # Status filter
    status_filter = st.radio("Status", ["draft", "archived", "all"], horizontal=True,
                             format_func=lambda x: {"draft": "📝 Draft", "archived": "📦 Archiviert", "all": "🗂 Alle"}[x])

    status_param = None if status_filter == "all" else status_filter

    try:
        resp = requests.get(f"{api_base}/api/calculations", params={"limit": 100}, timeout=10)
        calcs = resp.json() if resp.ok else []
    except Exception:
        calcs = []

    # Filter by status
    if status_param:
        calcs = [c for c in calcs if c.get("status") == status_param]

    # Search
    query = st.text_input(t("search"), key="verlauf_search").lower()
    if query:
        calcs = [c for c in calcs if query in (c.get("session_name", "") + str(c["id"])).lower()]

    if not calcs:
        st.info(t("no_results"))
        return

    st.caption(f"{len(calcs)} Berechnungen gefunden")

    for calc in calcs:
        with st.container(border=True):
            col1, col2, col3, col4 = st.columns([3, 1, 1, 1])
            with col1:
                name = calc.get("session_name") or f"Berechnung #{calc['id']}"
                st.markdown(f"**{name}**")
                st.caption(f"#{calc['id']} · {calc['updated_at'][:16]} · {calc.get('language', 'de')}")
            with col2:
                st.caption(calc.get("status", "draft"))
            with col3:
                if st.button(t("restore"), key=f"restore_{calc['id']}"):
                    _restore(api_base, calc["id"])
            with col4:
                if st.button(t("delete"), key=f"delete_{calc['id']}"):
                    # Confirm dialog via session state
                    if f"confirm_{calc['id']}" not in st.session_state:
                        st.session_state[f"confirm_{calc['id']}"] = False
                    st.session_state[f"confirm_{calc['id']}"] = not st.session_state.get(f"confirm_{calc['id']}")

                if st.session_state.get(f"confirm_{calc['id']}"):
                    st.warning(t("confirm_delete"))
                    if st.button("✅ Ja", key=f"yes_{calc['id']}"):
                        requests.delete(f"{api_base}/api/calculations/{calc['id']}", timeout=5)
                        st.session_state[f"confirm_{calc['id']}"] = False
                        st.rerun()


def _restore(api_base: str, calc_id: int):
    """Load a saved calculation into the rechner session."""
    try:
        resp = requests.get(f"{api_base}/api/calculations/{calc_id}", timeout=10)
        if resp.ok:
            data = resp.json()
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
            st.success(f"Berechnung #{calc_id} geladen. Wechsle zu 'Rechner'...")
            # Navigate to Rechner
            st.session_state.nav = "🧮 Rechner"
            st.rerun()
    except Exception as e:
        st.error(f"Fehler beim Laden: {e}")
