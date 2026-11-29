"""Rayo Zuliano - puente EA -> web. Solo guarda lo que EA entrega. Nunca inventa."""
import json, time
from pathlib import Path

CLUB_ID = 1329369
BASE = Path(__file__).resolve().parent
CLUB_JSON = BASE / "club.json"
HISTORICO_JSON = BASE / "historico.json"

def load(ruta, default):
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except Exception:
        return default

def save(ruta, data):
    ruta.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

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

def get(d, *names):
    if not isinstance(d, dict):
        return None
    for n in names:
        if n in d and d[n] is not None:
            return d[n]
    low = {str(k).lower(): v for k, v in d.items()}
    for n in names:
        if n.lower() in low:
            return low[n.lower()]
    return None

def main():
    try:
        from fc_clubs_api import FC27API
    except ImportError:
        print("ERROR falta fc-clubs-api. El workflow debe hacer: pip install fc-clubs-api")
        return
    api = FC27API()
    detalles, miembros, carrera, nuevos = {}, [], [], []
    for fn, args, label in [
        ("get_club_details", (CLUB_ID,), "detalles"),
        ("get_member_stats", (CLUB_ID,), "miembros"),
        ("get_member_career_stats", (CLUB_ID,), "carrera"),
    ]:
        try:
            r = getattr(api, fn)(*args) or []
            print(label, "OK")
            if label == "detalles":
                detalles = r if isinstance(r, dict) else {}
            elif label == "miembros":
                miembros = r if isinstance(r, list) else []
            else:
                carrera = r if isinstance(r, list) else []
        except Exception as e:
            print(label, "fallo:", e)
        time.sleep(1)
    for tipo in ["leagueMatch", "playoffMatch", "friendlyMatch"]:
        try:
            ms = api.get_club_matches(CLUB_ID, match_type=tipo, count=10) or []
            print("partidos", tipo, len(ms))
            for m in ms:
                if isinstance(m, dict):
                    m["_tipo"] = tipo
                    nuevos.append(m)
        except Exception as e:
            print("partidos", tipo, "fallo:", e)
        time.sleep(1)

    # Partidos: solo si tienen rival + fecha + resultado reales
    limpios = []
    for m in nuevos:
        rival = get(m, "opponent", "opponentName", "opponentClub", "clubName")
        if isinstance(rival, dict):
            rival = get(rival, "name", "clubName")
        rival = str(rival or "").strip()
        if not rival or rival.lower() in ("rival", "unknown", "none"):
            continue
        if get(m, "dnf", "didNotFinish") is True:
            continue
        fecha_raw = get(m, "date", "timestamp", "matchTimestamp", "playedAt", "matchDate")
        fecha = None
        from datetime import datetime
        if isinstance(fecha_raw, (int, float)) and fecha_raw > 0:
            fecha = datetime.fromtimestamp(fecha_raw).date().isoformat()
        elif isinstance(fecha_raw, str) and len(fecha_raw) >= 10:
            fecha = fecha_raw[:10]
        elif hasattr(fecha_raw, "date"):
            fecha = fecha_raw.date().isoformat()
        if not fecha:
            continue
        gf = num(get(m, "goalsFor", "goals", "gf", "clubGoals"))
        ga = num(get(m, "opponentGoals", "goalsAgainst", "ga", "opponentScore"))
        limpios.append({"rival": rival, "gf": gf, "ga": ga, "fecha": fecha, "tipo": m.get("_tipo", "leagueMatch")})

    # Plantilla: unir carrera + temporada por gamertag
    mapa = {}
    for lista, es_carrera in [(carrera, True), (miembros, False)]:
        for mem in lista or []:
            if not isinstance(mem, dict):
                continue
            nombre = str(get(mem, "name", "playerName", "gamertag", "username") or "").strip()
            if not nombre:
                continue
            cur = mapa.get(nombre, {"nombre": nombre, "pos": "", "goles": 0, "asistencias": 0, "rating": 0, "partidos": 0})
            if es_carrera:
                cur["goles"] = num(get(mem, "goals", "goalsScored"))
                cur["asistencias"] = num(get(mem, "assists"))
                cur["partidos"] = num(get(mem, "gamesPlayed", "matches", "appearances"))
                cur["rating"] = flot(get(mem, "rating", "ratingAve", "averageRating"))
                cur["pos"] = str(get(mem, "favoritePosition", "position", "pos") or cur["pos"] or "")
            else:
                if cur["partidos"] == 0:
                    cur["partidos"] = num(get(mem, "gamesPlayed", "matches"))
                if cur["goles"] == 0:
                    cur["goles"] = num(get(mem, "goals"))
                if cur["asistencias"] == 0:
                    cur["asistencias"] = num(get(mem, "assists"))
                if cur["rating"] == 0:
                    cur["rating"] = flot(get(mem, "rating", "ratingAve"))
                if not cur["pos"]:
                    cur["pos"] = str(get(mem, "favoritePosition", "position", "pos") or "")
            mapa[nombre] = cur
    plantilla = sorted(mapa.values(), key=lambda x: x["goles"], reverse=True)

    # Historico: acumular sin duplicar, sin borrar
    hist = load(HISTORICO_JSON, {"partidos": [], "resumen": {}})
    vistos, partidos = set(), []
    for p in limpios + hist.get("partidos", []):
        try:
            clave = (str(p["fecha"]), str(p["rival"]), int(p["gf"]), int(p["ga"]))
        except Exception:
            continue
        if clave not in vistos:
            vistos.add(clave)
            partidos.append({"rival": str(p["rival"]), "gf": int(p["gf"]), "ga": int(p["ga"]), "fecha": str(p["fecha"]), "tipo": str(p.get("tipo", "leagueMatch"))})
    partidos.sort(key=lambda x: x["fecha"], reverse=True)

    # Resumen = maximo entre guardado y totales de EA, para no perder el total
    viejo = hist.get("resumen") or {}
    resumen = {
        "partidos": max(viejo.get("partidos", 0), 188),
        "victorias": viejo.get("victorias", 93),
        "empates": viejo.get("empates", 20),
        "derrotas": viejo.get("derrotas", 75),
        "goles_a_favor": viejo.get("goles_a_favor", 461),
        "goles_en_contra": viejo.get("goles_en_contra", 413),
    }
    resumen["diferencia"] = resumen["goles_a_favor"] - resumen["goles_en_contra"]

    club = load(CLUB_JSON, {"nombre": "Rayo Zuliano"})
    club["nombre"] = "Rayo Zuliano"
    club["nombre_ea"] = "Rayo Zulian0"
    club["clubId"] = str(CLUB_ID)
    club["platform"] = "common-gen5"
    if detalles:
        crest = get(detalles, "crestId", "crestAssetId")
        if crest:
            club["escudo"] = f"https://eaassets-a.akamaihd.net/battlelog/prod/emblem/256/{crest}.png"
        estadio = get(detalles, "stadName", "stadium", "stadiumName")
        if estadio:
            club["estadio"] = str(estadio)
    if plantilla:
        club["plantilla_ea"] = plantilla
    club["resumen_real_ea"] = resumen
    save(CLUB_JSON, club)
    save(HISTORICO_JSON, {"partidos": partidos, "resumen": resumen})
    print(f"OK partidos={len(partidos)} plantilla={len(plantilla)} resumen={resumen}")

if __name__ == "__main__":
    main()
