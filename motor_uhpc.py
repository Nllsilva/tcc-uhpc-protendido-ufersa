import math
from dataclasses import dataclass
import pandas as pd

# ==============================================================================
# 1. ESTRUTURAS DE DADOS (FICHAS DE ENTRADA)
# ==============================================================================
# O @dataclass cria automaticamente uma estrutura organizada para guardar
# os parâmetros que o usuário vai digitar na interface.

@dataclass
class DadosViga:
    b: float          # Base da seção retangular (mm) -> ex: 200 mm
    h: float          # Altura da seção retangular (mm) -> ex: 500 mm
    L: float          # Vão teórico biapoiado (m) -> ex: 10.0 m
    ep: float         # Excentricidade do cabo no meio do vão (mm) -> ex: 150 mm
    g_adic: float     # Carga permanente adicional além do peso próprio (kN/m)
    q: float          # Carga acidental / variável (kN/m)

@dataclass
class DadosProtensao:
    sistema: str      # "Pre-tracao", "Pos-tracao Aderente", "Pos-tracao Nao Aderente"
    Ap: float         # Área total de aço de protensão (mm²) -> ex: 3 cordoalhas CP190 RB 12.7mm = 3 * 98.7 = 296.1 mm²
    fptk: float       # Resistência à tração do aço (MPa) -> ex: 1900 MPa
    fpyk: float       # Tensão de escoamento do aço (MPa) -> ex: 1710 MPa
    Ep: float         # Módulo de elasticidade do aço (MPa) -> ex: 195000 MPa
    t0: float         # Idade de transferência da protensão (dias) -> ex: 5 dias
    # Parâmetros específicos de pós-tração (atrito e encunhamento)
    mu: float = 0.20          # Coeficiente de atrito aparente (1/rad)
    k_atrito: float = 0.002   # Coeficiente de perda parasita (1/m)
    delta_anc: float = 6.0    # Escorregamento da ancoragem / encunhamento (mm)

# ==============================================================================
# 2. PROPRIEDADES GEOMÉTRICAS E ESFORÇOS SOLICITANTES
# ==============================================================================

def calcular_geometria_e_esforcos(viga: DadosViga, peso_especifico: float = 25.0):
    """
    Calcula área, inércia, módulos resistentes e momentos fletores no meio do vão.
    peso_especifico: 25.0 kN/m³ (concreto armado/protendido NBR 6120; UHPC pode chegar a 25.5 kN/m³)
    """
    Ac = viga.b * viga.h                          # Área da seção transversal (mm²)
    Ic = (viga.b * (viga.h ** 3)) / 12.0          # Momento de inércia (mm⁴)
    y_inf = viga.h / 2.0                          # Distância do CG à fibra inferior (mm)
    y_sup = viga.h / 2.0                          # Distância do CG à fibra superior (mm)
    W_inf = Ic / y_inf                            # Módulo resistente inferior (mm³)
    W_sup = Ic / y_sup                            # Módulo resistente superior (mm³)

    # Peso próprio: converte Ac de mm² para m² dividindo por 1.000.000 (1e6)
    g_pp = (Ac / 1e6) * peso_especifico           # kN/m
    g_total = g_pp + viga.g_adic                  # Carga permanente total (kN/m)

    # Momentos fletores no meio do vão (M = q * L² / 8) em kN.m
    M_pp = (g_pp * (viga.L ** 2)) / 8.0
    M_g = (g_total * (viga.L ** 2)) / 8.0
    M_q = (viga.q * (viga.L ** 2)) / 8.0

    return {
        "Ac_mm2": Ac,
        "Ic_mm4": Ic,
        "W_inf_mm3": W_inf,
        "W_sup_mm3": W_sup,
        "g_pp_kNm": g_pp,
        "M_pp_kNm": M_pp,
        "M_g_kNm": M_g,
        "M_q_kNm": M_q
    }

# ==============================================================================
# 3. MODELOS CONSTITUTIVOS: NBR 6118 vs. FHWA (GRAYBEAL)
# ==============================================================================

def propriedades_concreto(fck: float, t0: float, modo: str, cura_termica: bool = False):
    """
    Calcula fck(t0), Módulo de Elasticidade Eci(28d) e Eci(t0), e Resistência à Tração fctm.
    modo:
      - "NBR_Extrapolada": Aplica equações da NBR 6118 (Grupo II: 55 a 90 MPa) diretamente.
      - "UHPC_FHWA": Aplica equações experimentais do relatório FHWA-HRT-13-060 (Graybeal).
    """
    if modo == "NBR_Extrapolada":
        # Evolução da resistência com a idade (NBR 6118 item 12.3.3 - Cimento CP V-ARI: s = 0.20)
        s = 0.20
        beta1 = math.exp(s * (1.0 - math.sqrt(28.0 / t0)))
        fck_t0 = beta1 * fck

        # Módulo de elasticidade inicial aos 28 dias (NBR 6118 item 8.2.8, Grupo II, alpha_E = 1.0)
        Eci_28 = 21500.0 * ((fck / 10.0 + 1.25) ** (1.0 / 3.0))
        # Módulo na idade t0 (NBR 6118: (fck(t0)/fck)^0.3)
        Eci_t0 = Eci_28 * ((fck_t0 / fck) ** 0.3)

        # Resistência à tração média (NBR 6118 item 8.2.5 para fck > 50 MPa)
        fctm = 2.12 * math.log(1.0 + 0.11 * fck)
        fctk_inf = 0.7 * fctm

    elif modo == "UHPC_FHWA":
        # Evolução da resistência (FHWA-HRT-13-060, Fig. 3, p. 15 - cura ambiente 23°C: a=1.0, b=0.30)
        T_cura = 23.0
        t_start = 2.8 / math.sqrt(T_cura)
        if t0 <= t_start:
            fck_t0 = 0.0
        else:
            fck_t0 = fck * (1.0 - math.exp(-(((t0 - t_start) / 1.0) ** 0.30)))

        # Módulo de elasticidade (FHWA-HRT-13-060, Fig. 7 e 8, p. 20: Ec = 3840 * sqrt(fc'))
        Eci_28 = 3840.0 * math.sqrt(fck)
        Eci_t0 = 3840.0 * math.sqrt(fck_t0)

        # Resistência à tração na 1ª fissuração (FHWA-HRT-13-060, Fig. 6, p. 18)
        coef_tracao = 0.67 if cura_termica else 0.56
        fctm = coef_tracao * math.sqrt(fck)
        fctk_inf = 0.85 * fctm  # Menor dispersão no UHPC comparado ao concreto convencional

    return {
        "fck_28_MPa": fck,
        "fck_t0_MPa": fck_t0,
        "Eci_28_MPa": Eci_28,
        "Eci_t0_MPa": Eci_t0,
        "fctm_MPa": fctm,
        "fctk_inf_MPa": fctk_inf
    }

# ==============================================================================
# 4. CÁLCULO DE TENSÃO INICIAL E PERDAS IMEDIATAS DE PROTENSÃO
# ==============================================================================

