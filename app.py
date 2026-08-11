from __future__ import annotations

import hashlib
import html
import json
import math
import os
import re
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "data"
DB_PATH = APP_DIR / "secp_local.db"
REPO_DIR = APP_DIR / "repositorio_demo"
REPO_DIR.mkdir(parents=True, exist_ok=True)

CONFIG = json.loads((APP_DIR / "config.json").read_text(encoding="utf-8"))
CPE = pd.read_csv(DATA_DIR / "cpe.csv")
CFT = pd.read_csv(DATA_DIR / "cft.csv")
MATRIX = pd.read_csv(DATA_DIR / "matriz_cpe_cft.csv")
REFS = pd.read_csv(DATA_DIR / "referencias.csv")
CAREER = pd.read_csv(DATA_DIR / "ruta_carrera.csv")
TRAINING = pd.read_csv(DATA_DIR / "catalogo_formacion.csv")
CFT_GRADE_GUIDES = json.loads((DATA_DIR / "cft_grados_gaceta_38924.json").read_text(encoding="utf-8"))

st.set_page_config(page_title=f"{CONFIG['short']} v0.3", page_icon=CONFIG.get('emoji','🧪'), layout="wide", initial_sidebar_state="expanded")

CSS = """
<style>
:root{--navy:#08233f;--blue:#0b63ce;--sky:#eaf7ff;--green:#1f8a70;--gold:#f0b429;--red:#d64545;--purple:#5b4b8a;}
.block-container{padding-top:1.8rem;padding-bottom:2rem;max-width:1500px}
h1,h2,h3{color:var(--navy);letter-spacing:-.02em}
[data-testid="stSidebar"]{background:#f3f7fb}
.hero{border:1px solid #b7e3ff;background:linear-gradient(135deg,#ffffff 0%,#eef9ff 100%);border-radius:18px;padding:26px 28px;box-shadow:0 6px 18px rgba(8,35,63,.08)}
.badge{display:inline-block;padding:6px 10px;border-radius:999px;margin:4px;background:#eef8ff;color:#0b63ce;border:1px solid #b7e3ff;font-size:12px;text-decoration:none}
.card{border:1px solid #dfe7ef;border-radius:14px;padding:16px;background:#fff;box-shadow:0 2px 8px rgba(8,35,63,.04);margin-bottom:10px}
.info-blue{border-left:6px solid #0b63ce;padding:13px 15px;background:#eaf4ff;border-radius:8px;margin:10px 0}
.info-yellow{border-left:6px solid #f0b429;padding:13px 15px;background:#fff7df;border-radius:8px;margin:10px 0}
.info-red{border-left:6px solid #d64545;padding:13px 15px;background:#fff0f0;border-radius:8px;margin:10px 0}
.info-green{border-left:6px solid #1f8a70;padding:13px 15px;background:#eefaf6;border-radius:8px;margin:10px 0}
.reading{border:1px solid #cfe3f5;background:#f7fbff;border-radius:10px;padding:12px 14px;margin:6px 0 12px;color:#294861}
.footer{font-size:12px;color:#6b7280;border-top:1px solid #e5e7eb;margin-top:2rem;padding-top:1rem}
.kpi-label{color:#526579;font-size:12px}.small{font-size:12px;color:#607080}
.stToolbarActions{ display: none; }
.stAppHeader { display: none; }
@media (max-width: 800px){.block-container{padding-left:1rem;padding-right:1rem}.hero{padding:18px}.badge{font-size:10px;padding:5px 8px}}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

# ---------------------------- Persistence -----------------------------------
def db_conn():
    conn=sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory=sqlite3.Row
    return conn


def init_db():
    with db_conn() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS evaluations(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL, employee_code TEXT NOT NULL, name TEXT NOT NULL,
            role TEXT, area TEXT, target_level TEXT, cpe_score REAL, cft_score REAL,
            evidence_score REAL, fit_score REAL, performance_score REAL, potential_score REAL, box_label TEXT, career_level TEXT,
            notes TEXT, cpe_json TEXT NOT NULL, cft_json TEXT NOT NULL, plan_json TEXT NOT NULL,
            formula_version TEXT NOT NULL, app_version TEXT NOT NULL)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS evidences(
            id INTEGER PRIMARY KEY AUTOINCREMENT, evaluation_id INTEGER, timestamp TEXT,
            employee_code TEXT, cpe_code TEXT, cft_code TEXT, evidence_type TEXT,
            title TEXT, file_name TEXT, file_path TEXT, url TEXT, status TEXT, verified_by TEXT,
            FOREIGN KEY(evaluation_id) REFERENCES evaluations(id))""")
        existing={row[1] for row in conn.execute("PRAGMA table_info(evaluations)").fetchall()}
        for col in ('performance_score','potential_score'):
            if col not in existing:
                conn.execute(f"ALTER TABLE evaluations ADD COLUMN {col} REAL")
        conn.commit()
init_db()


def get_evaluations() -> pd.DataFrame:
    with db_conn() as conn:
        return pd.read_sql_query("SELECT * FROM evaluations ORDER BY id DESC", conn)


def get_evidences(eval_id: int|None=None) -> pd.DataFrame:
    with db_conn() as conn:
        if eval_id:
            return pd.read_sql_query("SELECT * FROM evidences WHERE evaluation_id=? ORDER BY id DESC",conn,params=[eval_id])
        return pd.read_sql_query("SELECT * FROM evidences ORDER BY id DESC",conn)


def save_evaluation(payload: dict[str,Any]) -> int:
    fields=['timestamp','employee_code','name','role','area','target_level','cpe_score','cft_score','evidence_score','fit_score','performance_score','potential_score','box_label','career_level','notes','cpe_json','cft_json','plan_json','formula_version','app_version']
    vals=[payload[f] for f in fields]
    q=f"INSERT INTO evaluations({','.join(fields)}) VALUES ({','.join(['?']*len(fields))})"
    with db_conn() as conn:
        cur=conn.execute(q,vals); conn.commit(); return int(cur.lastrowid)


def update_plan(eval_id:int, plan:list[dict[str,Any]]):
    with db_conn() as conn:
        conn.execute("UPDATE evaluations SET plan_json=? WHERE id=?",(json.dumps(plan,ensure_ascii=False),eval_id)); conn.commit()


def save_evidence(row:dict[str,Any]):
    fields=['evaluation_id','timestamp','employee_code','cpe_code','cft_code','evidence_type','title','file_name','file_path','url','status','verified_by']
    with db_conn() as conn:
        conn.execute(f"INSERT INTO evidences({','.join(fields)}) VALUES ({','.join(['?']*len(fields))})",[row.get(f,'') for f in fields]); conn.commit()

# ---------------------------- Scoring / XAI ----------------------------------
EVIDENCE_MAP={'Sin evidencia':0,'Declarada':35,'Adjunta':70,'Verificada':100}
POTENTIAL_CODES=['CG-06','CG-07','CG-08','CG-13','CG-14','CG-17','CG-20','CG-28']


def normalize_grade(value:float,min_v:float,max_v:float)->float:
    if pd.isna(value) or max_v<=min_v: return float('nan')
    return max(0.0,min(100.0,(float(value)-float(min_v))/(float(max_v)-float(min_v))*100.0))


def band(v:float)->str:
    return 'Bajo' if v<60 else ('Medio' if v<80 else 'Alto')


def box_label(x:float,y:float)->str:
    labels={
      ('Alto','Alto'):'Talento crítico / Referente',('Alto','Medio'):'Alto desempeño estable',('Alto','Bajo'):'Experto focalizado',
      ('Medio','Alto'):'Potencial acelerable',('Medio','Medio'):'Desarrollo consistente',('Medio','Bajo'):'Soporte operativo con seguimiento',
      ('Bajo','Alto'):'Potencial latente con brechas',('Bajo','Medio'):'Plan intensivo de mejora',('Bajo','Bajo'):'Riesgo de desempeño / Reentrenamiento'
    }
    return labels[(band(x),band(y))]


