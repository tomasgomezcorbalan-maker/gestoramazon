import streamlit as st
import pandas as pd
import pdfplumber
import re
from datetime import date

# --- CONFIGURACIÓN ---
st.set_page_config(page_title="Gestor FBA Pro", page_icon="📦", layout="wide")
st.markdown("""
<style>
    .metric-container {
        background-color: #f0f2f6;
        border-radius: 10px;
        padding: 15px;
        border-left: 5px solid #ff9900;
    }
    .stButton>button { border-radius: 5px; font-weight: bold; width: 100%; }
</style>
""", unsafe_allow_html=True)

st.title("📦 Gestor FBA: Ventas vs Facturas")
st.markdown("---")

# --- FUNCIONES DE AYUDA (Solo para Compras/PDF) ---
def limpiar_moneda_pdf(valor_str):
    """Limpia el texto de una celda de PDF para el escáner"""
    if not isinstance(valor_str, str): return 0.0
    limpio = re.sub(r'[^\d.,-]', '', valor_str).strip()
    if not limpio: return 0.0
    try:
        limpio = limpio.replace(',', '.')
        if limpio.count('.') > 1:
            partes = limpio.split('.')
            limpio = "".join(partes[:-1]) + "." + partes[-1]
        return float(limpio)
    except:
        return 0.0

def extraer_datos_pdf(file):
    """Extrae datos buscando la tabla del PDF (Lógica de compras que funciona bien)"""
    fecha_encontrada = str(date.today())
    base, iva, total = 0.0, 0.0, 0.0
    
    with pdfplumber.open(file) as pdf:
        page = pdf.pages[0]
        text = page.extract_text() or ""
        match_fecha = re.search(r'\d{2}[/-]\d{2}[/-]\d{4}|\d{4}[/-]\d{2}[/-]\d{2}', text)
        if match_fecha: fecha_encontrada = match_fecha.group(0)
            
        tables = page.extract_tables()
        for table in tables:
            if not table or len(table) < 2: continue
            for row in table:
                if not row or not row[0]: continue
                if str(row[0]).strip().lower() == "total":
                    try:
                        if len(row) > 4:
                            base = limpiar_moneda_pdf(row[1])
                            iva = limpiar_moneda_pdf(row[3])
                            total = limpiar_moneda_pdf(row[4])
                        elif len(row) > 1:
                            total = limpiar_moneda_pdf(row[-1])
                            base = total / 1.21
                            iva = total - base
                    except: pass
                    break
            if total != 0: break

    return {"Nombre Archivo": file.name, "Fecha": fecha_encontrada, "Base Imponible": base, "IVA": iva, "Total": total}

# --- MEMORIA ---
if 'gastos_df' not in st.session_state:
    st.session_state['gastos_df'] = pd.DataFrame(columns=["Concepto", "Fecha", "Base Imponible", "IVA", "Total"])

col_ventas, col_compras = st.columns(2)

# ==========================================
# 1. SECCIÓN VENTAS (TU CÓDIGO RESTAURADO)
# ==========================================
with col_ventas:
    st.header("📈 1. Ventas (Ingresos)")
    st.info("Sube el archivo 'Monthly Transaction Report' de Amazon")
    
    uploaded_file = st.file_uploader("Arrastra tu reporte (.csv o .xlsx)", type=["csv", "xlsx", "xls"])
    
    total_ventas_bruto = 0.0
    base_imponible_ventas = 0.0
    iva_repercutido = 0.0
    
    if uploaded_file:
        try:
            # Lógica inteligente para leer CSV o Excel
            if uploaded_file.name.endswith('.csv'):
                try:
                    df_ventas = pd.read_csv(uploaded_file, sep=',', low_memory=False)
                except:
                    # Si falla, probar con punto y coma (común en Europa)
                    uploaded_file.seek(0)
                    df_ventas = pd.read_csv(uploaded_file, sep=';', low_memory=False)
            else:
                df_ventas = pd.read_excel(uploaded_file)
            
            # Buscar columna (ignorando mayúsculas)
            col_target = "TOTAL_ACTIVITY_VALUE_AMT_VAT_INCL"
            cols_map = {c.upper(): c for c in df_ventas.columns}
            
            if col_target in cols_map:
                real_col = cols_map[col_target]
                
                # --- TU CÓDIGO ORIGINAL DE LIMPIEZA ---
                # Limpieza de datos (quitar símbolos de moneda, convertir comas a puntos)
                df_ventas[real_col] = df_ventas[real_col].astype(str).str.replace('€', '').str.replace(',', '.')
                df_ventas[real_col] = pd.to_numeric(df_ventas[real_col], errors='coerce').fillna(0)
                
                total_ventas_bruto = df_ventas[real_col].sum()
                
                # CÁLCULOS
                base_imponible_ventas = total_ventas_bruto / 1.21
                iva_repercutido = total_ventas_bruto - base_imponible_ventas
                
                st.success(f"✅ Archivo procesado: {len(df_ventas)} ventas encontradas.")
            else:
                st.error(f"⚠️ No encuentro la columna '{col_target}'. Verifica el archivo.")
                
        except Exception as e:
            st.error(f"Error leyendo el archivo: {e}")

    st.markdown("##### 📊 Resumen Ventas")
    # He añadido una tercera columna para mostrar el TOTAL también, como pediste antes
    c1, c2, c3 = st.columns(3)
    c1.metric("Total Ventas", f"{total_ventas_bruto:,.2f} €")
    c2.metric("Base Imponible", f"{base_imponible_ventas:,.2f} €")
    c3.metric("IVA Repercutido (+)", f"{iva_repercutido:,.2f} €")


