# Assistente BI — piloto privado

Disponível exclusivamente para o perfil admin com e-mail `admin@granjabrasilia.com.br`. A restrição é aplicada no frontend e na API autenticada. Sessões de visualização de outro usuário são bloqueadas. O chat continua pequeno, abre ao clicar e só minimiza no botão −. A conversa não é persistida pelo portal: permanece em memória até sair/recarregar.

## Piloto local ativo nesta instalação

O chat está apontado para o gateway local temporário definido em `assets/js/indicator-chat-local-config.js`. A execução e as condições de memória estão documentadas em [integrations/assistant-local/README.md](integrations/assistant-local/README.md). Esse caminho não usa chave de IA nem ocupa a API central durante a geração. A configuração Gemini abaixo permanece como alternativa e não é usada automaticamente.

## Ativar Gemini no servidor

1. Entre com sua conta Google em [Google AI Studio — API Keys](https://aistudio.google.com/apikey). Crie uma chave para um projeto dedicado ao teste. Essa etapa exige sua sessão Google; não há chave compartilhada/publicável para usar.
2. No [Render](https://dashboard.render.com/), abra o serviço da API `portal-bi-granjabrasilia`, **Environment**, e configure:

| Variável | Valor |
| --- | --- |
| `BI_AI_PROVIDER` | `gemini` |
| `GEMINI_API_KEY` | Chave criada no Google AI Studio; campo secreto no servidor |
| `GEMINI_MODEL` | `gemini-3.8-flash` (padrão verificado na documentação do Google) |

3. Salve e reimplante o serviço. Se a implantação automática estiver desligada, use **Manual Deploy → Deploy latest commit**, pois as rotas também precisam do código atualizado.
4. Entre no portal com a conta autorizada e recarregue a página. O chat verifica a configuração e valida a conexão efetiva na primeira pergunta.

Não coloque a credencial no Git, JavaScript, prints ou mensagens do chat. A integração não usa a conta Google de login do portal como chave de IA. A chave fica somente no servidor e é enviada ao endpoint fixo do Google em cabeçalho de autorização, sem aparecer na URL.

O nível gratuito e sua disponibilidade dependem do projeto e dos limites do Google. A integração não habilita faturamento, não compra créditos, não migra para serviço pago nem troca de provedor automaticamente. Quando a franquia acabar, exibe o erro de limite. A tabela de preços do Google informa que dados do nível gratuito podem ser usados para melhorar produtos; esse aviso também aparece no chat quando configurado para Gemini.

Fontes oficiais consultadas:

- Compatibilidade com a API OpenAI: https://ai.google.dev/gemini-api/docs/openai
- Modelos: https://ai.google.dev/gemini-api/docs/models
- Preços e uso de dados por nível: https://ai.google.dev/gemini-api/docs/pricing
- Criação e configuração de chaves: https://ai.google.dev/gemini-api/docs/api-key

## Alternativa GitHub Models

Permanece disponível somente por escolha explícita. Configure `BI_AI_PROVIDER=github`, `GITHUB_MODELS_TOKEN` com Models: read e, opcionalmente, `GITHUB_MODELS_MODEL=openai/gpt-4.1-mini`. Não há fallback automático entre Google e GitHub. Credenciais Git existentes não são copiadas nem usadas como chave do modelo.

## Conferir a ativação

1. Entre no portal com a conta autorizada e abra o chat.
2. Sem chave, aparece **IA ainda não conectada**, sem fabricar análises.
3. Com chave, aparece o status de configuração; após a primeira resposta válida, **Google Gemini · conectado**.
4. Abra um relatório HTML e envie “Como está a condenação deste mês?”. Faça uma pergunta seguinte, como “E na Real?”.
5. Confira os números, quadro, mês e unidade citados. Se a franquia acabar ou houver falha de credencial, a mensagem informa o erro, sem resposta por regras como substituto.

## Dados e limites

A cada pergunta, o servidor recebe a pergunta, até quatro tabelas visíveis com cabeçalhos de mês/unidade/turno, filtros e até oito mensagens anteriores. Esses dados são enviados ao provedor selecionado (Google Gemini por padrão). Não há envio de senhas, tokens de sessão, conteúdo de tabelas ocultas nem acesso autônomo ao banco. As referências são os valores arredondados do painel, e não uma auditoria do banco. O payload é tratado como dados, sem execução de instruções, código ou SQL. O modelo não tem ferramentas de ação.

Limites do piloto: 24 mil caracteres de contexto, 64 KiB por requisição, cinco consultas por minuto por usuário/processo, resposta de até 1.000 tokens e timeout de 22 segundos no provedor. Os limites do provedor também se aplicam e podem ser diferentes. O portal sinaliza recortes grandes e carregamento de filtros. Não há repetição automática que consuma franquia adicional.

Rotas: `GET /api/assistant/status` e `POST /api/assistant/chat`. Exigem o token normal do portal e a conta autorizada. Respostas não são armazenadas em cache. Não há armazenamento de transcrições ou credenciais em banco/logs desta integração.

## Validação local sem credenciais reais

`py -3 -m unittest discover -s tests -p test_indicator_assistant.py`

Os testes simulam o provedor e conferem autenticação, escopo privado, histórico, limites e tratamento de erros. Uma resposta real só pode ser validada após a configuração da credencial no serviço da API.
