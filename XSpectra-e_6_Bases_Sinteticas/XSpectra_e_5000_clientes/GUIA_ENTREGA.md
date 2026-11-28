# Anticipar el deterioro de pago antes del atraso

Base 100 % sintética para el desafío de Caja Trujillo. Los importes están en soles. Se reutilizan las tablas originales de 5.000 clientes ficticios y se añaden señales de persistencia y un ejercicio reproducible de priorización. LEEME.md y MANIFIESTO.json documentan los archivos de la base original. Los nombres y zonas son ficticios y la base carece de datos de contacto o de identificación personal real.

## Qué predecir

Al 20 de noviembre de 2026 los 5.000 clientes tienen cero días de mora. Para cada cliente se observa si su próxima cuota alcanza 7 días de atraso dentro de los 30 días siguientes, hasta el 20 de diciembre de 2026. Se simularon 749 eventos (14,98 %). Llegar a 7 días de atraso es el evento de este ejercicio.

El paquete contiene 60.000 observaciones semanales y 30.000 pagos históricos. Las señales nuevas comparan depósitos, ventas y transacciones recientes con el comportamiento habitual de cada negocio. El conteo de semanas con actividad baja permite distinguir una caída aislada de una caída persistente. La historia disponible cubre 12 semanas, por lo que no sirve para estimar estacionalidad anual.

## Cómo usar los archivos nuevos

| Archivo | Uso |
| --- | --- |
| senales_persistencia.csv | Seis variables nuevas por cliente y corte, calculadas con las 12 semanas observadas. |
| diccionario_senales.csv | Fórmulas, unidades y tratamiento de denominadores cero. |
| particion_clientes.csv | 3.500 clientes de entrenamiento y 1.500 de prueba, sin solapamiento. |
| priorizacion_prueba.csv | Probabilidad estimada, posición, marca de alerta, evidencia disponible al corte y estado de revisión. |
| SOLO_EVALUACION_metricas_alertas.csv | Comparación de alertas, precisión, sensibilidad y falsos positivos, en total y por sector y zona ficticia. |
| SOLO_EVALUACION_metricas_probabilidad.csv | ROC AUC, precisión promedio y puntuación de Brier en prueba. |
| reproducir.py | Valida datos, calcula señales, entrena la regresión logística y reproduce las salidas nuevas. |

Para entrenar, unir variables_derivadas.csv, senales_persistencia.csv y particion_clientes.csv por cliente_id, credito_id y fecha_corte. Unir SOLO_EVALUACION_resultados_30d.csv exclusivamente para obtener la etiqueta. Excluir identificadores, fecha de corte, resultados futuros, predicciones y marcas de alerta de los predictores. Sector y zona se usan para revisar diferencias en métricas. Las diferencias entre grupos sintéticos deben interpretarse junto con sus tamaños de muestra.

Para reproducir, descomprimir el ZIP y ejecutar `python reproducir.py` con pandas, numpy y scikit-learn instalados. Los CSV usan UTF-8 con BOM, coma como separador, punto decimal y fechas ISO. En Power BI, relacionar las tablas a través de la dimensión clientes con cardinalidad uno a muchos y evitar rutas activas duplicadas.

## Resultado de la prueba

Ambos métodos tuvieron el mismo cupo de 425 alertas entre 1.500 clientes de prueba. Cada uno detectó 157 de los 225 eventos y generó 268 falsos positivos. La precisión fue 36,9 % y la sensibilidad 69,8 % en ambos casos. El modelo permite ordenar casos, pero en este ejercicio no redujo falsos positivos al cupo evaluado.

La evaluación separa clientes de un único corte. Las métricas y probabilidades reflejan la simulación y no establecen desempeño en otros periodos ni en la cartera real. La tabla priorizada sirve para revisión humana de la evidencia antes de considerar un contacto preventivo. No contiene acciones realizadas ni permite estimar su impacto.
