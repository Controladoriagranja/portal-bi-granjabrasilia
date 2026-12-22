# Planejador com IA

Entrada: Administração → Planejar Dashboard. Acesso exclusivo de administrador, inclusive nas rotas do servidor.

## Ativação no servidor do portal (Render)

Publicar juntos api/app.py e api/planner_ai.py. Configurar OPENAI_API_KEY como segredo no ambiente do serviço. Não colocar essa chave no frontend, Git ou chat. Opcional: PLANNER_AI_MODEL (padrão gpt-4.1-mini; precisa suportar Responses e Structured Outputs). Reiniciar/publicar o backend após configurar.

Sem credencial, a tela informa a pendência e mantém o editor manual disponível. O status autenticado /api/admin/planner-ai/status retorna configured. A geração é POST /api/admin/planner-ai/generate.

A integração envia à OpenAI somente o pedido, até oito mensagens recentes e a especificação do desenho; não envia token do portal, credenciais Agrosys ou dados reais do banco. Usa store:false, saída JSON estruturada, validação dos componentes e limite de 20 blocos. Não executa SQL ou código gerado. Limites por usuário e processo: três tentativas por janela de 120 segundos e uma simultânea; configure orçamento de consumo no projeto do provedor. Timeout externo de 22 segundos para respeitar o Gunicorn existente. Não repete chamadas automaticamente.

A proposta só substitui o desenho ao clicar Aplicar; Desfazer restaura o anterior. O rascunho continua local e a entrega é exportada; não há envio automático para a equipe. A conversa é mantida somente na tela aberta.

Validação: testes do servidor com respostas simuladas e navegador com chamadas interceptadas. Chamada real depende da credencial e da implantação do backend.

## Modelos e biblioteca visual

A abertura padrão é Montar com modelos, sem depender de IA. Modelos: Compras, Vendas, Produção e Tela em branco. Usar modelo solicita confirmação quando há peças e permite desfazer a troca. Os dados de origem existentes no formulário são preservados.

Arrastar da biblioteca adiciona uma peça; arrastar peças existentes muda a ordem; clique também adiciona. Os componentes permitem editar tipo, título, texto/valor de exemplo, filtros, colunas de tabela, cor e largura (um quarto, um terço, metade ou tela inteira). Duplicar, mover antes/depois e remover ficam no painel de configuração. Botões de Atualizar, Limpar filtros, Exportar Excel, Voltar, Ver detalhes e Maximizar são peças de demonstração; suas ações finais são descritas no campo de comportamento. Não executam cargas nem navegação real.

Os rascunhos anteriores continuam legíveis. A exportação JSON inclui as peças e suas configurações. Acesso continua exclusivo de administrador, validado pelo portal e por /api/auth/me.
