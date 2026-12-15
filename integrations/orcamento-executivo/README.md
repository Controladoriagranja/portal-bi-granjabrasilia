# Bi Econômico - Financeiro

Dashboard administrativo em `controladoria/orcamento/`, usando valores realizados de `orcamento_html.acompanhamento_atual`. O vínculo de áreas foi informado pelo usuário em 09/12/2026 e está em `orcamento_executivo_empresas.json`. Áreas inativas 48 e 49 ficam excluídas.

## Serviço

Copiar o módulo Python e o JSON para `API/api_zootecnico/`. Incluir ambos no Dockerfile.zootecnico antes da validação de inicialização:

```dockerfile
COPY API/api_zootecnico/orcamento_executivo.py .
COPY API/api_zootecnico/orcamento_executivo_empresas.json .
```

Registrar no final de servico_zootecnico.py:

```python
from orcamento_executivo import criar_router_orcamento_executivo
app.include_router(criar_router_orcamento_executivo(banco))
```

Rota autenticada: `GET /api/controladoria/orcamento-executivo/painel?empresa=grupo&referencia=2026-12-09`. Exige administrador pela identidade CENTRAL, inclusive para acesso direto. O catálogo do portal também filtra o relatório para os demais perfis.

## Regras

- Contas oficiais 200, 300, 400, 700, 750 e 900 somadas uma vez por área/mês, sem somar novamente contas filhas.
- Quatro cartões de receita líquida: ano até referência, mês da referência, mês anterior e mesmo mês anterior no ano anterior.
- Gráfico móvel de 12 meses com receita líquida e custo absoluto da conta 300.
- Botões de conta atualizam análise monetária e percentual sem nova consulta. Percentuais calculados pelos totais sobre a receita líquida, nunca pela média dos percentuais mensais.
- Valores não importados ficam indisponíveis; acumulado anual exige todos os meses do ano até a referência. Receita zero não produz percentual.
- Usa a atualização existente do orçamento. Não cria nova coleta nem altera agendamentos.

Validação realizada: cálculos unitários, controle administrativo, consolidação das quatro empresas com dados reais em 12 meses e seis contas; navegador Edge desktop e larguras 390/320 px; manutenção da última consulta durante carregamento e erro.


DRE: filtros Ano e Mês permitem comparar até 24 competências lado a lado. Empresa
mantém as cinco opções anteriores. Dia seleciona uma data de referência disponível
em `orcamento_html.cargas`: os valores são o acumulado mensal daquele arquivo,
não o movimento financeiro isolado do dia. Sem Dia, usa `acompanhamento_atual`;
com Dia, usa a última carga confirmada daquela referência e competência. Uma
competência sem carga nessa data aparece sem dados, nunca como zero estimado.
`/filtros-dre` e `/rendimento` permanecem sob a mesma autorização administrativa.


## Verificação obrigatória da publicação

Não substituir este módulo por cópias antigas que contenham apenas `/painel`.
A interface também depende de `/rendimento` e `/filtros-dre`, e `/painel` deve
aceitar `meses` e `dia`. Em 10/12/2026 foi identificada a regressão para uma
versão sem essas rotas. O módulo completo foi restaurado no serviço local.
O Dockerfile ativo recebeu esta verificação, após os comandos COPY:

```dockerfile
RUN python -c "from servico_zootecnico import app; paths={r.path for r in app.routes}; required={'/api/controladoria/orcamento-executivo/'+p for p in ('painel','rendimento','filtros-dre')}; assert required<=paths, 'Rotas obrigatorias ausentes: '+str(required-paths)"
```

Preservar a verificação ao atualizar o Dockerfile compartilhado. Depois de
recriar somente o serviço `zootecnico`, conferir as três rotas e a consulta
por meses no processo em execução; compilar uma imagem não atualiza por si
só o contêiner existente.


## Estrutura oficial da DRE — Plano Auxiliar 853

A DRE usa `orcamento_html.plano_auxiliar` como catálogo de contas. Ordenação:
percorrer a hierarquia por `superior`, ordenando os filhos por `sequencia`.
O filtro Grau usa diretamente `grau` (1 a 4); não inferir o grau pelo número
da conta nem pela descrição do acompanhamento. As descrições do cadastro
são apresentadas com três pontos por grau abaixo da raiz, conforme o HTML
original do Agrosys. A validação de 10/12 comparou as 232 linhas do cadastro
com o relatório `plano_auxiliar_853.html`, incluindo ordem, nome, pontos,
grau e conta superior. Os valores continuam sendo os realizados oficiais
de cada conta no acompanhamento; nunca somar contas filhas aos subtotais.
Conta sem registro no mês é exibida como traço, sem estimar zero.


Apresentação da DRE Gerencial: meses e contas sem valor ou somente com zeros nas empresas selecionadas são ocultados. Contas com movimento em alguma seleção permanecem com seus valores originais. O comparativo anual do resumo usa o mesmo mês de referência no ano anterior (dezembro/2026 versus dezembro/2025), para receita e custo. A chave mes_atual_ano_anterior é a preferida; a chave antiga é mantida como alias compatível.


## Acumulado anual da DRE Gerencial

`GET /api/controladoria/orcamento-executivo/rendimento?agrupamento=anual&anos=2025,2026` retorna um período por ano, mantendo as contas, hierarquia e empresas da visão mensal. O padrão continua `agrupamento=mensal`. O anual não aceita `meses` ou `dia`: soma os meses disponíveis de cada ano selecionado, até o mês atual quando se trata do ano corrente. A resposta inclui quantidade de meses, meses esperados e faltantes e referência dos dados.