def career_from_fit(fit:float, critical_block:bool)->str:
    if critical_block: return str(CAREER.iloc[0]['denominacion'])+' (bloqueo crítico)'
    idx=0 if fit<45 else (1 if fit<58 else (2 if fit<70 else (3 if fit<80 else (4 if fit<88 else (5 if fit<95 else 6)))))
    return str(CAREER.iloc[min(idx,len(CAREER)-1)]['denominacion'])


def manifested_cft(cpe_df:pd.DataFrame)->pd.DataFrame:
    curr=dict(zip(cpe_df['codigo'],cpe_df['nivel_actual']))
    out=[]
    for _,row in CFT.iterrows():
        m=MATRIX[MATRIX['codigo_cft']==row['codigo']]
        vals=[]; weights=[]
        for _,rel in m.iterrows():
            val=curr.get(rel['codigo_cpe'])
            if pd.notna(val):
                vals.append(float(val)/4*100); weights.append(float(rel['intensidad']))
        score=sum(v*w for v,w in zip(vals,weights))/sum(weights) if weights and sum(weights)>0 else float('nan')
        out.append({'codigo':row['codigo'],'manifestacion_cpe':score})
    return pd.DataFrame(out)


def generate_plan(cpe_eval:pd.DataFrame,cft_eval:pd.DataFrame,fit:float)->list[dict[str,Any]]:
    rows=[]
    gaps=cpe_eval[cpe_eval['brecha_puntos']>0.01].sort_values(['prioridad','brecha_puntos'],ascending=[False,False])
    for _,g in gaps.iterrows():
        cat=TRAINING[TRAINING['codigo_cpe']==g['codigo']]
        if g['brecha_pct']>=50: picks=['Curso','Entrenamiento','Pasantía/Proyecto']
        elif g['brecha_pct']>=25: picks=['Entrenamiento','Pasantía/Proyecto']
        else: picks=['Entrenamiento']
        rel=MATRIX[(MATRIX['codigo_cpe']==g['codigo']) & (MATRIX['intensidad']>=3)].sort_values('intensidad',ascending=False)
        cft_codes=', '.join(rel['codigo_cft'].head(6).tolist())
        for typ in picks:
            r=cat[cat['tipo_accion']==typ]
            if r.empty: continue
            r=r.iloc[0]
            horizon='0-30 días' if g['brecha_pct']>=50 else ('31-60 días' if g['brecha_pct']>=25 else '61-90 días')
            rows.append({
              'codigo_cpe':g['codigo'],'cpe':g['nombre'],'brecha_pct':round(float(g['brecha_pct']),1),'cft_fortalecidas':cft_codes,
              'tipo_accion':typ,'accion_recomendada':r['accion_formativa'],'duracion_horas':int(r['duracion_horas']),
              'horizonte':horizon,'responsable':'Supervisor inmediato + RR.HH./Formación + referente técnico',
              'evidencia_requerida':r['evidencia_requerida'],'indicador_cierre':r['criterio_cierre'],
              'fuente_verificacion':r['fuente_verificacion'],'url_fuente':r['url_fuente'],'estado':'Pendiente',
              'origen_recomendacion':'Motor local explicable v0.3','explicacion':f"Se recomienda porque {g['codigo']} presenta una brecha de {g['brecha_pct']:.1f}% respecto al perfil objetivo."
            })
    if not rows:
        rows.append({'codigo_cpe':'TRANSVERSAL','cpe':'Consolidación y transferencia','brecha_pct':0.0,'cft_fortalecidas':'CG-08, CG-13, CG-14, CG-17, CG-23','tipo_accion':'Proyecto/Mentoría','accion_recomendada':'Conducir una mejora documentada y transferir una lección aprendida al equipo.','duracion_horas':24,'horizonte':'Continuo','responsable':'Evaluado + Supervisor','evidencia_requerida':'Informe de mejora, presentación, retroalimentación y verificación de impacto.','indicador_cierre':'Transferencia completada y mejora verificada.','fuente_verificacion':'Sistema de gestión del laboratorio','url_fuente':'','estado':'Pendiente','origen_recomendacion':'Motor local explicable v0.3','explicacion':'El perfil no presenta brechas técnicas significativas; se prioriza consolidación y transferencia.'})
    return rows


def calculate(form:dict[str,Any])->dict[str,Any]:
    cpe=form['cpe'].copy(); cft=form['cft'].copy()
    cpe['nivel_actual']=pd.to_numeric(cpe['nivel_actual'],errors='coerce')
    cpe['nivel_objetivo']=pd.to_numeric(cpe['nivel_objetivo'],errors='coerce')
    cft['grado_observado']=pd.to_numeric(cft['grado_observado'],errors='coerce')
    missing_cpe=cpe['nivel_actual'].isna().sum(); missing_cft=cft['grado_observado'].isna().sum()
    if missing_cpe or missing_cft:
        raise ValueError(f"Complete la evaluación: faltan {missing_cpe} CPE y {missing_cft} CFT por valorar.")
    invalid_cft=cft[(cft['grado_observado']<cft['grado_min'])|(cft['grado_observado']>cft['grado_max'])]
    if not invalid_cft.empty:
        codes=', '.join(invalid_cft['codigo'].tolist())
        raise ValueError(f"Grados CFT fuera de la escala oficial: {codes}. Revise mínimos y máximos.")
    cpe['nivel_actual']=cpe['nivel_actual'].clip(0,4)
    cpe['nivel_objetivo']=cpe['nivel_objetivo'].clip(0.5,4)
    cpe['brecha_puntos']=(cpe['nivel_objetivo']-cpe['nivel_actual']).clip(lower=0)
    cpe['brecha_pct']=(cpe['brecha_puntos']/cpe['nivel_objetivo']*100).fillna(0)
    cpe['prioridad']=cpe['critica'].map({True:2,False:1})
    weights=cpe['peso'].astype(float)
    cpe_score=(cpe['nivel_actual']/4*100*weights).sum()/weights.sum()
    fit=(cpe[['nivel_actual','nivel_objetivo']].min(axis=1)*weights).sum()/(cpe['nivel_objetivo']*weights).sum()*100
    evidence_score=cpe['estado_evidencia'].map(EVIDENCE_MAP).fillna(0).mul(weights).sum()/weights.sum()
    manifest=manifested_cft(cpe)
    cft=cft.merge(manifest,on='codigo',how='left')
    cft['puntaje_directo']=cft.apply(lambda r:normalize_grade(r['grado_observado'],r['grado_min'],r['grado_max']),axis=1)
    cft['puntaje_combinado']=0.70*cft['puntaje_directo']+0.30*cft['manifestacion_cpe']
    cft_score=cft['puntaje_combinado'].mean()
    potential=cft[cft['codigo'].isin(POTENTIAL_CODES)]['puntaje_combinado'].mean()
    x=0.85*cpe_score+0.15*evidence_score; y=potential
    critical_block=bool(((cpe['critica']==True)&(cpe['nivel_actual']<2.0)).any())
    box=box_label(x,y); career=career_from_fit(fit,critical_block)
    plan=generate_plan(cpe,cft,fit)
    return {'cpe':cpe,'cft':cft,'cpe_score':cpe_score,'cft_score':cft_score,'evidence_score':evidence_score,'fit_score':fit,'x':x,'y':y,'box':box,'career':career,'critical_block':critical_block,'plan':plan}

