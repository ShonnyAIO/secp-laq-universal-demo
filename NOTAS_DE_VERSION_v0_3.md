# Notas de versión SECP-LAQ Universal v0.3

## Estandarización aplicada

- Página de inicio compacta con fuentes enlazadas, cuatro indicadores y avisos celeste, amarillo y rojo.
- Menú común de diez módulos.
- 30 Competencias Fundamentales Transversales (CFT) de la Gaceta Oficial N.º 38.924.
- Competencias Profesionales Específicas (CPE) sectoriales.
- Matriz CPE-CFT completa, con intensidad 1-4, justificación y evidencia esperada.
- Evaluación en blanco, persistencia SQLite, carga de evaluaciones y botón Limpiar.
- Nivel actual vs objetivo, radar CPE, radar CFT, 9-Box, mapa de evaluados y torta de carrera.
- Plan de desarrollo vinculado a brechas, cursos, entrenamientos, pasantías/proyectos y evidencia.
- Repositorio local de evidencias y preparación para integraciones corporativas.
- Motor local explicable y conexión opcional con OpenAI API.
- Exportaciones CSV y reporte individual HTML.
- Instaladores/lanzadores para Windows, macOS y Linux; acceso web responsivo desde Android/iOS.
- Manual de uso en DOCX y PDF.

## Limitaciones deliberadas

- La matriz es una propuesta experta preliminar y debe validarse por panel sectorial.
- No hay autenticación empresarial ni HTTPS en el demo.
- No hay aplicación nativa Android/iOS; el acceso móvil es por navegador.
- La IA no adopta decisiones laborales automáticas.
- Las fuentes y cursos deben verificarse antes de aprobar un plan individual.


## Cambio principal v0.3
La captura numérica tabular de CPE y CFT fue sustituida por controles deslizantes guiados (`st.select_slider`). Cada CFT presenta el indicador oficial y las conductas asociadas del grado seleccionado.