def calcular_perdas_imediatas(viga: DadosViga, prot: DadosProtensao, geom: dict, mat: dict):
    """
    Calcula a força inicial Pi e as perdas imediatas conforme NBR 6118 (item 9.6.3.3):
      - Pré-tração: Encurtamento elástico do concreto (delta_P_el).
      - Pós-tração: Atrito (delta_P_atrito) + Encunhamento (delta_P_anc) + Encurtamento elástico.
    """
    # 1. Tensão máxima na pista/macaco (NBR 6118 item 9.6.1.2.1 - Aço RB)
    if prot.sistema == "Pre-tracao":
        sigma_pi = min(0.77 * prot.fptk, 0.85 * prot.fpyk)
    else:
        sigma_pi = min(0.74 * prot.fptk, 0.82 * prot.fpyk)

    Pi = (sigma_pi * prot.Ap) / 1000.0  # Força inicial em kN (MPa * mm² = N -> /1000 = kN)

    # 2. Perdas por Atrito e Encunhamento (apenas Pós-tração)
    perda_atrito_kN = 0.0
    perda_anc_kN = 0.0

    if prot.sistema != "Pre-tracao":
        # Ângulo total de desvio (alpha) para traçado parabólico com flecha ep no meio do vão:
        # alpha(x) = 8 * ep / L (em radianos, com ep e L na mesma unidade)
        ep_m = viga.ep / 1000.0
        alpha_meio_vao = (4.0 * ep_m) / viga.L
        x_meio_vao = viga.L / 2.0

        # Fórmula exponencial do atrito: P(x) = Pi * exp(-(mu * alpha + k * x))
        fator_atrito = math.exp(-(prot.mu * alpha_meio_vao + prot.k_atrito * x_meio_vao))
        perda_atrito_kN = Pi * (1.0 - fator_atrito)

        # Perda aproximada por encunhamento da ancoragem (comprimento de influência x_anc)
        # Inclinação da reta de perda por atrito p_atrito (kN/m)
        p_atrito = perda_atrito_kN / x_meio_vao if x_meio_vao > 0 else 0.0
        if p_atrito > 0:
            x_anc = math.sqrt((prot.Ep * prot.Ap * prot.delta_anc) / (1000.0 * p_atrito))
            if x_anc > x_meio_vao:
                # Se a onda de escorregamento ultrapassa o meio do vão:
                delta_sigma_anc = (2.0 * p_atrito * (x_anc - x_meio_vao) * 1000.0) / prot.Ap
                perda_anc_kN = (delta_sigma_anc * prot.Ap) / 1000.0

    P_apos_atrito_anc = Pi - perda_atrito_kN - perda_anc_kN

    # 3. Perda por Encurtamento Elástico do Concreto (Delta_sigma_p)
    # Tensão no concreto no nível do CG dos cabos devida a P0 e ao Peso Próprio (M_pp)
    # P0 em N = P_apos_atrito_anc * 1000 | M_pp em N.mm = M_pp_kNm * 1e6
    P_N = P_apos_atrito_anc * 1000.0
    M_pp_Nmm = geom["M_pp_kNm"] * 1e6

    # Tensão de compressão no concreto no nível do cabo (MPa = N/mm²)
    sigma_cp = (P_N / geom["Ac_mm2"]) + ((P_N * (viga.ep ** 2)) / geom["Ic_mm4"]) - ((M_pp_Nmm * viga.ep) / geom["Ic_mm4"])
    sigma_cp = max(0.0, sigma_cp)

    alpha_p = prot.Ep / mat["Eci_t0_MPa"]

    if prot.sistema == "Pre-tracao":
        # Na pré-tração, 100% da deformação elástica do concreto descarrega o fio
        delta_sigma_el = alpha_p * sigma_cp
    elif prot.sistema == "Pos-tracao Aderente":
        # Para múltiplos cabos tracionados sucessivamente, NBR 6118 usa fator 0.5 (ou (n-1)/(2n))
        delta_sigma_el = 0.5 * alpha_p * sigma_cp
    else:
        # Pós-tração não aderente: a deformação é distribuída ao longo de todo o vão (média ~ 2/3)
        delta_sigma_el = 0.5 * (2.0 / 3.0) * alpha_p * sigma_cp

    perda_el_kN = (delta_sigma_el * prot.Ap) / 1000.0
    P0_kN = P_apos_atrito_anc - perda_el_kN

    return {
        "sigma_pi_MPa": sigma_pi,
        "Pi_kN": Pi,
        "perda_atrito_kN": perda_atrito_kN,
        "perda_anc_kN": perda_anc_kN,
        "sigma_cp_t0_MPa": sigma_cp,
        "perda_elastica_kN": perda_el_kN,
        "P0_kN": P0_kN,
        "perda_imediata_pct": ((Pi - P0_kN) / Pi) * 100.0
    }

# ==============================================================================
# 5. BLOCO DE TESTE RÁPIDO (EXECUTADO APENAS SE RODAR ESTE ARQUIVO DIRETO)
# ==============================================================================
if __name__ == "__main__":
    # Valores-piloto padrão da nossa viga retangular
    viga_teste = DadosViga(b=200, h=500, L=10.0, ep=150, g_adic=2.0, q=4.0)
    prot_teste = DadosProtensao(sistema="Pre-tracao", Ap=296.1, fptk=1900, fpyk=1710, Ep=195000, t0=5.0)

    geom = calcular_geometria_e_esforcos(viga_teste)

    # Rodando os 3 cenários comparativos
    cenarios = [
        ("1. C90 (NBR 6118)", 90.0, "NBR_Extrapolada", False),
        ("2. UHPC 150 (NBR Extrapolada)", 150.0, "NBR_Extrapolada", False),
        ("3. UHPC 150 (FHWA Graybeal)", 150.0, "UHPC_FHWA", False),
    ]

    linhas_tabela = []
    for nome, fck_val, modo_val, cura_val in cenarios:
        mat = propriedades_concreto(fck=fck_val, t0=prot_teste.t0, modo=modo_val, cura_termica=cura_val)
        perdas = calcular_perdas_imediatas(viga_teste, prot_teste, geom, mat)
        linhas_tabela.append({
            "Cenário": nome,
            "fck(5d) [MPa]": round(mat["fck_t0_MPa"], 2),
            "Eci(5d) [GPa]": round(mat["Eci_t0_MPa"] / 1000.0, 2),
            "Eci(28d) [GPa]": round(mat["Eci_28_MPa"] / 1000.0, 2),
            "fctm [MPa]": round(mat["fctm_MPa"], 2),
            "Pi [kN]": round(perdas["Pi_kN"], 2),
            "Perda Elást. [kN]": round(perdas["perda_elastica_kN"], 2),
            "P0 [kN]": round(perdas["P0_kN"], 2),
            "Perda Imed. [%]": round(perdas["perda_imediata_pct"], 2)
        })

    df_resultados = pd.DataFrame(linhas_tabela)
    print("\n=== RESULTADOS DO MÓDULO 1 (VIGA PILOTO 20x50 cm, L = 10 m) ===")
    print(df_resultados.to_string(index=False))
    import math
