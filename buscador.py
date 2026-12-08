import datetime
import json
import os
import time
import unicodedata
import urllib.parse
import feedparser
import requests
from bs4 import BeautifulSoup

SUPABASE_URL = os.environ["SUPABASE_URL"].strip().rstrip("/")
SUPABASE_SECRET_KEY = os.environ["SUPABASE_SECRET_KEY"].strip()
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"].strip()

HEADERS_WEB = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
}

MAX_NUEVOS_POR_EJECUCION = 25

PATRONES_DESCARTAR = (
    "/fallo-",
    "/fallos-",
    "/finalizado-",
    "/finalizados-",
    "/ganador",
    "/ganadores",
    "/resultado",
    "/resultados",
    "/archivo",
    "/publicar",
    "__trashed",
    "/tag/",
    "/category/",
    "/categoria/",
    "/autor/",
    "/author/",
    "/contacto",
    "/aviso-legal",
    "/politica-",
)

ZONAS_DESTACADAS = {
    "galicia", "a coruna", "la coruna", "coruna", "lugo",
    "ourense", "orense", "pontevedra", "asturias", "oviedo",
    "gijon", "aviles", "zamora", "leon", "ponferrada", "bierzo"
}

RSS_FUENTES = [
    # 1. PRIORIDAD: Pintura rápida en Galicia, Asturias, Zamora y León (Google News + Bing)
    ("https://news.google.com/rss/search?q=%22pintura+r%C3%A1pida%22+(Galicia+OR+Coru%C3%B1a+OR+Lugo+OR+Ourense+OR+Pontevedra+OR+Asturias+OR+Zamora+OR+Le%C3%B3n)&hl=es&gl=ES&ceid=ES:es", "pintura_rapida"),
    ("https://news.google.com/rss/search?q=%22pintura+al+aire+libre%22+(Galicia+OR+Coru%C3%B1a+OR+Lugo+OR+Ourense+OR+Pontevedra+OR+Asturias+OR+Zamora+OR+Le%C3%B3n)&hl=es&gl=ES&ceid=ES:es", "pintura_rapida"),
    ("https://www.bing.com/news/search?q=%22pintura+r%C3%A1pida%22+(Galicia+OR+Asturias+OR+Zamora+OR+Le%C3%B3n+OR+Coru%C3%B1a+OR+Lugo+OR+Ourense+OR+Pontevedra)&format=rss&mkt=es-ES", "pintura_rapida"),

    # 2. Pintura rápida resto de España
    ("https://news.google.com/rss/search?q=%22concurso+de+pintura+r%C3%A1pida%22+OR+%22certamen+de+pintura+r%C3%A1pida%22+bases&hl=es&gl=ES&ceid=ES:es", "pintura_rapida"),

    # 3. Concursos de pintura seca nacionales (España)
    ("https://news.google.com/rss/search?q=%22certamen+de+pintura%22+OR+%22premio+de+pintura%22+bases+convocatoria+Espa%C3%B1a&hl=es&gl=ES&ceid=ES:es", "pintura_seca"),
    ("https://news.google.com/rss/search?q=%22concurso+nacional+de+pintura%22+OR+%22sal%C3%B3n+de+oto%C3%B1o%22+pintura+bases&hl=es&gl=ES&ceid=ES:es", "pintura_seca"),
    ("https://www.deconcursos.com/categoria/pintura/feed/", "pintura_seca"),

    # 4. Concursos de pintura seca internacionales
    ("https://news.google.com/rss/search?q=%22concurso+internacional+de+pintura%22+OR+%22bienal+internacional+de+pintura%22+bases&hl=es&gl=ES&ceid=ES:es", "pintura_seca"),
    ("https://news.google.com/rss/search?q=%22international+painting+competition%22+OR+%22painting+prize%22+%22open+call%22&hl=en&gl=US&ceid=US:en", "pintura_seca"),
]

PAGINAS_LISTADO = [
    ("https://pinturarapida.net/", "pintura_rapida", ["pinturarapida.net/20"]),
    ("https://www.deconcursos.com/categoria/pintura/", "pintura_seca", ["deconcursos.com/"]),
    ("https://www.elcaballete.com/concursos", "pintura_rapida", ["/concursos/"]),
    ("https://www.pinturaes.com/concursos", "pintura_seca", ["/concursos/"]),
]


def normalizar(texto):
    if not texto:
        return ""
    s = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode("ascii")
    return s.lower().strip()


def es_url_descartable(url):
    u = normalizar(url)
    if not u.startswith(("http://", "https://")):
        return True
    return any(pat in u for pat in PATRONES_DESCARTAR)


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


def obtener_urls_existentes():
    if ".supabase.co" not in SUPABASE_URL:
        raise RuntimeError(
            f"SUPABASE_URL incorrecta ('{SUPABASE_URL}'). Debe ser https://dsavywxrtcctdxhezibj.supabase.co"
        )
    url = f"{SUPABASE_URL}/rest/v1/concursos?select=fuente_url&fuente_url=not.is.null"
    r = requests.get(url, headers=supabase_headers(), timeout=20)
    print(f"Supabase GET status={r.status_code}, type={r.headers.get('content-type')}")
    r.raise_for_status()
    if not r.text.strip():
        return set()
    try:
        return {row["fuente_url"] for row in r.json() if row.get("fuente_url")}
    except Exception:
        print(f"Respuesta inesperada de Supabase: {r.text[:400]}")
        raise


