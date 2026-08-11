# SECP-LAQ Universal v0.3 - Estándar Inteligentista

Sistema local de evaluación, seguimiento y desarrollo de Competencias Profesionales Específicas (CPE) y Competencias Fundamentales Transversales (CFT).

## Inicio rápido

- Windows: ejecute `INSTALAR_WINDOWS.bat` una vez y luego `INICIAR_WINDOWS_LOCAL.bat`.
- macOS/Linux: ejecute `chmod +x *.sh *.command`, luego `./INSTALAR_MAC_LINUX.sh` y `./INICIAR_MAC.command` o `./INICIAR_LINUX.sh`.
- Móvil/tablet: inicie el modo de red local en una computadora/servidor y abra `http://IP_DEL_SERVIDOR:8501` desde Android, iPhone o iPad. No es una aplicación nativa; es una aplicación web responsiva.

## Datos y persistencia

- SQLite: `secp_local.db`.
- Evidencias demo: `repositorio_demo/`.
- Los formularios aparecen en blanco; las evaluaciones guardadas persisten y pueden recargarse.
- El botón Limpiar crea una evaluación nueva sin borrar registros previos.

## IA

- Motor local explicable por reglas: funciona sin internet.
- Prompt copiable para ChatGPT u otro asistente aprobado.
- OpenAI API opcional mediante `OPENAI_API_KEY`; requiere cuenta, crédito, contrato y controles de privacidad.
- Ninguna salida de IA produce ascensos, sanciones o autorizaciones automáticas.

## Alcance del demo

Herramienta de apoyo. No sustituye normas, acreditación, regulación, protocolos oficiales, decisiones clínicas/sanitarias, auditorías ni juicio profesional autorizado.


## Evaluación con controles deslizantes
- CPE: `st.select_slider` con estado inicial **Sin valorar** y niveles 0-4 descritos.
- CFT: `st.select_slider` con los grados, indicadores y conductas oficiales de la Gaceta N.º 38.924.
- El formulario conserva selecciones al navegar, permite cargar evaluaciones guardadas y se reinicia con **Limpiar formulario**.
