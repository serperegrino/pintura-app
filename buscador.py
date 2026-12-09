import datetime
import json
import os
import re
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

MODELOS_GEMINI = [
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
]

ZONAS_DESTACADAS = {
    "galicia", "a coruna", "la coruna", "coruna", "lugo",
    "ourense", "orense", "pontevedra", "asturias", "oviedo",
    "gijon", "zamora", "leon"
}

# Solo noticias de los últimos 30 días (when:30d)
RSS_RECIENTES = [
    ("https://news.google.com/rss/search?q=%22pintura+r%C3%A1pida%22+(Galicia+OR+Asturias+OR+Zamora+OR+Le%C3%B3n)+when:30d&hl=es&gl=ES&ceid=ES:es", "pintura_rapida"),
    ("https://news.google.com/rss/search?q=(%22pintura+r%C3%A1pida%22+OR+%22pintura+al+aire+libre%22)+concurso+when:30d&hl=es&gl=ES&ceid=ES:es", "pintura_rapida"),
    ("https://news.google.com/rss/search?q=(%22certamen+de+pintura%22+OR+%22premio+de+pintura%22)+convocatoria+when:30d&hl=es&gl=ES&ceid=ES:es", "pintura_seca"),
    ("https://news.google.com/rss/search?q=(%22painting+competition%22+OR+%22painting+prize%22)+(%22open+call%22+OR+%22call+for+entries%22)+when:30d&hl=en-US&gl=US&ceid=US:en", "pintura_seca"),
]

