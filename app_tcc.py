import io
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# Importa as classes e funções que criamos no motor_uhpc.py
from motor_uhpc import (
    DadosViga,
    DadosProtensao,
    calcular_geometria_e_esforcos,
    propriedades_concreto,
    calcular_perdas_imediatas,
    calcular_perdas_progressivas,
    verificar_tensoes_els,
    calcular_elu_flexao,
)

# ==============================================================================
# 1. CONFIGURAÇÃO DA PÁGINA DO APLICATIVO WEB
# ==============================================================================
st.set_page_config(
    page_title="Análise UHPC Protendido | NBR 6118 vs. FHWA",
    page_icon="🏗️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("🏗️ Análise Comparativa de Vigas Protendidas: Concreto Convencional vs. UHPC")
st.markdown(
    "**Ferramenta Computacional de Apoio ao TCC** — Confronto entre a extrapolação da **ABNT NBR 6118** "
    "e os modelos experimentais do relatório **FHWA-HRT-13-060 (Graybeal)** em Perdas de Protensão, ELS e ELU."
)
st.divider()

# ==============================================================================
# 2. BARRA LATERAL (INPUTS PARAMETRIZADOS DO USUÁRIO)
# ==============================================================================
with st.sidebar:
    st.header("⚙️ Parâmetros de Entrada")

    st.subheader("1. Geometria e Carregamento")
    b = st.number_input("Base da viga b [mm]", min_value=80.0, max_value=1000.0, value=200.0, step=10.0)
    h = st.number_input("Altura da viga h [mm]", min_value=150.0, max_value=2000.0, value=500.0, step=25.0)
    L = st.number_input("Vão teórico biapoiado L [m]", min_value=2.0, max_value=40.0, value=10.0, step=0.5)
    ep_max = (h / 2.0) - 35.0
    ep = st.slider(
        "Excentricidade do cabo ep [mm]",
        min_value=0.0,
        max_value=float(max(10.0, ep_max)),
        value=min(150.0, float(max(10.0, ep_max))),
        step=5.0,
    )
    g_adic = st.number_input("Carga permanente adicional g [kN/m]", min_value=0.0, max_value=100.0, value=2.0, step=0.5)
    q = st.number_input("Carga acidental q [kN/m]", min_value=0.0, max_value=100.0, value=4.0, step=0.5)

    st.subheader("2. Sistema de Protensão")
    sistema = st.selectbox(
        "Tipo de Protensão",
        options=["Pre-tracao", "Pos-tracao Aderente", "Pos-tracao Nao Aderente"],
        index=0,
    )
    n_cordoalhas = st.number_input("Nº de cordoalhas (CP190 RB Ø12,7mm)", min_value=1, max_value=24, value=3, step=1)
    area_unit = st.number_input("Área unitária por cordoalha [mm²]", min_value=50.0, max_value=200.0, value=98.7, step=0.1)
    Ap = n_cordoalhas * area_unit
    st.caption(f"Área total de aço protendido: **Ap = {Ap:.2f} mm²**")

    t0 = st.slider("Idade de transferência t0 [dias]", min_value=1, max_value=28, value=5, step=1)

    with st.expander("Parâmetros Avançados do Aço e Atrito"):
        fptk = st.number_input("fptk do aço [MPa]", value=1900.0, step=50.0)
        fpyk = st.number_input("fpyk do aço [MPa]", value=1710.0, step=50.0)
        Ep = st.number_input("Ep do aço [MPa]", value=195000.0, step=1000.0)
        mu = st.number_input("Coef. de atrito μ [1/rad]", value=0.20, step=0.02)
        k_atrito = st.number_input("Perda parasita k [1/m]", value=0.002, step=0.0005, format="%.4f")
        delta_anc = st.number_input("Encunhamento Δanc [mm]", value=6.0, step=0.5)

    st.subheader("3. Parâmetros dos Concretos")
    fck_conv = st.slider("fck Concreto Referência (NBR) [MPa]", min_value=40, max_value=90, value=90, step=5)
    fck_uhpc = st.slider("fck UHPC [MPa]", min_value=120, max_value=200, value=150, step=5)
    cura_termica = st.checkbox("UHPC submetido à cura térmica a vapor", value=False)
    fct_res_uhpc = st.slider(
        "Resistência residual pós-fissuração UHPC [MPa]",
        min_value=0.0,
        max_value=16.0,
        value=8.0,
        step=0.5,
        help="FHWA-HRT-13-060 Tabela 12: 9,7 a 15,9 MPa. Use 0 MPa para análise conservadora sem fibras no ELU.",
    )

# ==============================================================================
# 3. EXECUÇÃO DO MOTOR DE CÁLCULO NOS 3 CENÁRIOS
# ==============================================================================
viga = DadosViga(b=b, h=h, L=L, ep=ep, g_adic=g_adic, q=q)
prot = DadosProtensao(
    sistema=sistema,
    Ap=Ap,
    fptk=fptk,
    fpyk=fpyk,
    Ep=Ep,
    t0=float(t0),
    mu=mu,
    k_atrito=k_atrito,
    delta_anc=delta_anc,
)

geom = calcular_geometria_e_esforcos(viga)

cenarios_config = [
    (f"1. C{fck_conv} (NBR 6118)", float(fck_conv), "NBR_Extrapolada", False, 0.0),
    (f"2. UHPC {fck_uhpc} (NBR Extrapolada)", float(fck_uhpc), "NBR_Extrapolada", False, 0.0),
    (f"3. UHPC {fck_uhpc} (FHWA + Fibras)", float(fck_uhpc), "UHPC_FHWA", cura_termica, fct_res_uhpc),
]

resultados = []
for nome, fck_val, modo_val, cura_val, fct_res_val in cenarios_config:
    mat = propriedades_concreto(
        fck=fck_val, t0=prot.t0, modo=modo_val, cura_termica=cura_val, fct_res_uhpc=fct_res_val
    )
    imed = calcular_perdas_imediatas(viga, prot, geom, mat)
    prog = calcular_perdas_progressivas(viga, prot, geom, mat, imed)
    els = verificar_tensoes_els(viga, geom, mat, imed, prog)
    elu = calcular_elu_flexao(viga, prot, geom, mat, prog)

    resultados.append({
        "nome": nome,
        "mat": mat,
        "imed": imed,
        "prog": prog,
        "els": els,
        "elu": elu,
    })

# ==============================================================================
# 4. CARTÕES DE INDICADORES PRINCIPAIS (KPIs)
# ==============================================================================
r_nbr_uhpc = resultados[1]
r_fhwa_uhpc = resultados[2]

col1, col2, col3, col4 = st.columns(4)
col1.metric(
    label="Força Efetiva Final P∞ (UHPC FHWA)",
    value=f"{r_fhwa_uhpc['prog']['P_inf_kN']:.2f} kN",
    delta=f"{r_fhwa_uhpc['prog']['P_inf_kN'] - r_nbr_uhpc['prog']['P_inf_kN']:+.2f} kN vs. NBR Extrap.",
)
col2.metric(
    label="Perda Total de Protensão (UHPC FHWA)",
    value=f"{r_fhwa_uhpc['prog']['perda_total_pct']:.2f}%",
    delta=f"{r_fhwa_uhpc['prog']['perda_total_pct'] - r_nbr_uhpc['prog']['perda_total_pct']:+.2f}% vs. NBR Extrap.",
    delta_color="inverse",
)
col3.metric(
    label="Momento Resistente MRd (UHPC FHWA)",
    value=f"{r_fhwa_uhpc['elu']['M_rd_kNm']:.1f} kN.m",
    delta=f"{r_fhwa_uhpc['elu']['M_rd_kNm'] - r_nbr_uhpc['elu']['M_rd_kNm']:+.1f} kN.m vs. NBR Extrap.",
)
col4.metric(
    label="Fator de Segurança ELU (MRd / MSd)",
    value=f"{r_fhwa_uhpc['elu']['FS_ELU']:.2f}",
    delta=f"MSd = {geom['M_sd_kNm']:.1f} kN.m",
)

st.divider()

# ==============================================================================
# 5. ABAS DE ANÁLISE DETALHADA E GRÁFICOS INTERATIVOS
# ==============================================================================
aba1, aba2, aba3, aba4 = st.tabs([
    "📉 Perdas de Protensão",
    "📐 Tensões e Serviço (ELS)",
    "💪 Capacidade Última (ELU)",
    "📥 Tabelas Completas e Exportação Excel",
])

# --- ABA 1: PERDAS DE PROTENSÃO ---
with aba1:
    st.subheader("Decomposição das Perdas de Protensão (Imediatas vs. Progressivas)")

    df_perdas = pd.DataFrame([
        {
            "Cenário": r["nome"],
            "fck(t0) [MPa]": round(r["mat"]["fck_t0_MPa"], 2),
            "Eci(t0) [GPa]": round(r["mat"]["Eci_t0_MPa"] / 1000.0, 2),
            "Eci(28d) [GPa]": round(r["mat"]["Eci_28_MPa"] / 1000.0, 2),
            "Pi [kN]": round(r["imed"]["Pi_kN"], 2),
            "Perda Imed. [kN]": round(r["imed"]["Pi_kN"] - r["imed"]["P0_kN"], 2),
            "P0 [kN]": round(r["imed"]["P0_kN"], 2),
            "Perda Prog. [kN]": round(r["prog"]["perda_progressiva_kN"], 2),
            "P∞ [kN]": round(r["prog"]["P_inf_kN"], 2),
            "Perda Total [%]": round(r["prog"]["perda_total_pct"], 2),
        }
        for r in resultados
    ])
    st.dataframe(df_perdas, use_container_width=True, hide_index=True)

    fig_perdas = go.Figure()
    nomes_cen = [r["nome"] for r in resultados]
    perdas_imed = [r["imed"]["Pi_kN"] - r["imed"]["P0_kN"] for r in resultados]
    perdas_prog = [r["prog"]["perda_progressiva_kN"] for r in resultados]

    fig_perdas.add_trace(go.Bar(name="Perdas Imediatas (Atrito + Anc. + Elástica) [kN]", x=nomes_cen, y=perdas_imed, marker_color="#3b82f6"))
    fig_perdas.add_trace(go.Bar(name="Perdas Progressivas (Fluência + Retração + Relaxação) [kN]", x=nomes_cen, y=perdas_prog, marker_color="#ef4444"))
    fig_perdas.update_layout(
        barmode="stack",
        title="Comparativo de Perdas de Protensão Acumuladas [kN]",
        yaxis_title="Perda de Força [kN]",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        height=420,
    )
    st.plotly_chart(fig_perdas, use_container_width=True)

# --- ABA 2: TENSÕES E ELS ---
with aba2:
    st.subheader("Verificação de Tensões Normais (+ Compressão | - Tração)")

    df_els = pd.DataFrame([
        {
            "Cenário": r["nome"],
            "σ_sup(t0) [MPa]": round(r["els"]["sigma_sup_t0_MPa"], 2),
            "σ_inf(t0) [MPa]": round(r["els"]["sigma_inf_t0_MPa"], 2),
            "Status Ato (t0)": r["els"]["status_t0"],
            "σ_inf(ELS-D) [MPa]": round(r["els"]["sigma_inf_ELS_D_MPa"], 2),
            "Status ELS-D": r["els"]["status_ELS_D"],
            "σ_inf(ELS-F) [MPa]": round(r["els"]["sigma_inf_ELS_F_MPa"], 2),
            "Limite Tração (-fctk,inf) [MPa]": round(r["els"]["lim_trac_ELS_F_MPa"], 2),
            "Status ELS-F": r["els"]["status_ELS_F"],
        }
        for r in resultados
    ])
    st.dataframe(df_els, use_container_width=True, hide_index=True)

    fig_els = go.Figure()
    fig_els.add_trace(go.Bar(
        name="Tensão Borda Inferior ELS-F [MPa]",
        x=nomes_cen,
        y=[r["els"]["sigma_inf_ELS_F_MPa"] for r in resultados],
        marker_color="#10b981",
    ))
    fig_els.add_trace(go.Bar(
        name="Limite Admissível de Tração (-fctk,inf) [MPa]",
        x=nomes_cen,
        y=[r["els"]["lim_trac_ELS_F_MPa"] for r in resultados],
        marker_color="#f59e0b",
    ))
    fig_els.add_hline(y=0, line_dash="dash", line_color="gray", annotation_text="Limite de Descompressão (0 MPa)")
    fig_els.update_layout(
        barmode="group",
        title="Tensão Atuante na Fibra Inferior (ELS-F) vs. Limite de Fissuração [MPa]",
        yaxis_title="Tensão Normal [MPa]",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        height=420,
    )
    st.plotly_chart(fig_els, use_container_width=True)

# --- ABA 3: ELU À FLEXÃO ---
with aba3:
    st.subheader("Capacidade Resistente Última à Flexão (ELU)")

    df_elu = pd.DataFrame([
        {
            "Cenário": r["nome"],
            "Linha Neutra x [mm]": round(r["elu"]["x_LN_mm"], 1),
            "Domínio": r["elu"]["dominio"],
            "Força Aço Rsp [kN]": round(r["elu"]["R_sp_kN"], 1),
            "Força Fibras Rtf [kN]": round(r["elu"]["R_tf_fibras_kN"], 1),
            "Contrib. Fibras [%]": round(r["elu"]["contrib_fibras_pct"], 1),
            "MSd [kN.m]": round(r["elu"]["M_sd_kNm"], 1),
            "MRd [kN.m]": round(r["elu"]["M_rd_kNm"], 1),
            "FS (MRd/MSd)": round(r["elu"]["FS_ELU"], 2),
            "Status ELU": r["elu"]["status_ELU"],
        }
        for r in resultados
    ])
    st.dataframe(df_elu, use_container_width=True, hide_index=True)

    fig_elu = go.Figure()
    m_aco = [r["elu"]["M_rd_kNm"] * (1.0 - r["elu"]["contrib_fibras_pct"] / 100.0) for r in resultados]
    m_fib = [r["elu"]["M_rd_kNm"] * (r["elu"]["contrib_fibras_pct"] / 100.0) for r in resultados]

    fig_elu.add_trace(go.Bar(name="Parcela Resistente do Aço Protendido [kN.m]", x=nomes_cen, y=m_aco, marker_color="#1d4ed8"))
    fig_elu.add_trace(go.Bar(name="Parcela Resistente Pós-Fissuração das Fibras [kN.m]", x=nomes_cen, y=m_fib, marker_color="#059669"))
    fig_elu.add_hline(
        y=geom["M_sd_kNm"],
        line_dash="dash",
        line_color="#dc2626",
        annotation_text=f"Momento Solicitante MSd = {geom['M_sd_kNm']:.1f} kN.m",
    )
    fig_elu.update_layout(
        barmode="stack",
        title="Decomposição do Momento Resistente de Cálculo (MRd) vs. Solicitante (MSd)",
        yaxis_title="Momento Fletor [kN.m]",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        height=420,
    )
    st.plotly_chart(fig_elu, use_container_width=True)

# --- ABA 4: EXPORTAÇÃO EXCEL ---
with aba4:
    st.subheader("Exportar Relatório Completo para Planilha Excel (.xlsx)")
    st.write(
        "Gere um arquivo Excel estruturado contendo os parâmetros de entrada, propriedades geométricas, "
        "perdas de protensão, tensões em serviço (ELS) e resistência última (ELU) para anexar ao TCC ou enviar ao orientador."
    )

    df_inputs = pd.DataFrame([
        {"Parâmetro": "Base b [mm]", "Valor": b},
        {"Parâmetro": "Altura h [mm]", "Valor": h},
        {"Parâmetro": "Vão L [m]", "Valor": L},
        {"Parâmetro": "Excentricidade ep [mm]", "Valor": ep},
        {"Parâmetro": "Carga permanente adicional g [kN/m]", "Valor": g_adic},
        {"Parâmetro": "Carga acidental q [kN/m]", "Valor": q},
        {"Parâmetro": "Sistema de Protensão", "Valor": sistema},
        {"Parâmetro": "Área total de aço Ap [mm²]", "Valor": Ap},
        {"Parâmetro": "Idade de transferência t0 [dias]", "Valor": t0},
        {"Parâmetro": "fck Concreto Referência [MPa]", "Valor": fck_conv},
        {"Parâmetro": "fck UHPC [MPa]", "Valor": fck_uhpc},
        {"Parâmetro": "Cura térmica UHPC", "Valor": "Sim" if cura_termica else "Não"},
        {"Parâmetro": "Resistência residual pós-fissuração [MPa]", "Valor": fct_res_uhpc},
    ])

    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df_inputs.to_excel(writer, sheet_name="1_Parametros_Entrada", index=False)
        df_perdas.to_excel(writer, sheet_name="2_Perdas_Protensao", index=False)
        df_els.to_excel(writer, sheet_name="3_Verificacao_ELS", index=False)
        df_elu.to_excel(writer, sheet_name="4_Capacidade_ELU", index=False)

    st.download_button(
        label="📥 Baixar Planilha Completa (Resultados_TCC_UHPC.xlsx)",
        data=buffer.getvalue(),
        file_name="Resultados_TCC_UHPC.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )