# Guiones de la auditoría independiente (#8)

Comprobaciones propias que respaldan los dictámenes publicados en el [issue #8](https://github.com/romeladlc-prog/quant-pattern-agent/issues/8). Se guardan al pausar el proyecto el 27/12/2026 (UTC).

**Son guiones desechables, archivados tal como se usaron.** No forman parte de Quant ni de su CI. No contienen claves ni datos de Alpaca: usan datos simulados. Las rutas (`/home/user/wt/…`, `/tmp/sci/…`) son las del contenedor de la auditoría; para repetirlos hay que crear un worktree en el SHA indicado y ajustarlas. No se volvieron a ejecutar al archivarlos.

| Guion | Qué comprueba | PR y SHA |
|---|---|---|
| `p4.py`, `e4.py`, `cmp.py`, `inicial/mtf.py` | Causalidad por prefijo del motor y del contexto | #4 `875b66b` |
| `p5.py`, `p6.py`, `p6b.py`, `h5.py`, `d3.py`, `ep.py` | Regímenes: causalidad, reproducibilidad, kappa y episodios | #5 `5f89ac6`, #31 |
| `a.py`, `rv.py`, `size.py` | Tamaño de la prueba de medias, sesgo de RV20 y efecto de la asimetría | #31 |
| `ac.py` | Resultado de AC-06/2: p de Holm reconstruidos y filas sobrantes | #31 `77629c5` |
| `b.py`, `c.py`, `d.py`, `q29.py`, `q29x.py`, `q31.py` | Contrato de barras, ajustes y congelado de datos | #29, #31 |
| `lim.py`, `lim0.py` | Corte de acciones corporativas en 1.000 registros (E1), con un servidor falso | #29 `f904840` |
| `q33.py`, `q33b.py` | Splits en el visor y hallazgo E2 | #33 `ab714cf` |
| `w36.py`, `mhc.py`, `px.py` | Visor con datos de mercado: causalidad, caducidad de descargas y bloqueo de red | #36 `ba7eb84` |
| `lic.py`, `ctl.py` | Licencias por SHA y control de la frecuencia de figuras | #37 `29d9b62` |
| `c38.py` | Sensibilidad del contraste de dividendos | #38 `773eae5` |
| `mut.sh` | Aplica una mutación, pasa las pruebas y restaura el archivo | Varios |
| `inicial/` | Sondeos de la primera pasada: licencias, rendimiento, mutaciones y procesos | Varios |
