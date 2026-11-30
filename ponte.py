"""
Ponte do Visual Kanban com o Visualfil Cloud.

Leitura do agregado publicado (Cloud -> Kanban) e envio de eventos de status
(Kanban -> Cloud -> Netlify). Em modo demo usa `dados_demo.json`, permitindo
validar o ciclo completo sem publicar nenhum Apps Script.
"""
from __future__ import annotations

import copy
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

from contrato import evento_status, normalizar_payload

DEMO = Path(__file__).with_name("dados_demo.json")
_estado: dict | None = None


def _agora() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def estado() -> dict:
    """Estado local compartilhado (persiste enquanto o processo Streamlit vive)."""
    global _estado
    if _estado is None:
        _estado = json.loads(DEMO.read_text(encoding="utf-8"))
        _estado.setdefault("kanban_local", {})
    return _estado


def modo_demo() -> bool:
    return os.getenv("VISUALFIL_DEMO", "").lower() in {"1", "true", "sim", "yes"} or not _url_cloud()


def _secrets(nome: str) -> str:
    try:
        import streamlit as st
        return str(st.secrets.get(nome, "") or "")
    except Exception:
        return ""


def _url_cloud() -> str:
    return str(_secrets("vfcloud_url") or os.getenv("VFCLOUD_URL", "")).strip().lstrip("=").strip()


def _token_cloud() -> str:
    return str(_secrets("vf_admin_token") or os.getenv("VF_ADMIN_TOKEN", "")).strip()


def _post_cloud(action: str, **dados: Any) -> dict:
    url = _url_cloud()
    if not url:
        raise RuntimeError("Configure vfcloud_url nos secrets do Visual Kanban.")
    resposta = requests.post(url, json={"action": action, "token": _token_cloud(), **dados}, timeout=120)
    resposta.raise_for_status()
    return resposta.json()


def receber_demanda() -> list[dict]:
    """Importa a demanda publicada pelo Cloud (ou o demo local)."""
    if modo_demo():
        e = estado()
        payload = copy.deepcopy(e["agregado"])
        cartoes = normalizar_payload(payload)["cards"]
        for cartao in cartoes:
            chave = cartao["chave"]
            if chave in e["kanban_local"]:
                cartao["status"] = e["kanban_local"][chave].get("status", cartao["status"])
                cartao["qtd_pronta"] = e["kanban_local"][chave].get("qtd_pronta", 0)
                cartao["qtd_quebra"] = e["kanban_local"][chave].get("qtd_quebra", 0)
        return cartoes

    resultado = _post_cloud("agregado_ler", demanda_id=estado().get("publicacao", {}).get("demanda_id", ""))
    if not resultado.get("ok"):
        raise RuntimeError(resultado.get("erro", "Falha ao ler agregado do Cloud."))
    return normalizar_payload({"demanda_id": resultado.get("demanda_id", ""), "dados": resultado.get("dados", {})})["cards"]


def publicar_status(chave: str, status: str, **extra: Any) -> dict:
    """Envia um evento de status ao barramento do Cloud."""
    ev = evento_status(chave, status, atualizado_em=_agora(), **extra)
    if modo_demo():
        e = estado()
        for atual in e.setdefault("eventos", []):
            if atual.get("chave") == chave:
                atual.update(ev)
                break
        else:
            e["eventos"].insert(0, ev)
        e.setdefault("auditoria", []).insert(0, {
            "id": "AUD-K-" + str(len(e["auditoria"]) + 1), "data": ev["atualizado_em"],
            "ator": extra.get("origem", "visual-kanban"), "acao": "kanban_evento_salvar",
            "alvo": f"{chave} -> {status}", "detalhe": json.dumps(ev, ensure_ascii=False), "ip": "",
        })
        return {"ok": True, "evento": ev, "modo": "demo"}
    resposta = _post_cloud("kanban_evento_salvar", eventos=[ev], origem="visual-kanban")
    if not resposta.get("ok"):
        raise RuntimeError(resposta.get("erro", "Falha ao publicar evento."))
    return {"ok": True, "evento": ev, "resposta": resposta, "modo": "producao"}


def registrar_local(chave: str, status: str, qtd_pronta: int = 0, qtd_quebra: int = 0) -> None:
    estado()["kanban_local"][chave] = {
        "status": status, "qtd_pronta": qtd_pronta, "qtd_quebra": qtd_quebra,
        "atualizado_em": _agora(),
    }
