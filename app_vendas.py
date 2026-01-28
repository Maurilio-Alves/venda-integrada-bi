import streamlit as st
import sqlite3
import pandas as pd
from datetime import datetime, date
from fpdf import FPDF

# --- 1. CONFIGURAÇÃO ---
st.set_page_config(page_title="Venda Integrada", layout="wide", page_icon="📈")

def conectar():
    return sqlite3.connect('banco_vendas.db', check_same_thread=False, timeout=10)

conn = conectar()
c = conn.cursor()

# Tabelas
c.execute('CREATE TABLE IF NOT EXISTS clientes (nome TEXT, email TEXT, telefone TEXT, endereco TEXT, cidade TEXT)')
c.execute('CREATE TABLE IF NOT EXISTS produtos (nome TEXT, quantidade INTEGER, preco_custo REAL, preco_venda REAL)')
c.execute('CREATE TABLE IF NOT EXISTS vendas (cliente TEXT, produto TEXT, quantidade INTEGER, valor_total REAL, lucro REAL, data TEXT)')
conn.commit()

# --- 2. FUNÇÕES PDF ---
def gerar_pdf_vendas(df):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", "B", 16)
    pdf.cell(200, 10, txt="RELATÓRIO DE VENDAS", ln=True, align='C')
    pdf.ln(10)
    pdf.set_font("Arial", size=10)
    for index, row in df.iterrows():
        linha = f"{row['data']} | {row['cliente']} | {row['produto']} | Qtd: {row['quantidade']} | Total: R${row['valor_total']:.2f}"
        pdf.cell(200, 8, txt=linha, ln=True)
    return pdf.output(dest='S').encode('latin-1')

def gerar_pdf_estoque(df):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", "B", 16)
    pdf.cell(200, 10, txt="RELATÓRIO DE INVENTÁRIO (ESTOQUE)", ln=True, align='C')
    pdf.ln(10)
    pdf.set_font("Arial", "B", 10)
    pdf.cell(80, 10, "Produto", 1); pdf.cell(40, 10, "Qtd", 1); pdf.cell(60, 10, "Valor de Venda Un.", 1)
    pdf.ln()
    pdf.set_font("Arial", size=10)
    for index, row in df.iterrows():
        pdf.cell(80, 10, str(row['Produto']), 1)
        pdf.cell(40, 10, str(row['Estoque']), 1)
        pdf.cell(60, 10, f"R$ {row['Preço Venda']:.2f}", 1)
        pdf.ln()
    return pdf.output(dest='S').encode('latin-1')

# --- 3. MENU LATERAL ---
if 'pagina' not in st.session_state:
    st.session_state.pagina = "Dashboard"

with st.sidebar:
    st.title("🚀 Venda Integrada")
    if st.button("📊 Dashboard"): st.session_state.pagina = "Dashboard"
    if st.button("🛒 Realizar Venda"): st.session_state.pagina = "Venda"
    if st.button("📄 Relatórios & Exportação"): st.session_state.pagina = "Relatorio"
    st.markdown("---")
    if st.button("👥 Clientes"): st.session_state.pagina = "Cliente"
    if st.button("🍎 Produtos / Estoque"): st.session_state.pagina = "Produto"
    st.markdown("---")
    if st.button("🗑️ Resetar Sistema"):
        c.execute("DELETE FROM clientes"); c.execute("DELETE FROM produtos"); c.execute("DELETE FROM vendas")
        conn.commit(); st.rerun()

# --- 4. DASHBOARD ---
if st.session_state.pagina == "Dashboard":
    st.header("📈 Painel de Performance")
    df_v = pd.read_sql_query("SELECT * FROM vendas", conn)
    if not df_v.empty:
        m1, m2 = st.columns(2)
        m1.metric("Faturamento", f"R$ {df_v['valor_total'].sum():,.2f}")
        m2.metric("Lucro Líquido", f"R$ {df_v['lucro'].sum():,.2f}")
        st.bar_chart(df_v.groupby('produto')[['valor_total', 'lucro']].sum())
    else:
        st.info("Aguardando vendas...")