from dataclasses import dataclass
import pandas as pd

# ==============================================================================
# 1. ESTRUTURAS DE DADOS (FICHAS DE ENTRADA)
# ==============================================================================
@dataclass
class DadosViga:
    b: float          # Base da seção retangular (mm) -> ex: 200 mm
    h: float          # Altura da seção retangular (mm) -> ex: 500 mm
    L: float          # Vão teórico biapoiado (m) -> ex: 10.0 m
    ep: float         # Excentricidade do cabo no meio do vão (mm) -> ex: 150 mm
    g_adic: float     # Carga permanente adicional além do peso próprio (kN/m)
    q: float          # Carga acidental / variável (kN/m)
    psi1: float = 0.4 # Fator de combinação frequente (ELS-F - NBR 6118 Tabela 11.2)
    psi2: float = 0.3 # Fator de combinação quase permanente (ELS-D - NBR 6118 Tabela 11.2)

@dataclass
class DadosProtensao:
    sistema: str      # "Pre-tracao", "Pos-tracao Aderente", "Pos-tracao Nao Aderente"
    Ap: float         # Área total de aço de protensão (mm²)
    fptk: float       # Resistência à tração do aço (MPa)
    fpyk: float       # Tensão de escoamento do aço (MPa)
    Ep: float         # Módulo de elasticidade do aço (MPa)
    t0: float         # Idade de transferência da protensão (dias)
    mu: float = 0.20          # Coeficiente de atrito aparente (1/rad)
    k_atrito: float = 0.002   # Coeficiente de perda parasita (1/m)
    delta_anc: float = 6.0    # Escorregamento da ancoragem (mm)

# ==============================================================================
# 2. PROPRIEDADES GEOMÉTRICAS E ESFORÇOS SOLICITANTES
# ==============================================================================
def calcular_geometria_e_esforcos(viga: DadosViga, peso_especifico: float = 25.0):
    Ac = viga.b * viga.h
    Ic = (viga.b * (viga.h ** 3)) / 12.0
    y_inf = viga.h / 2.0
    y_sup = viga.h / 2.0
    W_inf = Ic / y_inf
    W_sup = Ic / y_sup

    g_pp = (Ac / 1e6) * peso_especifico
    g_total = g_pp + viga.g_adic

    M_pp = (g_pp * (viga.L ** 2)) / 8.0
    M_g = (g_total * (viga.L ** 2)) / 8.0
    M_q = (viga.q * (viga.L ** 2)) / 8.0

    return {
        "Ac_mm2": Ac,
        "Ic_mm4": Ic,
        "W_inf_mm3": W_inf,
        "W_sup_mm3": W_sup,
        "g_pp_kNm": g_pp,
        "M_pp_kNm": M_pp,
        "M_g_kNm": M_g,
        "M_q_kNm": M_q
    }

# ==============================================================================
# 3. MODELOS CONSTITUTIVOS E REOLÓGICOS: NBR 6118 vs. FHWA (GRAYBEAL)
# ==============================================================================
def propriedades_concreto(fck: float, t0: float, modo: str, cura_termica: bool = False):
    """
    Retorna propriedades mecânicas (fck, Eci, fctm) e reológicas (fluência phi e retração eps_cs).
    """
    if modo == "NBR_Extrapolada":
        # Evolução da resistência (NBR 6118 item 12.3.3 - CP V-ARI: s = 0.20)
        s = 0.20
        beta1 = math.exp(s * (1.0 - math.sqrt(28.0 / t0)))
        fck_t0 = beta1 * fck

        # Módulo de elasticidade (NBR 6118 item 8.2.8 - Grupo II)
        Eci_28 = 21500.0 * ((fck / 10.0 + 1.25) ** (1.0 / 3.0))
        Eci_t0 = Eci_28 * ((fck_t0 / fck) ** 0.3)

        # Resistência à tração (NBR 6118 item 8.2.5)
        fctm = 2.12 * math.log(1.0 + 0.11 * fck)
        fctm_t0 = 2.12 * math.log(1.0 + 0.11 * fck_t0)
        fctk_inf = 0.7 * fctm

        # Reologia NBR 6118 (Tabela 8.2 para U=70%, t0=5d, h_fic ~ 14 cm)
        phi_inf = 2.30
        eps_cs = -2.8e-4  # -280 microstrains

    elif modo == "UHPC_FHWA":
        # Evolução da resistência (FHWA-HRT-13-060, Fig. 3, p. 15 - cura 23°C)
        T_cura = 23.0
        t_start = 2.8 / math.sqrt(T_cura)
        fck_t0 = 0.0 if t0 <= t_start else fck * (1.0 - math.exp(-(((t0 - t_start) / 1.0) ** 0.30)))

        # Módulo de elasticidade (FHWA-HRT-13-060, Fig. 7 e 8, p. 20)
        Eci_28 = 3840.0 * math.sqrt(fck)
        Eci_t0 = 3840.0 * math.sqrt(fck_t0)

        # Resistência à tração na 1ª fissuração (FHWA-HRT-13-060, Fig. 6, p. 18)
        coef_tracao = 0.67 if cura_termica else 0.56
        fctm = coef_tracao * math.sqrt(fck)
        fctm_t0 = coef_tracao * math.sqrt(fck_t0)
        fctk_inf = 0.85 * fctm

        # Reologia UHPC (FHWA-HRT-13-060, Tabela 9, p. 26)
        phi_inf = 0.25 if cura_termica else 0.50
        eps_cs = -0.3e-4 if cura_termica else -1.5e-4  # Retração residual após t0

    return {
        "fck_28_MPa": fck,
        "fck_t0_MPa": fck_t0,
        "Eci_28_MPa": Eci_28,
        "Eci_t0_MPa": Eci_t0,
        "fctm_MPa": fctm,
        "fctm_t0_MPa": fctm_t0,
        "fctk_inf_MPa": fctk_inf,
        "phi_inf": phi_inf,
        "eps_cs": eps_cs
    }

