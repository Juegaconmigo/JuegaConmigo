"""
Rayo Zuliano FC 27 - Actualizador REAL con API de EA
------------------------------------------------------
En la web se muestra como "Rayo Zuliano" (con O).
En EA el club esta creado como "Rayo Zulian0" (con cero).
Por eso CLUB_ID = 1329369.

Usa los endpoints publicos de EA:
https://proclubs.ea.com/api/fc/

El historico NUNCA se borra, solo suma partidos nuevos.
EA solo da los ultimos 10 partidos, por eso los guardamos.
"""

import json
import urllib.request
from pathlib import Path
from datetime import date

# ===================== DATOS REALES =====================
PLATFORM = "common-gen5"
CLUB_ID = "1329369"  # Rayo Zulian0 en EA - se muestra como Rayo Zuliano en la web
# ==========================================================

BASE = Path(__file__).resolve().parent
CLUB_JSON = BASE / "club.json"
HISTORICO_JSON = BASE / "historico.json"
API = "https://proclubs.ea.com/api/fc"
HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}


def pedir(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def cargar_json(ruta, por_defecto):
    if not ruta.exists():
        return por_defecto
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return por_defecto


def guardar_json(ruta, datos):
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def resultado(p):
    if p["gf"] > p["ga"]:
        return "V"
    if p["gf"] == p["ga"]:
        return "E"
    return "D"


def main():
    print(f"Buscando Rayo Zulian0 - plataforma={PLATFORM} clubId={CLUB_ID}")

    try:
        info = pedir(f"{API}/clubs/info?platform={PLATFORM}&clubIds={CLUB_ID}")
        club_info = info[0] if isinstance(info, list) and info else {}
    except Exception as e:
        print(f"No pude traer info del club: {e}")
        club_info = {}

    try:
        stats = pedir(f"{API}/clubs/overallStats?platform={PLATFORM}&clubIds={CLUB_ID}")
        overall = stats[0] if isinstance(stats, list) and stats else {}
    except Exception as e:
        print(f"No pude traer overallStats: {e}")
        overall = {}

    try:
        matches = pedir(f"{API}/clubs/matches?platform={PLATFORM}&clubIds={CLUB_ID}&matchType=leagueMatch&maxResultCount=10")
    except Exception as e:
        print(f"No pude traer partidos: {e}")
        matches = []

    try:
        members = pedir(f"{API}/members/stats?platform={PLATFORM}&clubId={CLUB_ID}")
        miembros = members.get("members", []) if isinstance(members, dict) else []
    except Exception as e:
        print(f"No pude traer miembros: {e}")
        miembros = []

    nuevos = []
    for m in matches or []:
        try:
            clubs = m.get("clubs", {})
            if not isinstance(clubs, dict):
                continue
            mi_goles = 0
            rival_goles = 0
            rival_nombre = "Rival"
            for cid, c in clubs.items():
                if str(cid) == str(CLUB_ID):
                    mi_goles = int(c.get("goals", 0))
                else:
                    rival_nombre = str(c.get("details", {}).get("name", "Rival"))
                    rival_goles = int(c.get("goals", 0))
            ts = m.get("timestamp") or m.get("matchTimestamp") or 0
            fecha = date.fromtimestamp(int(ts)).isoformat() if ts else date.today().isoformat()
            nuevos.append({"rival": rival_nombre, "gf": mi_goles, "ga": rival_goles, "fecha": fecha})
        except Exception as e:
            print(f"Partido ignorado: {e}")
            continue

    print(f"EA devolvio {len(nuevos)} partidos nuevos")

    historico = cargar_json(HISTORICO_JSON, {"partidos": []})
    vistos = set()
    partidos = []
    for p in nuevos + historico.get("partidos", []):
        try:
            clave = (str(p["fecha"]), str(p["rival"]), int(p["gf"]), int(p["ga"]))
        except Exception:
            continue
        if clave not in vistos:
            vistos.add(clave)
            partidos.append({"rival": str(p["rival"]), "gf": int(p["gf"]), "ga": int(p["ga"]), "fecha": str(p["fecha"])})

    partidos.sort(key=lambda x: x["fecha"], reverse=True)
    victorias = sum(1 for p in partidos if resultado(p) == "V")
    empates = sum(1 for p in partidos if resultado(p) == "E")
    derrotas = len(partidos) - victorias - empates
    gf = sum(p["gf"] for p in partidos)
    ga = sum(p["ga"] for p in partidos)
    racha = 0
    for p in partidos:
        if resultado(p) == "V":
            racha += 1
        else:
            break
    mejor, actual = 0, 0
    for p in sorted(partidos, key=lambda x: x["fecha"]):
        if resultado(p) == "V":
            actual += 1
            mejor = max(mejor, actual)
        else:
            actual = 0

    club = cargar_json(CLUB_JSON, {"nombre": "Rayo Zuliano"})
    club["nombre"] = "Rayo Zuliano"
    club["nombre_ea"] = "Rayo Zulian0"
    club["clubId"] = CLUB_ID
    club["platform"] = PLATFORM
    if club_info.get("details", {}).get("crestId"):
        club["escudo"] = f"https://eaassets-a.akamaihd.net/battlelog/prod/emblem/256/{club_info['details']['crestId']}.png"
    if overall:
        club["overall"] = overall

    plantilla = []
    for mem in miembros:
        try:
            plantilla.append({
                "nombre": mem.get("name", "Jugador"),
                "pos": mem.get("favoritePosition", ""),
                "goles": int(mem.get("goals", 0)),
                "asistencias": int(mem.get("assists", 0)),
                "rating": float(mem.get("ratingAve", 0)),
                "partidos": int(mem.get("gamesPlayed", 0)),
            })
        except Exception:
            continue
    if plantilla:
        club["plantilla_ea"] = plantilla

    resumen_final = {
        "partidos": len(partidos),
        "victorias": victorias,
        "empates": empates,
        "derrotas": derrotas,
        "goles_a_favor": gf,
        "goles_en_contra": ga,
        "diferencia": gf - ga,
        "racha_actual": racha,
        "mejor_racha": mejor,
    }
    if overall and overall.get("gamesPlayed") is not None:
        try:
            resumen_final = {
                "partidos": int(overall.get("gamesPlayed", len(partidos))),
                "victorias": int(overall.get("wins", victorias)),
                "empates": int(overall.get("ties", empates)),
                "derrotas": int(overall.get("losses", derrotas)),
                "goles_a_favor": int(overall.get("goals", gf)),
                "goles_en_contra": int(overall.get("goalsAgainst", ga)),
                "diferencia": int(overall.get("goals", gf)) - int(overall.get("goalsAgainst", ga)),
                "racha_actual": racha,
                "mejor_racha": mejor,
            }
        except Exception:
            pass
    else:
        viejo = historico.get("resumen") or {}
        if viejo.get("partidos", 0) > resumen_final["partidos"]:
            resumen_final = viejo
            resumen_final["racha_actual"] = racha
            resumen_final["mejor_racha"] = mejor
    guardar_json(CLUB_JSON, club)
    guardar_json(HISTORICO_JSON, {
        "partidos": partidos,
        "resumen": resumen_final,
    })
    print(f"OK - {len(partidos)} partidos en historico.json | V:{victorias} E:{empates} D:{derrotas} GF:{gf} GA:{ga}")


if __name__ == "__main__":
    main()
