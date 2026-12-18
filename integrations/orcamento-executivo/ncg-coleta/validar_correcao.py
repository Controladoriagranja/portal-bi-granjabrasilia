from pathlib import Path
import json,subprocess
from bs4 import BeautifulSoup
root=Path(r"\\192.168.1.139\Controladoria\BI_Granja\Exportacoes\Controladoria\NCG")
code="from servico_zootecnico import banco\nimport json\nwith banco() as c: print(json.dumps(c.execute('SELECT empresa,dados FROM orcamento_html.ncg_gerencial').fetchall()))"
rows=json.loads(subprocess.check_output(['docker','exec','bi_granja_zootecnico','python','-c',code],text=True));db={r['empresa']:r['dados']for r in rows};checked=0;empty=[]
for year in [2025,2026]:
 folder=root/f'correcao_contexto_{year}';state=json.loads((folder/'estado.json').read_text(encoding='utf-8'))
 assert all(state.get(str(i),{}).get('status')=='IMPORTADO'for i in range(1,20))
 for company in range(1,20):
  data=db[str(company)];actual={r[0]:dict(zip(data['colunas'][2:],r[2:]))for r in data['linhas']}
  soup=BeautifulSoup((folder/f'empresa_{company}.html').read_text(encoding='utf-8'),'html.parser');rr=[[c.get_text(' ',strip=True)for c in tr.find_all(['td','th'],recursive=False)]for tr in soup.find_all('tr')];header=next((r for r in rr if r[:2]==['Conta','Conta Nome']),None)
  if not header:
   assert not any(v for r in actual.values()for m,v in r.items()if m.endswith('/'+str(year)))
   empty.append((year,company));continue
  ix=[i for i,v in enumerate(header)if v.endswith('/'+str(year))]
  assert len(ix)==12
  for row in rr:
   if len(row)==len(header)and row[0].isdigit():
    for i in ix:assert actual[row[0]][header[i]]==row[i],(year,company,row[0],header[i]);checked+=1
print('VALIDADO',checked,'valores mensais originais; sem movimento:',empty)
