/* ==========================================================================
   Visual Kanban · configuração
   --------------------------------------------------------------------------
   BANCO ÚNICO / URL ÚNICA: cole a URL do Web App do Visualfil Cloud (a mesma
   de vfcloud_url, termina em /exec). Se já houver URL salva pela engrenagem,
   limpe vk_api_url no localStorage para usar esta.
   ========================================================================== */

window.VK_CONFIG = {
  apiUrl: "COLOQUE_A_URL_UNICA_DO_CLOUD_AQUI",

  // Intervalos de atualização automática (ms)
  pollMs: 20000,
  chatPollMs: 8000,
  // Com a aba do navegador em segundo plano o chat quase não muda: desacelera.
  chatPollOciosoMs: 60000,
  // Sincronização incremental do chat (1 chamada em vez de 3).
  // false força o caminho antigo, útil para voltar atrás sem republicar.
  chatSync: true,

  // Nome exibido
  appNome: "Visual Kanban",
  versao: "1.5.11",
};