# ==============================================================================
# 4. PERDAS IMEDIATAS DE PROTENSÃO
# ==============================================================================
def calcular_perdas_imediatas(viga: DadosViga, prot: DadosProtensao, geom: dict, mat: dict):
    if prot.sistema == "Pre-tracao":
        sigma_pi = min(0.77 * prot.fptk, 0.85 * prot.fpyk)
    else:
        sigma_pi = min(0.74 * prot.fptk, 0.82 * prot.fpyk)

    Pi = (sigma_pi * prot.Ap) / 1000.0

    perda_atrito_kN = 0.0
    perda_anc_kN = 0.0

    if prot.sistema != "Pre-tracao":
        ep_m = viga.ep / 1000.0
        alpha_meio_vao = (4.0 * ep_m) / viga.L
        x_meio_vao = viga.L / 2.0

        fator_atrito = math.exp(-(prot.mu * alpha_meio_vao + prot.k_atrito * x_meio_vao))
        perda_atrito_kN = Pi * (1.0 - fator_atrito)

        p_atrito = perda_atrito_kN / x_meio_vao if x_meio_vao > 0 else 0.0
        if p_atrito > 0:
            x_anc = math.sqrt((prot.Ep * prot.Ap * prot.delta_anc) / (1000.0 * p_atrito))
            if x_anc > x_meio_vao:
                delta_sigma_anc = (2.0 * p_atrito * (x_anc - x_meio_vao) * 1000.0) / prot.Ap
                perda_anc_kN = (delta_sigma_anc * prot.Ap) / 1000.0

    P_apos_atrito_anc = Pi - perda_atrito_kN - perda_anc_kN
    P_N = P_apos_atrito_anc * 1000.0
    M_pp_Nmm = geom["M_pp_kNm"] * 1e6

    sigma_cp = (P_N / geom["Ac_mm2"]) + ((P_N * (viga.ep ** 2)) / geom["Ic_mm4"]) - ((M_pp_Nmm * viga.ep) / geom["Ic_mm4"])
    sigma_cp = max(0.0, sigma_cp)

    alpha_p = prot.Ep / mat["Eci_t0_MPa"]

    if prot.sistema == "Pre-tracao":
        delta_sigma_el = alpha_p * sigma_cp
    elif prot.sistema == "Pos-tracao Aderente":
        delta_sigma_el = 0.5 * alpha_p * sigma_cp
    else:
        delta_sigma_el = 0.5 * (2.0 / 3.0) * alpha_p * sigma_cp

    perda_el_kN = (delta_sigma_el * prot.Ap) / 1000.0
    P0_kN = P_apos_atrito_anc - perda_el_kN

    return {
        "sigma_pi_MPa": sigma_pi,
        "Pi_kN": Pi,
        "perda_atrito_kN": perda_atrito_kN,
        "perda_anc_kN": perda_anc_kN,
        "sigma_cp_t0_MPa": sigma_cp,
        "perda_elastica_kN": perda_el_kN,
        "P0_kN": P0_kN,
        "perda_imediata_pct": ((Pi - P0_kN) / Pi) * 100.0
    }

# ==============================================================================
# 5. MÓDULO 2: PERDAS PROGRESSIVAS (FLUÊNCIA, RETRAÇÃO E RELAXAÇÃO)
# ==============================================================================
def calcular_perdas_progressivas(viga: DadosViga, prot: DadosProtensao, geom: dict, mat: dict, imed: dict):
    """
    Calcula as perdas progressivas pelo processo simplificado da NBR 6118 (item 9.6.3.4.2).
    """
    P0_N = imed["P0_kN"] * 1000.0
    sigma_p0 = P0_N / prot.Ap
    M_g_Nmm = geom["M_g_kNm"] * 1e6

    # Tensão no concreto no nível do cabo devida a P0 e cargas permanentes totais (Mg)
    sigma_c_p0g = (P0_N / geom["Ac_mm2"]) + ((P0_N * (viga.ep ** 2)) / geom["Ic_mm4"]) - ((M_g_Nmm * viga.ep) / geom["Ic_mm4"])
    sigma_c_p0g = max(0.0, sigma_c_p0g)

    # Relaxação pura do aço de relaxação baixa (RB) - NBR 6118 Tabela 8.4 (psi_1000 = 2.5% para 0.7*fptk)
    razao_tensao = sigma_p0 / prot.fptk
    psi_1000 = 0.025 * ((razao_tensao / 0.70) ** 2)  # Ajuste quadrático conforme nível de tensão
    psi_inf = 2.5 * psi_1000                          # Fator de extrapolação t -> infinito (NBR 6118)
    chi = -math.log(max(0.01, 1.0 - psi_inf))
    delta_sigma_pr = chi * sigma_p0

    # Parâmetros da equação acoplada
    alpha_p = prot.Ep / mat["Eci_28_MPa"]
    rho_p = prot.Ap / geom["Ac_mm2"]
    phi = mat["phi_inf"]
    eps_cs = abs(mat["eps_cs"])

    numerador = (eps_cs * prot.Ep) + (alpha_p * sigma_c_p0g * phi) + delta_sigma_pr
    denominador = 1.0 + alpha_p * rho_p * (1.0 + (geom["Ac_mm2"] * (viga.ep ** 2)) / geom["Ic_mm4"]) * (1.0 + 0.8 * phi)

    delta_sigma_csr = numerador / denominador
    perda_prog_kN = (delta_sigma_csr * prot.Ap) / 1000.0
    P_inf_kN = imed["P0_kN"] - perda_prog_kN

    return {
        "sigma_c_p0g_MPa": sigma_c_p0g,
        "perda_retracao_isolada_MPa": eps_cs * prot.Ep,
        "perda_fluencia_isolada_MPa": alpha_p * sigma_c_p0g * phi,
        "perda_relaxacao_isolada_MPa": delta_sigma_pr,
        "delta_sigma_csr_MPa": delta_sigma_csr,
        "perda_progressiva_kN": perda_prog_kN,
        "perda_progressiva_pct": (perda_prog_kN / imed["Pi_kN"]) * 100.0,
        "P_inf_kN": P_inf_kN,
        "perda_total_pct": ((imed["Pi_kN"] - P_inf_kN) / imed["Pi_kN"]) * 100.0
    }

# ==============================================================================
# 6. MÓDULO 2: VERIFICAÇÃO DE TENSÕES NORMAIS E ESTADOS LIMITES DE SERVIÇO (ELS)
# ==============================================================================
def verificar_tensoes_els(viga: DadosViga, geom: dict, mat: dict, imed: dict, prog: dict):
    """
    Verifica tensões nas fibras superior e inferior:
      - Convenção: (+) Compressão | (-) Tração
      - Etapa 1: Ato da protensão (t0) -> P0 + M_pp
      - Etapa 2: Serviço (t_inf) -> P_inf + M_g + psi * M_q (ELS-D e ELS-F)
    """
    Ac = geom["Ac_mm2"]
    W_sup = geom["W_sup_mm3"]
    W_inf = geom["W_inf_mm3"]

    # --- ETAPA 1: ATO DA PROTENSÃO (t0) ---
    P0_N = imed["P0_kN"] * 1000.0
    M_pp_Nmm = geom["M_pp_kNm"] * 1e6

    sigma_sup_t0 = (P0_N / Ac) - ((P0_N * viga.ep) / W_sup) + (M_pp_Nmm / W_sup)
    sigma_inf_t0 = (P0_N / Ac) + ((P0_N * viga.ep) / W_inf) - (M_pp_Nmm / W_inf)

    lim_comp_t0 = 0.70 * mat["fck_t0_MPa"]
    lim_trac_t0 = -1.20 * mat["fctm_t0_MPa"]
    status_t0 = "OK" if (sigma_inf_t0 <= lim_comp_t0 and sigma_sup_t0 >= lim_trac_t0) else "ALERTA"

    # --- ETAPA 2: SERVIÇO EM TEMPO INFINITO (t_inf) ---
    P_inf_N = prog["P_inf_kN"] * 1000.0
    M_g_Nmm = geom["M_g_kNm"] * 1e6
    M_q_Nmm = geom["M_q_kNm"] * 1e6

    # Combinação Quase Permanente (ELS-D: M_g + psi2 * M_q)
    M_qp_Nmm = M_g_Nmm + viga.psi2 * M_q_Nmm
    sigma_inf_els_d = (P_inf_N / Ac) + ((P_inf_N * viga.ep) / W_inf) - (M_qp_Nmm / W_inf)

    # Combinação Frequente (ELS-F: M_g + psi1 * M_q)
    M_freq_Nmm = M_g_Nmm + viga.psi1 * M_q_Nmm
    sigma_sup_els_f = (P_inf_N / Ac) - ((P_inf_N * viga.ep) / W_sup) + (M_freq_Nmm / W_sup)
    sigma_inf_els_f = (P_inf_N / Ac) + ((P_inf_N * viga.ep) / W_inf) - (M_freq_Nmm / W_inf)

    lim_trac_els_f = -mat["fctk_inf_MPa"]
    status_els_d = "OK (Comprimida)" if sigma_inf_els_d >= 0.0 else "Descomprimida"
    status_els_f = "OK (Sem fissura)" if sigma_inf_els_f >= lim_trac_els_f else "Fissura"

    return {
        "sigma_sup_t0_MPa": sigma_sup_t0,
        "sigma_inf_t0_MPa": sigma_inf_t0,
        "lim_comp_t0_MPa": lim_comp_t0,
        "status_t0": status_t0,
        "sigma_inf_ELS_D_MPa": sigma_inf_els_d,
        "status_ELS_D": status_els_d,
        "sigma_sup_ELS_F_MPa": sigma_sup_els_f,
        "sigma_inf_ELS_F_MPa": sigma_inf_els_f,
        "lim_trac_ELS_F_MPa": lim_trac_els_f,
        "status_ELS_F": status_els_f
    }

