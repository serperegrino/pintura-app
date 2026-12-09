import datetime
import os
import re
import unicodedata
import urllib.parse
import feedparser
import requests
from bs4 import BeautifulSoup

SUPABASE_URL = os.environ["SUPABASE_URL"].strip().rstrip("/")
SUPABASE_SECRET_KEY = os.environ["SUPABASE_SECRET_KEY"].strip()

HEADERS_WEB = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
}

PROVINCIAS_COMUNIDAD = {
    "a coruna": ("A Coruña", "Galicia"),
    "la coruna": ("A Coruña", "Galicia"),
    "coruna": ("A Coruña", "Galicia"),
    "lugo": ("Lugo", "Galicia"),
    "ourense": ("Ourense", "Galicia"),
    "orense": ("Ourense", "Galicia"),
    "pontevedra": ("Pontevedra", "Galicia"),
    "asturias": ("Asturias", "Principado de Asturias"),
    "oviedo": ("Asturias", "Principado de Asturias"),
    "gijon": ("Asturias", "Principado de Asturias"),
    "aviles": ("Asturias", "Principado de Asturias"),
    "zamora": ("Zamora", "Castilla y León"),
    "leon": ("León", "Castilla y León"),
    "ponferrada": ("León", "Castilla y León"),
    "alava": ("Álava", "País Vasco"),
    "araba": ("Álava", "País Vasco"),
    "albacete": ("Albacete", "Castilla-La Mancha"),
    "alicante": ("Alicante", "Comunidad Valenciana"),
    "almeria": ("Almería", "Andalucía"),
    "avila": ("Ávila", "Castilla y León"),
    "badajoz": ("Badajoz", "Extremadura"),
    "islas baleares": ("Islas Baleares", "Islas Baleares"),
    "mallorca": ("Islas Baleares", "Islas Baleares"),
    "barcelona": ("Barcelona", "Cataluña"),
    "burgos": ("Burgos", "Castilla y León"),
    "caceres": ("Cáceres", "Extremadura"),
    "cadiz": ("Cádiz", "Andalucía"),
    "cantabria": ("Cantabria", "Cantabria"),
    "santander": ("Cantabria", "Cantabria"),
    "castellon": ("Castellón", "Comunidad Valenciana"),
    "ciudad real": ("Ciudad Real", "Castilla-La Mancha"),
    "cordoba": ("Córdoba", "Andalucía"),
    "cuenca": ("Cuenca", "Castilla-La Mancha"),
    "girona": ("Girona", "Cataluña"),
    "gerona": ("Girona", "Cataluña"),
    "granada": ("Granada", "Andalucía"),
    "guadalajara": ("Guadalajara", "Castilla-La Mancha"),
    "guipuzcoa": ("Guipúzcoa", "País Vasco"),
    "gipuzkoa": ("Guipúzcoa", "País Vasco"),
    "huelva": ("Huelva", "Andalucía"),
    "huesca": ("Huesca", "Aragón"),
    "jaen": ("Jaén", "Andalucía"),
    "la rioja": ("La Rioja", "La Rioja"),
    "logrono": ("La Rioja", "La Rioja"),
    "las palmas": ("Las Palmas", "Canarias"),
    "lleida": ("Lleida", "Cataluña"),
    "lerida": ("Lleida", "Cataluña"),
    "madrid": ("Madrid", "Comunidad de Madrid"),
    "malaga": ("Málaga", "Andalucía"),
    "murcia": ("Murcia", "Región de Murcia"),
    "navarra": ("Navarra", "Navarra"),
    "pamplona": ("Navarra", "Navarra"),
    "palencia": ("Palencia", "Castilla y León"),
    "salamanca": ("Salamanca", "Castilla y León"),
    "santa cruz de tenerife": ("Santa Cruz de Tenerife", "Canarias"),
    "tenerife": ("Santa Cruz de Tenerife", "Canarias"),
    "segovia": ("Segovia", "Castilla y León"),
    "sevilla": ("Sevilla", "Andalucía"),
    "soria": ("Soria", "Castilla y León"),
    "tarragona": ("Tarragona", "Cataluña"),
    "teruel": ("Teruel", "Aragón"),
    "toledo": ("Toledo", "Castilla-La Mancha"),
    "valencia": ("Valencia", "Comunidad Valenciana"),
    "valladolid": ("Valladolid", "Castilla y León"),
    "vizcaya": ("Vizcaya", "País Vasco"),
    "bizkaia": ("Vizcaya", "País Vasco"),
    "bilbao": ("Vizcaya", "País Vasco"),
    "zaragoza": ("Zaragoza", "Aragón"),
}

