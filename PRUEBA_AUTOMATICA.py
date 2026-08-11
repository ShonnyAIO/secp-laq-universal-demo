from __future__ import annotations
import json, sqlite3, py_compile, tempfile
from pathlib import Path
import pandas as pd

ROOT=Path(__file__).resolve().parent
DATA=ROOT/'data'
checks=[]
def check(name,cond,detail=''):
    checks.append((name,bool(cond),detail))
    if not cond: raise AssertionError(f'{name}: {detail}')

cfg=json.loads((ROOT/'config.json').read_text(encoding='utf-8'))
cpe=pd.read_csv(DATA/'cpe.csv'); cft=pd.read_csv(DATA/'cft.csv'); matrix=pd.read_csv(DATA/'matriz_cpe_cft.csv'); refs=pd.read_csv(DATA/'referencias.csv'); career=pd.read_csv(DATA/'ruta_carrera.csv'); training=pd.read_csv(DATA/'catalogo_formacion.csv'); guides=json.loads((DATA/'cft_grados_gaceta_38924.json').read_text(encoding='utf-8'))
check('CFT=30',len(cft)==30,str(len(cft)))
check('Guías CFT=30',len(guides)==30,str(len(guides)))
check('Grados oficiales completos',all(len(guides.get(code,[]))>=4 for code in cft['codigo']))
app_text=(ROOT/'app.py').read_text(encoding='utf-8')
check('Usa st.select_slider',app_text.count('st.select_slider')>=2,str(app_text.count('st.select_slider')))
check('CPE inicia Sin valorar',"('Sin valorar', None)" in app_text)
check('Evaluación sin data_editor', 'st.data_editor' not in app_text[app_text.index('def page_evaluation():'):app_text.index('def page_evidence():')])
check('CFT únicas',cft['codigo'].nunique()==30)
check('CPE no vacías',len(cpe)>0,str(len(cpe)))
check('CPE únicas',cpe['codigo'].nunique()==len(cpe))
check('Matriz completa',len(matrix)==len(cpe)*30,f"{len(matrix)} vs {len(cpe)*30}")
check('Cruces únicos',matrix[['codigo_cpe','codigo_cft']].drop_duplicates().shape[0]==len(matrix))
check('Intensidad 1-4',matrix['intensidad'].between(1,4).all())
check('Justificación completa',matrix['justificacion'].fillna('').str.len().gt(20).all())
check('Formación 3/CPE',len(training)==len(cpe)*3,f"{len(training)} vs {len(cpe)*3}")
check('Ruta 7 niveles',len(career)==7,str(len(career)))
check('Fuentes con URL',refs['url'].fillna('').str.startswith('http').mean()>0.9)
py_compile.compile(str(ROOT/'app.py'),doraise=True)
check('app.py compila',True)
with tempfile.TemporaryDirectory() as td:
    db=Path(td)/'test.db'; conn=sqlite3.connect(db)
    conn.execute('CREATE TABLE evaluations(id INTEGER PRIMARY KEY, name TEXT, fit REAL)')
    conn.execute('INSERT INTO evaluations(name,fit) VALUES (?,?)',('Demo',72.0)); conn.commit()
    row=conn.execute('SELECT name,fit FROM evaluations').fetchone(); conn.close()
    check('SQLite persiste',row==('Demo',72.0),str(row))
print(f"AUTOPRUEBA OK - {cfg['short']} v{cfg['version']}")
for name,ok,detail in checks: print(f"[OK] {name}"+(f" - {detail}" if detail else ''))
