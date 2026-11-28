from pathlib import Path
import io, zipfile
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import RobustScaler

ROOT=Path(__file__).resolve().parent
KEY=["cliente_id","credito_id","fecha_corte"]
TARGET="alcanzo_mora_7dias_en_30d"
st.set_page_config(page_title="XSpectra-e | Alerta temprana",page_icon="✦",layout="wide")
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Playfair+Display:wght@500;600;700&display=swap');
.stApp{background:linear-gradient(135deg,#f7f5ef,#edf0f1);color:#17233c;font-family:'DM Sans',sans-serif}
h1,h2,h3{font-family:'Playfair Display',serif!important;color:#17233c}
[data-testid="stMetric"]{background:#fff;border:1px solid #e9e4d8;border-radius:14px;padding:16px 18px;box-shadow:0 5px 18px #24314b0b}
[data-testid="stMetricLabel"]{color:#737b87;font-size:.75rem;letter-spacing:.08em;text-transform:uppercase}
[data-testid="stMetricValue"]{font-family:'Playfair Display',serif;color:#17233c}
section[data-testid="stSidebar"]{background:#17233c}
section[data-testid="stSidebar"] *{color:#f8f4eb!important}
</style>""",unsafe_allow_html=True)

def key_for(filename):
 s=Path(filename).stem.lower()
 return "resultados" if s=="solo_evaluacion_resultados_30d" else s if s in {"clientes","creditos","historial_pagos","series_semanales","variables_derivadas","senales_persistencia"} else None
def readcsv(b): return pd.read_csv(io.BytesIO(b),encoding="utf-8-sig",low_memory=False)
def uploaded(files):
 out={}
 for f in files:
  if f.name.lower().endswith(".zip"):
   with zipfile.ZipFile(io.BytesIO(f.getvalue())) as z:
    for n in z.namelist():
     k=key_for(Path(n).name)
     if k and n.lower().endswith(".csv"): out[k]=readcsv(z.read(n))
  elif f.name.lower().endswith(".csv") and key_for(f.name): out[key_for(f.name)]=readcsv(f.getvalue())
 return out
def folders():
 return {p.name:p for p in sorted(ROOT.iterdir()) if p.is_dir() and (p/"variables_derivadas.csv").exists() and (p/"SOLO_EVALUACION_resultados_30d.csv").exists()}
def readfolder(p):
 return {key_for(f.name):pd.read_csv(f,encoding="utf-8-sig",low_memory=False) for f in p.glob("*.csv") if key_for(f.name)}
def analyze(t):
 if not {"variables_derivadas","resultados"}<=set(t): raise ValueError("Se requieren variables_derivadas.csv y SOLO_EVALUACION_resultados_30d.csv.")
 v=t["variables_derivadas"].copy(); y=t["resultados"].copy()
 if any(c not in v or c not in y for c in KEY) or TARGET not in y: raise ValueError("Faltan claves o la etiqueta futura del escenario.")
 if v.cliente_id.duplicated().any() or y.cliente_id.duplicated().any(): raise ValueError("Se espera una fila por cliente en variables y resultados.")
 y[TARGET]=pd.to_numeric(y[TARGET],errors="coerce")
 if y[TARGET].isna().any() or not set(y[TARGET].unique())<={0,1}: raise ValueError("Etiqueta futura incompleta o distinta de 0/1.")
 d=v.merge(y[KEY+[TARGET]],on=KEY,validate="one_to_one")
 for name in ["senales_persistencia","clientes","creditos"]:
  if name not in t: continue
  o=t[name]
  if name=="senales_persistencia":
   keys=[c for c in KEY if c in o and c in d]
   if "cliente_id" in keys: d=d.merge(o[keys+[c for c in o if c not in d and c not in keys]],on=keys,how="left",validate="one_to_one")
  elif "cliente_id" in o:
   keep=[c for c in o if c=="cliente_id" or c in {"sector","zona_sintetica","negocio_sintetico","antiguedad_negocio_meses","monto_original_soles","cuota_mensual_soles","plazo_original_meses","linea_capital_trabajo_soles","proximo_vencimiento"}]
   d=d.merge(o[keep],on="cliente_id",how="left",validate="many_to_one")
 deny=set(KEY+[TARGET,"numero_senales","alerta_preventiva_regla","dias_mora_actual"])
 features=[c for c in d if c not in deny and not any(w in c.lower() for w in ["resultado","mora_7","alerta","probabilidad","prioridad","prediccion","particion","fecha_","estado_revision"]) and c not in {"sector","zona_sintetica","negocio_sintetico"} and pd.api.types.is_numeric_dtype(d[c]) and d[c].notna().any() and d[c].nunique()>1]
 target=d[TARGET].astype(int)
 if len(d)<50 or not features or target.value_counts().min()<4: raise ValueError("Se necesitan 50 clientes, predictores numéricos y casos de mora/no mora suficientes.")
 tr,te=train_test_split(np.arange(len(d)),test_size=.30,random_state=42,stratify=target)
 model=make_pipeline(SimpleImputer(strategy="median"),RobustScaler(),LogisticRegression(max_iter=1500,random_state=42))
 model.fit(d.iloc[tr][features],target.iloc[tr])
 q=d.iloc[te].copy(); q["y_real"]=target.iloc[te].values; q["puntaje"]=model.predict_proba(d.iloc[te][features])[:,1]
 sig=pd.to_numeric(q.get("numero_senales",pd.Series(0,index=q.index)),errors="coerce").fillna(0)
 rule=pd.to_numeric(q.get("alerta_preventiva_regla",pd.Series(0,index=q.index)),errors="coerce").fillna(0)
 days=pd.to_numeric(q.get("dias_hasta_vencimiento",pd.Series(999,index=q.index)),errors="coerce").fillna(999)
 q["regla_score"]=rule*100+sig*10-days.clip(-999,999)/1000
 return d,v,q,features,model,tr,te
def metrics(y,score,k):
 order=np.argsort(-np.asarray(score),kind="stable"); p=np.zeros(len(y),int); p[order[:k]]=1; y=np.asarray(y,int)
 tp=int(((p==1)&(y==1)).sum()); fp=int(((p==1)&(y==0)).sum()); fn=int(((p==0)&(y==1)).sum()); tn=int(((p==0)&(y==0)).sum())
 return {"Alertas":k,"VP":tp,"FP":fp,"FN":fn,"VN":tn,"Precisión":tp/max(tp+fp,1),"Sensibilidad":tp/max(tp+fn,1),"Tasa FP":fp/max(fp+tn,1)}
fmt=lambda x:f"{x:.1%}"

st.markdown("<div style='color:#92702a;letter-spacing:.2em;font-weight:700'>XSPECTRA-E · ANALÍTICA DE CARTERA</div>",unsafe_allow_html=True)
st.title("Alerta temprana de deterioro de pago")
st.caption("Prioriza revisiones con señales transaccionales, evidencia trazable y validación humana.")
with st.sidebar:
 st.markdown("## XSpectra-e")
 mode=st.radio("Origen de datos",["Escenarios de la carpeta","Subir otra base"])
 if mode.startswith("Escenarios"):
  opts=folders()
  if opts:
   scenario=st.selectbox("Escenario",list(opts),format_func=lambda x:x.replace("XSpectra_e_","").replace("_clientes"," clientes"))
   tables=readfolder(opts[scenario])
  else: scenario=""; tables={}
 else:
  files=st.file_uploader("ZIP de un escenario o CSV",type=["zip","csv"],accept_multiple_files=True,help="Debe contener variables_derivadas.csv y SOLO_EVALUACION_resultados_30d.csv.")
  tables=uploaded(files) if files else {}; scenario="Carga del analista"; st.caption("Carga temporal, procesada en memoria.")
 st.divider()
 cap=st.slider("Cupo para comparar métodos",5,50,28,1,format="%d%%")
 st.caption("Modelo y regla usan el mismo número de alertas.")
if not tables: st.info("Selecciona un escenario o carga sus archivos."); st.stop()
try: d,v,q,features,model,tr,te=analyze(tables)
except Exception as e: st.error(f"No se pudo analizar la base: {e}"); st.stop()
k=max(1,min(len(q),round(len(q)*cap/100))); mm=metrics(q.y_real,q.puntaje,k); rm=metrics(q.y_real,q.regla_score,k)
auc=roc_auc_score(q.y_real,q.puntaje); ap=average_precision_score(q.y_real,q.puntaje); bri=brier_score_loss(q.y_real,q.puntaje)
order=q.sort_values(["puntaje","cliente_id"],ascending=[False,True]).index
q["Grupo"]="Sin alerta actual"; q.loc[order[:k],"Grupo"]="Prioridad de revisión"; q.loc[order[k:k+round(.2*len(q))],"Grupo"]="Siguiente revisión"
q["Revisión"]=q.cliente_id.astype(str).map(st.session_state.get("reviews",{})).fillna("Pendiente")
cut=v.fecha_corte.iloc[0] if "fecha_corte" in v else "No disponible"
st.subheader(f"Escenario {scenario.replace('XSpectra_e_','').replace('_clientes',' clientes')} · Corte {cut}")
st.caption("Base sintética. La etiqueta futura es simulada; estas métricas no prueban desempeño en cartera real.")
a,b,c,e=st.columns(4); a.metric("Clientes analizados",f"{len(d):,}"); b.metric("Evento futuro",fmt(d[TARGET].mean()),help="Alcanzó 7 días de mora dentro de los 30 días."); c.metric("Prioridad de revisión",f"{k:,}"); e.metric("Precisión al cupo",fmt(mm["Precisión"]))
st.caption(f"ROC AUC {auc:.3f} · Average precision {ap:.3f} · Brier {bri:.3f} · prueba {len(q):,} · predictores {len(features)}")
t1,t2,t3,t4,t5=st.tabs(["Resumen","Cola priorizada","Perfil del cliente","Evidencia y métricas","Calidad"])
with t1:
 l,r=st.columns(2)
 with l:
  counts=q["Grupo"].value_counts().reindex(["Prioridad de revisión","Siguiente revisión","Sin alerta actual"]).fillna(0).rename_axis("Grupo").reset_index(name="Clientes")
  fig=px.pie(counts,values="Clientes",names="Grupo",hole=.62,color="Grupo",color_discrete_map={"Prioridad de revisión":"#b8862d","Siguiente revisión":"#6685a5","Sin alerta actual":"#66845b"}); fig.update_layout(height=320,margin=dict(t=8,b=8),legend_title_text=""); st.plotly_chart(fig,use_container_width=True)
 with r:
  h=q.copy(); h["Resultado futuro"]=h.y_real.map({0:"No alcanzó 7 días",1:"Alcanzó 7 días"})
  fig=px.histogram(h,x="puntaje",color="Resultado futuro",nbins=24,barmode="overlay",opacity=.7,color_discrete_map={"No alcanzó 7 días":"#66845b","Alcanzó 7 días":"#b8862d"}); fig.update_layout(height=320,xaxis_title="Puntaje",yaxis_title="Clientes"); st.plotly_chart(fig,use_container_width=True)
 l,r=st.columns(2)
 with l:
  long=pd.DataFrame([{"Método":"Modelo",**mm},{"Método":"Regla",**rm}]).melt(id_vars="Método",value_vars=["Precisión","Sensibilidad","Tasa FP"],var_name="Métrica",value_name="Valor")
  fig=px.bar(long,x="Métrica",y="Valor",color="Método",barmode="group",text=long.Valor.map(fmt),color_discrete_map={"Modelo":"#b8862d","Regla":"#6685a5"}); fig.update_layout(height=320,yaxis_tickformat=".0%",yaxis_title=""); st.plotly_chart(fig,use_container_width=True)
 with r:
  w=tables.get("series_semanales")
  if w is not None and {"fin_semana","depositos_7d_soles","saldo_final_soles"}<=set(w):
   w=w.copy(); w["fin_semana"]=pd.to_datetime(w.fin_semana,errors="coerce"); z=w.groupby("fin_semana",as_index=False).agg(Depositos=("depositos_7d_soles","median"),Saldo=("saldo_final_soles","median"))
   fig=px.line(z,x="fin_semana",y=["Depositos","Saldo"],markers=True,color_discrete_sequence=["#b8862d","#6685a5"]); fig.update_layout(height=320,yaxis_title="Mediana en soles"); st.plotly_chart(fig,use_container_width=True)
  else: st.info("Agrega series_semanales.csv para visualizar tendencias.")
 st.info(f"Con {k} alertas, el modelo halló {mm['VP']} de {int(q.y_real.sum())} eventos en la prueba. Regla comparada al mismo cupo.")
with t2:
 st.markdown("### Casos para revisión humana")
 view=q.sort_values("puntaje",ascending=False).copy()
 cols=st.columns(3); sec=["Todos"]+sorted(view.sector.dropna().astype(str).unique()) if "sector" in view else ["Todos"]; zone=["Todas"]+sorted(view.zona_sintetica.dropna().astype(str).unique()) if "zona_sintetica" in view else ["Todas"]
 sf=cols[0].selectbox("Sector",sec); zf=cols[1].selectbox("Zona",zone); limit=cols[2].selectbox("Filas",[20,50,100,"Todas"])
 if sf!="Todos" and "sector" in view:view=view[view.sector.astype(str)==sf]
 if zf!="Todas" and "zona_sintetica" in view:view=view[view.zona_sintetica.astype(str)==zf]
 view=view if limit=="Todas" else view.head(limit)
 show=[c for c in ["cliente_id","negocio_sintetico","sector","zona_sintetica","puntaje","Grupo","dias_hasta_vencimiento","numero_senales","Revisión"] if c in view]
 view=view[show].copy()
 if "puntaje" in view:view["puntaje"]=view.puntaje.map(fmt)
 st.dataframe(view,use_container_width=True,hide_index=True,height=420)
 export_q=q.drop(columns=[TARGET,"y_real","regla_score"],errors="ignore"); st.download_button("Descargar cola CSV",export_q.to_csv(index=False).encode("utf-8-sig"),"cola_xspectra.csv","text/csv")
 st.caption("El puntaje prioriza revisión; no confirma mora ni autoriza una acción automática.")
with t3:
 st.markdown("### Expediente individual")
 ids=q.sort_values("puntaje",ascending=False).cliente_id.astype(str).tolist()
 cid=st.selectbox("Cliente de prueba",ids,format_func=lambda x:f"{x} · {fmt(float(q.loc[q.cliente_id.astype(str)==x,'puntaje'].iloc[0]))}")
 row=q[q.cliente_id.astype(str)==cid].iloc[0]; l,r=st.columns(2)
 with l:
  st.metric("Puntaje estimado",fmt(row.puntaje)); st.write("**Grupo:**",row.Grupo)
  for c in ["sector","zona_sintetica","dias_hasta_vencimiento"]:
   if c in row and pd.notna(row[c]):st.write(f"**{c.replace('_',' ').title()}:** {row[c]}")
  st.markdown("**Evidencia al corte**")
  ev=[c for c in ["variacion_depositos_4s","variacion_depositos_4s_vs_mediana_8s","pendiente_saldo_4s","variacion_uso_linea_4s","cobertura_proxima_cuota","max_dias_atraso_historico"] if c in row and pd.notna(row[c])]
  for c in ev:st.write(f"- {c.replace('_',' ').capitalize()}: **{float(row[c]):,.3f}**")
 with r:
  opts=["Pendiente","Contactar preventivamente","Monitorear","No contactar","Cerrado"]; prev=st.session_state.get("reviews",{}).get(cid,"Pendiente")
  status=st.selectbox("Conclusión de revisión",opts,index=opts.index(prev) if prev in opts else 0,key="s"+cid); note=st.text_area("Nota",key="n"+cid)
  if st.button("Registrar revisión",key="b"+cid):
   st.session_state.setdefault("reviews",{})[cid]=status; st.session_state.setdefault("notes",{})[cid]=note; st.success("Guardado en sesión; descarga para conservarlo.")
 w=tables.get("series_semanales")
 if w is not None and {"cliente_id","fin_semana"}<=set(w):
  own=w[w.cliente_id.astype(str)==cid].copy(); own["fin_semana"]=pd.to_datetime(own.fin_semana,errors="coerce")
  opts=[c for c in ["depositos_7d_soles","saldo_final_soles","uso_linea_credito","ventas_estimadas_7d_soles"] if c in own]
  if opts:
   metric=st.selectbox("Serie semanal",opts); st.plotly_chart(px.line(own.sort_values("fin_semana"),x="fin_semana",y=metric,markers=True),use_container_width=True)
 pay=tables.get("historial_pagos")
 if pay is not None and "cliente_id" in pay:
  hist=pay[pay.cliente_id.astype(str)==cid]
  if not hist.empty:st.markdown("#### Pagos históricos");st.dataframe(hist,use_container_width=True,hide_index=True)
 reviews=[{"cliente_id":i,"estado":s,"nota":st.session_state.get("notes",{}).get(i,"")} for i,s in st.session_state.get("reviews",{}).items()]
 if reviews:st.download_button("Descargar revisiones CSV",pd.DataFrame(reviews).to_csv(index=False).encode("utf-8-sig"),"revisiones_xspectra.csv","text/csv")
with t4:
 st.markdown("### Evaluación fuera de muestra")
 st.caption(f"Partición reproducible por cliente: {len(tr):,} entrenamiento y {len(te):,} prueba; semilla 42; cupo {k:,}.")
 a,b,c,e=st.columns(4);a.metric("ROC AUC",f"{auc:.3f}");b.metric("Average precision",f"{ap:.3f}");c.metric("Brier",f"{bri:.3f}");e.metric("Tasa falsos positivos",fmt(mm["Tasa FP"]))
 st.dataframe(pd.DataFrame([{"Método":"Modelo",**mm},{"Método":"Regla",**rm}]).style.format({x:"{:.1%}" for x in ["Precisión","Sensibilidad","Tasa FP"]}),use_container_width=True,hide_index=True)
 if "sector" in q:
  s=q.groupby("sector",dropna=False).agg(clientes=("y_real","size"),eventos=("y_real","sum")).reset_index();s["tasa"]=s.eventos/s.clientes
  st.plotly_chart(px.bar(s,x="sector",y="tasa",color="sector",text=s.apply(lambda x:f"{x.clientes} · {x.tasa:.1%}",axis=1)),use_container_width=True)
 cf=pd.DataFrame({"Variable":[x.replace("_"," ").capitalize() for x in features],"Coeficiente":model.named_steps["logisticregression"].coef_[0]});cf["abs"]=cf.Coeficiente.abs();cf=cf.nlargest(min(12,len(cf)),"abs").sort_values("Coeficiente")
 st.plotly_chart(px.bar(cf,x="Coeficiente",y="Variable",orientation="h",color="Coeficiente",color_continuous_scale=["#6685a5","#eee9db","#b8862d"]),use_container_width=True)
 st.warning("Resultados futuros, alertas y mora actual se excluyen de los predictores. Los datos sintéticos no demuestran mejora causal de recuperación.")
with t5:
 st.markdown("### Integridad y cobertura")
 checks=[("Cliente único",not v.cliente_id.duplicated().any(),f"{v.cliente_id.nunique():,}"),("Cruce 1:1",len(d)==len(v)==len(tables["resultados"]),f"{len(d):,} filas"),("Etiqueta 0/1",not tables["resultados"][TARGET].isna().any(),f"{int(d[TARGET].sum()):,} eventos")]
 if "dias_mora_actual" in v:checks.append(("Al día en corte",pd.to_numeric(v.dias_mora_actual,errors="coerce").fillna(-1).eq(0).all(),"Mora actual = 0"))
 w=tables.get("series_semanales")
 if w is not None:
  bal={"saldo_inicial_soles","depositos_7d_soles","egresos_7d_soles","saldo_final_soles"}
  if bal<=set(w):
   delta=(w.saldo_inicial_soles+w.depositos_7d_soles-w.egresos_7d_soles-w.saldo_final_soles).abs();checks.append(("Conciliación ≤ S/ 0.01",bool((delta<=.011).all()),f"máximo S/ {delta.max():.2f}"))
  if {"cliente_id","fin_semana"}<=set(w):checks.append(("Cliente/semana única",not w.duplicated(["cliente_id","fin_semana"]).any(),f"{w.cliente_id.nunique():,} clientes"))
 st.dataframe(pd.DataFrame([{"Control":n,"Estado":"Correcto" if ok else "Revisar","Detalle":detail} for n,ok,detail in checks]),use_container_width=True,hide_index=True)
 st.dataframe(pd.DataFrame([{"Tabla":n,"Filas":len(x),"Columnas":len(x.columns)} for n,x in tables.items()]),use_container_width=True,hide_index=True)
 st.write("**Predictores:**",", ".join(features));st.write("Excluidos: IDs, fechas, resultados futuros, mora actual y salidas de la regla.")
 st.info("Las muestras se analizan por separado porque se solapan. Para estimar impacto real se requieren gestiones, resultados posteriores al contacto y comparación apropiada.")

