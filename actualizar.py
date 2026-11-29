"""
Rayo Zuliano FC 27 - Actualizador REAL con API de EA
------------------------------------------------------
Usa los endpoints publicos que usa la misma web de EA:
https://proclubs.ea.com/api/fc/

PASO 1: Conseguir PLATFORM y CLUB_ID
  1. Abrir en el navegador (cambiar Rayo%20Zuliano si hace falta):
     https://proclubs.ea.com/api/fc/allTimeLeaderboard/search?platform=common-gen5&clubName=Rayo%20Zuliano
  2. Buscar "clubId" en esa pagina. Ese numero es tu CLUB_ID.
  3. Si no aparece nada, probar con otra plataforma:
     - common-gen5 = PS5 / Xbox Series / PC
     - common-gen4 = PS4 / Xbox One
     - pc       = PC (en algunas versiones)
     - switch   = Nintendo Switch
  4. Pegar esos 2 valores abajo en PLATFORM y CLUB_ID.

PASO 2: Subir este archivo a GitHub y listo.
El historico NUNCA se borra, solo suma partidos nuevos.
EA solo da los ultimos 10 partidos, por eso los guardamos.
"""

import json
import urllib.request
import urllib.error
from pathlib import Path
from datetime import date

# ===================== ACA EDITAS VOS =====================
PLATFORM = "common-gen5"   # <-- cambiar si tu club es de otra plataforma
CLUB_ID = "63172"               # <-- PEGAR ACA EL NUMERO clubId, ej: "1234567"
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
        print(f"AVISO: {ruta.name} danado, se usa valor por defecto.")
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
    if not CLUB_ID or not CLUB_ID.strip():
        print("FALTA CLUB_ID: segui el PASO 1 del comentario de arriba y pegalo en CLUB_ID.")
        print("Sin eso no puedo pedir datos reales a EA. No se borro nada.")
        return

    club_id = CLUB_ID.strip()
    print(f"Buscando Rayo Zuliano - plataforma={PLATFORM} clubId={club_id}")

    # 1. Info del club (nombre, escudo, division)
    try:
        info = pedir(f"{API}/clubs/info?platform={PLATFORM}&clubIds={club_id}")
        club_info = info[0] if isinstance(info, list) and info else {}
    except Exception as e:
        print(f"No pude traer info del club: {e}")
        club_info = {}

    # 2. Stats generales
    try:
        stats = pedir(f"{API}/clubs/overallStats?platform={PLATFORM}&clubIds={club_id}")
        overall = stats[0] if isinstance(stats, list) and stats else {}
    except Exception as e:
        print(f"No pude traer overallStats: {e}")
        overall = {}

    # 3. Ultimos partidos (EA solo da los ultimos 10)
    try:
        matches = pedir(f"{API}/clubs/matches?platform={PLATFORM}&clubIds={club_id}&matchType=leagueMatch&maxResultCount=10")
    except Exception as e:
        print(f"No pude traer partidos: {e}")
        matches = []

    # 4. Miembros / plantilla
    try:
        members = pedir(f"{API}/members/stats?platform={PLATFORM}&clubId={club_id}")
        miembros = members.get("members", []) if isinstance(members, dict) else []
    except Exception as e:
        print(f"No pude traer miembros: {e}")
        miembros = []

    # ---- Convertir partidos de EA a nuestro formato ----
    nuevos = []
    for m in matches or []:
        try:
            # EA devuelve clubs: { clubId: {...} } con el resultado de cada club
            # Buscamos nuestro club y el rival
            clubs = m.get("clubs", {})
            mi = clubs.get(str(club_id)) or clubs.get(int(club_id)) if isinstance(clubs, dict) else None
            if not mi:
                # Algunos formatos devuelven lista
                continue
            # Rival = el otro club
            rival_nombre = "Rival"
            mi_goles = 0
            rival_goles = 0
            for cid, c in clubs.items():
                if str(cid) == str(club_id):
                    mi_goles = int(c.get("goals", 0))
                else:
                    rival_nombre = str(c.get("details", {}).get("name", "Rival"))
                    rival_goles = int(c.get("goals", 0))
            # Fecha: EA usa timestamp en segundos
            ts = m.get("timestamp") or m.get("matchTimestamp") or 0
            if ts:
                fecha = date.fromtimestamp(int(ts)).isoformat()
            else:
                fecha = date.today().isoformat()
            nuevos.append({"rival": rival_nombre, "gf": mi_goles, "ga": rival_goles, "fecha": fecha})
        except Exception as e:
            print(f"Partido ignorado por formato raro: {e}")
            continue

    print(f"EA devolvio {len(nuevos)} partidos nuevos")

    # ---- ACUMULAR: nunca borrar ----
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

    # ---- Guardar club.json ----
    club = cargar_json(CLUB_JSON, {"nombre": "Rayo Zuliano"})
    club["nombre"] = club_info.get("details", {}).get("name", club.get("nombre", "Rayo Zuliano"))
    # Escudo de EA si viene
    if club_info.get("details", {}).get("crestId"):
        club["escudo"] = f"https://eaassets-a.akamaihd.net/battlelog/prod/emblem/256/{club_info['details']['crestId']}.png"
    club["clubId"] = club_id
    club["platform"] = PLATFORM
    if overall:
        club["overall"] = overall

    # ---- Guardar plantilla real si EA la dio ----
    plantilla = []
    for mem in miembros:
        try:
            plantilla.append({
                "nombre": mem.get("name", "Jugador"),
                "pos": mem.get("favoritePosition", mem.get("pos", "")),
                "goles": int(mem.get("goals", 0)),
                "asistencias": int(mem.get("assists", 0)),
                "rating": float(mem.get("ratingAve", 0)),
                "partidos": int(mem.get("gamesPlayed", 0)),
            })
        except Exception:
            continue
    if plantilla:
        club["plantilla_ea"] = plantilla

    guardar_json(CLUB_JSON, club)
    guardar_json(HISTORICO_JSON, {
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
    })
    print(f"OK - {len(partidos)} partidos en historico.json | V:{victorias} E:{empates} D:{derrotas} GF:{gf} GA:{ga}")


if __name__ == "__main__":
    main()
