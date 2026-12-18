from pathlib import Path
import json,subprocess,sys,time
from datetime import datetime
root=Path(r'C:\BI_Granja')
pause=root/'Automacao/Agenda_2h/pausa_periodica.json'
while True:
 result=subprocess.run([sys.executable,'-u',str(Path(__file__).with_name('coletar_semanal.py'))])
 if result.returncode==0:break
 print('Coleta pendente; retomando o mesmo processo em 5 minutos.',flush=True);time.sleep(300)
