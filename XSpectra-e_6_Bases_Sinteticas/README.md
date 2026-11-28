# XSpectra-e · Alerta temprana

Dashboard local Python/Streamlit para comparar escenarios sintéticos, revisar señales y priorizar casos.

## Iniciar
Ejecuta INICIAR_XSPECTRA.bat en Windows. La primera vez instala requirements.txt.

## Datos
Detecta subcarpetas con variables_derivadas.csv y SOLO_EVALUACION_resultados_30d.csv. Puedes cargar un ZIP o varios CSV del mismo escenario. La carga se procesa en memoria. Cada escenario se analiza por separado porque las muestras se solapan.

## Método y límites
Partición 70/30 por cliente, semilla 42. Regresión logística con variables numéricas al corte. IDs, alertas/regla, mora actual y resultados futuros se excluyen de los predictores. Regla y modelo se comparan con el mismo cupo. Las bases son sintéticas: no prueban desempeño real ni impacto causal en recuperación. Exporta las revisiones humanas antes de cerrar la sesión.