# ---------------------------- Form state -------------------------------------
def blank_form(target_level:str='N3')->dict[str,Any]:
    target_row=CAREER[CAREER['nivel']==target_level]
    target=float(target_row['objetivo_cpe'].iloc[0]) if not target_row.empty else 3.0
    cpe=CPE[['codigo','nombre','dominio','peso','critica']].copy()
    cpe['nivel_actual']=float('nan'); cpe['nivel_objetivo']=target; cpe['estado_evidencia']='Sin evidencia'; cpe['nota_evidencia']=''
    cft=CFT[['codigo','competencia','grado_min','grado_max','categoria']].copy()
    cft['grado_observado']=float('nan')
    return {'meta':{'employee_code':'','name':'','role':'','area':CONFIG.get('area_default',''),'target_level':target_level,'notes':''},'cpe':cpe,'cft':cft,'result':None,'saved_id':None,'token':0}

if 'eval_form' not in st.session_state:
    st.session_state.eval_form=blank_form('N3')


def load_eval_record(eval_id:int):
    ev=get_evaluations(); row=ev[ev['id']==eval_id]
    if row.empty: return
    r=row.iloc[0]
    cpe=pd.DataFrame(json.loads(r['cpe_json'])); cft=pd.DataFrame(json.loads(r['cft_json']))
    base=blank_form(str(r['target_level']))
    # keep only editable columns while preserving original schema
    base['meta']={'employee_code':r['employee_code'],'name':r['name'],'role':r['role'],'area':r['area'],'target_level':r['target_level'],'notes':r['notes']}
    for col in base['cpe'].columns:
        if col in cpe.columns: base['cpe'][col]=cpe[col].values
    for col in base['cft'].columns:
        if col in cft.columns: base['cft'][col]=cft[col].values
    base['result']=calculate(base); base['saved_id']=int(eval_id); base['token']=st.session_state.eval_form.get('token',0)+1
    st.session_state.eval_form=base


# ---------------------- Slider evaluation helpers ----------------------------
CPE_LEVELS = [
    ('Sin valorar', None),
    ('0 · Sin evidencia de dominio', 0.0),
    ('1 · Básico / requiere guía constante', 1.0),
    ('2 · Operativo con apoyo o supervisión', 2.0),
    ('3 · Competente y autónomo', 3.0),
    ('4 · Avanzado / mentor / referente', 4.0),
]
CPE_LABEL_TO_VALUE = {label: value for label, value in CPE_LEVELS}


def _is_missing(value: Any) -> bool:
    try:
        return bool(pd.isna(value))
    except Exception:
        return value is None


def cpe_label_from_value(value: Any) -> str:
    if _is_missing(value):
        return 'Sin valorar'
    numeric = float(value)
    return min(CPE_LEVELS[1:], key=lambda pair: abs(float(pair[1]) - numeric))[0]


def cft_options(code: str) -> list[str]:
    rows = CFT_GRADE_GUIDES.get(code, [])
    options = ['Sin valorar']
    for row in rows:
        indicator = re.sub(r'\s+', ' ', str(row.get('indicador', ''))).strip()
        if len(indicator) > 82:
            indicator = indicator[:79].rstrip() + '...'
        options.append(f"{int(row['grado'])} · {indicator}")
    return options


def cft_grade_from_label(label: str) -> float:
    if label == 'Sin valorar':
        return float('nan')
    return float(int(label.split('·', 1)[0].strip()))


def cft_label_from_value(code: str, value: Any) -> str:
    if _is_missing(value):
        return 'Sin valorar'
    grade = int(round(float(value)))
    prefix = f'{grade} ·'
    for option in cft_options(code):
        if option.startswith(prefix):
            return option
    return 'Sin valorar'


def cft_guide_for_grade(code: str, grade: Any) -> dict[str, Any] | None:
    if _is_missing(grade):
        return None
    grade_i = int(round(float(grade)))
    for row in CFT_GRADE_GUIDES.get(code, []):
        if int(row.get('grado')) == grade_i:
            return row
    return None


# ---------------------------- UI helpers -------------------------------------
def interpretation(title:str,how:str,importance:str):
    st.markdown(f'<div class="reading"><b>Cómo leer {html.escape(title)}:</b> {html.escape(how)}<br><b>Importancia:</b> {html.escape(importance)}</div>',unsafe_allow_html=True)


def source_badges()->str:
    badges=[]
    for b in CONFIG.get('refs_badges',[]):
        match=REFS[REFS['referencia'].str.contains(re.escape(b.split()[0]),case=False,na=False)]
        url=match.iloc[0]['url'] if not match.empty else ''
        if isinstance(url,str) and url.startswith('http'):
            badges.append(f'<a class="badge" href="{html.escape(url)}" target="_blank">{html.escape(b)}</a>')
        else:
            badges.append(f'<span class="badge">{html.escape(b)}</span>')
    return ''.join(badges)


def footer():
    st.markdown(f'<div class="footer">{html.escape(CONFIG["short"])} v0.3 · Demo localhost estandarizado · Herramienta de apoyo al desarrollo y seguimiento de competencias. No sustituye regulación, acreditación, auditoría oficial, protocolos sectoriales ni juicio profesional autorizado.</div>',unsafe_allow_html=True)


def nav():
    st.sidebar.title(CONFIG['short'])
    st.sidebar.caption(CONFIG['title'])
    items=['Inicio','Base metodológica de la herramienta inteligentista','Competencias Fundamentales Transversales (CFT)','Competencias Profesionales Específicas (CPE)','Matriz CPE-CFT','Evaluación','Evidencias y trazabilidad','Plan de desarrollo y carrera','Dashboard gerencial','Reportes']
    page=st.sidebar.radio('Navegación',items)
    st.sidebar.divider()
    st.sidebar.caption('v0.3 · SQLite · XAI · repositorio demo')
    return page

# ---------------------------- Pages ------------------------------------------
def page_home():
    hero=(f'<div class="hero"><h1>{html.escape(CONFIG["short"])}</h1>'
          f'<h2>{html.escape(CONFIG["title"])}</h2>'
          f'<p>Herramienta local para diagnosticar, desarrollar y seguir Competencias Profesionales Específicas y Competencias Fundamentales Transversales en {html.escape(CONFIG["sector"])}, con brechas, evidencias, ruta de carrera y asistencia de IA explicable opcional.</p>'
          f'<div>{source_badges()}</div></div>')
    st.markdown(hero,unsafe_allow_html=True)
    c1,c2,c3,c4=st.columns(4)
    c1.metric('Competencias Profesionales Específicas',len(CPE)); c2.metric('Competencias Fundamentales Transversales',len(CFT)); c3.metric('Cruces CPE-CFT',len(MATRIX)); c4.metric('Fuentes visibles',len(REFS))
    st.header('Qué evalúa y organiza')
    st.markdown(f"- **Dominio profesional:** {len(CPE)} CPE propias de {CONFIG['sector']}, con nivel actual, objetivo, brecha y evidencia.\n- **Desempeño fundamental transversal:** las 30 CFT de la Gaceta Oficial N.º 38.924, con grado oficial y puntaje normalizado.\n- **Desarrollo recursivo:** las CFT cualifican la práctica profesional y la práctica de las CPE genera experiencias para fortalecer y evidenciar las CFT.\n- **Crecimiento profesional:** evaluación, 9-Box, plan verificable, evidencias, dashboard, reportes y ruta de carrera.")
    st.markdown('<div class="info-blue"><b>9-Box:</b> La matriz 9-Box se utiliza como instrumento de visualización y apoyo a la decisión. No sustituye la evaluación profesional, técnica, conductual, legal o documental, ni determina por sí sola la promoción, permanencia o idoneidad del trabajador.</div>',unsafe_allow_html=True)
    st.markdown('<div class="info-yellow"><b>Uso responsable:</b> Esta herramienta apoya decisiones de diagnóstico, formación, desarrollo y carrera. No sustituye protocolos oficiales, requisitos de acreditación, dictámenes regulatorios, decisiones clínicas o sanitarias, auditorías formales ni el juicio profesional autorizado.</div>',unsafe_allow_html=True)
    st.markdown('<div class="info-red"><b>Límite crítico:</b> Una puntuación favorable no autoriza a ejecutar actividades para las cuales la persona no haya sido formalmente capacitada, evaluada, autorizada o supervisada. Las brechas críticas de seguridad, calidad, ética o integridad de datos requieren intervención humana.</div>',unsafe_allow_html=True)
    footer()


