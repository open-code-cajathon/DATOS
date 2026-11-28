# Anticipar el deterioro de pago antes del atraso
## Alcance
Base 100 % sintética de 5.000 microempresarios y 5.000 créditos, creada para prototipado educativo. No proviene de Caja Trujillo.
Se eligieron 5.000 clientes y una historia de 12 semanas para este ejercicio.
Fecha de corte 20 de noviembre de 2026. Zona horaria de referencia America/Lima.
Todos los clientes tienen dias_mora_actual = 0 en el corte.
El resultado futuro se observa hasta el 20 de diciembre de 2026.
Los importes están expresados en soles y los ratios en decimal. Por ejemplo, -0.20 es una caída del 20 % y 0.85 equivale al uso del 85 % de la línea.

## Archivos
1. clientes.csv contiene 5.000 negocios ficticios, un registro por cliente.
2. creditos.csv contiene 5.000 créditos vigentes. Un crédito por cliente en el ejemplo. Incluye cuota, próxima fecha de vencimiento y línea de capital de trabajo.
3. historial_pagos.csv contiene 30.000 cuotas históricas, seis por cliente, vencidas entre mayo y octubre de 2026. Todas tienen pago observado antes del corte. El atraso histórico no implica atraso actual.
4. series_semanales.csv contiene 60.000 observaciones, doce semanas de siete días por cliente. La última termina en la fecha de corte. Cada combinación cliente_id + fin_semana es única.
5. variables_derivadas.csv contiene 5.000 perfiles calculados con información conocida al corte.
6. SOLO_EVALUACION_resultados_30d.csv contiene 5.000 resultados futuros. No se incorpora como entrada al modelo.
7. MANIFIESTO.json contiene columnas, conteos y comprobaciones del generador.

## Claves y relaciones
cliente_id conecta clientes con créditos, pagos, series, variables y resultados.
credito_id conecta créditos con pagos, series, variables y resultados.
cuota_id identifica cada cuota histórica.
Para Power BI, usar clientes como dimensión y creditos, historial_pagos, series_semanales y variables_derivadas como tablas relacionadas por cliente_id. Evitar crear simultáneamente varias rutas activas redundantes por cliente_id y credito_id.
Las tablas de periodos diferentes no se suman entre sí. Para conteo de clientes usar clientes distintos, no filas de series ni de pagos.

## Convenciones de los datos
Los nombres y las zonas son ficticios. No se incluyen DNI, teléfonos ni datos de contacto.
Cada cliente tiene un crédito amortizable de cuota mensual y una línea de capital de trabajo con utilización variable.
linea_capital_trabajo_soles es el límite de esa línea. uso_linea_credito se refiere a esa línea y no al saldo del crédito amortizable.
ventas_estimadas_7d_soles representa un estimado operativo separado de depósitos bancarios. Las ventas y los depósitos no son iguales.
proporcion_ventas_digitales es una fracción entre 0 y 1.
saldo_promedio_7d_soles es la media de los siete saldos diarios de cierre simulados.
Cada semana concilia saldo_inicial + depósitos - egresos = saldo_final, con tolerancia máxima de un céntimo.
La simulación limita egresos a los fondos disponibles. No incluye sobregiros, intereses ni comisiones de la cuenta.
Para el historial, dias_atraso_observado = máximo de 0 y fecha_pago - fecha_vencimiento. Todas las cuotas históricas se pagan íntegramente.

## Variables derivadas
Se calculan una vez por cliente al 20 de noviembre.
- saldo_promedio_7d_soles corresponde a la última semana.
- variacion_depositos_7d = depósitos de la última semana / depósitos de la semana anterior - 1.
- variacion_depositos_4s = promedio de depósitos de las últimas cuatro semanas / promedio de las cuatro semanas anteriores - 1.
- variacion_saldo_4s = saldo promedio de la última semana / máximo de 1 sol y saldo promedio de cuatro semanas antes - 1. El piso de 1 sol evita división por cero y debe tenerse en cuenta al interpretar cambios muy altos.
- pendiente_saldo_4s es la pendiente de regresión lineal de los cuatro saldos promedio más recientes, en soles por semana. Un valor negativo expresa descenso.
- uso_linea_credito corresponde a la última semana.
- variacion_uso_linea_4s = uso actual - uso de cuatro semanas antes. Una variación 0.10 equivale a diez puntos porcentuales.
- cobertura_proxima_cuota = saldo final de la última semana / cuota mensual.
- flujo_neto_7d_soles = depósitos de la última semana - egresos de esa semana.
- cuotas_atrasadas_historicas cuenta cuotas pagadas después de su fecha de vencimiento.
- max_dias_atraso_historico es el mayor atraso entre las seis cuotas observadas.
- dias_hasta_vencimiento usa la próxima cuota conocida al corte.
- dias_mora_actual es 0 para toda la población elegible del ejercicio.

