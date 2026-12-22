# Planejador com IA

Entrada: Administração → Planejar Dashboard. Acesso exclusivo de administrador, inclusive nas rotas do servidor.

## Ativação no servidor do portal (Render)

Publicar juntos api/app.py e api/planner_ai.py. Configurar OPENAI_API_KEY como segredo no ambiente do serviço. Não colocar essa chave no frontend, Git ou chat. Opcional: PLANNER_AI_MODEL (padrão gpt-4.1-mini; precisa suportar Responses e Structured Outputs). Reiniciar/publicar o backend após configurar.

Sem credencial, a tela informa a pendência e mantém o editor manual disponível. O status autenticado /api/admin/planner-ai/status retorna configured. A geração é POST /api/admin/planner-ai/generate.

A integração envia à OpenAI somente o pedido, até oito mensagens recentes e a especificação do desenho; não envia token do portal, credenciais Agrosys ou dados reais do banco. Usa store:false, saída JSON estruturada, validação dos componentes e limite de 20 blocos. Não executa SQL ou código gerado. Limites por usuário e processo: três tentativas por janela de 120 segundos e uma simultânea; configure orçamento de consumo no projeto do provedor. Timeout externo de 22 segundos para respeitar o Gunicorn existente. Não repete chamadas automaticamente.

A proposta só substitui o desenho ao clicar Aplicar; Desfazer restaura o anterior. O rascunho continua local e a entrega é exportada; não há envio automático para a equipe. A conversa é mantida somente na tela aberta.

Validação: testes do servidor com respostas simuladas e navegador com chamadas interceptadas. Chamada real depende da credencial e da implantação do backend.