Valores são somados por ano/área/conta, sem somar filhos novamente aos subtotais. Percentuais são recalculados sobre a receita líquida anual, preservando a regra de sinais do demonstrativo. Ausência de valor continua nula. Permissões de administradores/diretores preservadas. Validação de 14/12/2026: 4 testes de cálculo/validação/autorização, reconciliação de 2.320 células com a soma dos períodos mensais de 2025 e 2026, navegador desktop/mobile.


## Projetos (15/12/2026)

O módulo reúne Visão Executiva, DRE Gerencial e Projetos na mesma API, sem alterar o prefixo existente. O catálogo identifica `orcamento_html` como **Bi Econômico - Financeiro**. A autorização administrativa/diretoria continua obrigatória.

- `GET /api/controladoria/orcamento-executivo/projetos`: resumo por empresa/unidade/projeto, prazo, situação do ERP, orçamento, realizado e diferença (previsto menos real).
- `GET /api/controladoria/orcamento-executivo/projetos/detalhe?empresa=1&unidade=10&projeto=23`: identificação completa, campos financeiros e tabelas de itens/movimentos/OCs presentes na fonte.
- Fonte: Controle de Projetos, `wrc750d01` / saída `wrc750r01`, menu 30068, módulo Suprimentos (Novo) 27932; primeira integração na empresa 1, todas as unidades.
- Recorte solicitado: criação e movimento de 01/01/2019 até a referência da coleta.
- Importação atômica, com conferência do total de projetos e rejeição de chaves repetidas ou valores incompatíveis. Arquivos originais preservados; nenhuma linha de exemplo é publicada como dado real.
- Sem carga confirmada, a API informa `em_processamento: true`; a tela acompanha a coleta automaticamente, sem apresentar zeros ou projetos fictícios.
- Situação do projeto é a original. Status de prazo considera encerramento/cancelamento e a previsão de encerramento pela data de São Paulo.
- Módulos autoritativos: `Banco/postgresql_granja/modulos_persistentes/orcamento_executivo.py` e `projetos_financeiro.py`, ambos protegidos no Docker. O Dockerfile inclui o novo módulo, e o compose possui seu volume persistente.
- Coleta/importação e checkpoints: `Automacao/Projetos_20261215`. Confirma a janela `wpd007m1` antes de aguardar o arquivo, preservando processos já solicitados. A atualização diária começa em 16/12/2026 às 00h30, em tarefa exclusiva do Windows, usando a primeira conta livre entre 1, 2 e 3; conta 4 permanece no monitoramento.


Base provisória aprovada pelo usuário: processo **4076913**, conta Power BI 1, **264 projetos**, carregado em 15/12/2026. O arquivo possui escopo integral (1900 até 15/12/2026), preservado explicitamente como provisório; o recorte de 2019 continua configurado para a coleta regular. O valor real da listagem é o `Vlr. Real` do cabeçalho do projeto, conforme o exemplo AN NR 12 enviado pelo usuário. O `Valor Real` do resumo financeiro é preservado em seção própria: a fonte contém valores diferentes entre essas duas apresentações, portanto a implementação não os intercambia. As coletas regulares usam uma conta livre entre 1, 2 e 3. Retomadas preservam a conta e o processo originais, com checkpoints por data.
- A API retorna `empresa_nome` e `unidade_nome` extraídos da identificação original do projeto, junto aos respectivos códigos.
- A lista possui totais fixos de previsto, real e diferença para todos os projetos dos filtros selecionados. Empresa, unidade, situação, status e datas de criação usam pesquisa e seleção múltipla.
- O detalhe abre na própria página; mantém os movimentos e as OCs e apresenta o resumo financeiro original em faixa horizontal no final.
- Dois gráficos acima da lista somam o valor real do cabeçalho por situação do projeto e por status, usando os mesmos filtros e centavos dos totais. Valores completos aparecem ao passar o mouse.
- O status inicia com Atrasado e No prazo; Encerrado permanece como opção desmarcada. Limpar filtros restaura essa seleção inicial.
- No gráfico por situação, BLOQUEADO soma o valor previsto; as demais situações somam o valor real. O título, a nota e o tooltip indicam a base de valor. O gráfico por status e os totais de realizado mantêm o valor real original.
- A lista de projetos e as tabelas de movimentos/OCs permitem ordenar pelos cabeçalhos, alternando maior/menor. A comparação considera números brasileiros, valores monetários, datas e prazo em dias; campos vazios permanecem ao final.
- Clicar numa barra de situação ou status seleciona a categoria no filtro correspondente, preserva os outros filtros e atualiza lista, totais e gráficos. Limpar filtros restaura a seleção inicial de status.


Agenda de Projetos atualizada em 15/12/2026: tarefa Windows `BI Granja - Projetos Diario 00h30`, diariamente às 00h30 (America/Sao_Paulo), primeira execução em 16/12. A rotina foi removida de `DAILY` em `Agenda_2h/agenda.py`, evitando duplicação na fila geral. Configuração: `Automacao/Projetos_20261215/agendamento.json`; iniciador: `executar_diario_projetos.py`. A reserva global aceita `AGROSYS_POOL_CONTAS=1,2,3`; a retomada escolhe a conta original pelo checkpoint. Espera máxima de geração: 7200s, consultas a cada 30s, `manter_processo=True`. A tarefa impede instâncias simultâneas, pode despertar o computador e reutiliza a carga do dia já concluída. Tentativas após interrupções reaproveitam o processo confirmado, sem nova solicitação.

Um segundo clique na mesma barra do gráfico remove a seleção aplicada por ela e restaura a seleção anterior daquele filtro. Alterações manuais e Limpar filtros descartam a seleção temporária do gráfico.
