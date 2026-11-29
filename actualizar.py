"""
Rayo Zuliano FC 27 - Actualizador del historico
------------------------------------------------
Lee club.json + historico.json, los valida, los ordena y
deja todo listo para que index.html los muestre.

Si mas adelante conectas la API real de EA Sports FC 27 Pro Clubs,
solo tenes que completar la funcion obtener_partidos_api()
sin tocar el resto.
"""

import json
from pathlib import Path
from datetime import date

BASE = Path(__file__).resolve().parent
CLUB_JSON = BASE / "club.json"
HISTORICO_JSON = BASE / "historico.json"


def cargar_json(ruta, por_defecto):
    if not ruta.exists():
        return por_defecto
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        print(f"AVISO: {ruta.name} esta danado, se usa valor por defecto.")
        return por_defecto


def guardar_json(ruta, datos):
    ruta.write_text(
        json.dumps(datos, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def resultado(partido):
    if partido["gf"] > partido["ga"]:
        return "V"
    if partido["gf"] == partido["ga"]:
        return "E"
    return "D"


def validar_partido(partido):
    """Devuelve el partido limpio o None si no sirve."""
    try:
        rival = str(partido.get("rival", "")).strip()
        gf = int(partido.get("gf", 0))
        ga = int(partido.get("ga", 0))
        fecha = str(partido.get("fecha", "")).strip()
        if not rival or not fecha:
            return None
        if gf < 0 or ga < 0:
            return None
        # Valida que la fecha sea YYYY-MM-DD
        date.fromisoformat(fecha)
        return {"rival": rival, "gf": gf, "ga": ga, "fecha": fecha}
    except (ValueError, TypeError, AttributeError):
        return None


def obtener_partidos_api():
    """
    Aca iria la llamada real a EA Sports FC 27 Pro Clubs.
    Por ahora devuelve None para no pisar el historico guardado.
    Cuando tengas el endpoint, hace que devuelva una lista como:
    [{"rival": "Tormenta FC", "gf": 3, "ga": 1, "fecha": "2026-11-29"}]
    """
    return None


def main():
    club = cargar_json(CLUB_JSON, {"nombre": "Rayo Zuliano", "escudo": ""})
    historico = cargar_json(HISTORICO_JSON, {"partidos": []})

    partidos = []
    vistos = set()

    # 1. Partidos nuevos desde la API (si en el futuro la conectas)
    nuevos = obtener_partidos_api() or []
    for partido in nuevos:
        limpio = validar_partido(partido)
        if limpio:
            clave = (limpio["fecha"], limpio["rival"], limpio["gf"], limpio["ga"])
            if clave not in vistos:
                vistos.add(clave)
                partidos.append(limpio)

    # 2. Historico guardado - NUNCA se borra, solo se suma
    for partido in historico.get("partidos", []):
        limpio = validar_partido(partido)
        if limpio:
            clave = (limpio["fecha"], limpio["rival"], limpio["gf"], limpio["ga"])
            if clave not in vistos:
                vistos.add(clave)
                partidos.append(limpio)

    # 3. Ordenar: mas reciente primero
    partidos.sort(key=lambda p: p["fecha"], reverse=True)

    # 4. Resumen para el index.html (opcional, pero util)
    victorias = sum(1 for p in partidos if resultado(p) == "V")
    empates = sum(1 for p in partidos if resultado(p) == "E")
    derrotas = len(partidos) - victorias - empates
    gf = sum(p["gf"] for p in partidos)
    ga = sum(p["ga"] for p in partidos)

    # Racha actual
    racha = 0
    for p in partidos:
        if resultado(p) == "V":
            racha += 1
        else:
            break

    # Mejor racha
    mejor = 0
    actual = 0
    for p in sorted(partidos, key=lambda x: x["fecha"]):
        if resultado(p) == "V":
            actual += 1
            mejor = max(mejor, actual)
        else:
            actual = 0

    historico_final = {
        "partidos": partidos,
        "resumen": {
            "partidos": len(partidos),
            "victorias": victorias,
            "empates": empates,
            "derrotas": derrotas,
            "goles_a_favor": gf,
            "goles_en_contra": ga,
            "diferencia": gf - ga,
            "racha_actual": racha,
            "mejor_racha": mejor,
        },
    }

    guardar_json(HISTORICO_JSON, historico_final)
    guardar_json(CLUB_JSON, club)

    print(f"OK - {len(partidos)} partidos en historico.json")
    print(f"V: {victorias} | E: {empates} | D: {derrotas} | GF: {gf} | GA: {ga} | Dif: {gf - ga}")


if __name__ == "__main__":
    main()