def page_method():
    st.title('Base metodológica de la herramienta inteligentista')
    st.write('Este módulo explica la lógica común, las fuentes, las fórmulas y los límites de la herramienta. Todas las recomendaciones son trazables y deben ser revisadas por personas autorizadas.')
    st.subheader('Relación recursiva de desarrollo profesional')
    nodes=['CFT: capacidades fundamentales','CPE: práctica profesional','Evidencia objetiva','Retroalimentación y aprendizaje','Plan de carrera']
    fig=go.Figure(go.Sankey(node=dict(label=nodes,pad=20,thickness=22),link=dict(source=[0,1,1,2,3,3],target=[1,2,3,3,0,4],value=[5,5,4,5,4,3])))
    fig.update_layout(height=390,margin=dict(l=20,r=20,t=20,b=20)); st.plotly_chart(fig,use_container_width=True)
    interpretation('el flujo recursivo','siga las flechas: las CFT cualifican la ejecución de CPE; la práctica produce evidencia; la evidencia permite retroalimentar, aprender y construir el plan de carrera.','Evita tratar las competencias como listas aisladas y muestra un ciclo de desarrollo verificable.')
    st.subheader('Matriz CPE-CFT y escala de intensidad')
    st.markdown('**Eje X:** CG-01 a CG-30 (CFT).  **Eje Y:** CPE sectoriales. Cada celda registra intensidad 1-4, justificación y evidencia esperada. Todas las CFT se consideran en todas las CPE; la intensidad distingue relación transversal, complementaria, directa o crítica.')
    st.latex(r"CFT_{combinada}=0.70\times CFT_{observada\ normalizada}+0.30\times Manifestacion_{CPE}")
    st.latex(r"Puntaje\ normalizado=\frac{Grado\ observado-Grado\ minimo}{Grado\ maximo-Grado\ minimo}\times 100")
    st.latex(r"Adecuacion\ al\ perfil=\frac{\sum_i min(CPE_{actual,i},CPE_{objetivo,i})\times peso_i}{\sum_i CPE_{objetivo,i}\times peso_i}\times 100")
    st.markdown('<div class="info-green"><b>XAI aplicada:</b> la herramienta muestra entradas, escalas, pesos, fórmulas, brechas, reglas críticas, fuentes y explicación de cada recomendación. La IA generativa es opcional y nunca reemplaza la decisión del supervisor, RR.HH. o comité autorizado.</div>',unsafe_allow_html=True)
    st.subheader('Lógica SECP estandarizada')
    st.markdown(f"1. **CPE:** comprender, ejecutar, interpretar y documentar actividades de {CONFIG['sector']} con evidencia, seguridad, trazabilidad y criterio profesional.\n2. **CFT:** capacidades conductuales, cognitivas, éticas, relacionales y organizacionales que atraviesan la práctica.\n3. **Matriz CPE-CFT:** el dominio profesional se consolida fortaleciendo y evidenciando CFT en situaciones reales.\n4. **9-Box:** desempeño CPE ponderado por evidencia + potencial CFT de aprendizaje, adaptación, liderazgo e innovación.\n5. **Ruta de carrera:** desarrollo progresivo con brechas, cursos, entrenamientos, pasantías, mentoría, proyectos y evidencia documentada.\n6. **Enfoque inteligentista:** conecta inteligencia individual, colectiva, artificial y creativa para transformar datos y experiencia en decisiones responsables, aprendizaje, innovación y mejora.")
    st.subheader('Referencias y Bases Metodológicas')
    for _,r in REFS.iterrows():
        st.markdown(f"<div class='card'><b>{html.escape(str(r['referencia']))}</b><br><span class='small'>{html.escape(str(r['titulo_oficial']))} · {html.escape(str(r['institucion']))} · {html.escape(str(r['tipo']))}</span><p>{html.escape(str(r['aporte']))}</p><b>Autoridad:</b> {html.escape(str(r['autoridad']))} &nbsp; <a href='{html.escape(str(r['url']))}' target='_blank'>Consultar fuente oficial</a></div>",unsafe_allow_html=True)
    footer()


def page_cft():
    st.title('Competencias Fundamentales Transversales (CFT)')
    st.caption('Denominación inteligentista de las 30 competencias genéricas establecidas en la Gaceta Oficial N.º 38.924. Se conservan los códigos CG-01 a CG-30 para trazabilidad normativa.')
    cat=st.multiselect('Filtrar por categoría',sorted(CFT['categoria'].unique()))
    q=st.text_input('Buscar CFT')
    df=CFT.copy()
    if cat: df=df[df['categoria'].isin(cat)]
    if q: df=df[df.astype(str).agg(' '.join,axis=1).str.contains(q,case=False,na=False)]
    st.dataframe(df[['codigo','competencia','categoria','grado_min','grado_max','definicion']],use_container_width=True,hide_index=True)
    st.download_button('Descargar catálogo CFT',CFT.to_csv(index=False).encode('utf-8-sig'),'catalogo_cft.csv','text/csv')
    footer()


def page_cpe():
    st.title('Competencias Profesionales Específicas (CPE)')
    dom=st.multiselect('Filtrar por dominio',sorted(CPE['dominio'].unique()))
    q=st.text_input('Buscar CPE')
    df=CPE.copy()
    if dom: df=df[df['dominio'].isin(dom)]
    if q: df=df[df.astype(str).agg(' '.join,axis=1).str.contains(q,case=False,na=False)]
    st.dataframe(df[['codigo','nombre','dominio','clasificacion','critica','alcance','justificacion','evidencia_sugerida']],use_container_width=True,hide_index=True)
    st.download_button('Descargar catálogo CPE',CPE.to_csv(index=False).encode('utf-8-sig'),'catalogo_cpe.csv','text/csv')
    footer()


def page_matrix():
    st.title('Matriz CPE-CFT')
    st.write('Matriz completa: cada CPE se cruza con las 30 CFT. La intensidad no es una correlación estadística; es una relación experta preliminar, explicable y sujeta a validación sectorial.')
    cpe_sel=st.selectbox('Filtrar por CPE',['Todas']+CPE['codigo'].tolist())
    levels=st.multiselect('Filtrar por intensidad',[1,2,3,4],default=[1,2,3,4])
    q=st.text_input('Buscar en justificaciones')
    df=MATRIX.copy()
    if cpe_sel!='Todas': df=df[df['codigo_cpe']==cpe_sel]
    if levels: df=df[df['intensidad'].isin(levels)]
    if q: df=df[df.astype(str).agg(' '.join,axis=1).str.contains(q,case=False,na=False)]
    pivot=MATRIX.pivot(index='codigo_cpe',columns='codigo_cft',values='intensidad')
    fig=px.imshow(pivot,aspect='auto',color_continuous_scale='Blues',zmin=1,zmax=4,labels={'x':'CFT (eje X)','y':'CPE (eje Y)','color':'Intensidad'})
    fig.update_layout(height=max(500,32*len(CPE))); st.plotly_chart(fig,use_container_width=True)
    interpretation('el mapa de calor','cada fila es una CPE y cada columna una CFT. Los tonos más oscuros indican mayor intensidad de manifestación y desarrollo. Pase el cursor sobre una celda para ver su valor.','Permite reconocer qué capacidades fundamentales deben observarse y fortalecerse durante cada práctica profesional.')
    primary=MATRIX.groupby(['codigo_cft','competencia_fundamental_transversal','intensidad']).size().reset_index(name='relaciones')
    fig2=px.bar(primary,x='codigo_cft',y='relaciones',color='intensidad',barmode='stack',title='Intensidad de relaciones por CFT')
    st.plotly_chart(fig2,use_container_width=True)
    interpretation('la gráfica de barras','la altura total muestra cuántas relaciones fueron analizadas por CFT; los segmentos distinguen intensidades 1-4.','Ayuda a detectar CFT sobrerrepresentadas, poco vinculadas o pendientes de revisión experta.')
    st.dataframe(df,use_container_width=True,hide_index=True,height=430)
    st.download_button('Descargar matriz CPE-CFT completa',MATRIX.to_csv(index=False).encode('utf-8-sig'),'matriz_cpe_cft.csv','text/csv')
    footer()


