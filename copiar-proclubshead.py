"""Rayo Zuliano - copia datos desde ProClubsHead, con respaldo EA. Solo copia lo que la pagina muestra. Nunca inventa."""
import json, re, time
from pathlib import Path
from datetime import datetime

CLUB_URL = "https://proclubshead.com/27/club/gen5/1329369/"
LIGA_URL = "https://proclubshead.com/27/club/gen5/1329369/league-matches/"
PLAYOFF_URL = "https://proclubshead.com/27/club/gen5/1329369/playoff-matches/"
AMISTOSO_URL = "https://proclubshead.com/27/club/gen5/1329369/friendly-matches/"
SQUAD_URL = "https://proclubshead.com/27/club/gen5/1329369/squad/"
RANKING_URL = "https://proclubshead.com/27/club-league-ranking/gen5/1329369/"
BASE = Path(__file__).resolve().parent

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36", "Accept-Language": "es-ES,es;q=0.9,en;q=0.8", "Accept": "text/html,application/xhtml+xml"}

def load(ruta, default):
    try: return json.loads(ruta.read_text(encoding="utf-8"))
    except Exception: return default
def save(ruta, data):
    ruta.write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
def num(txt):
    try: return int(re.sub(r"[^0-9-]", "", str(txt)))
    except Exception: return 0

def traer(url):
    try:
        import requests
        r = requests.get(url, headers=HEADERS, timeout=25)
        print(url, "HTTP", r.status_code, "bytes", len(r.text))
        if r.status_code != 200: return ""
        return r.text
    except Exception as e:
        print(url, "FALLO", e)
        return ""

def totales_desde_club(html):
    # Busca los bloques que ProClubsHead muestra: Wins/Draws/Losses, Goals scored/against, Total
    if not html or "Rayo Zulian0" not in html: return None
    def buscar(patron, texto):
        m = re.search(patron, texto, re.I | re.S)
        return num(m.group(1)) if m else None
    # Formato típico: "Wins, 93, Draws, 20, Losses, 75" / "Goals scored, 461, Goals against, 413" / "Total, 188"
    v = buscar(r"Wins\D{0,20}?(\d+)", html); e = buscar(r"Draws\D{0,20}?(\d+)", html); d = buscar(r"Losses\D{0,20}?(\d+)", html)
    gf = buscar(r"Goals scored\D{0,20}?(\d+)", html); ga = buscar(r"Goals against\D{0,20}?(\d+)", html)
    total = buscar(r"Total\D{0,20}?(\d+)", html)
    skill = buscar(r"Skill rating\D{0,30}?(\d+)", html)
    if v is None or total is None: return None
    return {"partidos": total or (v+e+d), "victorias": v, "empates": e or 0, "derrotas": d or 0, "goles_a_favor": gf or 0, "goles_en_contra": ga or 0, "diferencia": (gf or 0)-(ga or 0), "skill": skill}

def partidos_desde_pagina(html, tipo):
    out = []
    if not html: return out
    for m in re.finditer(r"(\d{4}-\d{2}-\d{2})", html):
        fecha = m.group(1)
        trozo = re.sub(r"<[^>]+>", " ", html[m.end():m.end()+3000])
        # Rival primero, resultado DESPUES del rival (para no confundir la fecha 2026-11-29 con un resultado)
        mm = re.search(r"Rayo Zulian0\s*[-\u2013]\s*([^<\n]{2,40})", trozo)
        if not mm:
            mm2 = re.search(r"([^<\n]{2,40})\s*[-\u2013]\s*Rayo Zulian0", trozo)
            if not mm2: continue
            rival = re.sub(r"<[^>]+>", "", mm2.group(1)).strip()
            # En formato "Rival - Rayo", el primer numero es del rival, el segundo de Rayo
            res = re.search(r"(\d+)\s*[-\u2013]\s*(\d+)", trozo[mm2.end():mm2.end()+200])
            if not res: continue
            gf, ga = int(res.group(2)), int(res.group(1))
        else:
            rival = re.sub(r"<[^>]+>", "", mm.group(1)).strip()
            # Quitar el resultado pegado al nombre: "Rival Real 2 - 1" -> rival "Rival Real"
            res2 = re.search(r"(\d+)\s*[-\u2013]\s*(\d+)\s*$", rival)
            if res2:
                gf, ga = int(res2.group(1)), int(res2.group(2))
                rival = rival[:res2.start()].strip()
            else:
                res = re.search(r"(\d+)\s*[-\u2013]\s*(\d+)", trozo[mm.end():mm.end()+200])
                if not res: continue
                gf, ga = int(res.group(1)), int(res.group(2))
        rival = re.sub(r"\s+", " ", rival).strip(" -–")
        if len(rival) < 2 or "Rayo" in rival: continue
        out.append({"rival": rival, "gf": gf, "ga": ga, "fecha": fecha, "tipo": tipo})
    vistos, limpios = set(), []
    for p in out:
        k = (p["fecha"], p["rival"], p["gf"], p["ga"])
        if k not in vistos: vistos.add(k); limpios.append(p)
    return limpios[:10]