PALABRAS_DESCARTAR = (
    "ganador", "ganadora", "ganadores", "gano el", "ganó el",
    "premiados", "fallo del jurado", "entrega de premios",
    "clausura", "exposicion de las obras", "exposición de"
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
    urls = set()
    firmas = set()
    for row in r.json():
        if row.get("fuente_url"):
            urls.add(row["fuente_url"])
        t = normalizar(row.get("titulo"))
        f = row.get("fecha_concurso") or ""
        if t:
            firmas.add(f"{t}|{f}")
    return urls, firmas


def limpiar_json_texto(raw):
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
    return json.loads(raw)


def llamar_gemini(payload, usar_google_search=False):
    headers_ai = {
        "Content-Type": "application/json",
        "x-goog-api-key": GEMINI_API_KEY,
    }
    modelos = ["gemini-3.8-flash", "gemini-3.6-flash"] if usar_google_search else MODELOS_GEMINI

    for modelo in modelos:
        endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent"
        for intento in range(2):
            try:
                r = requests.post(endpoint, headers=headers_ai, json=payload, timeout=45)
                if r.status_code == 200:
                    data = r.json()
                    cand = data["candidates"][0]
                    partes = cand.get("content", {}).get("parts", [])
                    texto = "\n".join(p.get("text", "") for p in partes if "text" in p)
                    chunks = cand.get("groundingMetadata", {}).get("groundingChunks", [])
                    fuentes = []
                    for ch in chunks:
                        w = ch.get("web") or {}
                        if w.get("uri"):
                            fuentes.append(f"{w.get('title', 'Fuente')}: {w['uri']}")
                    return texto, fuentes
                if r.status_code in (429, 503):
                    print(f"Modelo {modelo} ocupado ({r.status_code}), esperando 12s...")
                    time.sleep(12)
                    continue
                print(f"Modelo {modelo} devolvió {r.status_code}: {r.text[:180]}")
                break
            except Exception as e:
                print(f"Error llamando a {modelo}: {e}")
                break
    return None, []


def resolver_url_real(url):
    if not url:
        return None
    if "vertexaisearch.cloud.google.com" in url or "news.google.com" in url:
        try:
            r = requests.get(url, headers=HEADERS_WEB, timeout=10, allow_redirects=True, stream=True)
            final = r.url
            r.close()
            if final and "google.com" not in final and "vertexaisearch" not in final:
                return final
        except Exception:
            pass
    return url


def buscar_con_google_grounding(consulta_titulo, instruccion_busqueda):
    hoy = datetime.date.today().isoformat()
    print(f"\n🔎 Búsqueda Google en vivo: {consulta_titulo}...")

    prompt_search = f"""Hoy es {hoy}.
Usa Google Search para encontrar convocatorias REALES y VIGENTES (con inscripción abierta hoy o celebración próxima a partir de {hoy}) sobre:
{instruccion_busqueda}

Para cada concurso encontrado, indica:
- Título exacto del certamen
- Modalidad (pintura rápida al aire libre o pintura seca/estudio)
- País, provincia y localidad
- Fecha del concurso y/o fecha límite de inscripción exacta (YYYY-MM-DD)
- Primer premio y detalles de premios
- Horario de sellado / entrega (si es pintura rápida) y medidas/técnica
- Enlace oficial o de la web donde salen las bases (URL real, NO inventes URLs)

Si no encuentras convocatorias vigentes confirmadas, dilo claramente y NO inventes ninguna."""

    texto_crudo, fuentes = llamar_gemini({
        "contents": [{"parts": [{"text": prompt_search}]}],
        "tools": [{"google_search": {}}],
        "generationConfig": {"temperature": 0.1}
    }, usar_google_search=True)

    if not texto_crudo:
        return []

    time.sleep(8)

    prompt_json = f"""Hoy es {hoy}. Convierte SOLO los concursos reales y vigentes encontrados en el siguiente texto en un array JSON.
No inventes ningún dato ni ninguna fecha. Si un campo no aparece, pon null.

Fuentes reales detectadas por Google Search:
{chr(10).join(fuentes[:15])}

Texto con los resultados:
{texto_crudo}

Devuelve EXCLUSIVAMENTE un array JSON válido de objetos con estas claves exactas:
[
  {{
    "titulo": string,
    "modalidad": "pintura_rapida" o "pintura_seca",
    "pais": string,
    "fecha_concurso": "YYYY-MM-DD" o null,
    "fecha_limite_inscripcion": "YYYY-MM-DD" o null,
    "localidad": string o null,
    "provincia": string o null,
    "comunidad": string o null,
    "horario_sellado": string o null,
    "horario_entrega": string o null,
    "primer_premio": string o null,
    "premios_detalles": string o null,
    "medidas_soporte": string o null,
    "tecnica": string o null,
    "bases": string o null
  }}
]"""

    json_txt, _ = llamar_gemini({
        "contents": [{"parts": [{"text": prompt_json}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "temperature": 0.0
        }
    }, usar_google_search=False)

    if not json_txt:
        return []

    try:
        items = limpiar_json_texto(json_txt)
        return items if isinstance(items, list) else []
    except Exception as e:
        print(f"Error parseando JSON de búsqueda: {e}")
        return []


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


def guardar_si_nuevo(item, urls_existentes, firmas_existentes, origen_fallback=""):
    hoy = datetime.date.today().isoformat()
    titulo = (item.get("titulo") or "").strip()
    if not titulo:
        return False

    fecha_evento = item.get("fecha_concurso") or item.get("fecha_limite_inscripcion")
    if not fecha_evento or not re.match(r"^\d{4}-\d{2}-\d{2}$", fecha_evento):
        return False
    if fecha_evento < hoy:
        return False

    bases_url = resolver_url_real(item.get("bases") or origen_fallback)
    fuente_clave = bases_url or f"auto://{normalizar(titulo)[:80]}/{fecha_evento}"
    firma = f"{normalizar(titulo)}|{fecha_evento}"

    if fuente_clave in urls_existentes or firma in firmas_existentes:
        return False

    registro = {
        "titulo": titulo,
        "modalidad": item.get("modalidad") if item.get("modalidad") in ("pintura_rapida", "pintura_seca") else "pintura_seca",
        "pais": item.get("pais") or "España",
        "fecha_concurso": fecha_evento,
        "fecha_limite_inscripcion": item.get("fecha_limite_inscripcion"),
        "localidad": item.get("localidad") or "",
        "provincia": item.get("provincia") or item.get("pais") or "",
        "comunidad": item.get("comunidad"),
        "horario_sellado": item.get("horario_sellado"),
        "horario_entrega": item.get("horario_entrega"),
        "primer_premio": str(item["primer_premio"]) if item.get("primer_premio") is not None else None,
        "premios_detalles": item.get("premios_detalles"),
        "medidas_soporte": item.get("medidas_soporte"),
        "tecnica": item.get("tecnica"),
        "bases": bases_url,
        "estado": "activo",
        "destacado": es_destacado(item),
        "fuente_url": fuente_clave,
    }

    url = f"{SUPABASE_URL}/rest/v1/concursos"
    headers = supabase_headers()
    headers["Prefer"] = "resolution=ignore-duplicates,return=minimal"
    r = requests.post(url, headers=headers, json=registro, timeout=20)
    if r.status_code not in (200, 201, 204):
        print(f"Error guardando '{titulo}': {r.status_code} {r.text}")
        return False

    urls_existentes.add(fuente_clave)
    firmas_existentes.add(firma)
    marca = "⭐ DESTACADO" if registro["destacado"] else "✅"
    print(f"  {marca} Guardado: {titulo} ({registro['modalidad']} · {registro['pais']} · {fecha_evento})")
    return True


def revisar_rss_recientes(urls_existentes, firmas_existentes):
    hoy_dt = datetime.datetime.utcnow()
    hace_30_dias = hoy_dt - datetime.timedelta(days=30)
    candidatos = []

    for rss_url, pista in RSS_RECIENTES:
        try:
            r = requests.get(rss_url, headers=HEADERS_WEB, timeout=15)
            feed = feedparser.parse(r.content)
            for entry in feed.entries[:10]:
                pub = entry.get("published_parsed")
                if pub:
                    pub_dt = datetime.datetime(*pub[:6])
                    if pub_dt < hace_30_dias:
                        continue
                titulo_rss = entry.get("title", "")
                if any(p in normalizar(titulo_rss) for p in PALABRAS_DESCARTAR):
                    continue
                link = entry.get("link", "")
                if not link:
                    continue
                resumen = BeautifulSoup(entry.get("summary", ""), "html.parser").get_text(" ", strip=True)
                candidatos.append((link, pista, f"{titulo_rss}\n{resumen}"))
        except Exception as e:
            print(f"Aviso RSS: {e}")

    print(f"\n📰 Noticias recientes (<30 días) filtradas en RSS: {len(candidatos)}")
    guardados = 0
    hoy = datetime.date.today().isoformat()

    for link, pista, fallback in candidatos[:10]:
        url_real = resolver_url_real(link)
        if url_real in urls_existentes:
            continue

        texto = fallback
        try:
            r = requests.get(url_real, headers=HEADERS_WEB, timeout=12)
            if r.status_code == 200:
                soup = BeautifulSoup(r.text, "html.parser")
                for tag in soup(["script", "style", "nav", "footer", "header"]):
                    tag.decompose()
                t = " ".join(soup.get_text(" ", strip=True).split())
                if len(t) > 200:
                    texto = t[:6500]
        except Exception:
            pass

        prompt = f"""Hoy es {hoy}. URL: {url_real}. Categoría sugerida: {pista}.
Si el texto es una convocatoria ABIERTA o PRÓXIMA (fecha >= {hoy}) de un concurso de pintura, responde en JSON con:
{{"es_convocatoria_abierta": true, "titulo": string, "modalidad": "pintura_rapida" o "pintura_seca", "pais": string, "fecha_concurso": "YYYY-MM-DD" o null, "fecha_limite_inscripcion": "YYYY-MM-DD" o null, "localidad": string o null, "provincia": string o null, "comunidad": string o null, "horario_sellado": string o null, "horario_entrega": string o null, "primer_premio": string o null, "premios_detalles": string o null, "medidas_soporte": string o null, "tecnica": string o null, "bases": "{url_real}"}}
Si es una noticia pasada, ganadores o no es pintura, responde: {{"es_convocatoria_abierta": false}}

Texto:
{texto}"""

        txt, _ = llamar_gemini({
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1}
        }, usar_google_search=False)
        time.sleep(10)

        if not txt:
            continue
        try:
            item = limpiar_json_texto(txt)
            if item.get("es_convocatoria_abierta") and guardar_si_nuevo(item, urls_existentes, firmas_existentes, url_real):
                guardados += 1
        except Exception:
            pass

    return guardados


def main():
    urls_existentes, firmas_existentes = obtener_existentes()
    print(f"Concursos ya en Supabase: {len(firmas_existentes)}")

    total_guardados = 0

    busquedas = [
        (
            "Pintura Rápida España (prioridad Galicia, Asturias, Zamora y León)",
            "Concursos y certámenes de pintura rápida al aire libre en España con celebración próxima en diciembre de 2026 o año 2027 (en especial en Galicia: A Coruña, Lugo, Ourense, Pontevedra; Asturias; Zamora; León; y el resto de España, incluyendo portales como elCaballete o ayuntamientos)."
        ),
        (
            "Pintura Seca España (certámenes y premios vigentes)",
            "Certámenes, premios y concursos nacionales de pintura (pintura seca / de estudio) en España con inscripción abierta actualmente (consulta portales como ArteInformado premios de pintura vigentes en España, MundoArti pintura abiertos, AEPE y convocatorias oficiales diciembre 2026 - 2027)."
        ),
        (
            "Pintura Seca Internacional (resto del mundo)",
            "International painting competitions, painting prizes and art open calls worldwide (Europe, USA, Latin America, Asia) with open call for entries and deadlines in late December 2026 or 2027."
        ),
    ]

    for nombre, instruccion in busquedas:
        items = buscar_con_google_grounding(nombre, instruccion)
        print(f"  Resultados extraídos en '{nombre}': {len(items)}")
        for item in items:
            if guardar_si_nuevo(item, urls_existentes, firmas_existentes):
                total_guardados += 1
        time.sleep(10)

    total_guardados += revisar_rss_recientes(urls_existentes, firmas_existentes)

    print(f"\n🏁 Proceso terminado. Nuevos guardados hoy: {total_guardados}")


if __name__ == "__main__":
    main()
