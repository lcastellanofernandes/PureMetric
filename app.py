import re
import json
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from google import genai
from PIL import Image

st.set_page_config(page_title="Analisador de Redes Sociais", layout="wide")

# ---------------------------------------------------------
# CONFIGURAÇÃO DO GEMINI
# ---------------------------------------------------------
GEMINI_API_KEY = st.secrets.get("GEMINI_API_KEY", "")
gemini_client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None


# ---------------------------------------------------------
# DETECÇÃO DE PLATAFORMA PELO LINK
# ---------------------------------------------------------
def detectar_plataforma(link: str) -> str:
    link = link.lower()
    if "instagram.com" in link:
        return "Instagram"
    if "linkedin.com" in link:
        return "LinkedIn"
    if "tiktok.com" in link:
        return "TikTok"
    if "pinterest.com" in link:
        return "Pinterest"
    return "Desconhecida"


def extrair_usuario(link: str) -> str:
    match = re.search(r"(?:instagram|tiktok|pinterest)\.com/(@?[\w\.\-]+)", link)
    if match:
        return match.group(1).replace("@", "")
    match = re.search(r"linkedin\.com/(?:in|company)/([\w\-]+)", link)
    if match:
        return match.group(1)
    return "perfil"


# ---------------------------------------------------------
# EXTRAÇÃO DE DADOS DO PRINT VIA GEMINI
# ---------------------------------------------------------
def extrair_dados_print(imagem: Image.Image, plataforma: str) -> dict:
    prompt = f"""
    Você está vendo um print de tela de estatísticas/insights do {plataforma}.
    Extraia os seguintes números, se estiverem visíveis na imagem.
    Responda APENAS com um JSON válido, sem texto adicional, no formato:

    {{
      "seguidores": <número inteiro ou null>,
      "posts": <número inteiro de posts/publicações no período ou null>,
      "media_likes": <número inteiro ou null>,
      "media_comentarios": <número inteiro ou null>,
      "media_compartilhamentos": <número inteiro ou null>,
      "cliques_bio": <número inteiro ou null>
    }}

    Se algum valor não aparecer na imagem, use null. Não invente números.
    """

    resposta = gemini_client.models.generate_content(
        model="gemini-2.5-flash-lite",
        contents=[prompt, imagem],
    )
    texto = resposta.text.strip()

    # Remove possíveis blocos de código (```json ... ```)
    texto = re.sub(r"^```(?:json)?|```$", "", texto, flags=re.MULTILINE).strip()

    try:
        return json.loads(texto)
    except json.JSONDecodeError:
        st.warning("Não consegui interpretar todos os dados do print automaticamente. Preencha manualmente abaixo.")
        return {}


# ---------------------------------------------------------
# BENCHMARKS DE ENGAJAMENTO POR PLATAFORMA (referência geral)
# ---------------------------------------------------------
BENCHMARKS = {
    "Instagram": {"bom": 3.0, "medio": 1.0},
    "TikTok": {"bom": 6.0, "medio": 2.5},
    "LinkedIn": {"bom": 2.0, "medio": 0.7},
    "Pinterest": {"bom": 1.5, "medio": 0.5},
}

