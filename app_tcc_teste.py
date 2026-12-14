import io
import os
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from openpyxl.chart import BarChart, Reference

# Importa o motor de cálculo que já validamos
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
# 1. CONFIGURAÇÃO DA PÁGINA E IDENTIDADE VISUAL UFERSA
# ==============================================================================
st.set_page_config(
    page_title="TCC UFERSA | UHPC Protendido (NBR 6118:2023 vs. FHWA)",
    page_icon="🏗️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Paleta Institucional UFERSA (extraída da marca oficial)
AZUL_UFERSA = "#153277"
VERDE_UFERSA = "#78BE20"
CINZA_CLARO = "#F4F6F9"

# Estilização CSS customizada com as cores da UFERSA
st.markdown(
    f"""
    <style>
        .banner-desenvolvimento {{
            background-color: #FFF8E1;
            border-left: 6px solid #F59E0B;
            padding: 12px 16px;
            border-radius: 6px;
            margin-bottom: 16px;
            color: #78350F;
            font-weight: 600;
        }}
        .cabecalho-ufersa {{
            background-color: {CINZA_CLARO};
            border-top: 5px solid {VERDE_UFERSA};
            border-bottom: 4px solid {AZUL_UFERSA};
            padding: 18px 22px;
            border-radius: 8px;
            margin-bottom: 20px;
        }}
        .titulo-tcc {{
            color: {AZUL_UFERSA};
            font-size: 1.45rem;
            font-weight: 800;
            line-height: 1.3;
            margin-bottom: 8px;
        }}
        .subtitulo-inst {{
            color: #1F2937;
            font-size: 0.95rem;
            margin-bottom: 4px;
        }}
        div[data-testid="stMetric"] {{
            background-color: #FFFFFF;
            border-left: 4px solid {AZUL_UFERSA};
            padding: 12px;
            border-radius: 6px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.08);
        }}
    </style>
    """,
    unsafe_allow_html=True,
)

# Aviso de Programa em Desenvolvimento
st.markdown(
    "⚠️ **AVISO:** Programa computacional ainda em fase de desenvolvimento e validação acadêmica.",
)

# Cabeçalho Institucional com Logo da UFERSA Mossoró
col_logo, col_info = st.columns([1.2, 4.8], vertical_alignment="center")

with col_logo:
    if os.path.exists("logo_ufersa.png"):
        st.image("logo_ufersa.png", use_container_width=True)
    else:
        st.markdown(
            f"<div style='text-align:center; padding:15px; background:{AZUL_UFERSA}; color:white; "
            f"border-radius:8px; font-weight:bold;'>UFERSA<br><span style='color:{VERDE_UFERSA}; font-size:0.8em;'>MOSSORÓ - RN</span></div>",
            unsafe_allow_html=True,
        )

with col_info:
    st.markdown(
        f"""
        <div class="cabecalho-ufersa">
            <div class="subtitulo-inst"><strong>UNIVERSIDADE FEDERAL RURAL DO SEMI-ÁRIDO (UFERSA) — CAMPUS MOSSORÓ</strong><br>
            Trabalho de Conclusão de Curso (TCC) — Engenharia Civil</div>
            <div class="titulo-tcc">Avaliação da Aplicabilidade Extrapolada da ABNT NBR 6118:2023 ao Concreto de Ultra-Alto Desempenho em Elementos Protendidos: Influência dos Parâmetros</div>
            <div class="subtitulo-inst">
                <strong>Discente:</strong> Nichollas Alexandre Nascimento da Silva &nbsp;|&nbsp; <strong>Orientador:</strong> Prof. Dr. João Paulo Matos Xavier
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

# ==============================================================================
# 2. BARRA LATERAL (INPUTS PARAMETRIZADOS DO USUÁRIO)
# ==============================================================================
with st.sidebar:
    st.markdown(f"<h3 style='color:{AZUL_UFERSA};'>⚙️ Parâmetros de Entrada</h3>", unsafe_allow_html=True)

    with st.expander("🎓 Identificação Acadêmica (Exportação)", expanded=False):
        nome_aluno = st.text_input("Nome do Discente", value="Nichollas Alexandre Nascimento da Silva")
        nome_orientador = st.text_input("Nome do Orientador(a)", value="Prof. Dr. João Paulo Matos Xavier")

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
    cura_termica = st.checkbox(
        "UHPC submetido à cura térmica a vapor",
        value=False,
        help="Tratamento térmico (~90°C por 48h, FHWA-HRT-13-060): reduz fluência (φ=0,25), anula quase toda retração pós-cura e eleva tração direta.",
    )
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
    (f"1. C{fck_conv} (NBR 6118:2023)", float(fck_conv), "NBR_Extrapolada", False, 0.0),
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
    "📥 Exportação Excel com Gráficos",
])

nomes_cen = [r["nome"] for r in resultados]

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
    perdas_imed = [r["imed"]["Pi_kN"] - r["imed"]["P0_kN"] for r in resultados]
    perdas_prog = [r["prog"]["perda_progressiva_kN"] for r in resultados]

    fig_perdas.add_trace(go.Bar(name="Perdas Imediatas [kN]", x=nomes_cen, y=perdas_imed, marker_color=AZUL_UFERSA))
    fig_perdas.add_trace(go.Bar(name="Perdas Progressivas [kN]", x=nomes_cen, y=perdas_prog, marker_color=VERDE_UFERSA))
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
        marker_color=AZUL_UFERSA,
    ))
    fig_els.add_trace(go.Bar(
        name="Limite Admissível de Tração (-fctk,inf) [MPa]",
        x=nomes_cen,
        y=[r["els"]["lim_trac_ELS_F_MPa"] for r in resultados],
        marker_color=VERDE_UFERSA,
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

    fig_elu.add_trace(go.Bar(name="Parcela Resistente do Aço Protendido [kN.m]", x=nomes_cen, y=m_aco, marker_color=AZUL_UFERSA))
    fig_elu.add_trace(go.Bar(name="Parcela Resistente Pós-Fissuração das Fibras [kN.m]", x=nomes_cen, y=m_fib, marker_color=VERDE_UFERSA))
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

# --- ABA 4: EXPORTAÇÃO EXCEL COM GRÁFICOS NATIVOS ---
with aba4:
    st.subheader("Exportar Relatório Completo para Excel (.xlsx) com Gráficos")
    st.write(
        "A planilha gerada contém os dados institucionais da UFERSA, parâmetros de entrada, tabelas de cálculo "
        "e os **gráficos nativos editáveis** embutidos diretamente nas abas do Excel."
    )

    df_inputs = pd.DataFrame([
        {"Parâmetro": "Instituição", "Valor": "UFERSA - Campus Mossoró"},
        {"Parâmetro": "Discente", "Valor": nome_aluno},
        {"Parâmetro": "Orientador(a)", "Valor": nome_orientador},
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
        {"Parâmetro": "Cura térmica a vapor (UHPC)", "Valor": "Sim" if cura_termica else "Não"},
        {"Parâmetro": "Resistência residual pós-fissuração [MPa]", "Valor": fct_res_uhpc},
    ])

    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df_inputs.to_excel(writer, sheet_name="1_Parametros_Entrada", index=False)
        df_perdas.to_excel(writer, sheet_name="2_Perdas_Protensao", index=False)
        df_els.to_excel(writer, sheet_name="3_Verificacao_ELS", index=False)
        df_elu.to_excel(writer, sheet_name="4_Capacidade_ELU", index=False)

        # --- INSERINDO GRÁFICOS NATIVOS NAS ABAS DO EXCEL VIA OPENPYXL ---
        # Gráfico 1: Perdas Imediatas vs Progressivas (Aba 2)
        ws_perdas = writer.sheets["2_Perdas_Protensao"]
        chart1 = BarChart()
        chart1.type = "col"
        chart1.style = 10
        chart1.grouping = "stacked"
        chart1.overlap = 100
        chart1.title = "Perdas de Protensão: Imediatas vs. Progressivas [kN]"
        chart1.y_axis.title = "Perda [kN]"
        chart1.x_axis.title = "Cenário"
        # Colunas F (6 = Perda Imed.) e H (8 = Perda Prog.)
        data_imed = Reference(ws_perdas, min_col=6, min_row=1, max_row=4)
        data_prog = Reference(ws_perdas, min_col=8, min_row=1, max_row=4)
        cats1 = Reference(ws_perdas, min_col=1, min_row=2, max_row=4)
        chart1.add_data(data_imed, titles_from_data=True)
        chart1.add_data(data_prog, titles_from_data=True)
        chart1.set_categories(cats1)
        chart1.width = 18
        chart1.height = 10
        ws_perdas.add_chart(chart1, "A7")

        # Gráfico 2: Tensões ELS-F vs Limite de Tração (Aba 3)
        ws_els = writer.sheets["3_Verificacao_ELS"]
        chart2 = BarChart()
        chart2.type = "col"
        chart2.style = 11
        chart2.grouping = "clustered"
        chart2.title = "Tensão Fibra Inferior ELS-F vs. Limite de Tração [MPa]"
        chart2.y_axis.title = "Tensão [MPa]"
        # Colunas G (7 = sigma_inf ELS-F) e H (8 = Limite Tração)
        data_els = Reference(ws_els, min_col=7, max_col=8, min_row=1, max_row=4)
        cats2 = Reference(ws_els, min_col=1, min_row=2, max_row=4)
        chart2.add_data(data_els, titles_from_data=True)
        chart2.set_categories(cats2)
        chart2.width = 18
        chart2.height = 10
        ws_els.add_chart(chart2, "A7")

        # Gráfico 3: Momento Resistente MRd vs Solicitante MSd (Aba 4)
        ws_elu = writer.sheets["4_Capacidade_ELU"]
        chart3 = BarChart()
        chart3.type = "col"
        chart3.style = 12
        chart3.grouping = "clustered"
        chart3.title = "Momento Solicitante (MSd) vs. Momento Resistente (MRd) [kN.m]"
        chart3.y_axis.title = "Momento [kN.m]"
        # Colunas G (7 = MSd) e H (8 = MRd)
        data_elu = Reference(ws_elu, min_col=7, max_col=8, min_row=1, max_row=4)
        cats3 = Reference(ws_elu, min_col=1, min_row=2, max_row=4)
        chart3.add_data(data_elu, titles_from_data=True)
        chart3.set_categories(cats3)
        chart3.width = 18
        chart3.height = 10
        ws_elu.add_chart(chart3, "A7")

    st.download_button(
        label="📥 Baixar Planilha UFERSA com Gráficos (Resultados_TCC_UHPC_UFERSA.xlsx)",
        data=buffer.getvalue(),
        file_name="Resultados_TCC_UHPC_UFERSA.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

# ==============================================================================
# 6. RODAPÉ ACADÊMICO: REFERÊNCIAS BIBLIOGRÁFICAS E BIBLIOTECAS PYTHON
# ==============================================================================
st.divider()
with st.expander("📚 Referências Bibliográficas e Ferramentas Computacionais Utilizadas", expanded=True):
    col_ref1, col_ref2 = st.columns(2)

    with col_ref1:
        st.markdown(
            """
            **Referências Normativas e Técnicas (Engenharia Estrutural):**
            * **ABNT NBR 6118:2023** — *Projeto de estruturas de concreto — Procedimento*. Associação Brasileira de Normas Técnicas, Rio de Janeiro, 2023.
            * **RUSSELL, H. G.; GRAYBEAL, B. A.** *Ultra-High Performance Concrete: A State-of-the-Art Report for the Bridge Community*. Report No. **FHWA-HRT-13-060**, Federal Highway Administration, U.S. Department of Transportation, McLean, VA, June 2013.
            * **CHOLFE, L.; BONILHA, L.** *Concreto Protendido: Teoria e Prática*. 2. ed. São Paulo: Oficina de Textos, 2018.
            """
        )

    with col_ref2:
        st.markdown(
            """
            **Ambiente Computacional e Bibliotecas Python Utilizadas:**
            * **Python (v3.15):** Linguagem base de programação científica e estrutural.
            * **`NumPy`:** Operações vetoriais e resolução numérica do equilíbrio da linha neutra no ELU.
            * **`Pandas`:** Estruturação tabular dos cenários comparativos e manipulação de DataFrames.
            * **`Streamlit`:** Construção da interface web interativa e controles paramétricos em tempo real.
            * **`Plotly`:** Geração de gráficos interativos de alta resolução para análise de resultados.
            * **`OpenPyXL`:** Exportação automatizada para planilhas Excel (`.xlsx`) com geração de gráficos nativos.
            * **`Math` & `Dataclasses`:** Bibliotecas padrão do Python para equações analíticas e modelagem de dados estruturais.
            """
        )