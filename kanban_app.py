"""
Visual Kanban — quadro operacional de prioridades (analistas e confecções).

Princípio do visualkanban.streamlit.app, reconstruído sobre o contrato único:
  * recebe a demanda publicada pelo Visualfil Cloud;
  * mantém o quadro Pendente -> Em andamento -> Pronto -> Entregue;
  * permite produção parcial e bloqueia transições indevidas para confecção;
  * publica cada mudança de status de volta no barramento (Cloud -> Netlify);
  * chat e administração de usuários/confecções (backend Code.gs em produção).

Rodar:
    VISUALFIL_DEMO=1 python -m streamlit run kanban_app.py --server.port 8512
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

import ponte
import vk_client
from contrato import PRIORIDADES, STATUS, codigo_confeccao, kpis, normalizar_status
from datetime import datetime

st.set_page_config(page_title="Visual Kanban", page_icon="📋", layout="wide",
                   initial_sidebar_state="expanded")

CORES = {
    "Atrasado": "#dc2626", "Alta": "#ea580c", "Média": "#d97706", "Baixa": "#0284c7",
}
ROTULOS = {
    "Pendente": "A produzir", "Em andamento": "Em produção",
    "Pronto": "Pronto", "Entregue": "Entregue",
}
TRANSICOES = {
    "Pendente": ["Em andamento"],
    "Em andamento": ["Pendente", "Pronto"],
    "Pronto": ["Em andamento", "Entregue"],
    "Entregue": ["Pronto"],
}


def _iniciar():
    if "vk_cartoes" not in st.session_state:
        try:
            st.session_state["vk_cartoes"] = ponte.receber_demanda()
        except Exception as erro:
            st.session_state["vk_cartoes"] = []
            st.session_state["vk_erro"] = str(erro)
    if "vk_mensagens" not in st.session_state:
        st.session_state["vk_mensagens"] = [
            {"de": "Analista", "texto": "Quadro carregado. Bom trabalho!", "quando": "09:00"},
        ]
    if "vk_perfil" not in st.session_state:
        st.session_state["vk_perfil"] = "Analista"


def _recarregar():
    try:
        st.session_state["vk_cartoes"] = ponte.receber_demanda()
        st.session_state.pop("vk_erro", None)
        st.success("Quadro atualizado a partir da demanda publicada.")
    except Exception as erro:
        st.error(f"Falha ao recarregar: {erro}")


def _mover(cartao: dict, novo: str, qtd_pronta: int = 0, qtd_quebra: int = 0):
    chave = cartao["chave"]
    atual = cartao["status"]
    perfil = st.session_state.get("vk_perfil", "Analista")
    permitidas = TRANSICOES.get(atual, [])
    if perfil == "Confecção" and novo == "Entregue":
        st.error("Confecção não pode confirmar a entrega.")
        return
    if perfil == "Analista" or novo in permitidas:
        cartao["status"] = normalizar_status(novo)
        cartao["qtd_pronta"] = qtd_pronta
        cartao["qtd_quebra"] = qtd_quebra
        cartao["status_por"] = perfil
        ponte.registrar_local(chave, cartao["status"], qtd_pronta, qtd_quebra)
        resultado = ponte.publicar_status(
            chave, cartao["status"], origem=perfil,
            pedido=cartao.get("pedido", ""), confeccao=cartao.get("confeccao", ""),
        )
        if resultado.get("ok"):
            st.success(f"{chave.split('|')[0]} → **{cartao['status']}** · evento publicado no Cloud"
                       + (" (demo)" if resultado.get("modo") == "demo" else ""))
        else:
            st.error(str(resultado))
    else:
        st.error(f"Transição de {atual} para {novo} não é permitida.")


def _enviar_mensagem(texto: str, analista: str, codigo: str):
    quando = datetime.now().strftime("%H:%M")
    st.session_state["vk_mensagens"].append({"de": analista, "texto": texto, "quando": quando})
    if not ponte.modo_demo():
        try:
            token = vk_client.login()
            vk_client.call("enviarmensagem", token, mensagem=texto, codigo_confeccao=codigo)
        except Exception as erro:
            st.warning(f"Mensagem salva localmente; envio ao servidor falhou: {erro}")


_iniciar()

# ------------------------------------------------------------- sidebar
with st.sidebar:
    st.title("📋 Visual Kanban")
    st.caption("Prioridades em tempo real · contrato v1.0.0")
    st.session_state["vk_perfil"] = st.radio(
        "Perfil de acesso", ("Analista", "Confecção"),
        index=0 if st.session_state["vk_perfil"] == "Analista" else 1,
    )
    perfil = st.session_state["vk_perfil"]
    confeccoes = sorted({c["confeccao"] for c in st.session_state["vk_cartoes"]})
    conf_filtro = st.selectbox("Minha confecção", ["Todas"] + confeccoes) if confeccoes else "Todas"
    if st.button("🔄 Receber demanda do Cloud", width="stretch"):
        _recarregar()
    if st.button("📤 Publicar status no Cloud", width="stretch"):
        eventos = ponte.estado().get("eventos", [])
        if eventos:
            st.info(f"{len(eventos)} evento(s) no barramento — o Netlify já os enxerga via `/api/visualfil`.")
        else:
            st.info("Nenhum evento pendente.")
    st.divider()
    st.caption(
        "Modo " + ("**demo** (dados locais)" if ponte.modo_demo() else "**produção** (Google Sheets)")
    )
    if st.session_state.get("vk_erro"):
        st.error(st.session_state["vk_erro"])

if st.session_state.get("vk_erro"):
    st.warning("Não foi possível carregar o agregado do Cloud. Verifique a configuração.")

cartoes = list(st.session_state["vk_cartoes"])
if conf_filtro != "Todas" and perfil == "Confecção":
    cartoes = [c for c in cartoes if c["confeccao"] == conf_filtro]

with st.sidebar:
    busca = st.text_input("Buscar pedido/item/código")
    prio = st.multiselect("Prioridade", PRIORIDADES, default=list(PRIORIDADES))
    so_atrasados = st.checkbox("Só atrasados")
if busca:
    termo = busca.lower()
    cartoes = [c for c in cartoes if termo in " ".join(str(v) for v in c.values()).lower()]
cartoes = [c for c in cartoes if c["prioridade"] in prio]
if so_atrasados:
    cartoes = [c for c in cartoes if c["prioridade"] == "Atrasado"]

st.title("📋 Quadro de prioridades")
ind = kpis(cartoes)
colunas_kpi = st.columns(8)
for i, (rotulo, chave) in enumerate([
    ("Pedidos", "total"), ("Confecções", "confeccoes"), ("A produzir", "pendente"),
    ("Em produção", "em_andamento"), ("Prontos", "pronto"), ("Entregues", "entregue"),
    ("Unidades", "saldo"), ("Q.E.", "qe"),
]):
    colunas_kpi[i].metric(rotulo, ind.get(chave, 0))

aba_quadro, aba_lista, aba_chat, aba_admin = st.tabs(
    ["🗂️ Quadro", "📄 Lista", "💬 Chat", "⚙️ Administração"]
)

with aba_quadro:
    cols = st.columns(4)
    for col, status in zip(cols, STATUS):
        with col:
            itens = [c for c in cartoes if c["status"] == status]
            st.markdown(
                f"### {ROTULOS[status]} · {len(itens)}"
            )
            st.markdown(
                f"<div style='height:4px;background:{CORES['Atrasado'] if status=='Pendente' else '#0284c7'};"
                f"border-radius:4px;margin-bottom:10px'></div>", unsafe_allow_html=True,
            )
            if not itens:
                st.caption("Nenhum pedido nesta etapa.")
            for cartao in itens:
                with st.expander(
                    f"**#{cartao['pedido']}** · {cartao['produto'][:28]} · {cartao['prioridade']}",
                    expanded=False,
                ):
                    st.markdown(
                        f"<span style='background:{CORES.get(cartao['prioridade'], '#64748b')};color:white;"
                        f"padding:2px 8px;border-radius:10px;font-size:11px'>{cartao['prioridade']}</span>",
                        unsafe_allow_html=True,
                    )
                    st.write(f"**{cartao['confeccao']}** · `{cartao['cod_confec']}`")
                    st.caption(
                        f"Saldo {int(cartao['saldo']):,} · Q.E. {int(cartao['qe']):,} · "
                        f"Entrega {cartao['dt_entrega'] or '—'}"
                    )
                    if cartao.get("status_por"):
                        st.caption(f"Última ação: {cartao['status_por']}")
                    alvos = TRANSICOES.get(status, [])
                    if perfil == "Confecção":
                        alvos = [a for a in alvos if a != "Entregue"]
                    if alvos:
                        botoes = st.columns(len(alvos))
                        for botao, alvo in zip(botoes, alvos):
                            if botao.button(f"→ {alvo}", key=f"mv_{cartao['chave']}_{alvo}_{status}"):
                                _mover(cartao, alvo)
                    if status in ("Em andamento", "Pronto"):
                        with st.popover("◐ Produção parcial", use_container_width=True):
                            feitas = st.number_input(
                                "Peças prontas (total)", min_value=0,
                                value=int(cartao.get("qtd_pronta", 0)),
                                key=f"qp_{cartao['chave']}",
                            )
                            quebras = st.number_input(
                                "Peças com quebra (total)", min_value=0,
                                value=int(cartao.get("qtd_quebra", 0)),
                                key=f"qq_{cartao['chave']}",
                            )
                            if st.button("Registrar produção", key=f"reg_{cartao['chave']}"):
                                ponte.registrar_local(cartao["chave"], status, feitas, quebras)
                                if feitas + quebras >= cartao["saldo"] and cartao["saldo"] > 0:
                                    _mover(cartao, "Pronto", feitas, quebras)
                                else:
                                    st.success("Produção parcial registrada e publicada.")
                                    ponte.publicar_status(
                                        cartao["chave"], status, origem=perfil,
                                        qtd_pronta=feitas, qtd_quebra=quebras,
                                    )

with aba_lista:
    if cartoes:
        tabela = pd.DataFrame([{
            "Pedido": c["pedido"], "Prioridade": c["prioridade"], "Confecção": c["confeccao"],
            "Item": c["produto"], "Saldo": c["saldo"], "Q.E.": c["qe"],
            "Entrega": c["dt_entrega"], "Status": c["status"],
        } for c in cartoes])
        st.dataframe(tabela, hide_index=True, width="stretch", height=520)
        st.download_button(
            "⤓ Exportar CSV", data=tabela.to_csv(index=False, sep=";").encode("utf-8-sig"),
            file_name="visual_kanban.csv", mime="text/csv",
        )
    else:
        st.info("Nenhum cartão para exibir.")

with aba_chat:
    st.caption("Mensagens entre analistas e confecções (sincronizadas com o Code.gs em produção).")
    for msg in st.session_state["vk_mensagens"][-40:]:
        st.markdown(f"**{msg['de']}** · {msg['quando']}: {msg['texto']}")
    with st.form("form_chat", clear_on_submit=True):
        texto = st.text_input("Mensagem", max_chars=2000)
        if st.form_submit_button("Enviar"):
            if texto.strip():
                _enviar_mensagem(texto.strip(), st.session_state["vk_perfil"], conf_filtro)
                st.rerun()

with aba_admin:
    st.markdown("### Usuários e confecções")
    st.caption(
        "Em produção, a gestão completa usa `listarusuarios`, `criarusuario`, "
        "`listarconfeccoes` e `atualizarconfeccao` do Code.gs."
    )
    if not ponte.modo_demo():
        try:
            token = vk_client.login()
            usuarios = vk_client.call("listarusuarios", token).get("usuarios", [])
            confs = vk_client.call("listarconfeccoes", token).get("confeccoes", [])
            st.dataframe(pd.DataFrame(usuarios), hide_index=True, width="stretch")
            st.dataframe(pd.DataFrame(confs), hide_index=True, width="stretch")
        except Exception as erro:
            st.error(str(erro))
    else:
        linhas = []
        for nome in confeccoes:
            subset = [c for c in st.session_state["vk_cartoes"] if c["confeccao"] == nome]
            linhas.append({
                "Confecção": nome, "Código de vínculo": codigo_confeccao(nome),
                "Pedidos": len(subset), "Peças": sum(c["saldo"] for c in subset),
            })
        st.dataframe(pd.DataFrame(linhas), hide_index=True, width="stretch")
        st.caption("Use o código de vínculo ao cadastrar o usuário da confecção no Visual Kanban.")