def page_evaluation():
    st.title('Evaluación con controles deslizantes')
    st.caption('El formulario inicia en blanco. Seleccione cada nivel moviendo la bolita del control deslizante. Las selecciones permanecen al cambiar de módulo. “Limpiar formulario” inicia una nueva evaluación sin borrar el historial.')
    evs=get_evaluations()
    c0,c1,c2=st.columns([2,1,1])
    opts=['- No cargar -']+[f"#{int(r.id)} · {r.employee_code} · {r.name} · {r.timestamp}" for r in evs.itertuples()]
    selected=c0.selectbox('Cargar evaluación guardada',opts)
    if c1.button('Cargar',use_container_width=True,disabled=selected=='- No cargar -'):
        load_eval_record(int(selected.split('·')[0].replace('#','').strip())); st.rerun()
    if c2.button('Limpiar formulario',use_container_width=True):
        tok=st.session_state.eval_form.get('token',0)+1
        st.session_state.eval_form=blank_form('N3')
        st.session_state.eval_form['token']=tok
        st.rerun()

    form=st.session_state.eval_form
    st.subheader('Identificación y perfil objetivo')
    a,b,c=st.columns(3)
    form['meta']['employee_code']=a.text_input('Código del trabajador',value=form['meta']['employee_code'],key=f"emp_{form['token']}")
    form['meta']['name']=b.text_input('Nombre del evaluado',value=form['meta']['name'],key=f"name_{form['token']}")
    form['meta']['role']=c.text_input('Cargo o rol actual',value=form['meta']['role'],key=f"role_{form['token']}")
    d,e=st.columns([2,1])
    form['meta']['area']=d.text_input('Área / alcance',value=form['meta']['area'],key=f"area_{form['token']}")
    level_options=CAREER['nivel'].tolist()
    current_target=form['meta']['target_level'] if form['meta']['target_level'] in level_options else 'N3'
    form['meta']['target_level']=e.selectbox('Nivel de carrera objetivo',level_options,index=level_options.index(current_target),format_func=lambda x:f"{x} · {CAREER.loc[CAREER['nivel']==x,'denominacion'].iloc[0]}",key=f"target_{form['token']}")
    if st.button('Preparar / actualizar objetivos del perfil'):
        target=float(CAREER.loc[CAREER['nivel']==form['meta']['target_level'],'objetivo_cpe'].iloc[0])
        form['cpe']['nivel_objetivo']=target
        form['result']=None
        st.success('Objetivos actualizados; los niveles actuales y notas existentes se conservaron.')

    progress_placeholder=st.empty()
    tab1,tab2=st.tabs(['1. Evaluación CPE','2. Evaluación CFT'])
    with tab1:
        st.markdown('<div class="info-blue"><b>Cómo evaluar las CPE:</b> mueva la bolita hasta el nivel demostrado por evidencia. El nivel 0 significa ausencia de evidencia; “Sin valorar” significa que la competencia todavía no ha sido evaluada.</div>',unsafe_allow_html=True)
        domains=list(dict.fromkeys(form['cpe']['dominio'].astype(str).tolist()))
        for domain_index,domain in enumerate(domains):
            rows=form['cpe'][form['cpe']['dominio'].astype(str)==domain]
            with st.expander(f"{domain} · {len(rows)} CPE",expanded=(domain_index==0)):
                for idx,row in rows.iterrows():
                    critical=' · CRÍTICA' if bool(row['critica']) else ''
                    st.markdown(f"#### {row['codigo']} · {row['nombre']}{critical}")
                    selected_level=st.select_slider(
                        'Nivel actual demostrado',
                        options=[label for label,_ in CPE_LEVELS],
                        value=cpe_label_from_value(row['nivel_actual']),
                        key=f"cpe_slider_{form['token']}_{row['codigo']}",
                        help='Seleccione el nivel que el trabajador puede demostrar con evidencia objetiva y trazable.'
                    )
                    numeric=CPE_LABEL_TO_VALUE[selected_level]
                    form['cpe'].at[idx,'nivel_actual']=float('nan') if numeric is None else float(numeric)
                    objective=float(form['cpe'].at[idx,'nivel_objetivo'])
                    gap=None if numeric is None else max(0.0,objective-float(numeric))
                    m1,m2,m3=st.columns([1,1,2])
                    m1.metric('Nivel objetivo',f"{objective:.1f}")
                    m2.metric('Brecha', 'Pendiente' if gap is None else f"{gap:.1f} puntos")
                    evidence_options=list(EVIDENCE_MAP.keys())
                    current_evidence=str(form['cpe'].at[idx,'estado_evidencia'])
                    if current_evidence not in evidence_options:
                        current_evidence='Sin evidencia'
                    form['cpe'].at[idx,'estado_evidencia']=m3.selectbox(
                        'Estado de evidencia',evidence_options,index=evidence_options.index(current_evidence),
                        key=f"cpe_evidence_{form['token']}_{row['codigo']}"
                    )
                    form['cpe'].at[idx,'nota_evidencia']=st.text_input(
                        'Nota o referencia de evidencia',value=str(form['cpe'].at[idx,'nota_evidencia'] or ''),
                        placeholder='Ej.: certificado, SOP ejecutado, bitácora, cromatograma, informe o enlace.',
                        key=f"cpe_note_{form['token']}_{row['codigo']}"
                    )
                    st.divider()

    with tab2:
        st.markdown('<div class="info-blue"><b>Cómo evaluar las CFT:</b> cada control usa la escala oficial particular de la Gaceta N.º 38.924. Seleccione el indicador conductual que mejor describa el desempeño observado. La herramienta normaliza después el grado a 0-100.</div>',unsafe_allow_html=True)
        categories=list(dict.fromkeys(form['cft']['categoria'].astype(str).tolist()))
        for category_index,category in enumerate(categories):
            rows=form['cft'][form['cft']['categoria'].astype(str)==category]
            with st.expander(f"{category} · {len(rows)} CFT",expanded=(category_index==0)):
                for idx,row in rows.iterrows():
                    code=str(row['codigo'])
                    st.markdown(f"#### {code} · {row['competencia']}")
                    cft_master=CFT[CFT['codigo']==code]
                    if not cft_master.empty:
                        st.caption(str(cft_master.iloc[0]['definicion']))
                    options=cft_options(code)
                    selected_grade=st.select_slider(
                        'Grado oficial observado',
                        options=options,
                        value=cft_label_from_value(code,row['grado_observado']),
                        key=f"cft_slider_{form['token']}_{code}",
                        help=f"Escala oficial permitida: {int(row['grado_min'])} a {int(row['grado_max'])}."
                    )
                    grade=cft_grade_from_label(selected_grade)
                    form['cft'].at[idx,'grado_observado']=grade
                    guide=cft_guide_for_grade(code,grade)
                    if guide:
                        st.markdown(f"**Indicador seleccionado:** {guide['indicador']}")
                        st.caption(f"Conductas asociadas: {guide['conductas_asociadas']}")
                        normalized=normalize_grade(float(grade),float(row['grado_min']),float(row['grado_max']))
                        st.progress(normalized/100.0)
                        st.caption(f"Puntaje normalizado preliminar: {normalized:.1f}/100.")
                    else:
                        st.caption('Pendiente de valorar. Esta ausencia no se interpreta como desempeño cero.')
                    st.divider()

    valued_cpe=int(form['cpe']['nivel_actual'].notna().sum())
    valued_cft=int(form['cft']['grado_observado'].notna().sum())
    total_items=len(form['cpe'])+len(form['cft'])
    completed=valued_cpe+valued_cft
    with progress_placeholder.container():
        st.markdown(f"**Avance de la evaluación:** {completed} de {total_items} competencias valoradas ({completed/total_items*100:.0f}%).")
        st.progress(completed/total_items if total_items else 0.0)
        if completed < total_items:
            st.info(f"Pendientes: {len(form['cpe'])-valued_cpe} CPE y {len(form['cft'])-valued_cft} CFT. “Sin valorar” no equivale a cero.")
        else:
            st.success('Todas las CPE y CFT han sido valoradas.')

    form['meta']['notes']=st.text_area('Observaciones del evaluador',value=form['meta']['notes'],key=f"notes_{form['token']}")
    col_save,col_status=st.columns([1,3])
    if completed < total_items:
        col_status.warning('La evaluación solo podrá calcularse cuando todas las CPE y CFT estén valoradas.')
    else:
        col_status.success('Evaluación completa y lista para cálculo, guardado y generación automática del plan.')
    if col_save.button('Calcular y guardar',type='primary',use_container_width=True):
        if not form['meta']['employee_code'].strip() or not form['meta']['name'].strip():
            st.error('Ingrese código y nombre del trabajador.')
        else:
            try:
                result=calculate(form); form['result']=result
                payload={
                  'timestamp':datetime.now().isoformat(timespec='seconds'),'employee_code':form['meta']['employee_code'].strip(),'name':form['meta']['name'].strip(),'role':form['meta']['role'].strip(),'area':form['meta']['area'].strip(),'target_level':form['meta']['target_level'],
                  'cpe_score':result['cpe_score'],'cft_score':result['cft_score'],'evidence_score':result['evidence_score'],'fit_score':result['fit_score'],'performance_score':result['x'],'potential_score':result['y'],'box_label':result['box'],'career_level':result['career'],'notes':form['meta']['notes'],
                  'cpe_json':result['cpe'].to_json(orient='records',force_ascii=False),'cft_json':result['cft'].to_json(orient='records',force_ascii=False),'plan_json':json.dumps(result['plan'],ensure_ascii=False),'formula_version':'SECP-XAI-0.3','app_version':'0.3'
                }
                eval_id=save_evaluation(payload); form['saved_id']=eval_id
                st.success(f'Evaluación #{eval_id} calculada y guardada en la base SQLite local.')
            except Exception as exc:
                st.error(str(exc))

    if form.get('result'):
        r=form['result']; st.divider(); st.subheader('Resultado explicable de la evaluación')
        k1,k2,k3,k4,k5=st.columns(5)
        k1.metric('CPE',f"{r['cpe_score']:.1f}%"); k2.metric('CFT',f"{r['cft_score']:.1f}%"); k3.metric('Evidencia',f"{r['evidence_score']:.1f}%"); k4.metric('Adecuación al perfil',f"{r['fit_score']:.1f}%"); k5.metric('9-Box',r['box'])
        if r['critical_block']:
            st.markdown('<div class="info-red"><b>Bloqueo crítico:</b> una o más CPE críticas están por debajo de nivel 2. La herramienta no recomienda ascenso hasta cerrar y verificar esas brechas.</div>',unsafe_allow_html=True)
        fig=px.bar(r['cpe'],x='codigo',y=['nivel_actual','nivel_objetivo'],barmode='group',title='Nivel actual vs objetivo por CPE')
        st.plotly_chart(fig,use_container_width=True)
        interpretation('nivel actual vs objetivo','compare la barra actual con la barra objetivo. La diferencia es la brecha de desarrollo de cada CPE.','Permite priorizar cursos, entrenamientos, pasantías y evidencia según el perfil de carrera seleccionado.')
        rad=go.Figure(); rad.add_trace(go.Scatterpolar(r=r['cpe']['nivel_actual'],theta=r['cpe']['codigo'],fill='toself',name='CPE actual')); rad.add_trace(go.Scatterpolar(r=r['cpe']['nivel_objetivo'],theta=r['cpe']['codigo'],name='Objetivo')); rad.update_layout(polar=dict(radialaxis=dict(visible=True,range=[0,4])),height=520,title='Radar CPE')
        st.plotly_chart(rad,use_container_width=True); interpretation('el radar CPE','cada radio representa una CPE. El polígono actual debe aproximarse al objetivo; las hendiduras muestran brechas.','Resume fortalezas y necesidades profesionales del trabajador sin ocultar el detalle tabular.')
        rad2=go.Figure(); rad2.add_trace(go.Scatterpolar(r=r['cft']['puntaje_combinado'],theta=r['cft']['codigo'],fill='toself',name='CFT combinada')); rad2.update_layout(polar=dict(radialaxis=dict(visible=True,range=[0,100])),height=540,title='Radar CFT')
        st.plotly_chart(rad2,use_container_width=True); interpretation('el radar CFT','cada radio representa una de las 30 CFT. El valor combina 70% observación directa normalizada y 30% manifestación desde las CPE.','Muestra cómo la práctica profesional y la conducta observada se integran en una lectura transversal.')
        st.subheader('Perfil evaluado y brechas')
        st.dataframe(r['cpe'][['codigo','nombre','nivel_actual','nivel_objetivo','brecha_puntos','brecha_pct','estado_evidencia','critica']],use_container_width=True,hide_index=True)
        st.info(f"Ruta actual sugerida: {r['career']}. Consulte el módulo Plan de desarrollo y carrera para las acciones verificables.")
    footer()