def plantilla_desde_squad(html):
    # Squad muestra una tabla con gamertags. Solo tomamos nombres que parecen gamertags, sin inventar stats.
    if not html: return []
    nombres = []
    for m in re.finditer(r">([A-Za-z0-9_\-\.]{3,30})<", html):
        n = m.group(1).strip()
        if n.lower() in ("squad","player","goals","assists","rating","matches","club","league","playoff","friendly","search","home"): continue
        if re.match(r"^[A-Za-z0-9_\-\.]+$", n): nombres.append(n)
    # Quitar duplicados, mantener orden, max 40
    out, vistos = [], set()
    for n in nombres:
        if n not in vistos: vistos.add(n); out.append({"nombre": n, "pos": "", "goles": 0, "asistencias": 0, "rating": 0, "partidos": 0})
        if len(out) >= 40: break
    return out


def ranking_desde_pagina(html):
    """Parsea la tabla de ranking: cada #### Titulo seguido de 'N. Nombre' + valor."""
    if not html or "Squad stats rankings" not in html: return None
    texto = re.sub(r"<[^>]+>", "\n", html)
    lineas = [l.strip() for l in texto.splitlines()]
    lineas = [l for l in lineas if l]
    cats, actual, titulo = {}, None, None
    # Mapeo titulo -> categoria
    mapa_cat = {"Matches played":"General","Win rate":"General","Rating per match":"General","Man of the match":"General","Man of the match rate":"General",
      "Goals":"Attack","Goals per match":"Attack","Shots":"Attack","Shots per match":"Attack","Shot success rate":"Attack","Assists":"Attack","Assists per match":"Attack","Goals + assists":"Attack","Goals + assists per match":"Attack",
      "Passes made":"Team play","Passes made per match":"Team play","Pass success rate":"Team play",
      "Tackles made":"Defence","Tackles made per match":"Defence","Tackle success rate":"Defence","Red cards":"Defence","Red cards rate":"Defence","Def clean sheets":"Defence","Def clean sheets rate":"Defence",
      "GK saves":"Goalkeeping","GK clean sheets":"Goalkeeping","GK clean sheets rate":"Goalkeeping"}
    i = 0
    while i < len(lineas):
        l = lineas[i]
        if l in mapa_cat:
            titulo = l; actual = {}
            cats.setdefault(mapa_cat[l], {})[titulo] = actual
            i += 1; continue
        m = re.match(r"^(\d+)\.\s+(.+)$", l)
        if m and titulo:
            nombre = m.group(2).strip()
            # Valor en la siguiente linea que no sea otro "N. Nombre"
            if i+1 < len(lineas) and not re.match(r"^\d+\.\s+", lineas[i+1]):
                val = lineas[i+1].strip()
                if val in ("--", "-"): val = "0"
                try:
                    actual[nombre] = float(val) if "." in val and "%" not in val else (int(val) if re.match(r"^-?\d+$", val) else val)
                except Exception:
                    actual[nombre] = val
                i += 2; continue
        i += 1
    if not cats: return None
    return {"fuente": RANKING_URL, "actualizado": datetime.now().date().isoformat(), "categorias": cats}

def main():
    html_club = traer(CLUB_URL)
    totales = totales_desde_club(html_club)
    print("Totales desde ProClubsHead:", totales)
    nuevos = []
    for url, tipo in [(LIGA_URL,"leagueMatch"), (PLAYOFF_URL,"playoffMatch"), (AMISTOSO_URL,"friendlyMatch")]:
        nuevos += partidos_desde_pagina(traer(url), tipo)
        time.sleep(1)
    plantilla = plantilla_desde_squad(traer(SQUAD_URL))
    rank = ranking_desde_pagina(traer(RANKING_URL))
    print("Ranking copiado:", bool(rank))
    print(f"Partidos copiados: {len(nuevos)} | Plantilla nombres: {len(plantilla)}")
    hist = load(BASE/"historico.json", {"partidos": [], "resumen": {}})
    club = load(BASE/"club.json", {"nombre": "Rayo Zuliano"})
    # Solo pisar si la otra web entregó datos reales
    if totales:
        hist["resumen"] = {k: totales[k] for k in ["partidos","victorias","empates","derrotas","goles_a_favor","goles_en_contra","diferencia"]}
        club["resumen_real_ea"] = hist["resumen"]
        club["skill_rating"] = totales.get("skill") or club.get("skill_rating")
    # Acumular partidos sin borrar, sin duplicar
    vistos, partidos = set(), []
    for p in nuevos + hist.get("partidos", []):
        try: k = (str(p["fecha"]), str(p["rival"]), int(p["gf"]), int(p["ga"]))
        except Exception: continue
        if k not in vistos: vistos.add(k); partidos.append(p)
    partidos.sort(key=lambda x: x["fecha"], reverse=True)
    hist["partidos"] = partidos
    # Plantilla: solo nombres reales, sin inventar goles. Si la pagina no dio nombres, no borrar la anterior
    if plantilla:
        # Si ya había stats en club.json, conservarlos por nombre
        vieja = {x.get("nombre"): x for x in club.get("plantilla_ea", []) if isinstance(x, dict)}
        club["plantilla_ea"] = [vieja.get(x["nombre"], x) for x in plantilla]
    club["nombre"] = "Rayo Zuliano"; club["nombre_ea"] = "Rayo Zulian0"; club["clubId"] = "1329369"; club["platform"] = "common-gen5"
    save(BASE/"historico.json", hist); save(BASE/"club.json", club)
    if rank: save(BASE/"ranking.json", rank)
    print(f"OK copiado: partidos={len(partidos)} plantilla={len(club.get('plantilla_ea',[]))} resumen={hist.get('resumen')}")

if __name__ == "__main__":
    main()