ZONAS_DESTACADAS = {"A Coruña", "Lugo", "Ourense", "Pontevedra", "Asturias", "Zamora", "León"}

MESES_ES_EN = {
    "ene": 1, "enero": 1, "jan": 1, "january": 1,
    "feb": 2, "febrero": 2, "february": 2,
    "mar": 3, "marzo": 3, "march": 3,
    "abr": 4, "abril": 4, "apr": 4, "april": 4,
    "may": 5, "mayo": 5,
    "jun": 6, "junio": 6, "june": 6,
    "jul": 7, "julio": 7, "july": 7,
    "ago": 8, "agosto": 8, "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "septiembre": 9, "setiembre": 9, "september": 9,
    "oct": 10, "octubre": 10, "october": 10,
    "nov": 11, "noviembre": 11, "november": 11,
    "dic": 12, "diciembre": 12, "dec": 12, "december": 12,
}

PALABRAS_DESCARTAR = (
    "ganador", "ganadora", "ganadores", "gano el", "gana el", "conquista",
    "premiados", "fallo del jurado", "fallado el", "entrega de premios",
    "clausura", "finalizado", "contest ended", "literario", "relato",
    "fotografia solamente", "poesia", "microrrelato", "novela", "cortometraje"
)


def normalizar(texto):
    if not texto:
        return ""
    s = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", s.lower()).strip()


def supabase_headers():
    headers = {
        "apikey": SUPABASE_SECRET_KEY,
        "Accept": "application/json",
        "Content-Type": "application/json",
        "User-Agent": "PinturaAppBot/1.0",
    }
    if SUPABASE_SECRET_KEY.startswith("eyJ"):
        headers["Authorization"] = f"Bearer {SUPABASE_SECRET_KEY}"
    return headers


def obtener_existentes():
    url = f"{SUPABASE_URL}/rest/v1/concursos?select=titulo,fecha_concurso,fuente_url"
    r = requests.get(url, headers=supabase_headers(), timeout=20)
    print(f"Supabase GET status={r.status_code}")
    r.raise_for_status()
    urls, firmas = set(), set()
    for row in r.json():
        if row.get("fuente_url"):
            urls.add(row["fuente_url"])
        t = normalizar(row.get("titulo"))
        f = row.get("fecha_concurso") or ""
        if t:
            firmas.add(f"{t}|{f}")
    return urls, firmas


def construir_fecha_valida(y, m, d):
    try:
        if y < 100:
            y += 2000
        return datetime.date(y, m, d)
    except ValueError:
        return None


