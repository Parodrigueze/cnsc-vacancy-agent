import json
import unicodedata
from pathlib import Path
from typing import Any
import requests
import urllib3

# El servidor de SIMO presenta fallos en su cadena de certificados intermedios.
# Se desactiva la verificación SSL solo para consultas públicas de solo lectura.
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

SIMO_BASE_URL = "https://simo.cnsc.gov.co/empleos/ofertaPublica/"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}


def normalizar(texto: str) -> str:
    """Convierte a minúsculas y elimina tildes para comparaciones seguras."""
    if not texto:
        return ""
    texto = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


def cargar_perfil(ruta: str = "config/perfil.json") -> dict[str, Any]:
    return json.loads(Path(ruta).read_text(encoding="utf-8"))


def cumple_ubicacion(vacantes: list[dict], ciudades_permitidas: list[str]) -> list[str]:
    """Devuelve las ubicaciones que coinciden con el filtro; lista vacía si no coincide."""
    coincidencias = []
    for v in vacantes or []:
        muni = v.get("municipio") or {}
        nombre_muni = normalizar(muni.get("nombre", ""))
        nombre_depto = normalizar((muni.get("departamento") or {}).get("nombre", ""))
        for ciudad in ciudades_permitidas:
            if ciudad in nombre_muni or ciudad in nombre_depto:
                coincidencias.append(f"{muni.get('nombre', '')} ({(muni.get('departamento') or {}).get('nombre', '')})")
                break
    return list(set(coincidencias))


def extraer_vacantes_filtradas(perfil: dict[str, Any], max_paginas: int = 5, page_size: int = 50) -> list[dict[str, Any]]:
    filtros = perfil["filtros_duros"]
    salario_min = filtros["salario_minimo_cop"]
    niveles_ok = [normalizar(n) for n in filtros["niveles_permitidos"]]
    ciudades_ok = [normalizar(c) for c in filtros["ciudades_permitidas"]]

    candidatas: dict[int, dict[str, Any]] = {}

    for keyword in perfil["palabras_clave_busqueda"]:
        for page in range(max_paginas):
            params = {
                "search_palabraClave": keyword,
                "search_convocatoria": "",
                "page": page,
                "size": page_size,
            }
            resp = requests.get(SIMO_BASE_URL, params=params, headers=HEADERS, timeout=20, verify=False)
            resp.raise_for_status()
            items = resp.json()

            if not items:
                break

            for item in items:
                empleo = item.get("empleo") or {}
                opec_id = empleo.get("id")
                if not opec_id or opec_id in candidatas:
                    continue

                # 1. Descartar ascensos internos y cupos reservados por discapacidad
                if empleo.get("concursoAscenso") or empleo.get("condicionDiscapacidad"):
                    continue

                # 2. Filtro de nivel jerárquico
                nivel = normalizar((empleo.get("gradoNivel") or {}).get("nivelNombre", ""))
                denominacion = normalizar((empleo.get("denominacion") or {}).get("nombre", ""))
                es_docente = "docente" in nivel or "docente" in denominacion

                if not es_docente and not any(n in nivel for n in niveles_ok):
                    continue

                # 3. Filtro de salario (se omite para docentes por escalafón inicial)
                salario = empleo.get("asignacionSalarial") or 0
                if not es_docente and salario < salario_min:
                    continue

                # 4. Filtro geográfico
                ubicaciones = cumple_ubicacion(empleo.get("vacantes", []), ciudades_ok)
                if not ubicaciones:
                    continue

                # Estructurar solo los datos útiles para el evaluador LLM
                candidatas[opec_id] = {
                    "opec_id": opec_id,
                    "convocatoria": (empleo.get("convocatoria") or {}).get("nombre", ""),
                    "entidad": ((empleo.get("convocatoria") or {}).get("entidad") or {}).get("nombre", ""),
                    "denominacion": (empleo.get("denominacion") or {}).get("nombre", ""),
                    "nivel": (empleo.get("gradoNivel") or {}).get("nivelNombre", ""),
                    "salario": salario,
                    "ubicaciones": ubicaciones,
                    "requisitos_minimos": empleo.get("requisitosMinimos", []),
                    "funciones": [f.get("descripcion", "") for f in empleo.get("funciones", [])][:5],
                }

            if len(items) < page_size:
                break

    return list(candidatas.values())


if __name__ == "__main__":
    perfil = cargar_perfil()
    resultados = extraer_vacantes_filtradas(perfil)
    print(f"Vacantes que pasaron filtros duros: {len(resultados)}")
    for r in resultados[:5]:
        print(f"- OPEC {r['opec_id']} | {r['denominacion']} | ${r['salario']:,} | {r['entidad']} | {r['ubicaciones']}")