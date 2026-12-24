# Teste privado de IA local

Instalação nesta máquina: `C:\BI_Granja\IA_Local`.

- Runtime oficial llama.cpp, pacote Windows CPU b13687. Modelo Qwen3 0.6B Q4_K_M, aproximadamente 378 MB em disco, licença Apache 2.0. O modelo é pequeno e experimental: capacidade limitada, pode errar números e conclusões. Nenhuma resposta real foi validada enquanto a proteção de memória mantém o modelo parado.
- Duas threads de CPU, prioridade abaixo do normal, uma pergunta por vez, janela de contexto de 6.144 tokens e no máximo 384 tokens de resposta. Após 90 segundos sem uso, o runtime descarrega o modelo da memória e o recarrega na pergunta seguinte.
- O supervisor aguarda pelo menos 1,6 GB de RAM disponível em duas verificações. Se a memória disponível ficar abaixo de 700 MB em duas verificações, encerra somente o processo do modelo e volta a aguardar. Não encerra nem reinicia Docker, banco ou APIs existentes. Essa proteção reduz o risco, mas não garante ausência de contenção na máquina compartilhada.
- Gateway e modelo escutam somente em `127.0.0.1`, portas 11436 e 11435. Nenhuma porta do modelo é aberta diretamente na rede. O gateway é disponibilizado pelo túnel HTTPS temporário registrado em `connection.json`; ele valida a sessão central a cada requisição e só aceita o e-mail `admin@granjabrasilia.com.br`, perfil admin e sem visualização de outro usuário.
- Não precisa de chave Gemini/GitHub. O modelo executa no servidor local. O tráfego HTTPS passa pela Cloudflare; a sessão é validada na API central do portal. Os dados dos indicadores não são enviados a um provedor externo de IA.
- Não existe interface pública do llama.cpp, ferramentas, execução de SQL ou acesso autônomo ao banco. O modelo recebe somente o recorte visível e até quatro mensagens anteriores, com limites.

## Estado do teste

O supervisor grava `processes.json` com `waiting-memory`, `running` ou `stopped`. O gateway exibe o motivo no chat. `configured` só fica verdadeiro quando o runtime responde ao health check. O chat mantém a conversa ao minimizar no botão − e não fecha ao clicar fora.

Com a memória insuficiente, o teste NÃO está apto a responder: deve apresentar uma mensagem de espera, em vez de inventar análises. O primeiro teste funcional de geração precisa ser feito quando houver memória disponível. Gráficos externos/Power BI não são fontes conectadas deste piloto.

## Controle

- `iniciar_teste.ps1`: inicia o supervisor e gateway separados dos serviços existentes. O túnel desta sessão já foi iniciado; precisa permanecer em execução para o chat do portal alcançar a máquina.
- `parar_teste.ps1`: solicita parada do modelo/supervisor e encerra somente o gateway/túnel deste teste, conferindo os comandos dos processos. Não atua nos serviços do BI.
- Depois de reiniciar a máquina ou encerrar o túnel, é necessário iniciar um novo túnel e atualizar/publicar seu endereço em `assets/js/indicator-chat-local-config.js`. O endereço temporário não é uma credencial; o controle de acesso é feito no gateway. Não há inicialização automática no Windows neste piloto.

Os binários/modelo, hashes dos downloads, scripts de execução, PIDs e logs técnicos ficam em `IA_Local`. Não estão versionados os pesos, tokens ou conversas. Para reproduzir: copie `api/indicator_assistant.py` para `IA_Local/modules/`, os scripts desta pasta para `IA_Local`, o runtime para `bin` e o GGUF para `models`. O Python local precisa ter Flask, usado apenas para importar a validação compartilhada, não para servir o gateway.

## Fontes

- Runtime: https://github.com/ggml-org/llama.cpp/releases/tag/b13687
- Modelo quantizado: https://huggingface.co/unsloth/Qwen3-0.6B-GGUF
- Modelo original/licença: https://huggingface.co/Qwen/Qwen3-0.6B-GGUF

## Verificações

`py -3 -m unittest discover -s tests -p test_indicator_assistant_local.py`

Testes com sessão simulada verificam conta/role/preview, destino fixo da validação de sessão, execução local, limite de uma geração e guardas de memória/CPU. Testes reais sem autenticação pelo túnel devem retornar 403; `/v1/chat/completions` público deve retornar 404. Respostas reais do modelo dependem de memória disponível e precisam ser conferidas antes de usar em decisões.