def limpiar_url_redireccion(link):
    if "bing.com/news/apiclick" in link:
        parsed = urllib.parse.urlparse(link)
        params = urllib.parse.parse_qs(parsed.query)
        if "url" in params and params["url"]:
            return params["url"][0]
    return link


def extraer_texto_pagina(url, fallback_texto=""):
    try:
        r = requests.get(url, headers=HEADERS_WEB, timeout=15, allow_redirects=True)
        if r.status_code != 200:
            return fallback_texto, url
        url_final = r.url or url
        soup = BeautifulSoup(r.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()
        texto = " ".join(soup.get_text(" ", strip=True).split())
        return (texto[:7000] if len(texto) > 150 else fallback_texto), url_final
    except Exception:
        return fallback_texto, url


def recolectar_candidatos():
    candidatos = []
    vistos = set()
    descartadas_url = 0

    for idx, (rss_url, pista) in enumerate(RSS_FUENTES, start=1):
        añadidos_fuente = 0
        try:
            r = requests.get(rss_url, headers=HEADERS_WEB, timeout=15)
            feed = feedparser.parse(r.content)
            for entry in feed.entries[:15]:
                raw_link = entry.get("link", "")
                link = limpiar_url_redireccion(raw_link)
                if not link or link in vistos:
                    continue
                vistos.add(link)
                if es_url_descartable(link):
                    descartadas_url += 1
                    continue
                titulo = entry.get("title", "")
                resumen = BeautifulSoup(entry.get("summary", ""), "html.parser").get_text(" ", strip=True)
                candidatos.append({
                    "url": link,
                    "pista_modalidad": pista,
                    "fallback": f"{titulo}\n{resumen}"
                })
                añadidos_fuente += 1
            print(f"RSS #{idx} ({pista}): +{añadidos_fuente} enlaces")
        except Exception as e:
            print(f"Aviso leyendo RSS #{idx}: {e}")

    for list_url, pista, filtros_href in PAGINAS_LISTADO:
        añadidos_web = 0
        try:
            r = requests.get(list_url, headers=HEADERS_WEB, timeout=15)
            if r.status_code != 200:
                print(f"Listado {list_url}: HTTP {r.status_code}")
                continue
            soup = BeautifulSoup(r.text, "html.parser")
            base = f"{urllib.parse.urlparse(list_url).scheme}://{urllib.parse.urlparse(list_url).netloc}"
            for a in soup.find_all("a", href=True):
                href = urllib.parse.urljoin(base, a["href"]).split("#")[0]
                if href == list_url or href.rstrip("/") == list_url.rstrip("/"):
                    continue
                if not any(f in href for f in filtros_href):
                    continue
                if href in vistos:
                    continue
                vistos.add(href)
                if es_url_descartable(href):
                    descartadas_url += 1
                    continue
                candidatos.append({
                    "url": href,
                    "pista_modalidad": pista,
                    "fallback": a.get_text(" ", strip=True)
                })
                añadidos_web += 1
                if añadidos_web >= 20:
                    break
            print(f"Listado {list_url}: +{añadidos_web} enlaces")
        except Exception as e:
            print(f"Aviso leyendo listado {list_url}: {e}")

    print(f"URLs descartadas por filtro previo: {descartadas_url}")
    return candidatos


def analizar_con_gemini(texto, url, pista_modalidad):
    hoy = datetime.date.today().isoformat()
    prompt = f"""Eres un extractor experto de certámenes y concursos de pintura.
Fecha actual: {hoy}.
URL de origen: {url}
Pista de categoría: {pista_modalidad}

Analiza el siguiente texto y responde EXCLUSIVAMENTE con un objeto JSON válido con estas claves exactas:
{{
  "es_convocatoria_abierta": boolean,
  "titulo": string,
  "modalidad": "pintura_rapida" o "pintura_seca",
  "pais": string (ej. "España", "Portugal", "Reino Unido", "Francia", "Internacional"),
  "fecha_concurso": "YYYY-MM-DD" o null,
  "fecha_limite_inscripcion": "YYYY-MM-DD" o null,
  "localidad": string o null,
  "provincia": string o null,
  "comunidad": string o null,
  "horario_sellado": string o null,
  "horario_entrega": string o null,
  "primer_premio": string o null (ej. "1500"),
  "premios_detalles": string o null,
  "medidas_soporte": string o null,
  "tecnica": string o null,
  "bases": string o null (URL directa de las bases si aparece, si no usa "{url}")
}}

Reglas estrictas:
1. Pon "es_convocatoria_abierta": true SOLO si se trata de una convocatoria de concurso, certamen, bienal o premio de pintura vigente o futuro (cuya fecha o plazo sea igual o posterior a {hoy}).
2. Pon false si es una noticia sobre ganadores pasados ("ganó el certamen", "fallo del jurado"), una exposición sin concurso, un curso/taller, o un concurso de otra disciplina sin pintura (literatura, fotografía, escultura pura).
3. "pintura_rapida" = pintura al aire libre en una jornada (con sellado de lienzos/soportes). "pintura_seca" = pintura de estudio, certámenes nacionales o internacionales, premios de pintura o bienales.
4. En España escribe la provincia limpia (ej: "A Coruña", "Lugo", "Ourense", "Pontevedra", "Asturias", "Zamora", "León", "Madrid").

Texto:
{texto}
"""
    modelos = ["gemini-3.8-flash", "gemini-3.5-flash-lite"]
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "temperature": 0.1
        }
    }
    headers_ai = {
        "Content-Type": "application/json",
        "x-goog-api-key": GEMINI_API_KEY,
    }

    for modelo in modelos:
        endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent"
        for intento in range(2):
            try:
                r = requests.post(endpoint, headers=headers_ai, json=payload, timeout=90)
            except requests.exceptions.RequestException as e:
                print(f"Error de red/timeout con {modelo}: {e}")
                break
            if r.status_code == 200:
                data = r.json()
                raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
                return json.loads(raw_text)
            if r.status_code == 429:
                print("Límite de peticiones alcanzado, esperando 20s...")
                time.sleep(20)
                continue
            if r.status_code == 503 and intento == 0:
                print(f"Modelo {modelo} saturado (503), reintentando en 5s...")
                time.sleep(5)
                continue
            print(f"Modelo {modelo} devolvió {r.status_code}: {r.text[:200]}")
            break
    return None


