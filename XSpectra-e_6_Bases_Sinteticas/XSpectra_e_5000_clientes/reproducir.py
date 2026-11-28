"""Amplía la base sintética y reproduce la comparación. Python 3 + pandas, numpy y scikit-learn."""
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import RobustScaler
from sklearn.impute import SimpleImputer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

ROOT = Path(__file__).resolve().parent
KEY = ['cliente_id', 'credito_id', 'fecha_corte']
TARGET = 'alcanzo_mora_7dias_en_30d'

def read(name):
    return pd.read_csv(ROOT / f'{name}.csv')

def write(data, name):
    data.to_csv(ROOT / f'{name}.csv', index=False, encoding='utf-8-sig', float_format='%.6f')

s = read('series_semanales').sort_values(['cliente_id', 'fin_semana'])
v = read('variables_derivadas').sort_values('cliente_id')
c = read('clientes')
p = read('historial_pagos')
y = read('SOLO_EVALUACION_resultados_30d')
assert len(v) == len(c) == len(y) == 5000
assert not v.duplicated(KEY).any() and v.cliente_id.is_unique
assert p.cuota_id.is_unique and not s.duplicated(['cliente_id', 'fin_semana']).any()
assert v.dias_mora_actual.eq(0).all() and s.groupby('cliente_id').size().eq(12).all()
assert s.cliente_id.isin(c.cliente_id).all() and p.cliente_id.isin(c.cliente_id).all()
assert ((s.saldo_inicial_soles + s.depositos_7d_soles - s.egresos_7d_soles - s.saldo_final_soles).abs() < .011).all()
assert (s.fin_semana.max() <= v.fecha_corte.min()) and (p.fecha_pago.max() <= v.fecha_corte.min())
due = pd.to_datetime(y.fecha_vencimiento)
horizon = pd.to_datetime(y.fin_horizonte)
paid = pd.to_datetime(y.fecha_pago_observada_30d)
event = due + pd.Timedelta(days=7)
assert ((event <= horizon) & (paid.isna() | (paid >= event))).astype(int).eq(y[TARGET]).all()

d = v[KEY].copy().set_index('cliente_id')
definitions = [
    ('depositos_7d_soles', 'depositos'),
    ('ventas_estimadas_7d_soles', 'ventas'),
    ('numero_transacciones', 'transacciones'),
]
dictionary = [
    ('cliente_id', 'Identificador ficticio del cliente', 'texto'),
    ('credito_id', 'Identificador ficticio del crédito', 'texto'),
    ('fecha_corte', 'Fecha máxima de observación', 'fecha ISO'),
]
for column, tag in definitions:
    g = s.pivot(index='cliente_id', columns='fin_semana', values=column)
    history = g.iloc[:, :8]
    recent = g.iloc[:, 8:]
    baseline = history.median(axis=1)
    ratio = (recent.mean(axis=1) - baseline) / baseline.where(baseline > 0)
    low = recent.lt(baseline * .8, axis=0)
    d[f'variacion_{tag}_4s_vs_mediana_8s'] = ratio
    d[f'semanas_{tag}_bajo_80pct'] = low.sum(axis=1).where(baseline > 0)
    dictionary += [
        (f'variacion_{tag}_4s_vs_mediana_8s', 'Media de las últimas 4 semanas / mediana de las 8 anteriores - 1. Vacío si la base es cero.', 'ratio'),
        (f'semanas_{tag}_bajo_80pct', 'Semanas de las últimas 4 por debajo del 80% de la mediana de las 8 anteriores. Vacío si la base es cero.', '0 a 4'),
    ]
write(d.reset_index(), 'senales_persistencia')
write(pd.DataFrame(dictionary, columns=['campo','descripcion','unidad']), 'diccionario_senales')

data = v.merge(d.reset_index(), on=KEY, validate='1:1').merge(y[KEY+[TARGET]], on=KEY, validate='1:1')
train, test = train_test_split(data, test_size=.30, random_state=42, stratify=data[TARGET])
assert not set(train.cliente_id) & set(test.cliente_id)
excluded = KEY + [TARGET, 'alerta_preventiva_regla', 'numero_senales', 'dias_mora_actual']
features = data.columns.drop(excluded)
model = make_pipeline(SimpleImputer(strategy='median'), RobustScaler(), LogisticRegression(max_iter=1500))
model.fit(train[features], train[TARGET])
score = model.predict_proba(test[features])[:,1]
write(pd.concat([train[KEY].assign(particion='entrenamiento'), test[KEY].assign(particion='prueba')]).sort_values('cliente_id'), 'particion_clientes')
review = test[KEY + ['numero_senales', 'alerta_preventiva_regla', 'variacion_depositos_4s', 'pendiente_saldo_4s',
    'variacion_uso_linea_4s', 'cobertura_proxima_cuota', 'dias_hasta_vencimiento', 'semanas_depositos_bajo_80pct']].assign(probabilidad_simulada=score)
review = review.sort_values(['probabilidad_simulada','cliente_id'], ascending=[False,True]).reset_index(drop=True)
review['prioridad'] = review.index + 1
budget = int(review.alerta_preventiva_regla.sum())
review['alerta_modelo_cupo_equivalente'] = (review.prioridad <= budget).astype(int)
review['estado_revision'] = 'Pendiente' 
review.loc[review.alerta_modelo_cupo_equivalente.eq(0), 'estado_revision'] = 'Sin asignar'
write(review, 'priorizacion_prueba')
audit = review.merge(test[KEY+[TARGET]], on=KEY, validate='1:1').merge(c[['cliente_id','sector','zona_sintetica']], on='cliente_id', validate='1:1')
def metrics(group, prediction):
    actual = group[TARGET].eq(1)
    alert = group[prediction].eq(1)
    tp = int((actual & alert).sum())
    fp = int((~actual & alert).sum())
    fn = int((actual & ~alert).sum())
    tn = int((~actual & ~alert).sum())
    return dict(clientes=len(group), eventos=int(actual.sum()), alertas=int(alert.sum()), verdaderos_positivos=tp,
                falsos_positivos=fp, falsos_negativos=fn, verdaderos_negativos=tn,
                precision=tp/(tp+fp) if tp+fp else np.nan, sensibilidad=tp/(tp+fn) if tp+fn else np.nan,
                tasa_falsos_positivos=fp/(fp+tn) if fp+tn else np.nan)
rows = []
for label, prediction in [('Regla', 'alerta_preventiva_regla'), ('Logistica', 'alerta_modelo_cupo_equivalente')]:
    rows.append(dict(metodo=label, dimension='total', grupo='todos', **metrics(audit, prediction)))
    for dimension in ['sector', 'zona_sintetica']:
        for value, group in audit.groupby(dimension):
            rows.append(dict(metodo=label, dimension=dimension, grupo=value, **metrics(group, prediction)))
write(pd.DataFrame(rows), 'SOLO_EVALUACION_metricas_alertas')
write(pd.DataFrame([dict(clientes_prueba=len(test), roc_auc=roc_auc_score(test[TARGET],score),
     precision_promedio=average_precision_score(test[TARGET],score), brier=brier_score_loss(test[TARGET],score))]), 'SOLO_EVALUACION_metricas_probabilidad')
print(pd.DataFrame(rows).query("dimension == 'total'").to_string(index=False))
