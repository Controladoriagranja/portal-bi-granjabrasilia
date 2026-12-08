# Conferência de Fretes — Controladoria

Painel independente do BI de Logística, com acesso validado pela CENTRAL.

- Sem conhecimento e título: pendente de lançamento.
- Conhecimento e título com status PL: pendente de pagamento.
- Mesma empresa/unidade/OC/resumo com CT-es distintos: possível duplicidade, inclusive quando um documento só existe no histórico.
- Resumos diferentes na mesma OC não geram alerta.
- Documento ausente da exportação mais recente: mantido para conferência, sem inferir pagamento.

O PostgreSQL preserva cada versão dos arquivos em `controladoria.fretes_coletas` e `controladoria.fretes_historico`. Um gatilho captura a versão na mesma transação da importação, antes que uma importação posterior substitua a camada bruta. O histórico começa com a base disponível na implantação; versões já apagadas antes dessa implantação não podem ser recuperadas por esta rotina.

A tarefa `BI Granja - Conferencia Fretes Controladoria` confere novas versões a cada cinco minutos e atualiza apenas a projeção `fretes_painel`, em transação. A atualização desta projeção nunca apaga o histórico. A tela consulta `/api/controladoria/fretes` com paginação por rolagem, filtros e ordenação no servidor. Acesso exclusivo para Admin. Diretores e usuários com permissões por setor ou relatório não podem visualizar o cartão nem consultar os dados ou o histórico pelo link direto.

Nenhuma rotina desta integração lança ou paga fretes.