CALENDARIOS = {
    "Instagram": [
        ("Segunda", "Reels educativo (dica rápida do nicho)"),
        ("Terça", "Carrossel com lista/tutorial"),
        ("Quarta", "Stories interativo (enquete/pergunta)"),
        ("Quinta", "Reels de bastidores ou tendência"),
        ("Sexta", "Post de prova social (depoimento/case)"),
        ("Sábado", "Conteúdo leve/entretenimento"),
        ("Domingo", "Repost ou recapitulação da semana"),
    ],
    "TikTok": [
        ("Segunda", "Vídeo de tendência adaptado ao nicho"),
        ("Terça", "Tutorial rápido (15-30s)"),
        ("Quarta", "Vídeo de bastidores"),
        ("Quinta", "Resposta a comentário/duetos"),
        ("Sexta", "Conteúdo de entretenimento/humor"),
        ("Sábado", "Vídeo educativo mais longo"),
        ("Domingo", "Compilado/melhores momentos"),
    ],
    "LinkedIn": [
        ("Segunda", "Post de opinião/tendência do mercado"),
        ("Terça", "Estudo de caso ou resultado"),
        ("Quarta", "Carrossel educativo"),
        ("Quinta", "Bastidores da empresa/equipe"),
        ("Sexta", "Reflexão pessoal/lição aprendida"),
    ],
    "Pinterest": [
        ("Segunda", "Pin de inspiração (imagem vertical)"),
        ("Quarta", "Infográfico educativo"),
        ("Sexta", "Pin com link para blog/produto"),
        ("Domingo", "Pin de tendência sazonal"),
    ],
}

# ---------------------------------------------------------
# ESTADO DA SESSÃO (para guardar dados extraídos do print)
# ---------------------------------------------------------
if "dados_extraidos" not in st.session_state:
    st.session_state.dados_extraidos = {}

# ---------------------------------------------------------
# 1. ENTRADA DO LINK
# ---------------------------------------------------------
st.title("📊 Analisador de Redes Sociais")
st.write("Cole o link do perfil, envie um print das estatísticas e gere um relatório completo.")

link = st.text_input("Link do perfil (Instagram, LinkedIn, TikTok ou Pinterest)")

plataforma = "Desconhecida"
usuario = ""
if link:
    plataforma = detectar_plataforma(link)
    usuario = extrair_usuario(link)
    if plataforma == "Desconhecida":
        st.error("Não consegui identificar a rede social. Verifique o link.")
    else:
        st.success(f"Rede identificada: **{plataforma}** | Perfil: **@{usuario}**")

st.divider()

# ---------------------------------------------------------
# 2. UPLOAD DO PRINT (EXTRAÇÃO AUTOMÁTICA VIA GEMINI)
# ---------------------------------------------------------
st.header("1. Print das estatísticas (opcional)")
st.caption("Envie um ou mais prints das telas de Insights/Estatísticas da sua conta (ex: visão geral, alcance, cliques no link). O app vai combinar os dados de todos eles.")

prints_upload = st.file_uploader(
    "Prints de tela", type=["png", "jpg", "jpeg"], accept_multiple_files=True
)

if prints_upload:
    cols = st.columns(min(len(prints_upload), 4))
    for i, arquivo in enumerate(prints_upload):
        with cols[i % len(cols)]:
            st.image(Image.open(arquivo), caption=arquivo.name, width=200)

    if st.button("🔍 Extrair dados dos prints"):
        if not GEMINI_API_KEY:
            st.error("Chave de API do Gemini não configurada em .streamlit/secrets.toml.")
        else:
            dados_combinados = {}
            with st.spinner(f"Lendo {len(prints_upload)} print(s) com o Gemini..."):
                for arquivo in prints_upload:
                    imagem = Image.open(arquivo)
                    dados = extrair_dados_print(imagem, plataforma if plataforma != "Desconhecida" else "rede social")
                    for chave, valor in dados.items():
                        # Mantém o primeiro valor não nulo encontrado para cada campo
                        if valor is not None and dados_combinados.get(chave) is None:
                            dados_combinados[chave] = valor

            st.session_state.dados_extraidos = dados_combinados
            st.success(f"Dados extraídos de {len(prints_upload)} print(s)! Revise os campos abaixo antes de continuar.")

st.divider()

# ---------------------------------------------------------
# 3. DADOS ATUAIS DA CONTA (PRÉ-PREENCHIDOS, EDITÁVEIS)
# ---------------------------------------------------------
st.header("2. Dados atuais da conta")
st.caption("Confira e corrija os valores antes de gerar o relatório.")

extraidos = st.session_state.dados_extraidos

