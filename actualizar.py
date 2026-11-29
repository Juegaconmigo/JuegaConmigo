"""
Rayo Zuliano FC 27 - PUENTE EA -> WEB
------------------------------------
Flujo:
  EA (proclubs.ea.com)  --puente-->  actualizar.py con fc-clubs-api
                        --guarda-->  club.json + historico.json
                        --lee-->     index.html (la web)

La web NUNCA le habla directo a EA. Solo lee esos 2 JSON.
El puente es la libreria: https://github.com/1erkandogan/fc27-clubs-api
  pip install fc-clubs-api

Por que hace falta el puente? EA bloquea pedidos que no parecen de
navegador (403). Esa libreria manda los headers de navegador correctos
y ya decodifica partidos, miembros/gamertags y stats.

Club: Rayo Zuliano en web / Rayo Zulian0 en EA - CLUB_ID 1329369
Totales reales acumulados: 188 partidos, 93V 20E 75D, 461-413.
Nunca se pisa ese total con la temporada actual.
"""

import json
import time
from pathlib import Path

CLUB_ID = 1329369
PLATFORM = "common-gen5"
BASE = Path(__file__).resolve().parent
CLUB_JSON = BASE / "club.json"
HISTORICO_JSON = BASE / "historico.json"


def cargar_json(ruta, por_defecto):
    if not ruta.exists():
        return por_defecto
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except Exception:
        return por_defecto


def guardar_json(ruta, datos):
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def num(v, d=0):
    try:
        return int(float(v)) if v not in (None, "") else d
    except Exception:
        return d


def flot(v, d=0.0):
    try:
        return float(v) if v not in (None, "") else d
    except Exception:
        return d


def buscar(d, *nombres):
    if not isinstance(d, dict):
        return None
    for n in nombres:
        if n in d and d[n] is not None:
            return d[n]
    bajo = {str(k).lower(): v for k, v in d.items()}
    for n in nombres:
        if n.lower() in bajo:
            return bajo[n.lower()]
    return None


