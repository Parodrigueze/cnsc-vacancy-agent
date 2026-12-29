import time
from datetime import date
from extractor import cargar_perfil, extraer_vacantes_filtradas
from evaluator import evaluar_vacante
from storage import cargar_opecs_vistas, guardar_opecs_vistas
from notifier import enviar_alerta_telegram


def formatear_mensaje(vacante: dict, eval_res) -> str:
    alertas = "\n".join(f"• {a}" for a in eval_res.alertas_riesgo) if eval_res.alertas_riesgo else "Ninguna"
    ubicaciones = ", ".join(vacante["ubicaciones"])
    return (
        f"🚨 <b>{eval_res.veredicto} ({eval_res.puntaje_compatibilidad}/100)</b>\n"
        f"<b>OPEC:</b> {vacante['opec_id']}\n"
        f"<b>Cargo:</b> {vacante['denominacion']}\n"
        f"<b>Entidad:</b> {vacante['entidad']}\n"
        f"<b>Salario:</b> ${vacante['salario']:,} COP\n"
        f"<b>Ubicación:</b> {ubicaciones}\n\n"
        f"<b>Razón:</b> {eval_res.razon_principal}\n"
        f"<b>Alertas:</b>\n{alertas}"
    )


def ejecutar_pipeline() -> None:
    perfil = cargar_perfil()
    vistas = cargar_opecs_vistas()

    vacantes = extraer_vacantes_filtradas(perfil)
    nuevas = [v for v in vacantes if v["opec_id"] not in vistas]

    print(f"Total filtradas: {len(vacantes)} | Nuevas por evaluar: {len(nuevas)}")

    encontradas = 0
    for v in nuevas:
        res = evaluar_vacante(v, perfil)
        if not res:
            continue

        vistas.add(v["opec_id"])
        print(f"OPEC {res.opec_id} -> {res.veredicto} ({res.puntaje_compatibilidad}/100)")

        if res.veredicto in ("APLICA", "APLICA_CON_EQUIVALENCIA"):
            enviar_alerta_telegram(formatear_mensaje(v, res))
            encontradas += 1

        time.sleep(2)

    if nuevas:
        guardar_opecs_vistas(vistas)

    # Reporte semanal de estado cada lunes (0 = lunes)
    if date.today().weekday() == 0:
        resumen = (
            f"✅ <b>Reporte semanal — Agente CNSC activo</b>\n"
            f"• Vacantes filtradas hoy: {len(vacantes)}\n"
            f"• Nuevas evaluadas hoy: {len(nuevas)}\n"
            f"• Alertas enviadas hoy: {encontradas}\n"
            f"• Total histórico rastreado: {len(vistas)} OPEC"
        )
        enviar_alerta_telegram(resumen)

    print(f"Pipeline finalizado. Alertas enviadas: {encontradas}")


if __name__ == "__main__":
    ejecutar_pipeline()