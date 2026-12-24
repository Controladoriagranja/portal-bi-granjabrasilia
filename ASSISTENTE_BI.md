# Assistente BI — piloto privado

Disponível exclusivamente para o perfil admin com e-mail `admin@granjabrasilia.com.br`. A restrição é aplicada no frontend e na API autenticada. Sessões de visualização de outro usuário são bloqueadas. O chat continua pequeno, abre ao clicar e só minimiza no botão −. A conversa não é persistida pelo portal: permanece em memória até sair/recarregar.

## Ativar no servidor

No Render, abra o serviço da API `portal-bi-granjabrasilia`, **Environment**, e configure:

- `GITHUB_MODELS_TOKEN`: credencial do GitHub com acesso **Models: read**. Não coloque a credencial no Git, no JavaScript, em prints ou em mensagens do chat.
- `GITHUB_MODELS_MODEL`: identificador do modelo habilitado na conta. Padrão do piloto: `openai/gpt-4.1-mini`.

Crie uma credencial em https://github.com/settings/personal-access-tokens/new e habilite a permissão Models de leitura, conforme o tipo de conta. Confirme também que a conta tem acesso ao modelo selecionado e à franquia disponível. Não habilite cobrança para este teste sem decisão do responsável. A integração não ativa cobrança nem compra créditos automaticamente.

Salve as variáveis e reimplante a API. O campo da credencial fica somente no ambiente do servidor; não há campo para chave no portal. A API usa o endpoint fixo `https://models.github.ai/inference/chat/completions`. Não utiliza o token de login do portal nem credenciais Git existentes como chave de modelo.

Documentação do provedor: https://docs.github.com/en/github-models/use-github-models/prototyping-with-ai-models

## Conferir a ativação

1. Entre no portal com a conta autorizada e abra o chat.
2. Sem chave, aparece **IA ainda não conectada**, sem fabricar análises.
3. Com chave, aparece o status de configuração; após a primeira resposta válida, **GitHub Models · conectado**.
4. Abra um relatório HTML e envie “Como está a condenação deste mês?”. Faça uma pergunta seguinte, como “E na Real?”.
5. Confira os números, quadro, mês e unidade citados. Se a franquia acabar ou houver falha de credencial, a mensagem informa o erro, sem resposta por regras como substituto.

## Dados e limites

A cada pergunta, o servidor recebe a pergunta, até quatro tabelas visíveis com cabeçalhos de mês/unidade/turno, filtros e até oito mensagens anteriores. Esses dados são enviados ao GitHub Models. Não há envio de senhas, tokens de sessão, conteúdo de tabelas ocultas nem acesso autônomo ao banco. As referências são os valores arredondados do painel, e não uma auditoria do banco. O payload é tratado como dados, sem execução de instruções, código ou SQL. O modelo não tem ferramentas de ação.

Limites do piloto: 24 mil caracteres de contexto, 64 KiB por requisição, cinco consultas por minuto por usuário/processo, resposta de até 1.000 tokens e timeout de 22 segundos no provedor. Os limites do GitHub também se aplicam e podem ser diferentes. O portal sinaliza recortes grandes e carregamento de filtros. Não há repetição automática que consuma franquia adicional.

Rotas: `GET /api/assistant/status` e `POST /api/assistant/chat`. Exigem o token normal do portal e a conta autorizada. Respostas não são armazenadas em cache. Não há armazenamento de transcrições ou credenciais em banco/logs desta integração.

## Validação local sem credenciais reais

`py -3 -m unittest discover -s tests -p test_indicator_assistant.py`

Os testes simulam o provedor e conferem autenticação, escopo privado, histórico, limites e tratamento de erros. Uma resposta real só pode ser validada após a configuração da credencial no serviço da API.