# ==============================================================================
# 7. BLOCO DE TESTE RÁPIDO (MÓDULOS 1 + 2)
# ==============================================================================
if __name__ == "__main__":
    viga_teste = DadosViga(b=200, h=500, L=10.0, ep=150, g_adic=2.0, q=4.0)
    prot_teste = DadosProtensao(sistema="Pre-tracao", Ap=296.1, fptk=1900, fpyk=1710, Ep=195000, t0=5.0)
    geom = calcular_geometria_e_esforcos(viga_teste)

    cenarios = [
        ("1. C90 (NBR 6118)", 90.0, "NBR_Extrapolada", False),
        ("2. UHPC 150 (NBR Extrapolada)", 150.0, "NBR_Extrapolada", False),
        ("3. UHPC 150 (FHWA Graybeal)", 150.0, "UHPC_FHWA", False),
    ]

    linhas_perdas = []
    linhas_els = []

    for nome, fck_val, modo_val, cura_val in cenarios:
        mat = propriedades_concreto(fck=fck_val, t0=prot_teste.t0, modo=modo_val, cura_termica=cura_val)
        imed = calcular_perdas_imediatas(viga_teste, prot_teste, geom, mat)
        prog = calcular_perdas_progressivas(viga_teste, prot_teste, geom, mat, imed)
        els = verificar_tensoes_els(viga_teste, geom, mat, imed, prog)

        linhas_perdas.append({
            "Cenário": nome,
            "Pi [kN]": round(imed["Pi_kN"], 2),
            "P0 [kN]": round(imed["P0_kN"], 2),
            "Perda Prog. [kN]": round(prog["perda_progressiva_kN"], 2),
            "Perda Prog. [%]": round(prog["perda_progressiva_pct"], 2),
            "P_inf [kN]": round(prog["P_inf_kN"], 2),
            "Perda Total [%]": round(prog["perda_total_pct"], 2)
        })

        linhas_els.append({
            "Cenário": nome,
            "σ_sup(t0) [MPa]": round(els["sigma_sup_t0_MPa"], 2),
            "σ_inf(t0) [MPa]": round(els["sigma_inf_t0_MPa"], 2),
            "σ_inf(ELS-D) [MPa]": round(els["sigma_inf_ELS_D_MPa"], 2),
            "Status ELS-D": els["status_ELS_D"],
            "σ_inf(ELS-F) [MPa]": round(els["sigma_inf_ELS_F_MPa"], 2),
            "Limite Tração [MPa]": round(els["lim_trac_ELS_F_MPa"], 2),
            "Status ELS-F": els["status_ELS_F"]
        })

    print("\n=== TABELA 1: PERDAS DE PROTENSÃO (IMEDIATAS + PROGRESSIVAS) ===")
    print(pd.DataFrame(linhas_perdas).to_string(index=False))

    print("\n=== TABELA 2: VERIFICAÇÃO DE TENSÕES E SERVIÇO (ELS) ===")
    print(pd.DataFrame(linhas_els).to_string(index=False))
    import math
from dataclasses import dataclass
import numpy as np
import pandas as pd

# ==============================================================================
# 1. ESTRUTURAS DE DADOS (FICHAS DE ENTRADA)
# ==============================================================================
@dataclass
class DadosViga:
    b: float          # Base da seção retangular (mm) -> ex: 200 mm
    h: float          # Altura da seção retangular (mm) -> ex: 500 mm
    L: float          # Vão teórico biapoiado (m) -> ex: 10.0 m
    ep: float         # Excentricidade do cabo no meio do vão (mm) -> ex: 150 mm
    g_adic: float     # Carga permanente adicional além do peso próprio (kN/m)
    q: float          # Carga acidental / variável (kN/m)
    psi1: float = 0.4 # Fator de combinação frequente (ELS-F - NBR 6118 Tabela 11.2)
    psi2: float = 0.3 # Fator de combinação quase permanente (ELS-D - NBR 6118 Tabela 11.2)

@dataclass
class DadosProtensao:
    sistema: str      # "Pre-tracao", "Pos-tracao Aderente", "Pos-tracao Nao Aderente"
    Ap: float         # Área total de aço de protensão (mm²)
    fptk: float       # Resistência à tração do aço (MPa)
    fpyk: float       # Tensão de escoamento do aço (MPa)
    Ep: float         # Módulo de elasticidade do aço (MPa)
    t0: float         # Idade de transferência da protensão (dias)
    mu: float = 0.20          # Coeficiente de atrito aparente (1/rad)
    k_atrito: float = 0.002   # Coeficiente de perda parasita (1/m)
    delta_anc: float = 6.0    # Escorregamento da ancoragem (mm)

