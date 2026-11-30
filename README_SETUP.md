# Sistema 2 — Visual Kanban (analistas e confecções)

Reconstrução do princípio de `visualkanban.streamlit.app` dentro do repositório Git B
(`Mativis/visual_kanban`). O legado (`static/` + `android/` + `appscript/Code.gs`) foi
preservado; o novo app Streamlit é a interface amarrada ao ecossistema.

**Banco e URL únicos:** a versão implantada é `visualfil-cloud/appscript/KanbanUnificado.gs`,
que roda no **mesmo projeto Apps Script** do Cloud e usa a mesma planilha. As funções do
Kanban têm prefixo `vk_` e as ações públicas são `vk_login`, `vk_enviarkanban`, etc.
`vk_client.py` e `static/js/core.js` já adicionam esse prefixo automaticamente. Veja
`../DEPLOY_URL_UNICA.md`. O `Code.gs`/`setup()` desta pasta continua como fonte para o
gerador e para instalações legadas separadas.

## O que mudou

- `kanban_app.py` — quadro por prioridade/status com filtros, KPIs, produção parcial,
  chat, lista exportável e administração. Implementa as mesmas transições do `Code.gs`
  (confecção não confirma entrega nem reabre pedido entregue).
- `ponte.py` — recebe a demanda publicada pelo Cloud e publica eventos de status no
  barramento (`kanban_evento_salvar`). Em modo demo usa `dados_demo.json`.
- `vk_client.py` — cliente do backend operacional (`login`, `enviarmensagem`,
  `listarusuarios`, `listarconfeccoes`, …).
- `contrato.py` — cópia canônica do contrato (mesma `chave` e mesmo `codigo_confeccao`).

## Rodar

```powershell
$env:VISUALFIL_DEMO = "1"
python -m streamlit run kanban_app.py --server.port 8512
```

Em produção (sem `VISUALFIL_DEMO`), configure os secrets:

```toml
vfcloud_url = "URL_DO_CLOUD"
vf_admin_token = "VF_ADMIN_TOKEN"
kanban_visual_url = "URL_DO_CODE_GS"
kanban_visual_user = "analista"
kanban_visual_senha = "senha-forte"
```

## Integração

| Direção | Como |
|---|---|
| Cloud → Kanban | `ponte.receber_demanda()` lê o agregado da demanda publicada; `sincronizar_kanban` no Cloud chama `enviarkanban` no `Code.gs`. |
| Kanban → Cloud → Netlify | `ponte.publicar_status()` envia `kanban_evento_salvar`; o Cloud mescla no GET `?action=kanban`. |
| Kanban → Code.gs | `vk_client` usa token de sessão de 12 h do `login`. |

## Legado preservado

- `app.py` continua redirecionando para `static/index.html` (hospedagem do painel estático).
- `static/`, `android/`, `ota/` e `.github/workflows/android-apk.yml` continuam iguais.
- Para usar o novo app no Streamlit Cloud, troque o entry point para `kanban_app.py`
  (ou mantenha os dois e escolha conforme o público).
