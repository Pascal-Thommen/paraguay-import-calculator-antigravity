"""
Admin Page — Settings, Steuersätze, Datenbank-Statistiken.
"""
import streamlit as st
import requests


def show(api_base: str, lang: str):
    st.header("⚙️ Administración")

    # ── Settings ────────────────────────────────────────────────────────────
    st.subheader("Steuersätze & Standardwerte")

    try:
        resp = requests.get(f"{api_base}/api/settings", timeout=5)
        settings = resp.json() if resp.ok else {}
    except Exception:
        settings = {}

    if not settings:
        st.info("Keine Settings geladen. Backend nicht erreichbar?")
        return

    col_a, col_b = st.columns(2)

    with col_a:
        st.markdown("**Import-Steuern**")
        for key, label, help_text in [
            ("dai_rate_default", "Derecho Aduanero (%)", "Zollsatz, 14% ausserhalb Mercosur"),
            ("indi_rate", "INDI (%)", "Impuesto Nacional de Importación"),
            ("iva_rate", "IVA (%)", "Standard 10%"),
            ("isc_rate", "ISC (%)", "Impuesto Selectivo al Consumo"),
            ("ire_percepcion_rate", "Percepción IRE (%)", "0.4% Standard"),
            ("servicio_valoracion_rate", "Servicio Valoración (%)", "0.15%"),
        ]:
            val = float(settings.get(key, 0))
            new_val = st.number_input(label, value=val, step=0.5, format="%.2f", key=f"set_{key}", help=help_text)
            if new_val != val:
                requests.put(f"{api_base}/api/settings/{key}", params={"value": str(new_val)})
                st.rerun()

    with col_b:
        st.markdown("**Fixe Kosten (PYG)**")
        for key, label in [
            ("honorarios_despachante_fijo", "Honorarios Despachante"),
            ("canon_sofia_fijo", "Canon Informático Sofía"),
            ("visacion_consular_fijo", "Visación Consular"),
            ("fotocopias_fijo", "Fotocopias"),
            ("gastos_estiba_m3", "Estiba/Desestiba (pro m³)"),
            ("flete_internacional_kg", "Flete Internac. (pro kg)"),
            ("flete_nacional_kg", "Flete Nacional (pro kg)"),
            ("seguro_default_pct", "Seguro Default (%)"),
            ("tasa_portuaria_rate", "Tasa Portuaria (% CIF)"),
        ]:
            val = float(settings.get(key, 0))
            new_val = st.number_input(label, value=val, step=100.0, format="%.0f", key=f"set_{key}")
            if new_val != val:
                requests.put(f"{api_base}/api/settings/{key}", params={"value": str(new_val)})
                st.rerun()

    # ── DB Stats ────────────────────────────────────────────────────────────
    st.divider()
    st.subheader("📊 Datenbank-Statistiken")

    try:
        resp = requests.get(f"{api_base}/api/calculations?limit=1000", timeout=5)
        calcs = resp.json() if resp.ok else []
    except Exception:
        calcs = []

    col_s1, col_s2, col_s3 = st.columns(3)
    with col_s1:
        st.metric("Berechnungen (total)", len(calcs))
    with col_s2:
        st.metric("Drafts", sum(1 for c in calcs if c.get("status") == "draft"))
    with col_s3:
        st.metric("Archiviert", sum(1 for c in calcs if c.get("status") == "archived"))

    # ── Recent calculations ─────────────────────────────────────────────────
    if calcs:
        st.markdown("**Letzte 10 Berechnungen:**")
        for c in calcs[:10]:
            cols = st.columns([3, 1, 1])
            with cols[0]:
                st.write(f"#{c['id']} — {c['session_name'] or 'Unbenannt'} ({c['updated_at'][:16]})")
            with cols[1]:
                st.caption(c.get("language", "de"))
            with cols[2]:
                status = c.get("status", "draft")
                if st.button("Archivieren" if status == "draft" else "Reaktivieren",
                             key=f"status_{c['id']}", size="small"):
                    requests.put(
                        f"{api_base}/api/settings/calc_status_{c['id']}",
                        params={"value": "archived" if status == "draft" else "draft"},
                    )
                    st.rerun()

    st.divider()
    st.caption("API Base: " + api_base)
    st.caption("Backend Health: " + ("✅ Online" if _check_health(api_base) else "❌ Offline"))


def _check_health(api_base: str) -> bool:
    try:
        r = requests.get(f"{api_base}/api/health", timeout=3)
        return r.ok
    except Exception:
        return False