col1, col2, col3 = st.columns(3)
with col1:
    seguidores = st.number_input("Seguidores", min_value=0, value=int(extraidos.get("seguidores") or 1000))
    posts = st.number_input("Posts publicados (últimos 30 dias)", min_value=0, value=int(extraidos.get("posts") or 12))
with col2:
    media_likes = st.number_input("Média de curtidas por post", min_value=0, value=int(extraidos.get("media_likes") or 50))
    media_comentarios = st.number_input("Média de comentários por post", min_value=0, value=int(extraidos.get("media_comentarios") or 5))
with col3:
    media_compartilhamentos = st.number_input("Média de compartilhamentos/salvamentos", min_value=0, value=int(extraidos.get("media_compartilhamentos") or 3))
    cliques_bio = st.number_input("Cliques no link da bio (últimos 30 dias)", min_value=0, value=int(extraidos.get("cliques_bio") or 20))

nicho = st.text_input("Nicho / segmento da conta (ex: moda feminina, marketing digital, pet shop)")

st.divider()

# ---------------------------------------------------------
# 4. METAS DO USUÁRIO
# ---------------------------------------------------------
st.header("3. Metas de crescimento")

col1, col2 = st.columns(2)
with col1:
    objetivo = st.selectbox(
        "Qual o principal objetivo da página?",
        ["Vendas", "Geração de leads", "Branding/autoridade", "Comunidade/engajamento", "Tráfego para o site"],
    )
    meta_seguidores = st.number_input("Meta de seguidores", min_value=0, value=int(seguidores * 1.5))
    meta_engajamento = st.number_input("Meta de taxa de engajamento (%)", min_value=0.0, value=3.0, step=0.1)
with col2:
    meta_cliques_bio = st.number_input("Meta de cliques no link da bio (mensal)", min_value=0, value=int(cliques_bio * 2))
    prazo_meses = st.slider("Prazo para alcançar as metas (meses)", 1, 12, 3)

st.divider()