def page_evidence():
    st.title('Evidencias y trazabilidad')
    st.markdown('<div class="info-blue"><b>Repositorio demo:</b> los archivos se guardan localmente dentro de la carpeta del paquete. En una versión institucional, esta capa podrá conectarse con servidor documental, SharePoint, Google Drive, S3, Nextcloud, Odoo Documents u otro repositorio aprobado.</div>',unsafe_allow_html=True)
    evs=get_evaluations()
    if evs.empty: st.warning('Primero guarde una evaluación.'); footer(); return
    options={f"#{int(r.id)} · {r.employee_code} · {r.name}":int(r.id) for r in evs.itertuples()}
    label=st.selectbox('Evaluación',list(options)); eval_id=options[label]
    ev=evs[evs['id']==eval_id].iloc[0]
    c1,c2,c3=st.columns(3)
    cpe_code=c1.selectbox('CPE vinculada',['']+CPE['codigo'].tolist())
    cft_code=c2.selectbox('CFT vinculada',['']+CFT['codigo'].tolist())
    evidence_type=c3.selectbox('Tipo de evidencia',['Certificado','Práctica observada','Bitácora','Informe técnico','Resultado/COA','Auditoría','Proyecto','Pasantía','Otro'])
    title=st.text_input('Título o descripción de la evidencia')
    uploaded=st.file_uploader('Adjuntar archivo',type=None)
    url=st.text_input('URL o ruta de repositorio externo (opcional)')
    s1,s2=st.columns(2); status=s1.selectbox('Estado',['Adjunta','En revisión','Verificada','Rechazada']); verifier=s2.text_input('Verificada por')
    if st.button('Guardar evidencia',type='primary'):
        if not title.strip() or (uploaded is None and not url.strip()): st.error('Ingrese título y adjunte un archivo o URL.')
        else:
            file_name=''; file_path=''
            if uploaded is not None:
                safe=re.sub(r'[^A-Za-z0-9._-]+','_',uploaded.name)
                folder=REPO_DIR/re.sub(r'[^A-Za-z0-9_-]+','_',str(ev['employee_code']))/str(eval_id); folder.mkdir(parents=True,exist_ok=True)
                digest=hashlib.sha256(uploaded.getvalue()).hexdigest()[:12]
                dest=folder/f"{digest}_{safe}"; dest.write_bytes(uploaded.getvalue()); file_name=uploaded.name; file_path=str(dest.relative_to(APP_DIR))
            save_evidence({'evaluation_id':eval_id,'timestamp':datetime.now().isoformat(timespec='seconds'),'employee_code':ev['employee_code'],'cpe_code':cpe_code,'cft_code':cft_code,'evidence_type':evidence_type,'title':title,'file_name':file_name,'file_path':file_path,'url':url,'status':status,'verified_by':verifier})
            st.success('Evidencia registrada en el repositorio demo.')
    edf=get_evidences(eval_id)
    st.subheader('Evidencias registradas')
    st.dataframe(edf,use_container_width=True,hide_index=True)
    if not edf.empty: st.download_button('Descargar índice de evidencias',edf.to_csv(index=False).encode('utf-8-sig'),f'evidencias_eval_{eval_id}.csv','text/csv')
    footer()


