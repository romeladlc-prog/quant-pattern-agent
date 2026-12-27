# 3. Plan de aprovechamiento

## Qué se toma y cómo

| Componente | Origen | Clase | Forma de uso |
|---|---|---|---|
| Velas japonesas | TA-Lib 0.8.4 | A | Dependencia opcional, detrás de un adaptador que añade contexto |
| Hombro-cabeza-hombro y su inverso | neurotrader888, `head_shoulders.py` | B | Reescribir `check_hs_pattern` sobre los pivotes de Quant, sin su código de gráficos |
| Ajuste de línea que toca extremos | neurotrader888, `trendline_automation.py` | B | Portar `optimize_slope`; comparar con el ajuste lineal y dejar uno |
| Doble suelo y techo | ChartPatternRecognitionLib, `DoubleBottomScanner` | B | Portar validadores; el techo se obtiene por simetría |
| Triángulos, cuñas y rectángulos | ChartPatternRecognitionLib, `WedgeScannerEngine` | B/D | Reglas de alternancia y separación de pivotes. Para el rectángulo, la regla del prototipo |
| Validadores pequeños y combinables | ChartPatternRecognitionLib | C | Misma idea: cada regla devuelve si pasa y por qué |
| Casos de prueba | ChartPatternRecognitionLib | D | Reproducir la forma en sintético. Sus CSV de precios no se copian: la licencia del código no aclara la de los datos |
| Banderas | neurotrader888 | D | Sus reglas confirman demasiado pronto; se toma solo la medida del mástil |
| Filtro previo a la ruptura | stock-pattern | D | Solo la idea; no se copia código GPL |

Todo lo portado lleva SHA, archivo de origen, aviso MIT y fila en el índice de reutilización.

## Arquitectura

```
barras (contrato de datos de Quant)
   └─ pivotes causales de src/structure            ← ya existe
        ├─ reconocedores: funciones puras          ← propias, con reglas MIT portadas
        └─ velas: adaptador de TA-Lib              ← dependencia opcional
              └─ filtro de contexto y calidad      ← propio
                   └─ figura: estado y evidencia   ← propio, reusa los estados de src/patterns
                        ├─ API y visor
                        └─ estudio de eventos (#17)
```

- **Un solo sistema de pivotes.** Es lo que evita detecciones contradictorias y repintado.
- **Contrato de figura:** familia, versión de reglas, puntos con barra en que ocurren y barra en que se confirman, líneas, nivel de ruptura, nivel de invalidación, estado y motivo. Lleva `available_at`. Tiene calidad geométrica, nunca "probabilidad".
- **Salida aparte.** Se añade un canal nuevo; las siete familias, sus contratos y pruebas no cambian.
- **Sin TA-Lib, Quant sigue funcionando** y las velas aparecen como no disponibles.

## Riesgos

| Tipo | Riesgo | Respuesta |
|---|---|---|
| Científico | Baja precisión y poca coincidencia entre detectores | Etapa 1 corta, con filtro y puerta de decisión antes de la etapa 2 |
| Científico | No se sabe si las figuras aportan información | Se mide en #17; ninguna pantalla lo sugiere mientras tanto |
| Científico | No hay verdad de referencia real | Etiquetado ciego de 250 ventanas; mientras tanto, no publicar precisión real |
| Científico | Ajustar reglas mirando los mismos datos | Congelar umbrales y criterios antes de medir; usar series nuevas |
| Científico | 2016–2019 de 12 activos ya se miró, y las velas de 34 activos hasta 2019 | No usarlos como prueba limpia de las figuras |
| Científico | Doce figuras y muchos activos: falsos hallazgos por repetición | Corrección por comparaciones múltiples en #17 |
| Técnico | TA-Lib es código compilado | Fijar versión y hash; adaptador que se puede quitar |
| Técnico | neurotrader888 no tiene pruebas | Escribirlas antes de portar |
| Técnico | El filtro puede costar más que lo previsto | Límite de 25 h en la etapa 1; si no se cumple el criterio, parar |
| Legal | Quant no tiene licencia propia | Decisión del OWNER. MIT y BSD no la bloquean; GPL sí la condiciona |
| Legal | Precios incluidos en repositorios ajenos y derechos de Alpaca | No copiar datos. Barras y capturas con precios, también las ventanas para etiquetar, no salen del equipo de Romel; se publican solo agregados |
| Legal | Los contratos de Alpaca podrían limitar el uso de sus datos con modelos de ML | Aquí no se usó ninguno. No entrenar ni evaluar modelos con esos datos hasta aclarar qué contrato rige |
| Legal | Opcionales con titular dudoso: la licencia de Harmonic-Trading-Lab no nombra a nadie y la de smart-money-concepts nombra a otra persona | Aclararlo antes de reutilizarlos |
| Producto | El usuario lee una figura como recomendación | Mostrar estado, motivo e invalidación, sin probabilidad |