# ---------------------------------------------------------
# 5. GERAÇÃO DO RELATÓRIO
# ---------------------------------------------------------
if st.button("🚀 Gerar relatório", type="primary"):

    if plataforma == "Desconhecida" or not link:
        st.error("Insira um link válido antes de gerar o relatório.")
        st.stop()

    # --- Cálculos básicos ---
    engajamento_total = media_likes + media_comentarios + media_compartilhamentos
    taxa_engajamento = (engajamento_total / seguidores * 100) if seguidores > 0 else 0
    bench = BENCHMARKS.get(plataforma, {"bom": 2, "medio": 1})

    st.header("📈 Relatório de Análise")
    st.subheader(f"Perfil analisado: @{usuario} ({plataforma})")

    # --- Gauge de engajamento ---
    fig_gauge = go.Figure(go.Indicator(
        mode="gauge+number",
        value=round(taxa_engajamento, 2),
        title={"text": "Taxa de Engajamento Atual (%)"},
        gauge={
            "axis": {"range": [0, max(bench["bom"] * 2, taxa_engajamento + 1)]},
            "steps": [
                {"range": [0, bench["medio"]], "color": "#f8d7da"},
                {"range": [bench["medio"], bench["bom"]], "color": "#fff3cd"},
                {"range": [bench["bom"], bench["bom"] * 2], "color": "#d4edda"},
            ],
            "bar": {"color": "black"},
        },
    ))
    st.plotly_chart(fig_gauge, use_container_width=True)

    # --- Gráfico atual vs meta ---
    df_metas = pd.DataFrame({
        "Métrica": ["Seguidores", "Cliques na Bio (mensal)", "Engajamento (%)"],
        "Atual": [seguidores, cliques_bio, round(taxa_engajamento, 2)],
        "Meta": [meta_seguidores, meta_cliques_bio, meta_engajamento],
    })

    fig_bar = go.Figure(data=[
        go.Bar(name="Atual", x=df_metas["Métrica"], y=df_metas["Atual"]),
        go.Bar(name="Meta", x=df_metas["Métrica"], y=df_metas["Meta"]),
    ])
    fig_bar.update_layout(barmode="group", title="Situação Atual vs. Metas")
    st.plotly_chart(fig_bar, use_container_width=True)

    # --- Pontos fortes e fracos (regras simples) ---
    st.subheader("✅ Pontos fortes")
    pontos_fortes = []
    pontos_melhoria = []

    if taxa_engajamento >= bench["bom"]:
        pontos_fortes.append(f"Taxa de engajamento de {taxa_engajamento:.2f}% está acima da média do {plataforma} (boa referência: {bench['bom']}%).")
    elif taxa_engajamento >= bench["medio"]:
        pontos_melhoria.append(f"Taxa de engajamento ({taxa_engajamento:.2f}%) está na média, mas pode crescer até {bench['bom']}% com conteúdo mais interativo.")
    else:
        pontos_melhoria.append(f"Taxa de engajamento ({taxa_engajamento:.2f}%) está abaixo da média do {plataforma} ({bench['medio']}%). Priorize formatos interativos (enquetes, perguntas, CTAs claros).")

    if posts >= 12:
        pontos_fortes.append(f"Boa frequência de publicação ({posts} posts/mês).")
    else:
        pontos_melhoria.append(f"Frequência de publicação baixa ({posts} posts/mês). O ideal é publicar de forma mais constante.")

    if media_compartilhamentos > media_comentarios:
        pontos_fortes.append("Conteúdo está sendo compartilhado/salvo com frequência — sinal de valor percebido alto.")
    else:
        pontos_melhoria.append("Poucos compartilhamentos/salvamentos. Crie conteúdos 'salváveis' (listas, tutoriais, dicas práticas).")

    if cliques_bio > 0:
        cliques_por_seguidor = cliques_bio / seguidores * 100 if seguidores else 0
        if cliques_por_seguidor >= 1:
            pontos_fortes.append("Boa conversão de seguidores para cliques no link da bio.")
        else:
            pontos_melhoria.append("Poucos cliques no link da bio em relação ao número de seguidores. Reforce o CTA nos posts e na bio.")

    for p in pontos_fortes:
        st.markdown(f"- {p}")

    st.subheader("⚠️ Pontos de melhoria")
    for p in pontos_melhoria:
        st.markdown(f"- {p}")

    # --- Sugestão de calendário de conteúdo ---
    st.subheader("🗓️ Sugestão de calendário semanal")
    df_cal = pd.DataFrame(CALENDARIOS.get(plataforma, []), columns=["Dia", "Sugestão de conteúdo"])
    st.table(df_cal)

    # --- Sugestão de palavras-chave ---
    st.subheader("🔑 Palavras-chave sugeridas")
    if nicho:
        base = nicho.lower().strip()
        sugestoes = [
            base,
            f"dicas de {base}",
            f"como fazer {base}",
            f"{base} para iniciantes",
            f"tendências {base}",
            f"{base} 2026",
        ]
        st.write(", ".join(f"#{s.replace(' ', '')}" for s in sugestoes))
        st.caption("Use essas palavras em legendas, hashtags, descrições de vídeo e SEO de Pinterest/LinkedIn.")
    else:
        st.info("Informe o nicho da conta para gerar sugestões de palavras-chave personalizadas.")

    # --- Resumo / próximos passos ---
    st.subheader("📌 Resumo e próximos passos")
    crescimento_necessario = meta_seguidores - seguidores
    st.markdown(f"""
    - Para atingir **{meta_seguidores} seguidores** em **{prazo_meses} meses**, é necessário crescer aproximadamente **{crescimento_necessario / prazo_meses:.0f} seguidores/mês**.
    - Foque o conteúdo no objetivo escolhido: **{objetivo}**.
    - Acompanhe semanalmente a taxa de engajamento e os cliques no link da bio para medir progresso até a meta de {meta_engajamento}% e {meta_cliques_bio} cliques/mês.
    """)