def openai_recommend(prompt:str,api_key:str,model:str)->str:
    from openai import OpenAI
    client=OpenAI(api_key=api_key)
    response=client.responses.create(model=model,input=prompt)
    return response.output_text


def page_plan():
    st.title('Plan de desarrollo y carrera')
    evs=get_evaluations()
    if evs.empty: st.warning('No hay evaluaciones guardadas.'); footer(); return
    options={f"#{int(r.id)} · {r.employee_code} · {r.name} · {r.fit_score:.1f}%":int(r.id) for r in evs.itertuples()}
    label=st.selectbox('Seleccionar evaluación',list(options)); eval_id=options[label]
    ev=evs[evs['id']==eval_id].iloc[0]
    plan=json.loads(ev['plan_json'])
    st.markdown(f"**Evaluado:** {ev['name']} · **Perfil objetivo:** {ev['target_level']} · **Adecuación:** {ev['fit_score']:.1f}% · **Brecha global:** {100-ev['fit_score']:.1f}% · **9-Box:** {ev['box_label']} · **Ruta sugerida:** {ev['career_level']}")
    st.markdown(f'<div class="info-yellow"><b>Plan de carrera propuesto:</b> para cerrar la brecha de {100-ev["fit_score"]:.1f}% y alcanzar el 100% de adecuación al perfil objetivo, el trabajador deberá completar, demostrar y verificar las acciones formativas y experienciales siguientes. El porcentaje no significa perfección absoluta; representa cumplimiento del perfil definido.</div>',unsafe_allow_html=True)
    pdf=pd.DataFrame(plan)
    st.dataframe(pdf,use_container_width=True,hide_index=True,height=470)
    st.download_button('Descargar plan CSV',pdf.to_csv(index=False).encode('utf-8-sig'),f'plan_desarrollo_{ev["employee_code"]}_{eval_id}.csv','text/csv')
    st.subheader('Asistencia de IA para recomendaciones verificables')
    st.write('El plan local anterior se genera mediante reglas visibles y fuentes asociadas. La IA generativa puede ampliar opciones, pero sus recomendaciones deben verificarse, aprobarse y documentarse antes de incorporarlas.')
    summary=pdf[['codigo_cpe','cpe','brecha_pct','cft_fortalecidas','accion_recomendada','url_fuente']].to_dict('records') if not pdf.empty else []
    prompt=f"""Actúa como asistente de desarrollo profesional para {CONFIG['sector']}. Analiza estas brechas anonimizadas: {json.dumps(summary,ensure_ascii=False)}. Propón cursos, entrenamientos, pasantías, mentorías o proyectos. Para cada acción indica CPE, CFT fortalecidas, duración, evidencia medible, criterio de cierre y fuente oficial verificable. No inventes certificaciones ni proveedores. Distingue norma, acreditación, certificación y recomendación. La decisión final corresponde a supervisor y RR.HH."""
    st.text_area('Prompt verificable para ChatGPT u otro asistente aprobado',value=prompt,height=210)
    with st.expander('Conectar opcionalmente con OpenAI API'):
        st.warning('No envíe datos personales, clínicos, secretos industriales ni información regulada sin autorización, contrato, evaluación de privacidad y controles de retención. Use datos anonimizados para el demo.')
        api_key=st.text_input('OPENAI_API_KEY',type='password',value=os.getenv('OPENAI_API_KEY',''))
        model=st.text_input('Modelo',value=os.getenv('OPENAI_MODEL','gpt-5'))
        if st.button('Solicitar recomendación a OpenAI'):
            if not api_key: st.error('Ingrese una API key válida.')
            else:
                try:
                    ans=openai_recommend(prompt,api_key,model); st.session_state['ai_answer']=ans
                except Exception as exc: st.error(f'No fue posible consultar la API: {exc}')
        if st.session_state.get('ai_answer'):
            st.text_area('Respuesta de IA - pendiente de revisión humana',value=st.session_state['ai_answer'],height=300)
            if st.button('Anexar recomendación IA como nota del plan'):
                plan.append({'codigo_cpe':'IA-REVISION','cpe':'Recomendación complementaria','brecha_pct':round(100-float(ev['fit_score']),1),'cft_fortalecidas':'Según revisión','tipo_accion':'Asistencia IA','accion_recomendada':st.session_state['ai_answer'],'duracion_horas':0,'horizonte':'Pendiente de aprobación','responsable':'Supervisor + RR.HH.','evidencia_requerida':'Validación humana y fuente oficial','indicador_cierre':'Recomendación revisada, aprobada o descartada','fuente_verificacion':'OpenAI API + fuentes indicadas','url_fuente':'https://platform.openai.com/docs/quickstart/make-your-first-api-request','estado':'Pendiente de revisión','origen_recomendacion':'OpenAI API','explicacion':'Salida generativa; no vinculante.'}); update_plan(eval_id,plan); st.success('Nota IA anexada al plan como recomendación pendiente de revisión.')
    st.subheader('Ruta de carrera')
    st.dataframe(CAREER,use_container_width=True,hide_index=True)
    footer()


def latest_per_worker(evs:pd.DataFrame)->pd.DataFrame:
    if evs.empty: return evs
    return evs.sort_values('timestamp').groupby('employee_code',as_index=False).tail(1)