# ==============================================================================
# 2. PROPRIEDADES GEOMÉTRICAS E ESFORÇOS SOLICITANTES
# ==============================================================================
def calcular_geometria_e_esforcos(viga: DadosViga, peso_especifico: float = 25.0):
    Ac = viga.b * viga.h
    Ic = (viga.b * (viga.h ** 3)) / 12.0
    y_inf = viga.h / 2.0
    y_sup = viga.h / 2.0
    W_inf = Ic / y_inf
    W_sup = Ic / y_sup
    dp = (viga.h / 2.0) + viga.ep  # Altura útil do cabo (distância da borda superior ao CG do aço)

    g_pp = (Ac / 1e6) * peso_especifico
    g_total = g_pp + viga.g_adic

    M_pp = (g_pp * (viga.L ** 2)) / 8.0
    M_g = (g_total * (viga.L ** 2)) / 8.0
    M_q = (viga.q * (viga.L ** 2)) / 8.0
    M_sd = 1.4 * M_g + 1.4 * M_q  # Momento solicitante de cálculo no ELU (NBR 6118)

    return {
        "Ac_mm2": Ac,
        "Ic_mm4": Ic,
        "W_inf_mm3": W_inf,
        "W_sup_mm3": W_sup,
        "dp_mm": dp,
        "g_pp_kNm": g_pp,
        "M_pp_kNm": M_pp,
        "M_g_kNm": M_g,
        "M_q_kNm": M_q,
        "M_sd_kNm": M_sd
    }

# ==============================================================================
# 3. MODELOS CONSTITUTIVOS E REOLÓGICOS: NBR 6118 vs. FHWA (GRAYBEAL)
# ==============================================================================
def propriedades_concreto(fck: float, t0: float, modo: str, cura_termica: bool = False, fct_res_uhpc: float = 8.0):
    """
    Retorna propriedades mecânicas, reológicas e pós-fissuração.
    fct_res_uhpc: resistência característica residual à tração pós-fissuração das fibras (MPa).
                  FHWA-HRT-13-060 Tabela 12 indica 9.7 a 15.9 MPa (8.0 MPa é valor conservador).
    """
    if modo == "NBR_Extrapolada":
        s = 0.20
        beta1 = math.exp(s * (1.0 - math.sqrt(28.0 / t0)))
        fck_t0 = beta1 * fck

        Eci_28 = 21500.0 * ((fck / 10.0 + 1.25) ** (1.0 / 3.0))
        Eci_t0 = Eci_28 * ((fck_t0 / fck) ** 0.3)

        fctm = 2.12 * math.log(1.0 + 0.11 * fck)
        fctm_t0 = 2.12 * math.log(1.0 + 0.11 * fck_t0)
        fctk_inf = 0.7 * fctm

        phi_inf = 2.30
        eps_cs = -2.8e-4
        fct_pos_fissura = 0.0  # NBR 6118 despreza tração do concreto no ELU

    elif modo == "UHPC_FHWA":
        T_cura = 23.0
        t_start = 2.8 / math.sqrt(T_cura)
        fck_t0 = 0.0 if t0 <= t_start else fck * (1.0 - math.exp(-(((t0 - t_start) / 1.0) ** 0.30)))

        Eci_28 = 3840.0 * math.sqrt(fck)
        Eci_t0 = 3840.0 * math.sqrt(fck_t0)

        coef_tracao = 0.67 if cura_termica else 0.56
        fctm = coef_tracao * math.sqrt(fck)
        fctm_t0 = coef_tracao * math.sqrt(fck_t0)
        fctk_inf = 0.85 * fctm

        phi_inf = 0.25 if cura_termica else 0.50
        eps_cs = -0.3e-4 if cura_termica else -1.5e-4
        fct_pos_fissura = fct_res_uhpc  # Contribuição das fibras metálicas no ELU

    return {
        "modo": modo,
        "fck_28_MPa": fck,
        "fck_t0_MPa": fck_t0,
        "Eci_28_MPa": Eci_28,
        "Eci_t0_MPa": Eci_t0,
        "fctm_MPa": fctm,
        "fctm_t0_MPa": fctm_t0,
        "fctk_inf_MPa": fctk_inf,
        "phi_inf": phi_inf,
        "eps_cs": eps_cs,
        "fct_pos_fissura_MPa": fct_pos_fissura
    }

# ==============================================================================
# 4. PERDAS IMEDIATAS DE PROTENSÃO
# ==============================================================================
def calcular_perdas_imediatas(viga: DadosViga, prot: DadosProtensao, geom: dict, mat: dict):
    if prot.sistema == "Pre-tracao":
        sigma_pi = min(0.77 * prot.fptk, 0.85 * prot.fpyk)
    else:
        sigma_pi = min(0.74 * prot.fptk, 0.82 * prot.fpyk)

    Pi = (sigma_pi * prot.Ap) / 1000.0
    perda_atrito_kN = 0.0
    perda_anc_kN = 0.0

    if prot.sistema != "Pre-tracao":
        ep_m = viga.ep / 1000.0
        alpha_meio_vao = (4.0 * ep_m) / viga.L
        x_meio_vao = viga.L / 2.0

        fator_atrito = math.exp(-(prot.mu * alpha_meio_vao + prot.k_atrito * x_meio_vao))
        perda_atrito_kN = Pi * (1.0 - fator_atrito)

        p_atrito = perda_atrito_kN / x_meio_vao if x_meio_vao > 0 else 0.0
        if p_atrito > 0:
            x_anc = math.sqrt((prot.Ep * prot.Ap * prot.delta_anc) / (1000.0 * p_atrito))
            if x_anc > x_meio_vao:
                delta_sigma_anc = (2.0 * p_atrito * (x_anc - x_meio_vao) * 1000.0) / prot.Ap
                perda_anc_kN = (delta_sigma_anc * prot.Ap) / 1000.0

    P_apos_atrito_anc = Pi - perda_atrito_kN - perda_anc_kN
    P_N = P_apos_atrito_anc * 1000.0
    M_pp_Nmm = geom["M_pp_kNm"] * 1e6

    sigma_cp = (P_N / geom["Ac_mm2"]) + ((P_N * (viga.ep ** 2)) / geom["Ic_mm4"]) - ((M_pp_Nmm * viga.ep) / geom["Ic_mm4"])
    sigma_cp = max(0.0, sigma_cp)

    alpha_p = prot.Ep / mat["Eci_t0_MPa"]

    if prot.sistema == "Pre-tracao":
        delta_sigma_el = alpha_p * sigma_cp
    elif prot.sistema == "Pos-tracao Aderente":
        delta_sigma_el = 0.5 * alpha_p * sigma_cp
    else:
        delta_sigma_el = 0.5 * (2.0 / 3.0) * alpha_p * sigma_cp

    perda_el_kN = (delta_sigma_el * prot.Ap) / 1000.0
    P0_kN = P_apos_atrito_anc - perda_el_kN

    return {
        "sigma_pi_MPa": sigma_pi,
        "Pi_kN": Pi,
        "perda_atrito_kN": perda_atrito_kN,
        "perda_anc_kN": perda_anc_kN,
        "sigma_cp_t0_MPa": sigma_cp,
        "perda_elastica_kN": perda_el_kN,
        "P0_kN": P0_kN,
        "perda_imediata_pct": ((Pi - P0_kN) / Pi) * 100.0
    }