def es_destacado(item):
    if item.get("modalidad") != "pintura_rapida":
        return False
    campos = " ".join([
        normalizar(item.get("provincia")),
        normalizar(item.get("comunidad")),
        normalizar(item.get("localidad")),
        normalizar(item.get("titulo")),
    ])
    return any(z in campos for z in ZONAS_DESTACADAS)


def guardar_en_supabase(registro):
    url = f"{SUPABASE_URL}/rest/v1/concursos"
    headers = supabase_headers()
    headers["Prefer"] = "resolution=ignore-duplicates,return=minimal"
    r = requests.post(url, headers=headers, json=registro, timeout=20)
    if r.status_code not in (200, 201, 204):
        print(f"Error guardando {registro.get('titulo')}: {r.status_code} {r.text}")
        return False
    return True


def main():
    hoy = datetime.date.today().isoformat()
    existentes = obtener_urls_existentes()
    print(f"Concursos previos detectados por URL: {len(existentes)}")

    candidatos = recolectar_candidatos()
    nuevos = [c for c in candidatos if c["url"] not in existentes]
    print(f"Candidatos nuevos encontrados: {len(nuevos)}")

    procesados = 0
    guardados = 0

    for cand in nuevos:
        if procesados >= MAX_NUEVOS_POR_EJECUCION:
            break

        texto, url_final = extraer_texto_pagina(cand["url"], cand["fallback"])
        if url_final in existentes or es_url_descartable(url_final):
            continue
        if len(texto.strip()) < 80:
            continue

        procesados += 1
        print(f"[{procesados}] Analizando: {url_final}")
        res = analizar_con_gemini(texto, url_final, cand["pista_modalidad"])

        time.sleep(8)

        if not res or not res.get("es_convocatoria_abierta"):
            print("  -> Descartado (no es convocatoria abierta de pintura)")
            continue

        fecha_evento = res.get("fecha_concurso") or res.get("fecha_limite_inscripcion")
        if not fecha_evento or fecha_evento < hoy:
            print("  -> Descartado (sin fecha o fecha pasada)")
            continue

        registro = {
            "titulo": res.get("titulo") or "Certamen de Pintura",
            "modalidad": res.get("modalidad") or "pintura_seca",
            "pais": res.get("pais") or "España",
            "fecha_concurso": fecha_evento,
            "fecha_limite_inscripcion": res.get("fecha_limite_inscripcion"),
            "localidad": res.get("localidad") or "",
            "provincia": res.get("provincia") or res.get("pais") or "",
            "comunidad": res.get("comunidad"),
            "horario_sellado": res.get("horario_sellado"),
            "horario_entrega": res.get("horario_entrega"),
            "primer_premio": res.get("primer_premio"),
            "premios_detalles": res.get("premios_detalles"),
            "medidas_soporte": res.get("medidas_soporte"),
            "tecnica": res.get("tecnica"),
            "bases": res.get("bases") or url_final,
            "estado": "activo",
            "destacado": es_destacado(res),
            "fuente_url": url_final,
        }

        if guardar_en_supabase(registro):
            guardados += 1
            existentes.add(url_final)
            marca = "⭐ DESTACADO" if registro["destacado"] else "✅"
            print(f"  {marca} Guardado: {registro['titulo']} ({registro['modalidad']} · {registro['provincia']})")

    print(f"Proceso terminado. Nuevos guardados hoy: {guardados}")


if __name__ == "__main__":
    main()