## Regla preventiva de ejemplo
Se cuenta una señal por cada condición.
1. Depósitos de cuatro semanas caen al menos 20 %.
2. Pendiente del saldo de cuatro semanas negativa.
3. Uso de línea aumenta al menos 10 puntos porcentuales.
4. Cobertura de próxima cuota menor que 1.

numero_senales varía de 0 a 4.
alerta_preventiva_regla es 1 si existen tres o cuatro señales.
Los umbrales son ilustrativos y editables. La alerta expresa prioridad de revisión y no una conclusión de incumplimiento.
El resultado futuro se simula con probabilidad y ruido. La regla no determina de manera exacta quién tendrá mora.

## Variable objetivo
alcanzo_mora_7dias_en_30d = 1 si la próxima cuota llega a siete días de atraso dentro de los 30 días posteriores al corte, aunque luego se pague.
Si la cuota venció y se pagó entre uno y seis días después, el objetivo sigue siendo 0.
fecha_alcanza_mora_7dias corresponde a fecha_vencimiento + 7 días para los casos positivos.
dias_mora_al_dia30 indica el atraso todavía vigente al final de la ventana. Puede ser 0 aunque el cliente haya alcanzado previamente siete días de atraso y luego pagado.
fecha_pago_observada_30d queda vacía cuando no se observa pago de la cuota dentro del horizonte.
monto_pagado_30d_soles es 0 si no se observó pago y la cuota completa si se observó. Se refiere solamente a la siguiente cuota del crédito.

Mantener esta tabla separada de las variables predictoras. Se puede unir por cliente_id después de obtener alertas para calcular métricas.

## Qué desarrollar
1. Validar claves, rangos, fechas y conciliación de saldos.
2. Visualizar por cliente sus depósitos, saldos y uso de línea a lo largo de las doce semanas.
3. Crear una priorización basada en combinaciones de señales y proximidad de la cuota.
4. Comparar la regla propuesta con un modelo predictivo usando entrenamiento y prueba por cliente.
5. Preparar con IA una explicación trazable de la alerta con los valores, las variaciones y las fechas que la sustentan.
6. Presentar al analista el perfil del cliente y las verificaciones o acciones preventivas a considerar.
7. Registrar por separado las acciones realizadas y la validación humana.

## Evaluación
Separar clientes de entrenamiento y prueba. Todas las observaciones de un mismo cliente deben quedar en un solo grupo.
Para el prototipo con esta entrega, utilizar una fila por cliente desde variables_derivadas como entrada, y la etiqueta de SOLO_EVALUACION_resultados_30d como objetivo.
Excluir IDs como predictores del score.
Evaluar precisión, sensibilidad, falsos positivos, calibración y cantidad de casos que puede atender el equipo.
No repetir el mismo resultado futuro como etiqueta de las doce semanas. Para probar alertas en cada semana se necesita definir y simular un resultado futuro para cada fecha de corte.
Esta base permite practicar detección preventiva desde un corte en el que todos están al día. No demuestra una mejora real en recuperación o una reducción del tiempo de detección. Para medir ese impacto se necesitan gestiones, resultados posteriores y una comparación apropiada.
Las series muestran depósitos e indicadores sintéticos para desarrollar y probar el flujo, sin valoraciones sobre personas reales.

## Formato
CSV en UTF-8 con BOM. Separador coma. Punto decimal. Fechas ISO yyyy-mm-dd. Importar IDs como texto y montos como decimales.