def extraer_fecha_futura(texto):
    hoy = datetime.date.today()
    fechas = []
    t_norm = normalizar(texto)

    # 1) DD MMM AA (ej: "15 DIC 26", "07 FEB 27") o DD de mes de YYYY
    for m in re.finditer(r"\b(\d{1,2})\s*(?:de\s+)?([a-z]{3,10})\s*(?:de\s+|del\s+)?(\d{2,4})\b", t_norm):
        d, mes_str, y = int(m.group(1)), m.group(2), int(m.group(3))
        if mes_str in MESES_ES_EN:
            f = construir_fecha_valida(y, MESES_ES_EN[mes_str], d)
            if f:
                fechas.append(f)

    # 2) Month DD, YYYY (ej: "January 15, 2027", "December 15, 2026")
    for m in re.finditer(r"\b([a-z]{3,10})\s+(\d{1,2}),?\s+(\d{4})\b", t_norm):
        mes_str, d, y = m.group(1), int(m.group(2)), int(m.group(3))
        if mes_str in MESES_ES_EN:
            f = construir_fecha_valida(y, MESES_ES_EN[mes_str], d)
            if f:
                fechas.append(f)

    # 3) DD.MM.YYYY o DD/MM/YYYY o DD-MM-YYYY
    for m in re.finditer(r"\b(\d{1,2})[./-](\d{1,2})[./-](\d{4})\b", t_norm):
        a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        # Si b > 12 es formato americano MM-DD-YYYY
        f = construir_fecha_valida(y, a, b) if b > 12 else construir_fecha_valida(y, b, a)
        if f:
            fechas.append(f)

    # 4) YYYY-MM-DD
    for m in re.finditer(r"\b(202[6-8])-(\d{2})-(\d{2})\b", t_norm):
        f = construir_fecha_valida(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if f:
            fechas.append(f)

    futuras = sorted({f for f in fechas if hoy <= f <= hoy + datetime.timedelta(days=540)})
    return futuras[0].isoformat() if futuras else None


def detectar_ubicacion(texto):
    t = normalizar(texto)
    for clave, (prov, com) in PROVINCIAS_COMUNIDAD.items():
        if re.search(rf"\b{re.escape(clave)}\b", t):
            return prov, com, "España"
    if any(w in t for w in ("espana", "ayuntamiento", "diputacion", "concello", "ajuntament", "madrid", "andalucia", "galicia")):
        return "", "", "España"
    return "Internacional", None, "Internacional"


def extraer_premio(texto):
    m = re.search(r"(\d{1,3}(?:[.,]\d{3})+|\d{3,5})\s*(?:€|euros?)", texto, re.IGNORECASE)
    if m:
        return f"{m.group(1)} €"
    m2 = re.search(r"\$\s*(\d{1,3}(?:,\d{3})+|\d{3,5})", texto)
    if m2:
        return f"${m2.group(1)}"
    return None


def extraer_horario(texto, tipo="sellado"):
    if tipo == "sellado":
        m = re.search(r"(sellado[^.:\n]{0,30}(?:\d{1,2}[:.]\d{2}[^.\n]{0,60}))", texto, re.IGNORECASE)
    else:
        m = re.search(r"(entrega[^.:\n]{0,30}(?:\d{1,2}[:.]\d{2}[^.\n]{0,60}))", texto, re.IGNORECASE)
    return m.group(1).strip()[:140] if m else None


def detectar_modalidad(texto):
    t = normalizar(texto)
    if any(k in t for k in ("pintura rapida", "aire libre", "sellado de lienzos", "sellado de soportes", "plein air")):
        return "pintura_rapida"
    return "pintura_seca"


def guardar_si_nuevo(item, urls_existentes, firmas_existentes):
    titulo = re.sub(r"\s+", " ", (item.get("titulo") or "")).strip()[:180]
    fecha = item.get("fecha_concurso")
    fuente_url = item.get("fuente_url")
    if not titulo or not fecha or not fuente_url:
        return False

    firma = f"{normalizar(titulo)}|{fecha}"
    if fuente_url in urls_existentes or firma in firmas_existentes:
        return False

    prov = item.get("provincia") or ""
    mod = item.get("modalidad") or "pintura_seca"
    destacado = (mod == "pintura_rapida") and (
        prov in ZONAS_DESTACADAS or any(normalizar(z) in normalizar(titulo) for z in ZONAS_DESTACADAS)
    )

    registro = {
        "titulo": titulo,
        "modalidad": mod,
        "pais": item.get("pais") or "España",
        "fecha_concurso": fecha,
        "fecha_limite_inscripcion": item.get("fecha_limite_inscripcion") or fecha,
        "localidad": item.get("localidad") or prov,
        "provincia": prov or (item.get("pais") or "Internacional"),
        "comunidad": item.get("comunidad"),
        "horario_sellado": item.get("horario_sellado"),
        "horario_entrega": item.get("horario_entrega"),
        "primer_premio": item.get("primer_premio"),
        "premios_detalles": item.get("premios_detalles"),
        "medidas_soporte": item.get("medidas_soporte"),
        "tecnica": item.get("tecnica"),
        "bases": item.get("bases") or fuente_url,
        "estado": "activo",
        "destacado": destacado,
        "fuente_url": fuente_url,
    }

    url = f"{SUPABASE_URL}/rest/v1/concursos"
    headers = supabase_headers()
    headers["Prefer"] = "resolution=ignore-duplicates,return=minimal"
    r = requests.post(url, headers=headers, json=registro, timeout=20)
    if r.status_code not in (200, 201, 204):
        print(f"  Error guardando '{titulo}': {r.status_code} {r.text[:150]}")
        return False

    urls_existentes.add(fuente_url)
    firmas_existentes.add(firma)
    marca = "⭐ DESTACADO" if destacado else "✅"
    print(f"  {marca} Guardado: {titulo} [{mod} | {registro['pais']} | {fecha}]")
    return True


def scrapear_mundoarti():
    encontrados = []
    urls = [
        "https://www.mundoarti.com/v1/concursos/categoria/pintura",
        "https://www.mundoarti.com/concursos/",
    ]
    vistos = set()
    for u in urls:
        try:
            r = requests.get(u, headers=HEADERS_WEB, timeout=15)
            print(f"MundoArti ({u}): HTTP {r.status_code}")
            if r.status_code != 200:
                continue
            soup = BeautifulSoup(r.text, "html.parser")
            for a in soup.find_all("a", href=True):
                href = urllib.parse.urljoin("https://www.mundoarti.com", a["href"])
                if "/concursos/" not in href or href in vistos:
                    continue
                bloque = a.parent.get_text(" ", strip=True) if a.parent else a.get_text(" ", strip=True)
                if len(bloque) < 15:
                    bloque = a.get_text(" ", strip=True)
                b_norm = normalizar(bloque)
                if "finalizado" in b_norm or "cerrado" in b_norm or "resultados" in b_norm:
                    continue
                if any(p in b_norm for p in ("relato", "poesia", "literatura", "novela", "fotografia", "microrrelato")):
                    if "pintura" not in b_norm and "artes" not in b_norm:
                        continue
                fecha = extraer_fecha_futura(bloque)
                if not fecha:
                    continue
                vistos.add(href)
                titulo = a.get_text(" ", strip=True) or bloque[:90]
                titulo = re.sub(r"^\d{1,2}\s+[A-Z]{3}\s+\d{2}\s*\|\s*ABIERTO\.?\s*", "", titulo, flags=re.IGNORECASE).strip()
                prov, com, pais = detectar_ubicacion(bloque)
                encontrados.append({
                    "titulo": titulo,
                    "modalidad": detectar_modalidad(bloque),
                    "pais": pais,
                    "fecha_concurso": fecha,
                    "fecha_limite_inscripcion": fecha,
                    "provincia": prov,
                    "comunidad": com,
                    "primer_premio": extraer_premio(bloque),
                    "fuente_url": href,
                    "bases": href,
                })
        except Exception as e:
            print(f"Aviso MundoArti: {e}")
    return encontrados


def scrapear_internacionales():
    encontrados = []
    # 1) CallForEntries (Art directory)
    try:
        r = requests.get("https://www.callforentries.com/dir/art/", headers=HEADERS_WEB, timeout=15)
        print(f"CallForEntries: HTTP {r.status_code}")
        if r.status_code == 200:
            soup = BeautifulSoup(r.text, "html.parser")
            for a in soup.find_all("a", href=True):
                href = urllib.parse.urljoin("https://www.callforentries.com", a["href"])
                if "/dir/art/" not in href or href.rstrip("/") == "https://www.callforentries.com/dir/art":
                    continue
                cont = a.find_parent(["div", "article", "li"]) or a.parent
                txt = cont.get_text(" ", strip=True) if cont else a.get_text(" ", strip=True)
                fecha = extraer_fecha_futura(txt)
                if not fecha:
                    continue
                titulo = a.get_text(" ", strip=True)
                if len(titulo) < 6 or "view art" in titulo.lower():
                    h = cont.find(["h2", "h3", "h4", "strong"]) if cont else None
                    titulo = h.get_text(" ", strip=True) if h else txt[:90]
                encontrados.append({
                    "titulo": titulo,
                    "modalidad": "pintura_seca",
                    "pais": "Internacional",
                    "provincia": "Internacional",
                    "fecha_concurso": fecha,
                    "fecha_limite_inscripcion": fecha,
                    "primer_premio": extraer_premio(txt),
                    "fuente_url": href,
                    "bases": href,
                })
    except Exception as e:
        print(f"Aviso CallForEntries: {e}")

    # 2) ArtCallsAndEvents RSS
    try:
        r = requests.get("https://artcallsandevents.com/feed/", headers=HEADERS_WEB, timeout=15)
        print(f"ArtCallsAndEvents RSS: HTTP {r.status_code}")
        if r.status_code == 200:
            feed = feedparser.parse(r.content)
            for entry in feed.entries[:15]:
                titulo = entry.get("title", "")
                resumen = BeautifulSoup(entry.get("summary", ""), "html.parser").get_text(" ", strip=True)
                link = entry.get("link", "")
                fecha = extraer_fecha_futura(f"{titulo} {resumen}")
                if fecha and link:
                    encontrados.append({
                        "titulo": titulo,
                        "modalidad": "pintura_seca",
                        "pais": "Internacional",
                        "provincia": "Internacional",
                        "fecha_concurso": fecha,
                        "fecha_limite_inscripcion": fecha,
                        "primer_premio": extraer_premio(resumen),
                        "fuente_url": link,
                        "bases": link,
                    })
    except Exception as e:
        print(f"Aviso ArtCallsAndEvents: {e}")

    return encontrados


def scrapear_portales_espana():
    encontrados = []
    # PinturaRapida.net RSS (solo convocatorias, no premiados)
    try:
        r = requests.get("https://pinturarapida.net/feed/", headers=HEADERS_WEB, timeout=15)
        print(f"PinturaRapida.net RSS: HTTP {r.status_code}")
        if r.status_code == 200:
            feed = feedparser.parse(r.content)
            for entry in feed.entries[:25]:
                titulo = entry.get("title", "")
                if any(p in normalizar(titulo) for p in PALABRAS_DESCARTAR):
                    continue
                resumen = BeautifulSoup(entry.get("summary", ""), "html.parser").get_text(" ", strip=True)
                texto = f"{titulo} {resumen}"
                fecha = extraer_fecha_futura(texto)
                if not fecha:
                    continue
                prov, com, pais = detectar_ubicacion(texto)
                encontrados.append({
                    "titulo": titulo,
                    "modalidad": "pintura_rapida",
                    "pais": pais,
                    "fecha_concurso": fecha,
                    "provincia": prov,
                    "comunidad": com,
                    "horario_sellado": extraer_horario(resumen, "sellado"),
                    "horario_entrega": extraer_horario(resumen, "entrega"),
                    "primer_premio": extraer_premio(texto),
                    "fuente_url": entry.get("link"),
                    "bases": entry.get("link"),
                })
    except Exception as e:
        print(f"Aviso PinturaRapida.net: {e}")
    return encontrados


def scrapear_google_news_reciente():
    encontrados = []
    feeds = [
        ("https://news.google.com/rss/search?q=%22pintura+r%C3%A1pida%22+(Galicia+OR+Asturias+OR+Zamora+OR+Le%C3%B3n)+when:30d&hl=es&gl=ES&ceid=ES:es", "pintura_rapida"),
        ("https://news.google.com/rss/search?q=(%22pintura+r%C3%A1pida%22+OR+%22pintura+al+aire+libre%22)+concurso+when:30d&hl=es&gl=ES&ceid=ES:es", "pintura_rapida"),
        ("https://news.google.com/rss/search?q=(%22certamen+de+pintura%22+OR+%22premio+de+pintura%22)+convocatoria+bases+when:30d&hl=es&gl=ES&ceid=ES:es", "pintura_seca"),
        ("https://news.google.com/rss/search?q=(%22painting+competition%22+OR+%22painting+prize%22)+%22open+call%22+when:30d&hl=en-US&gl=US&ceid=US:en", "pintura_seca"),
    ]
    hoy_dt = datetime.datetime.utcnow()
    hace_30_dias = hoy_dt - datetime.timedelta(days=30)
    vistos = set()

    for rss_url, mod_pista in feeds:
        try:
            r = requests.get(rss_url, headers=HEADERS_WEB, timeout=15)
            feed = feedparser.parse(r.content)
            for entry in feed.entries[:10]:
                pub = entry.get("published_parsed")
                if pub and datetime.datetime(*pub[:6]) < hace_30_dias:
                    continue
                titulo = entry.get("title", "")
                link = entry.get("link", "")
                if not link or link in vistos:
                    continue
                if any(p in normalizar(titulo) for p in PALABRAS_DESCARTAR):
                    continue
                vistos.add(link)

                resumen = BeautifulSoup(entry.get("summary", ""), "html.parser").get_text(" ", strip=True)
                texto_completo = f"{titulo}\n{resumen}"
                url_final = link

                try:
                    resp = requests.get(link, headers=HEADERS_WEB, timeout=10, allow_redirects=True)
                    if "google.com" not in resp.url:
                        url_final = resp.url
                    if resp.status_code == 200:
                        soup = BeautifulSoup(resp.text, "html.parser")
                        for t in soup(["script", "style", "nav", "footer", "header"]):
                            t.decompose()
                        texto_pag = " ".join(soup.get_text(" ", strip=True).split())
                        if len(texto_pag) > 200:
                            texto_completo = f"{titulo}\n{texto_pag[:5000]}"
                except Exception:
                    pass

                t_norm = normalizar(texto_completo)
                if "pintura" not in t_norm and "painting" not in t_norm:
                    continue
                if not any(k in t_norm for k in ("bases", "inscripcion", "plazo", "premio", "convoca", "deadline", "open call")):
                    continue

                fecha = extraer_fecha_futura(texto_completo)
                if not fecha:
                    continue

                prov, com, pais = detectar_ubicacion(texto_completo)
                if mod_pista == "pintura_rapida" or "pintura rapida" in t_norm or "aire libre" in t_norm:
                    mod = "pintura_rapida"
                else:
                    mod = "pintura_seca"

                titulo_limpio = titulo.split(" - ")[0].strip() if " - " in titulo else titulo
                encontrados.append({
                    "titulo": titulo_limpio,
                    "modalidad": mod,
                    "pais": pais,
                    "fecha_concurso": fecha,
                    "provincia": prov,
                    "comunidad": com,
                    "horario_sellado": extraer_horario(texto_completo, "sellado"),
                    "horario_entrega": extraer_horario(texto_completo, "entrega"),
                    "primer_premio": extraer_premio(texto_completo),
                    "fuente_url": url_final,
                    "bases": url_final,
                })
        except Exception as e:
            print(f"Aviso Google News RSS: {e}")

    return encontrados


def main():
    urls_existentes, firmas_existentes = obtener_existentes()
    print(f"Concursos previos en Supabase: {len(firmas_existentes)}")

    bloques = [
        ("MundoArti", scrapear_mundoarti()),
        ("Internacionales", scrapear_internacionales()),
        ("Portales España", scrapear_portales_espana()),
        ("Google News (<30 días)", scrapear_google_news_reciente()),
    ]

    total_guardados = 0
    for nombre, lista in bloques:
        print(f"\n📦 {nombre}: {len(lista)} candidatos válidos encontrados")
        guardados_bloque = 0
        for item in lista:
            if guardar_si_nuevo(item, urls_existentes, firmas_existentes):
                guardados_bloque += 1
                total_guardados += 1
        print(f"   Nuevos guardados de {nombre}: {guardados_bloque}")

    print(f"\n🏁 Terminado en segundos. Total nuevos guardados hoy: {total_guardados}")


if __name__ == "__main__":
    main()
