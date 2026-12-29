# CNSC Vacancy Agent

Agente autónomo en Python que monitorea diariamente la oferta pública de empleos (OPEC) en **SIMO (CNSC)**, evalúa la compatibilidad real contra un perfil profesional usando **Gemini (`gemini-3.5-flash-lite`)** con salidas estructuradas (**Pydantic**), y envía alertas por **Telegram**.

## Arquitectura

1. **Extracción (`src/extractor.py`):** Consulta directa a los endpoints JSON de SIMO aplicando filtros determinísticos (salario mínimo, nivel jerárquico, ubicación y exclusión de concursos de ascenso) para minimizar el consumo de tokens.
2. **Evaluación normativa (`src/evaluator.py`):** Auditoría de Verificación de Requisitos Mínimos (VRM) con LLM bajo reglas de la **Ley 842 de 2003 (COPNIA)**, diferenciando experiencia profesional (post-tarjeta) de experiencia relacionada, y validando equivalencias. Incluye manejo de errores `429`/`503` con reintentos.
3. **Persistencia (`src/storage.py`):** Registro incremental de OPEC evaluadas en `data/seen_opecs.json` para evitar reprocesamiento y alertas duplicadas.
4. **Notificación (`src/notifier.py`):** Envío de alertas formateadas vía Telegram Bot API solo para vacantes con veredicto `APLICA` o `APLICA_CON_EQUIVALENCIA`.
5. **Automatización (`.github/workflows/daily_scan.yml`):** Ejecución serverless diaria (7:00 AM COT) mediante GitHub Actions con *auto-commit* del estado.

## Ejecución local

```bash
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env  # Completar con tus claves
python src/main.py