# ==========================================
# 2. SECCIÓN COMPRAS (ESCÁNER INTELIGENTE)
# ==========================================
with col_compras:
    st.header("📉 2. Compras (Facturas)")
    
    files = st.file_uploader("Sube tus facturas (PDF)", type=["pdf"], accept_multiple_files=True)
    
    if files:
        if st.button(f"🔍 Escanear {len(files)} facturas"):
            lista_datos = []
            barra = st.progress(0)
            for i, f in enumerate(files):
                lista_datos.append(extraer_datos_pdf(f))
                barra.progress((i + 1) / len(files))
            
            st.session_state['temp_facturas'] = pd.DataFrame(lista_datos)
            st.success("Escaneo finalizado. Revisa abajo.")

    # Zona de Revisión
    if 'temp_facturas' in st.session_state and not st.session_state['temp_facturas'].empty:
        st.write("**Revisión de Facturas Escaneadas:**")
        df_editado = st.data_editor(st.session_state['temp_facturas'], num_rows="dynamic", use_container_width=True)
        
        col_b1, col_b2 = st.columns(2)
        if col_b1.button("✅ Confirmar y Añadir"):
            df_final = df_editado.rename(columns={"Nombre Archivo": "Concepto"})
            st.session_state['gastos_df'] = pd.concat([st.session_state['gastos_df'], df_final], ignore_index=True)
            del st.session_state['temp_facturas']
            st.rerun()
        if col_b2.button("🗑️ Descartar"):
            del st.session_state['temp_facturas']
            st.rerun()

    # Tabla Histórica
    st.markdown("---")
    st.subheader("Libro de Gastos")
    
    if not st.session_state['gastos_df'].empty:
        edited_gastos = st.data_editor(st.session_state['gastos_df'], num_rows="dynamic", use_container_width=True)
        st.session_state['gastos_df'] = edited_gastos
        iva_soportado = edited_gastos["IVA"].sum()
    else:
        iva_soportado = 0.0
        st.info("No hay gastos registrados todavía.")

    st.metric("Total IVA Soportado (-)", f"{iva_soportado:,.2f} €")

# ==========================================
# 3. RESULTADO LIQUIDACIÓN
# ==========================================
st.markdown("---")
st.header("💰 Liquidación Final")

col_fin1, col_fin2, col_fin3 = st.columns([1, 1, 2])

# Cálculo final
resultado_iva = iva_repercutido - iva_soportado

col_fin1.metric("Total IVA Ventas", f"{iva_repercutido:,.2f} €")
col_fin2.metric("Total IVA Gastos", f"{iva_soportado:,.2f} €")

if resultado_iva > 0:
    col_fin3.metric("A PAGAR (Hacienda)", f"{resultado_iva:,.2f} €", delta=-resultado_iva, delta_color="inverse")
elif resultado_iva < 0:
    col_fin3.metric("A DEVOLVER (A tu favor)", f"{abs(resultado_iva):,.2f} €", delta=abs(resultado_iva), delta_color="normal")
else:
    col_fin3.metric("Resultado Neutro", "0.00 €")