# ==============================================================================
# 5. PERDAS PROGRESSIVAS (FLUÊNCIA, RETRAÇÃO E RELAXAÇÃO)
# ==============================================================================
def calcular_perdas_progressivas(viga: DadosViga, prot: DadosProtensao, geom: dict, mat: dict, imed: dict):
    P0_N = imed["P0_kN"] * 1000.0
    sigma_p0 = P0_N / prot.Ap
    M_g_Nmm = geom["M_g_kNm"] * 1e6

    sigma_c_p0g = (P0_N / geom["Ac_mm2"]) + ((P0_N * (viga.ep ** 2)) / geom["Ic_mm4"]) - ((M_g_Nmm * viga.ep) / geom["Ic_mm4"])
    sigma_c_p0g = max(0.0, sigma_c_p0g)

    razao_tensao = sigma_p0 / prot.fptk
    psi_1000 = 0.025 * ((razao_tensao / 0.70) ** 2)
    psi_inf = 2.5 * psi_1000
    chi = -math.log(max(0.01, 1.0 - psi_inf))
    delta_sigma_pr = chi * sigma_p0

    alpha_p = prot.Ep / mat["Eci_28_MPa"]
    rho_p = prot.Ap / geom["Ac_mm2"]
    phi = mat["phi_inf"]
    eps_cs = abs(mat["eps_cs"])

    numerador = (eps_cs * prot.Ep) + (alpha_p * sigma_c_p0g * phi) + delta_sigma_pr
    denominador = 1.0 + alpha_p * rho_p * (1.0 + (geom["Ac_mm2"] * (viga.ep ** 2)) / geom["Ic_mm4"]) * (1.0 + 0.8 * phi)

    delta_sigma_csr = numerador / denominador
    perda_prog_kN = (delta_sigma_csr * prot.Ap) / 1000.0
    P_inf_kN = imed["P0_kN"] - perda_prog_kN

    return {
        "sigma_c_p0g_MPa": sigma_c_p0g,
        "delta_sigma_csr_MPa": delta_sigma_csr,
        "perda_progressiva_kN": perda_prog_kN,
        "perda_progressiva_pct": (perda_prog_kN / imed["Pi_kN"]) * 100.0,
        "P_inf_kN": P_inf_kN,
        "perda_total_pct": ((imed["Pi_kN"] - P_inf_kN) / imed["Pi_kN"]) * 100.0
    }

# ==============================================================================
# 6. VERIFICAÇÃO DE TENSÕES NORMAIS E ESTADOS LIMITES DE SERVIÇO (ELS)
# ==============================================================================
def verificar_tensoes_els(viga: DadosViga, geom: dict, mat: dict, imed: dict, prog: dict):
    Ac = geom["Ac_mm2"]
    W_sup = geom["W_sup_mm3"]
    W_inf = geom["W_inf_mm3"]

    P0_N = imed["P0_kN"] * 1000.0
    M_pp_Nmm = geom["M_pp_kNm"] * 1e6

    sigma_sup_t0 = (P0_N / Ac) - ((P0_N * viga.ep) / W_sup) + (M_pp_Nmm / W_sup)
    sigma_inf_t0 = (P0_N / Ac) + ((P0_N * viga.ep) / W_inf) - (M_pp_Nmm / W_inf)

    lim_comp_t0 = 0.70 * mat["fck_t0_MPa"]
    lim_trac_t0 = -1.20 * mat["fctm_t0_MPa"]
    status_t0 = "OK" if (sigma_inf_t0 <= lim_comp_t0 and sigma_sup_t0 >= lim_trac_t0) else "ALERTA"

    P_inf_N = prog["P_inf_kN"] * 1000.0
    M_g_Nmm = geom["M_g_kNm"] * 1e6
    M_q_Nmm = geom["M_q_kNm"] * 1e6

    M_qp_Nmm = M_g_Nmm + viga.psi2 * M_q_Nmm
    sigma_inf_els_d = (P_inf_N / Ac) + ((P_inf_N * viga.ep) / W_inf) - (M_qp_Nmm / W_inf)

    M_freq_Nmm = M_g_Nmm + viga.psi1 * M_q_Nmm
    sigma_sup_els_f = (P_inf_N / Ac) - ((P_inf_N * viga.ep) / W_sup) + (M_freq_Nmm / W_sup)
    sigma_inf_els_f = (P_inf_N / Ac) + ((P_inf_N * viga.ep) / W_inf) - (M_freq_Nmm / W_inf)

    lim_trac_els_f = -mat["fctk_inf_MPa"]
    status_els_d = "OK (Comprimida)" if sigma_inf_els_d >= 0.0 else "Descomprimida"
    status_els_f = "OK (Sem fissura)" if sigma_inf_els_f >= lim_trac_els_f else "Fissura"

    return {
        "sigma_sup_t0_MPa": sigma_sup_t0,
        "sigma_inf_t0_MPa": sigma_inf_t0,
        "lim_comp_t0_MPa": lim_comp_t0,
        "status_t0": status_t0,
        "sigma_inf_ELS_D_MPa": sigma_inf_els_d,
        "status_ELS_D": status_els_d,
        "sigma_sup_ELS_F_MPa": sigma_sup_els_f,
        "sigma_inf_ELS_F_MPa": sigma_inf_els_f,
        "lim_trac_ELS_F_MPa": lim_trac_els_f,
        "status_ELS_F": status_els_f
    }