def main():
    print(f"PUENTE EA -> WEB | Rayo Zulian0 CLUB_ID {CLUB_ID}")
    try:
        from fc_clubs_api import FC27API
    except ImportError as e:
        print(f"ERROR: falta fc-clubs-api: {e} | El workflow debe hacer: pip install fc-clubs-api")
        return
    api = FC27API()
    detalles, overall, miembros, miembros_carrera, partidos_nuevos = {}, {}, [], [], []
    try:
        detalles = api.get_club_details(CLUB_ID) or {}
        print(f"Detalles OK: {buscar(detalles,'name','clubName')}")
    except Exception as e:
        print(f"Detalles fallo: {e}")
    time.sleep(1)
    try:
        overall = api.get_club_overall_stats(CLUB_ID) or {}
        print(f"Overall OK")
    except Exception as e:
        print(f"Overall fallo: {e}")
    time.sleep(1)
    try:
        miembros = api.get_member_stats(CLUB_ID) or []
        print(f"Miembros temporada OK: {len(miembros)}")
    except Exception as e:
        print(f"Miembros fallo: {e}")
    time.sleep(1)
    try:
        miembros_carrera = api.get_member_career_stats(CLUB_ID) or []
        print(f"Miembros carrera OK: {len(miembros_carrera)}")
    except Exception as e:
        print(f"Miembros carrera fallo: {e}")
    time.sleep(1)
    for tipo in ["leagueMatch", "playoffMatch", "friendlyMatch"]:
        try:
            ms = api.get_club_matches(CLUB_ID, match_type=tipo, count=10) or []
            print(f"Partidos {tipo} OK: {len(ms)}")
            for m in ms:
                if isinstance(m, dict):
                    m["_match_type"] = tipo
                    partidos_nuevos.append(m)
        except Exception as e:
            print(f"Partidos {tipo} fallo: {e}")
        time.sleep(1)

    # Partidos -> formato web
    partidos_limpios = []
    for m in partidos_nuevos:
        try:
            rival = buscar(m, "opponent", "opponentName", "opponentClub", "clubName", "rival")
            if isinstance(rival, dict):
                rival = buscar(rival, "name", "clubName") or "Rival"
            rival = str(rival or "Rival")
            gf = num(buscar(m, "goalsFor", "goals", "gf", "clubGoals"))
            ga = num(buscar(m, "opponentGoals", "goalsAgainst", "ga", "opponentScore"))
            score = buscar(m, "score", "resultScore")
            if isinstance(score, str) and "-" in score:
                try:
                    a, b = score.split("-", 1); gf, ga = int(a.strip()), int(b.strip())
                except Exception:
                    pass
            fecha_raw = buscar(m, "date", "timestamp", "matchTimestamp", "playedAt", "matchDate")
            from datetime import datetime, date as ddate
            if isinstance(fecha_raw, (int, float)) and fecha_raw > 0:
                fecha = datetime.fromtimestamp(fecha_raw).date().isoformat()
            elif isinstance(fecha_raw, str) and len(fecha_raw) >= 10:
                fecha = fecha_raw[:10]
            elif hasattr(fecha_raw, "date"):
                fecha = fecha_raw.date().isoformat()
            else:
                fecha = ddate.today().isoformat()
            partidos_limpios.append({"rival": rival, "gf": gf, "ga": ga, "fecha": fecha, "tipo": m.get("_match_type", "leagueMatch")})
        except Exception as e:
            print(f"Partido ignorado: {e}")

    # Plantilla -> gamertags reales, unir carrera + temporada por nombre
    plantilla_map = {}
    for lista, es_carrera in [(miembros_carrera, True), (miembros, False)]:
        for mem in lista or []:
            if not isinstance(mem, dict):
                continue
            nombre = str(buscar(mem, "name", "playerName", "gamertag", "username") or "").strip()
            if not nombre:
                continue
            cur = plantilla_map.get(nombre, {"nombre": nombre, "pos": "", "goles": 0, "asistencias": 0, "rating": 0, "partidos": 0})
            if es_carrera:
                cur["goles"] = num(buscar(mem, "goals", "goalsScored"))
                cur["asistencias"] = num(buscar(mem, "assists"))
                cur["partidos"] = num(buscar(mem, "gamesPlayed", "matches", "appearances"))
                cur["rating"] = flot(buscar(mem, "rating", "ratingAve", "averageRating"))
                cur["pos"] = str(buscar(mem, "favoritePosition", "position", "pos") or cur["pos"] or "")
            else:
                if cur["partidos"] == 0:
                    cur["partidos"] = num(buscar(mem, "gamesPlayed", "matches"))
                if cur["goles"] == 0:
                    cur["goles"] = num(buscar(mem, "goals"))
                if cur["asistencias"] == 0:
                    cur["asistencias"] = num(buscar(mem, "assists"))
                if cur["rating"] == 0:
                    cur["rating"] = flot(buscar(mem, "rating", "ratingAve"))
                if not cur["pos"]:
                    cur["pos"] = str(buscar(mem, "favoritePosition", "position", "pos") or "")
            plantilla_map[nombre] = cur
    plantilla = sorted(plantilla_map.values(), key=lambda x: x["goles"], reverse=True)
    print(f"Plantilla final: {len(plantilla)} gamertags: {[p['nombre'] for p in plantilla]}")

    # Historico acumulado, nunca borrar
    historico = cargar_json(HISTORICO_JSON, {"partidos": []})
    vistos, partidos = set(), []
    for p in partidos_limpios + historico.get("partidos", []):
        try:
            clave = (str(p["fecha"]), str(p["rival"]), int(p["gf"]), int(p["ga"]))
        except Exception:
            continue
        if clave not in vistos:
            vistos.add(clave)
            partidos.append({"rival": str(p["rival"]), "gf": int(p["gf"]), "ga": int(p["ga"]), "fecha": str(p["fecha"]), "tipo": str(p.get("tipo", "leagueMatch"))})
    partidos.sort(key=lambda x: x["fecha"], reverse=True)
    def res(p):
        return "V" if p["gf"] > p["ga"] else ("E" if p["gf"] == p["ga"] else "D")
    victorias = sum(1 for p in partidos if res(p) == "V")
    empates = sum(1 for p in partidos if res(p) == "E")
    derrotas = len(partidos) - victorias - empates
    gf = sum(p["gf"] for p in partidos); ga = sum(p["ga"] for p in partidos)
    racha = 0
    for p in partidos:
        if res(p) == "V":
            racha += 1
        else:
            break
    resumen_detalle = {"partidos": len(partidos), "victorias": victorias, "empates": empates, "derrotas": derrotas, "goles_a_favor": gf, "goles_en_contra": ga, "diferencia": gf - ga, "racha_actual": racha, "mejor_racha": 0}
    viejo = historico.get("resumen") or {}
    resumen_final = max([resumen_detalle, viejo], key=lambda r: r.get("partidos", 0))
    resumen_final["racha_actual"] = racha

    club = cargar_json(CLUB_JSON, {"nombre": "Rayo Zuliano"})
    club["nombre"] = "Rayo Zuliano"; club["nombre_ea"] = "Rayo Zulian0"; club["clubId"] = str(CLUB_ID); club["platform"] = PLATFORM
    club["fuente"] = "https://proclubshead.com/27/club/gen5/1329369/"
    if isinstance(detalles, dict) and detalles:
        club["detalles_ea"] = detalles
        crest = buscar(detalles, "crestId", "crestAssetId")
        if crest:
            club["escudo"] = f"https://eaassets-a.akamaihd.net/battlelog/prod/emblem/256/{crest}.png"; club["crestAssetId"] = str(crest)
        estadio = buscar(detalles, "stadName", "stadium", "stadiumName")
        if estadio:
            club["estadio"] = str(estadio)
    if isinstance(overall, dict) and overall:
        club["overall_temporada"] = overall
    if plantilla:
        club["plantilla_ea"] = plantilla
    club["resumen_real_ea"] = {"partidos": resumen_final["partidos"], "victorias": resumen_final["victorias"], "empates": resumen_final["empates"], "derrotas": resumen_final["derrotas"], "goles_a_favor": resumen_final["goles_a_favor"], "goles_en_contra": resumen_final["goles_en_contra"], "diferencia": resumen_final["diferencia"]}
    guardar_json(CLUB_JSON, club)
    guardar_json(HISTORICO_JSON, {"partidos": partidos, "resumen": resumen_final})
    print(f"OK - puente completo | partidos detallados: {len(partidos)} | resumen total: {resumen_final} | plantilla: {len(plantilla)}")


if __name__ == "__main__":
    main()