def page_dashboard():
    st.title('Dashboard gerencial')
    evs=get_evaluations()
    if evs.empty: st.info('No hay evaluaciones guardadas. El dashboard se alimentará automáticamente después de calcular y guardar.'); footer(); return
    latest=latest_per_worker(evs)
    c1,c2,c3,c4=st.columns(4)
    c1.metric('Trabajadores evaluados',latest['employee_code'].nunique()); c2.metric('Desempeño 9-Box',f"{latest['performance_score'].mean():.1f}%"); c3.metric('Potencial 9-Box',f"{latest['potential_score'].mean():.1f}%"); c4.metric('Adecuación promedio',f"{latest['fit_score'].mean():.1f}%")
    st.subheader('Mapa de evaluados')
    fig=px.scatter(latest,x='performance_score',y='potential_score',color='area',size='evidence_score',hover_name='name',hover_data=['employee_code','box_label','career_level','fit_score'],range_x=[0,100],range_y=[0,100])
    fig.add_vline(x=60,line_dash='dash'); fig.add_vline(x=80,line_dash='dash'); fig.add_hline(y=60,line_dash='dash'); fig.add_hline(y=80,line_dash='dash')
    st.plotly_chart(fig,use_container_width=True)
    interpretation('el mapa de evaluados','cada punto representa la última evaluación de un trabajador. La posición horizontal resume CPE, la vertical CFT y el tamaño refleja evidencia.','Permite comparar perfiles y priorizar desarrollo sin sustituir el análisis individual.')
    st.subheader('9-Box por analista')
    fig2=px.scatter(latest,x='performance_score',y='potential_score',text='name',color='box_label',hover_data=['employee_code','career_level','fit_score'],range_x=[0,100],range_y=[0,100])
    fig2.add_vline(x=60,line_dash='dash'); fig2.add_vline(x=80,line_dash='dash'); fig2.add_hline(y=60,line_dash='dash'); fig2.add_hline(y=80,line_dash='dash'); fig2.update_traces(textposition='top center')
    st.plotly_chart(fig2,use_container_width=True)
    interpretation('el 9-Box','los cuadrantes combinan desempeño profesional y potencial transversal. Un cuadrante orienta conversaciones y acciones; no produce ascensos automáticos.','Facilita segmentar acompañamiento, consolidación, promoción potencial o reentrenamiento con revisión humana.')
    p1,p2=st.columns(2)
    with p1:
        st.subheader('Distribución por nivel de carrera')
        fig3=px.pie(latest,names='career_level',hole=.25); st.plotly_chart(fig3,use_container_width=True)
        interpretation('la torta de carrera','cada porción muestra la proporción de trabajadores en la ruta sugerida por su última evaluación.','Apoya planificación de sucesión, formación y capacidad futura del laboratorio.')
    with p2:
        st.subheader('Distribución 9-Box')
        fig4=px.bar(latest.groupby('box_label').size().reset_index(name='personas'),x='box_label',y='personas'); st.plotly_chart(fig4,use_container_width=True)
        interpretation('la distribución 9-Box','la altura indica cuántas personas están en cada categoría.','Permite detectar concentraciones de talento, brechas sistémicas o necesidades de intervención.')
    st.subheader('Perfil individual')
    opts={f"{r.employee_code} · {r.name} · #{int(r.id)}":int(r.id) for r in latest.itertuples()}
    lab=st.selectbox('Trabajador / evaluación',list(opts)); r=evs[evs['id']==opts[lab]].iloc[0]
    cpe=pd.DataFrame(json.loads(r['cpe_json'])); cft=pd.DataFrame(json.loads(r['cft_json']))
    colA,colB=st.columns(2)
    with colA:
        rad=go.Figure(go.Scatterpolar(r=cpe['nivel_actual'],theta=cpe['codigo'],fill='toself')); rad.update_layout(polar=dict(radialaxis=dict(range=[0,4],visible=True)),height=500,title='Radar CPE'); st.plotly_chart(rad,use_container_width=True)
        interpretation('el radar CPE individual','observe el contorno y sus hendiduras; una hendidura representa menor dominio relativo.','Ayuda a conversar sobre fortalezas y prioridades del perfil profesional.')
    with colB:
        rad=go.Figure(go.Scatterpolar(r=cft['puntaje_combinado'],theta=cft['codigo'],fill='toself')); rad.update_layout(polar=dict(radialaxis=dict(range=[0,100],visible=True)),height=500,title='Radar CFT'); st.plotly_chart(rad,use_container_width=True)
        interpretation('el radar CFT individual','observe cómo se distribuyen las 30 capacidades transversales.','Ayuda a vincular conducta, aprendizaje y práctica profesional.')
    footer()


def report_html(row:pd.Series)->str:
    cpe=pd.DataFrame(json.loads(row['cpe_json'])); cft=pd.DataFrame(json.loads(row['cft_json'])); plan=pd.DataFrame(json.loads(row['plan_json']))
    return f"""<!doctype html><html><head><meta charset='utf-8'><title>Reporte {html.escape(row['employee_code'])}</title><style>body{{font-family:Arial,sans-serif;margin:36px;color:#08233f}}h1,h2{{color:#08233f}}table{{border-collapse:collapse;width:100%;font-size:12px}}th{{background:#eaf4ff}}th,td{{border:1px solid #ccd6e0;padding:7px;text-align:left}}.box{{padding:12px;background:#eef8ff;border-left:5px solid #0b63ce}}</style></head><body><h1>{html.escape(CONFIG['short'])} - Reporte individual</h1><div class='box'><b>Trabajador:</b> {html.escape(row['name'])} ({html.escape(row['employee_code'])})<br><b>Fecha:</b> {html.escape(row['timestamp'])}<br><b>Adecuación:</b> {row['fit_score']:.1f}% · <b>9-Box:</b> {html.escape(row['box_label'])} · <b>Ruta:</b> {html.escape(row['career_level'])}</div><h2>CPE</h2>{cpe.to_html(index=False)}<h2>CFT</h2>{cft.to_html(index=False)}<h2>Plan</h2>{plan.to_html(index=False)}<p><small>Reporte de apoyo. Requiere revisión y aprobación humana.</small></p></body></html>"""


def page_reports():
    st.title('Reportes')
    evs=get_evaluations(); st.dataframe(evs.drop(columns=['cpe_json','cft_json','plan_json'],errors='ignore'),use_container_width=True,hide_index=True,height=430)
    st.download_button('Descargar evaluaciones CSV',evs.to_csv(index=False).encode('utf-8-sig'),'evaluaciones.csv','text/csv')
    st.download_button('Descargar catálogo CPE CSV',CPE.to_csv(index=False).encode('utf-8-sig'),'catalogo_cpe.csv','text/csv')
    st.download_button('Descargar catálogo CFT CSV',CFT.to_csv(index=False).encode('utf-8-sig'),'catalogo_cft.csv','text/csv')
    st.download_button('Descargar matriz CPE-CFT CSV',MATRIX.to_csv(index=False).encode('utf-8-sig'),'matriz_cpe_cft.csv','text/csv')
    st.download_button('Descargar referencias CSV',REFS.to_csv(index=False).encode('utf-8-sig'),'referencias.csv','text/csv')
    evid=get_evidences(); st.download_button('Descargar índice de evidencias CSV',evid.to_csv(index=False).encode('utf-8-sig'),'evidencias.csv','text/csv')
    if not evs.empty:
        labels={f"#{int(r.id)} · {r.employee_code} · {r.name}":int(r.id) for r in evs.itertuples()}; lab=st.selectbox('Reporte individual',list(labels)); row=evs[evs['id']==labels[lab]].iloc[0]
        st.download_button('Descargar reporte individual HTML',report_html(row).encode('utf-8'),f"reporte_{row['employee_code']}_{int(row['id'])}.html",'text/html')
        st.subheader('Vista resumida del reporte seleccionado')
        st.json({'id':int(row['id']),'trabajador':row['name'],'codigo':row['employee_code'],'fecha':row['timestamp'],'cpe':round(row['cpe_score'],1),'cft':round(row['cft_score'],1),'desempeno_9box':round(row['performance_score'],1),'potencial_9box':round(row['potential_score'],1),'evidencia':round(row['evidence_score'],1),'adecuacion':round(row['fit_score'],1),'9box':row['box_label'],'ruta':row['career_level']})
    footer()

page=nav()
{
 'Inicio':page_home,
 'Base metodológica de la herramienta inteligentista':page_method,
 'Competencias Fundamentales Transversales (CFT)':page_cft,
 'Competencias Profesionales Específicas (CPE)':page_cpe,
 'Matriz CPE-CFT':page_matrix,
 'Evaluación':page_evaluation,
 'Evidencias y trazabilidad':page_evidence,
 'Plan de desarrollo y carrera':page_plan,
 'Dashboard gerencial':page_dashboard,
 'Reportes':page_reports,
}[page]()