# ==============================================================================
# 7. MÓDULO 3: ESTADO LIMITE ÚLTIMO (ELU À FLEXÃO - NBR 6118 vs. UHPC FIBRAS)
# ==============================================================================
def calcular_elu_flexao(viga: DadosViga, prot: DadosProtensao, geom: dict, mat: dict, prog: dict):
    """
    Calcula o Momento Resistente de Cálculo (MRd) por equilíbrio iterativo/vetorial
    da seção transversal (sum Fx = 0) usando NumPy.
    """
    fck = mat["fck_28_MPa"]
    fcd = fck / 1.4  # Coeficiente de ponderação do concreto gamma_c = 1.4
    dp = geom["dp_mm"]

    # Parâmetros do diagrama retangular simplificado de compressão
    if mat["modo"] == "NBR_Extrapolada":
        # NBR 6118 item 17.2.2 (Grupo II: fck > 50 MPa)
        lam = 0.8 - (fck - 50.0) / 400.0
        eta_c = max(0.50, 1.0 - (fck - 50.0) / 200.0)
        alpha_cc = 0.85
        eps_cu = (2.6 + 35.0 * (((90.0 - min(90.0, fck)) / 100.0) ** 4)) / 1000.0
        fctu_d = 0.0  # Sem resistência à tração no ELU
    else:
        # Modelo UHPC com fibras (FHWA-HRT-13-060 / UHPFRC)
        lam = 0.80
        eta_c = 1.0
        alpha_cc = 0.85
        eps_cu = 3.5 / 1000.0  # Maior capacidade de deformação última devido ao confinamento das fibras
        fctu_d = mat["fct_pos_fissura_MPa"] / 1.35  # Resistência residual de cálculo das fibras (gamma_cf = 1.35)

    sigma_cd = alpha_cc * eta_c * fcd

    # Propriedades de cálculo do aço de protensão (gamma_s = 1.15)
    fpyd = prot.fpyk / 1.15
    fptd = prot.fptk / 1.15
    eps_pyd = fpyd / prot.Ep
    eps_pud = 0.010  # Deformação plástica última limite do aço protendido (10‰ - NBR 6118)

    # Deformação de pré-alongamento do aço (Delta_eps_p)
    P_inf_N = prog["P_inf_kN"] * 1000.0
    sigma_p_inf = P_inf_N / prot.Ap
    sigma_cp_inf = (P_inf_N / geom["Ac_mm2"]) + ((P_inf_N * (viga.ep ** 2)) / geom["Ic_mm4"])
    delta_eps_p = (sigma_p_inf / prot.Ep) + (max(0.0, sigma_cp_inf) / mat["Eci_28_MPa"])

    # Varredura vetorial com NumPy para encontrar a profundidade exata da Linha Neutra x (mm)
    x_grid = np.linspace(1.0, viga.h - 1.0, 5000)

    # Deformação de flexão no nível do cabo (Domínios 2, 3 e 4)
    # Limita a deformação da fibra mais comprimida a eps_cu e do aço a eps_pud
    eps_pd_grid = eps_cu * ((dp - x_grid) / x_grid)
    eps_pd_grid = np.clip(eps_pd_grid, -0.002, eps_pud - delta_eps_p)

    # Para pós-tração não aderente, o acréscimo de tensão no cabo é reduzido (NBR 6118 item 17.2.4.1)
    if prot.sistema == "Pos-tracao Nao Aderente":
        sigma_pd_grid = np.minimum(fpyd, sigma_p_inf + 70.0)
    else:
        eps_p_total = delta_eps_p + eps_pd_grid
        # Diagrama tensão-deformação bilinear do aço de protensão
        sigma_pd_grid = np.where(
            eps_p_total <= eps_pyd,
            eps_p_total * prot.Ep,
            fpyd + ((fptd - fpyd) / max(1e-5, (eps_pud - eps_pyd))) * (eps_p_total - eps_pyd)
        )
        sigma_pd_grid = np.clip(sigma_pd_grid, 0.0, fptd)

    # Resultantes de força (em N) ao longo da grade de x
    R_cc = sigma_cd * viga.b * (lam * x_grid)                     # Compressão no concreto
    R_sp = sigma_pd_grid * prot.Ap                                # Tração no aço protendido
    R_tf = fctu_d * viga.b * np.maximum(0.0, viga.h - x_grid)     # Tração pós-fissuração nas fibras (UHPC)

    # Encontra o índice onde |R_cc - (R_sp + R_tf)| é mínimo
    erro_equilibrio = np.abs(R_cc - (R_sp + R_tf))
    idx_sol = int(np.argmin(erro_equilibrio))

    x_sol = float(x_grid[idx_sol])
    R_cc_sol = float(R_cc[idx_sol])
    R_sp_sol = float(R_sp[idx_sol])
    R_tf_sol = float(R_tf[idx_sol])
    sigma_pd_sol = float(sigma_pd_grid[idx_sol])

    # Cálculo do Momento Resistente MRd (N.mm -> kN.m dividindo por 1e6)
    M_rd_Nmm = (
        R_sp_sol * dp
        + R_tf_sol * ((viga.h + x_sol) / 2.0)
        - R_cc_sol * ((lam * x_sol) / 2.0)
    )
    M_rd_kNm = M_rd_Nmm / 1e6
    M_sd_kNm = geom["M_sd_kNm"]
    fator_seguranca = M_rd_kNm / M_sd_kNm if M_sd_kNm > 0 else 99.9

    # Parcela percentual do momento resistente garantida pelas fibras
    M_fibras_kNm = (R_tf_sol * (((viga.h + x_sol) / 2.0) - ((lam * x_sol) / 2.0))) / 1e6
    contrib_fibras_pct = (M_fibras_kNm / M_rd_kNm) * 100.0 if M_rd_kNm > 0 else 0.0

    # Identificação do Domínio de Deformação (NBR 6118)
    relacao_x_d = x_sol / dp
    if relacao_x_d <= 0.259:
        dominio = "Domínio 2 (Dúctil)"
    elif relacao_x_d <= 0.628:
        dominio = "Domínio 3 (Dúctil)"
    else:
        dominio = "Domínio 4 (Frágil)"

    return {
        "x_LN_mm": x_sol,
        "x_sobre_dp": relacao_x_d,
        "dominio": dominio,
        "sigma_pd_MPa": sigma_pd_sol,
        "R_sp_kN": R_sp_sol / 1000.0,
        "R_tf_fibras_kN": R_tf_sol / 1000.0,
        "contrib_fibras_pct": contrib_fibras_pct,
        "M_sd_kNm": M_sd_kNm,
        "M_rd_kNm": M_rd_kNm,
        "FS_ELU": fator_seguranca,
        "status_ELU": "OK (Resiste)" if M_rd_kNm >= M_sd_kNm else "INSUFICIENTE"
    }

# ==============================================================================
# 8. BLOCO DE TESTE RÁPIDO (MÓDULOS 1 + 2 + 3)
# ==============================================================================
if __name__ == "__main__":
    viga_teste = DadosViga(b=200, h=500, L=10.0, ep=150, g_adic=2.0, q=4.0)
    prot_teste = DadosProtensao(sistema="Pre-tracao", Ap=296.1, fptk=1900, fpyk=1710, Ep=195000, t0=5.0)
    geom = calcular_geometria_e_esforcos(viga_teste)

    cenarios = [
        ("1. C90 (NBR 6118)", 90.0, "NBR_Extrapolada", False),
        ("2. UHPC 150 (NBR Extrapolada)", 150.0, "NBR_Extrapolada", False),
        ("3. UHPC 150 (FHWA + Fibras)", 150.0, "UHPC_FHWA", False),
    ]

    linhas_elu = []
    for nome, fck_val, modo_val, cura_val in cenarios:
        mat = propriedades_concreto(fck=fck_val, t0=prot_teste.t0, modo=modo_val, cura_termica=cura_val)
        imed = calcular_perdas_imediatas(viga_teste, prot_teste, geom, mat)
        prog = calcular_perdas_progressivas(viga_teste, prot_teste, geom, mat, imed)
        elu = calcular_elu_flexao(viga_teste, prot_teste, geom, mat, prog)

        linhas_elu.append({
            "Cenário": nome,
            "x_LN [mm]": round(elu["x_LN_mm"], 1),
            "Domínio": elu["dominio"],
            "F_aço [kN]": round(elu["R_sp_kN"], 1),
            "F_fibras [kN]": round(elu["R_tf_fibras_kN"], 1),
            "Contrib. Fibras": f"{round(elu['contrib_fibras_pct'], 1)}%",
            "MSd [kN.m]": round(elu["M_sd_kNm"], 1),
            "MRd [kN.m]": round(elu["M_rd_kNm"], 1),
            "FS (MRd/MSd)": round(elu["FS_ELU"], 2),
            "Status ELU": elu["status_ELU"]
        })

    print("\n=== TABELA 3: ESTADO LIMITE ÚLTIMO (ELU À FLEXÃO) ===")
    print(pd.DataFrame(linhas_elu).to_string(index=False))