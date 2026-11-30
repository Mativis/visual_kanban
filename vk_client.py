"""Cliente HTTP do backend operacional do Visual Kanban (Apps Script Code.gs)."""
from __future__ import annotations

import os
import streamlit as st

import requests


def url() -> str:
    valor = ""
    try:
        valor = str(st.secrets.get("kanban_visual_url", "") or "")
    except Exception:
        pass
    return valor or os.getenv("KANBAN_VISUAL_URL", "")


def credenciais() -> tuple[str, str]:
    try:
        u = str(st.secrets.get("kanban_visual_user", "") or os.getenv("KANBAN_VISUAL_USER", ""))
        s = str(st.secrets.get("kanban_visual_senha", "") or os.getenv("KANBAN_VISUAL_SENHA", ""))
    except Exception:
        u = os.getenv("KANBAN_VISUAL_USER", "")
        s = os.getenv("KANBAN_VISUAL_SENHA", "")
    return u, s


def call(action: str, token: str = "", timeout: int = 90, **dados) -> dict:
    endpoint = url().strip().lstrip("=").strip()
    if not endpoint:
        raise RuntimeError("Configure `kanban_visual_url` nos secrets do Visual Kanban.")
    acao = str(action) if str(action).startswith("vk_") else f"vk_{action}"
    payload = {"action": acao, **dados}
    if token:
        payload["token"] = token
    resposta = requests.post(endpoint, json=payload, timeout=timeout)
    resposta.raise_for_status()
    return resposta.json()


def login() -> str:
    usuario, senha = credenciais()
    resultado = call("login", user=usuario, senha=senha, timeout=60)
    if not resultado.get("ok"):
        raise RuntimeError(resultado.get("erro", "Falha no login do Visual Kanban."))
    return str(resultado.get("token", ""))