# --- 5. CLIENTES ---
elif st.session_state.pagina == "Cliente":
    st.header("👥 Clientes")
    with st.form("cli"):
        n = st.text_input("Nome"); t = st.text_input("WhatsApp"); e = st.text_input("E-mail"); cid = st.text_input("Cidade"); end = st.text_area("Endereço")
        if st.form_submit_button("Salvar"):
            c.execute("INSERT INTO clientes VALUES (?,?,?,?,?)", (n, e, t, end, cid)); conn.commit(); st.rerun()
    st.dataframe(pd.read_sql_query("SELECT nome, telefone, cidade FROM clientes", conn), use_container_width=True)

# --- 6. PRODUTOS ---
elif st.session_state.pagina == "Produto":
    st.header("📦 Estoque")
    tab1, tab2 = st.tabs(["➕ Novo", "🆙 Repor"])
    with tab1:
        with st.form("p1"):
            np = st.text_input("Nome"); q = st.number_input("Qtd", 0); pc = st.number_input("Custo"); pv = st.number_input("Venda")
            if st.form_submit_button("Cadastrar"):
                c.execute("INSERT INTO produtos VALUES (?,?,?,?)", (np, q, pc, pv)); conn.commit(); st.rerun()
    with tab2:
        prods = [r[0] for r in c.execute("SELECT nome FROM produtos").fetchall()]
        if prods:
            with st.form("p2"):
                p_sel = st.selectbox("Produto", prods); q_add = st.number_input("Adicionar", 1)
                if st.form_submit_button("Atualizar"):
                    c.execute("UPDATE produtos SET quantidade = quantidade + ? WHERE nome = ?", (q_add, p_sel)); conn.commit(); st.rerun()
    st.dataframe(pd.read_sql_query("SELECT nome as Produto, quantidade as Estoque, preco_venda as 'Preço Venda' FROM produtos", conn), use_container_width=True)

# --- 7. VENDA ---
elif st.session_state.pagina == "Venda":
    st.header("🛒 Vendas")
    clis = [r[0] for r in c.execute("SELECT nome FROM clientes").fetchall()]
    prods_df = pd.read_sql_query("SELECT * FROM produtos", conn)
    if not clis or prods_df.empty: st.warning("Cadastre dados primeiro!")
    else:
        with st.form("v"):
            c_sel = st.selectbox("Cliente", clis); p_sel = st.selectbox("Produto", prods_df['nome'].tolist())
            est = prods_df[prods_df['nome'] == p_sel]['quantidade'].values[0]
            if est <= 5: st.warning(f"Estoque baixo: {est} un.")
            q_v = st.number_input("Qtd", 1)
            if st.form_submit_button("Vender"):
                info = prods_df[prods_df['nome'] == p_sel].iloc[0]
                if q_v <= info['quantidade']:
                    tot = q_v * info['preco_venda']; luc = tot - (q_v * info['preco_custo'])
                    c.execute("INSERT INTO vendas VALUES (?,?,?,?,?,?)", (c_sel, p_sel, q_v, tot, luc, date.today().strftime("%Y-%m-%d")))
                    c.execute("UPDATE produtos SET quantidade = quantidade - ? WHERE nome = ?", (q_v, p_sel))
                    conn.commit(); st.success("Vendido!"); st.rerun()

# --- 8. RELATÓRIOS (AGORA COM ESTOQUE!) ---
elif st.session_state.pagina == "Relatorio":
    st.header("📄 Central de Exportação")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("💰 Relatório de Vendas")
        d1 = st.date_input("De", date.today()); d2 = st.date_input("Até", date.today())
        df_v = pd.read_sql_query("SELECT * FROM vendas", conn)
        if not df_v.empty:
            df_v['data'] = pd.to_datetime(df_v['data']).dt.date
            df_f = df_v[(df_v['data'] >= d1) & (df_v['data'] <= d2)]
            st.download_button("Exportar Vendas (PDF)", gerar_pdf_vendas(df_f), "vendas.pdf")
        else: st.info("Sem vendas.")

    with col2:
        st.subheader("📦 Relatório de Estoque")
        df_est = pd.read_sql_query("SELECT nome as Produto, quantidade as Estoque, preco_venda as 'Preço Venda' FROM produtos", conn)
        if not df_est.empty:
            st.write(f"Total de itens cadastrados: {len(df_est)}")
            st.download_button("Exportar Estoque (PDF)", gerar_pdf_estoque(df_est), "estoque.pdf")
        else: st.info("Sem produtos.")

conn.close()