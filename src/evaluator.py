import json
import os
import time
from urllib import response
from urllib import response
from google.genai.errors import APIError
from datetime import date
from typing import Literal
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

load_dotenv()


class EvaluacionOPEC(BaseModel):
    opec_id: int
    veredicto: Literal["APLICA", "APLICA_CON_EQUIVALENCIA", "NO_APLICA"]
    puntaje_compatibilidad: int = Field(ge=0, le=100)
    razon_principal: str = Field(description="Explicación directa y concisa en máximo 2 líneas.")
    alertas_riesgo: list[str] = Field(default_factory=list, description="Requisitos críticos, trampas o dudas.")


def calcular_meses(fecha_inicio_str: str) -> int:
    inicio = date.fromisoformat(fecha_inicio_str)
    hoy = date.today()
    return (hoy.year - inicio.year) * 12 + (hoy.month - inicio.month) - (1 if hoy.day < inicio.day else 0)


def evaluar_vacante(vacante: dict, perfil: dict, max_reintentos: int = 3) -> EvaluacionOPEC | None:
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

    meses_prof = calcular_meses(perfil["fecha_inicio_experiencia_profesional"])
    meses_tec = calcular_meses(perfil["fecha_inicio_experiencia_tecnologica_ti"])

    prompt = f"""
Eres un auditor estricto de Verificación de Requisitos Mínimos (VRM) de la CNSC en Colombia.
Evalúa si el aspirante cumple los requisitos mínimos de la siguiente vacante (OPEC).

REGLAS LEGALES OBLIGATORIAS:
1. Experiencia Profesional / Profesional Relacionada (Ley 842 de 2003 para ingenierías): el aspirante tiene EXACTAMENTE {meses_prof} meses (contados desde su tarjeta profesional COPNIA). NO sumes experiencia previa como tecnólogo para este requisito.
2. Experiencia Relacionada (sin la palabra "profesional") o Laboral: el aspirante tiene {meses_tec} meses.
3. Posgrado: el aspirante está CURSANDO una especialización, NO está graduado aún. Si la OPEC exige título de posgrado y no tiene alternativa/equivalencia que el aspirante cumpla con experiencia, el veredicto es NO_APLICA.
4. Si cumple solo mediante equivalencia legal (Decreto 1083) o alternativa explícita en la OPEC, usa APLICA_CON_EQUIVALENCIA.
5. Sé estricto: ante duda de cumplimiento mínimo, marca NO_APLICA o explica el riesgo en alertas_riesgo.

PERFIL DEL ASPIRANTE:
{json.dumps(perfil, ensure_ascii=False, indent=2)}

DATOS DE LA VACANTE (OPEC):
{json.dumps(vacante, ensure_ascii=False, indent=2)}
"""

    for intento in range(1, max_reintentos + 1):
        try:
            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=EvaluacionOPEC,
                    temperature=0.1,
                ),
            )
            return EvaluacionOPEC.model_validate_json(response.text)
        except APIError as e:
            if e.code in (429, 503) and intento < max_reintentos:
                espera = 5 * intento
                print(f"  [Aviso] Error {e.code} en OPEC {vacante['opec_id']}. Reintentando en {espera}s...")
                time.sleep(espera)
            else:
                print(f"  [Error] Falló OPEC {vacante['opec_id']}: {e.message}")
                return None

if __name__ == "__main__":
    from extractor import cargar_perfil, extraer_vacantes_filtradas

    perfil = cargar_perfil()
    vacantes = extraer_vacantes_filtradas(perfil)
    print(f"Evaluando las primeras 3 de {len(vacantes)} vacantes...\n")

    for v in vacantes[:3]:
        res = evaluar_vacante(v, perfil)
        if res:
            print(f"OPEC {res.opec_id} | {res.veredicto} ({res.puntaje_compatibilidad}/100)")
            print(f"  Razón: {res.razon_principal}")
            if res.alertas_riesgo:
                print(f"  Alertas: {res.alertas_riesgo}")
            print("-" * 60)
        time.sleep(2)  # Evitar saturar la API