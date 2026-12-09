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
ONESIGNAL_APP_ID = os.environ.get("ONESIGNAL_APP_ID", "").strip()
ONESIGNAL_API_KEY = os.environ.get("ONESIGNAL_API_KEY", "").strip()

HEADERS_WEB = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
}

LUGAR_A_PROV_COM = {
    # Galicia
    "a coruna": ("A Coruña", "Galicia"), "la coruna": ("A Coruña", "Galicia"), "coruna": ("A Coruña", "Galicia"),
    "santiago de compostela": ("A Coruña", "Galicia"), "ferrol": ("A Coruña", "Galicia"),
    "carballo": ("A Coruña", "Galicia"), "betanzos": ("A Coruña", "Galicia"), "noia": ("A Coruña", "Galicia"),
    "ortigueira": ("A Coruña", "Galicia"), "cambre": ("A Coruña", "Galicia"),
    "lugo": ("Lugo", "Galicia"), "viveiro": ("Lugo", "Galicia"), "ribadeo": ("Lugo", "Galicia"),
    "monforte de lemos": ("Lugo", "Galicia"), "sarria": ("Lugo", "Galicia"), "vilalba": ("Lugo", "Galicia"),
    "begonte": ("Lugo", "Galicia"), "foz": ("Lugo", "Galicia"), "mondonedo": ("Lugo", "Galicia"),
    "ourense": ("Ourense", "Galicia"), "orense": ("Ourense", "Galicia"), "verin": ("Ourense", "Galicia"),
    "allariz": ("Ourense", "Galicia"), "ribadavia": ("Ourense", "Galicia"), "o carballino": ("Ourense", "Galicia"),
    "pontevedra": ("Pontevedra", "Galicia"), "vigo": ("Pontevedra", "Galicia"), "vilagarcia": ("Pontevedra", "Galicia"),
    "tui": ("Pontevedra", "Galicia"), "tuy": ("Pontevedra", "Galicia"), "baiona": ("Pontevedra", "Galicia"),
    "sanxenxo": ("Pontevedra", "Galicia"), "marin": ("Pontevedra", "Galicia"), "cangas": ("Pontevedra", "Galicia"),
    "cambados": ("Pontevedra", "Galicia"),
    # Asturias
    "asturias": ("Asturias", "Principado de Asturias"), "oviedo": ("Asturias", "Principado de Asturias"),
    "gijon": ("Asturias", "Principado de Asturias"), "aviles": ("Asturias", "Principado de Asturias"),
    "llanes": ("Asturias", "Principado de Asturias"), "ribadesella": ("Asturias", "Principado de Asturias"),
    "luarca": ("Asturias", "Principado de Asturias"), "villaviciosa": ("Asturias", "Principado de Asturias"),
    "cangas de onis": ("Asturias", "Principado de Asturias"), "cangas del narcea": ("Asturias", "Principado de Asturias"),
    "mieres": ("Asturias", "Principado de Asturias"), "langreo": ("Asturias", "Principado de Asturias"),
    "bueno": ("Asturias", "Principado de Asturias"),
    # Zamora y León
    "zamora": ("Zamora", "Castilla y León"), "benavente": ("Zamora", "Castilla y León"),
    "toro": ("Zamora", "Castilla y León"), "puebla de sanabria": ("Zamora", "Castilla y León"),
    "leon": ("León", "Castilla y León"), "ponferrada": ("León", "Castilla y León"),
    "astorga": ("León", "Castilla y León"), "la baneza": ("León", "Castilla y León"),
    "cacabelos": ("León", "Castilla y León"), "villafranca del bierzo": ("León", "Castilla y León"),
    # Resto de España
    "alava": ("Álava", "País Vasco"), "araba": ("Álava", "País Vasco"), "vitoria": ("Álava", "País Vasco"),
    "albacete": ("Albacete", "Castilla-La Mancha"), "almansa": ("Albacete", "Castilla-La Mancha"),
    "alicante": ("Alicante", "Comunidad Valenciana"), "onil": ("Alicante", "Comunidad Valenciana"),
    "elche": ("Alicante", "Comunidad Valenciana"),
    "almeria": ("Almería", "Andalucía"), "avila": ("Ávila", "Castilla y León"),
    "badajoz": ("Badajoz", "Extremadura"), "fregenal de la sierra": ("Badajoz", "Extremadura"),
    "fuente de cantos": ("Badajoz", "Extremadura"),
    "islas baleares": ("Islas Baleares", "Islas Baleares"), "mallorca": ("Islas Baleares", "Islas Baleares"),
    "palma": ("Islas Baleares", "Islas Baleares"),
    "barcelona": ("Barcelona", "Cataluña"), "granollers": ("Barcelona", "Cataluña"),
    "calldetenes": ("Barcelona", "Cataluña"), "sitges": ("Barcelona", "Cataluña"),
    "burgos": ("Burgos", "Castilla y León"), "medina de pomar": ("Burgos", "Castilla y León"),
    "caceres": ("Cáceres", "Extremadura"), "cadiz": ("Cádiz", "Andalucía"),
    "cantabria": ("Cantabria", "Cantabria"), "santander": ("Cantabria", "Cantabria"), "santona": ("Cantabria", "Cantabria"),
    "castellon": ("Castellón", "Comunidad Valenciana"), "alcora": ("Castellón", "Comunidad Valenciana"),
    "ciudad real": ("Ciudad Real", "Castilla-La Mancha"), "tomelloso": ("Ciudad Real", "Castilla-La Mancha"),
    "cordoba": ("Córdoba", "Andalucía"), "montoro": ("Córdoba", "Andalucía"),
    "cuenca": ("Cuenca", "Castilla-La Mancha"),
    "girona": ("Girona", "Cataluña"), "gerona": ("Girona", "Cataluña"),
    "vila d'amer": ("Girona", "Cataluña"), "cellera de ter": ("Girona", "Cataluña"),
    "la bisbal": ("Girona", "Cataluña"), "ripoll": ("Girona", "Cataluña"),
    "granada": ("Granada", "Andalucía"), "guadalajara": ("Guadalajara", "Castilla-La Mancha"),
    "guipuzcoa": ("Guipúzcoa", "País Vasco"), "gipuzkoa": ("Guipúzcoa", "País Vasco"), "donostia": ("Guipúzcoa", "País Vasco"),
    "huelva": ("Huelva", "Andalucía"), "huesca": ("Huesca", "Aragón"),
    "jaen": ("Jaén", "Andalucía"), "quesada": ("Jaén", "Andalucía"),
    "la rioja": ("La Rioja", "La Rioja"), "logrono": ("La Rioja", "La Rioja"), "villamediana": ("La Rioja", "La Rioja"),
    "las palmas": ("Las Palmas", "Canarias"), "lleida": ("Lleida", "Cataluña"), "lerida": ("Lleida", "Cataluña"),
    "madrid": ("Madrid", "Comunidad de Madrid"), "chinchon": ("Madrid", "Comunidad de Madrid"),
    "alcala de henares": ("Madrid", "Comunidad de Madrid"), "la cabrera": ("Madrid", "Comunidad de Madrid"),
    "malaga": ("Málaga", "Andalucía"), "antequera": ("Málaga", "Andalucía"), "dcoop": ("Málaga", "Andalucía"),
    "murcia": ("Murcia", "Región de Murcia"), "navarra": ("Navarra", "Navarra"), "pamplona": ("Navarra", "Navarra"),
    "palencia": ("Palencia", "Castilla y León"), "carrion de los condes": ("Palencia", "Castilla y León"),
    "salamanca": ("Salamanca", "Castilla y León"), "sancti-spiritus": ("Salamanca", "Castilla y León"),
    "santa cruz de tenerife": ("Santa Cruz de Tenerife", "Canarias"), "tenerife": ("Santa Cruz de Tenerife", "Canarias"),
    "segovia": ("Segovia", "Castilla y León"),
    "sevilla": ("Sevilla", "Andalucía"), "carmona": ("Sevilla", "Andalucía"), "montellano": ("Sevilla", "Andalucía"),
    "soria": ("Soria", "Castilla y León"), "tarragona": ("Tarragona", "Cataluña"), "teruel": ("Teruel", "Aragón"),
    "toledo": ("Toledo", "Castilla-La Mancha"), "santa cruz de la zarza": ("Toledo", "Castilla-La Mancha"),
    "valencia": ("Valencia", "Comunidad Valenciana"), "foios": ("Valencia", "Comunidad Valenciana"),
    "valladolid": ("Valladolid", "Castilla y León"),
    "vizcaya": ("Vizcaya", "País Vasco"), "bizkaia": ("Vizcaya", "País Vasco"), "bilbao": ("Vizcaya", "País Vasco"),
    "zaragoza": ("Zaragoza", "Aragón"),
}

ZONAS_DESTACADAS = {"A Coruña", "Lugo", "Ourense", "Pontevedra", "Asturias", "Zamora", "León"}

PAISES_EXTERNOS = {
    "london": "Reino Unido", "united kingdom": "Reino Unido", "reino unido": "Reino Unido", "england": "Reino Unido",
    "berlin": "Alemania", "alemania": "Alemania", "germany": "Alemania", "munich": "Alemania",
    "paris": "Francia", "francia": "Francia", "france": "Francia",
    "italia": "Italia", "italy": "Italia", "milan": "Italia", "roma": "Italia",
    "portugal": "Portugal", "lisboa": "Portugal", "porto": "Portugal",
    "new york": "Estados Unidos", "united states": "Estados Unidos", "usa": "Estados Unidos",
    "mexico": "México", "ciudad de mexico": "México",
    "argentina": "Argentina", "buenos aires": "Argentina",
    "colombia": "Colombia", "bogota": "Colombia",
    "tokyo": "Japón", "kyoto": "Japón", "osaka": "Japón", "japan": "Japón",
    "sydney": "Australia", "australia": "Australia",
    "amsterdam": "Países Bajos", "netherlands": "Países Bajos",
    "switzerland": "Suiza", "suiza": "Suiza", "grenchen": "Suiza",
}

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
    "fotografia solamente", "poesia", "microrrelato", "novela", "cortometraje",
    "ceramica", "curatorial", "beca archivo", "fotograficos", "residencia artistica"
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
    url = f"{SUPABASE_URL}/rest/v1/concursos?select=id,titulo,fecha_concurso,fuente_url,pais,provincia"
    r = requests.get(url, headers=supabase_headers(), timeout=20)
    print(f"Supabase GET status={r.status_code}")
    r.raise_for_status()
    por_url = {}
    firmas = set()
    for row in r.json():
        if row.get("fuente_url"):
            por_url[row["fuente_url"]] = row
        t = normalizar(row.get("titulo"))
        f = row.get("fecha_concurso") or ""
        if t:
            firmas.add(f"{t}|{f}")
    return por_url, firmas


def construir_fecha_valida(y, m, d):
    try:
        if y < 100:
            y += 2000
        return datetime.date(y, m, d)
    except ValueError:
        return None


def extraer_fecha_futura(texto, americano=False, preferir_primera=False):
    hoy = datetime.date.today()
    fechas = []
    t_norm = normalizar(texto)

    for m in re.finditer(r"\b(\d{1,2})\s*(?:de\s+)?([a-z]{3,10})\s*(?:de\s+|del\s+)?(\d{2,4})\b", t_norm):
        d, mes_str, y = int(m.group(1)), m.group(2), int(m.group(3))
        if mes_str in MESES_ES_EN:
            f = construir_fecha_valida(y, MESES_ES_EN[mes_str], d)
            if f:
                fechas.append(f)

    for m in re.finditer(r"\b([a-z]{3,10})\s+(\d{1,2}),?\s+(\d{4})\b", t_norm):
        mes_str, d, y = m.group(1), int(m.group(2)), int(m.group(3))
        if mes_str in MESES_ES_EN:
            f = construir_fecha_valida(y, MESES_ES_EN[mes_str], d)
            if f:
                fechas.append(f)

    for m in re.finditer(r"\b(\d{1,2})[./-](\d{1,2})[./-](\d{4})\b", t_norm):
        a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if americano or b > 12:
            f = construir_fecha_valida(y, a, b)
        else:
            f = construir_fecha_valida(y, b, a)
        if f:
            fechas.append(f)

    for m in re.finditer(r"\b(202[6-8])-(\d{2})-(\d{2})\b", t_norm):
        f = construir_fecha_valida(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if f:
            fechas.append(f)

    futuras = sorted({f for f in fechas if hoy <= f <= hoy + datetime.timedelta(days=540)})
    if not futuras:
        return None
    return futuras[0].isoformat() if preferir_primera else futuras[-1].isoformat()


def detectar_ubicacion(texto, forzar_internacional=False):
    t = normalizar(texto)
    for clave, (prov, com) in LUGAR_A_PROV_COM.items():
        if re.search(rf"\b{re.escape(clave)}\b", t):
            return prov, com, "España"

    if not forzar_internacional and any(w in t for w in (
        "espana", "espanol", "espanola", "residentes en espana", "territorio nacional",
        "ayuntamiento", "diputacion", "concello", "ajuntament", "xunta de galicia", "comunidad autonoma"
    )):
        return "España", None, "España"

    for clave, pais in PAISES_EXTERNOS.items():
        if re.search(rf"\b{re.escape(clave)}\b", t):
            return pais, None, pais

    return "Internacional", None, "Internacional"


def extraer_premio(texto):
    m = re.search(r"(\d{1,3}(?:[.,]\d{3})+|\d{3,5})\s*(?:€|euros?)", texto, re.IGNORECASE)
    if m:
        return f"{m.group(1)} €"
    m2 = re.search(r"([£$]\s*\d{1,3}(?:,\d{3})+|[£$]\s*\d{3,5})", texto)
    if m2:
        return m2.group(1).replace(" ", "")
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


def limpiar_titulo_mundoarti(titulo_raw):
    t = re.sub(r"^\d{1,2}\s+[A-Z]{3}\s+\d{2}\s*\|\s*ABIERTO\.?\s*", "", titulo_raw, flags=re.IGNORECASE)
    t = re.sub(r"^[\d.,]+\s*euros?\s+", "", t, flags=re.IGNORECASE)
    t = re.sub(r"^Exposici[oó]n\s+(individual|colectiva)\s+", "", t, flags=re.IGNORECASE)
    t = re.sub(r"\s+\d{1,2}\.\d{2}\.\d{4}.*$", "", t)
    return t.strip()


def guardar_o_actualizar(item, por_url, firmas_existentes, nuevos_guardados):
    titulo = re.sub(r"\s+", " ", (item.get("titulo") or "")).strip()[:180]
    fecha = item.get("fecha_concurso")
    fuente_url = item.get("fuente_url")
    if not titulo or not fecha or not fuente_url:
        return False

    prov = item.get("provincia") or ""
    pais = item.get("pais") or "España"
    mod = item.get("modalidad") or "pintura_seca"
    destacado = (mod == "pintura_rapida") and (
        prov in ZONAS_DESTACADAS or any(normalizar(z) in normalizar(titulo) for z in ZONAS_DESTACADAS)
    )

    prev = por_url.get(fuente_url)
    if prev:
        if prev.get("pais") == "Internacional" and pais == "España":
            patch_url = f"{SUPABASE_URL}/rest/v1/concursos?id=eq.{prev['id']}"
            patch_data = {
                "titulo": titulo,
                "pais": pais,
                "provincia": prov or "España",
                "comunidad": item.get("comunidad"),
                "localidad": item.get("localidad") or prov,
                "destacado": destacado,
            }
            requests.patch(patch_url, headers=supabase_headers(), json=patch_data, timeout=15)
            print(f"  🔄 Corregida ubicación: {titulo} -> {pais} ({prov})")
        return False

    firma = f"{normalizar(titulo)}|{fecha}"
    if firma in firmas_existentes:
        return False

    registro = {
        "titulo": titulo,
        "modalidad": mod,
        "pais": pais,
        "fecha_concurso": fecha,
        "fecha_limite_inscripcion": item.get("fecha_limite_inscripcion") or fecha,
        "localidad": item.get("localidad") or prov,
        "provincia": prov or pais,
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

    por_url[fuente_url] = registro
    firmas_existentes.add(firma)
    nuevos_guardados.append(registro)
    marca = "⭐ DESTACADO" if destacado else "✅"
    print(f"  {marca} Guardado: {titulo} [{mod} | {pais} · {registro['provincia']} | {fecha}]")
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
                b_norm = normalizar(bloque)
                if any(p in b_norm for p in ("finalizado", "cerrado", "resultados", "3d gallery", "museo virtual")):
                    continue
                if any(p in b_norm for p in PALABRAS_DESCARTAR):
                    if "pintura" not in b_norm and "artes plasticas" not in b_norm and "artes visuales" not in b_norm:
                        continue
                fecha = extraer_fecha_futura(bloque)
                if not fecha:
                    continue
                vistos.add(href)

                texto_ficha = bloque
                try:
                    rf = requests.get(href, headers=HEADERS_WEB, timeout=10)
                    if rf.status_code == 200:
                        sf = BeautifulSoup(rf.text, "html.parser")
                        for t in sf(["script", "style", "footer"]):
                            t.decompose()
                        texto_ficha = " ".join(sf.get_text(" ", strip=True).split())[:5500]
                except Exception:
                    pass

                titulo = limpiar_titulo_mundoarti(a.get_text(" ", strip=True) or bloque[:100])
                prov, com, pais = detectar_ubicacion(f"{titulo} {bloque} {texto_ficha}")
                encontrados.append({
                    "titulo": titulo,
                    "modalidad": detectar_modalidad(f"{titulo} {texto_ficha}"),
                    "pais": pais,
                    "fecha_concurso": fecha,
                    "fecha_limite_inscripcion": fecha,
                    "provincia": prov,
                    "comunidad": com,
                    "primer_premio": extraer_premio(bloque) or extraer_premio(texto_ficha),
                    "fuente_url": href,
                    "bases": href,
                })
        except Exception as e:
            print(f"Aviso MundoArti: {e}")
    return encontrados


def scrapear_arteinformado():
    encontrados = []
    paginas = [
        ("https://www.arteinformado.com/agenda/f/premios/pintura", False),
        ("https://www.arteinformado.com/agenda/f/premios/vigentes", True),
    ]
    vistos = set()
    for url_lista, es_global in paginas:
        try:
            r = requests.get(url_lista, headers=HEADERS_WEB, timeout=15)
            print(f"ArteInformado ({url_lista}): HTTP {r.status_code}")
            if r.status_code != 200:
                continue
            soup = BeautifulSoup(r.text, "html.parser")
            for a in soup.find_all("a", href=True):
                href = urllib.parse.urljoin("https://www.arteinformado.com", a["href"])
                if "/agenda/f/" not in href or href in vistos:
                    continue
                cont = a.find_parent(["div", "article", "li"]) or a.parent
                txt = cont.get_text(" ", strip=True) if cont else a.get_text(" ", strip=True)
                t_norm = normalizar(txt)
                if "fallado" in t_norm or "cerrada" in t_norm:
                    continue
                if "inscripcion abierta" not in t_norm and "convocado" not in t_norm:
                    continue
                if any(p in t_norm for p in PALABRAS_DESCARTAR) and "pintura" not in t_norm:
                    continue
                if es_global and not any(k in t_norm for k in ("pintura", "painting", "artes", "visual", "open call", "prize", "paisaje", "abstracto")):
                    continue

                fecha = extraer_fecha_futura(txt)
                if not fecha:
                    continue
                vistos.add(href)
                titulo = a.get_text(" ", strip=True)
                if len(titulo) < 6:
                    continue
                prov, com, pais = detectar_ubicacion(txt, forzar_internacional=es_global)
                encontrados.append({
                    "titulo": titulo,
                    "modalidad": detectar_modalidad(txt),
                    "pais": pais,
                    "fecha_concurso": fecha,
                    "fecha_limite_inscripcion": fecha,
                    "provincia": prov,
                    "comunidad": com,
                    "primer_premio": extraer_premio(txt),
                    "fuente_url": href,
                    "bases": href,
                })
        except Exception as e:
            print(f"Aviso ArteInformado: {e}")
    return encontrados


def scrapear_artopportunities():
    encontrados = []
    try:
        r = requests.get("https://artopportunities.org/", headers=HEADERS_WEB, timeout=15)
        print(f"ArtOpportunities.org: HTTP {r.status_code}")
        if r.status_code != 200:
            return encontrados
        soup = BeautifulSoup(r.text, "html.parser")
        vistos = set()
        for a in soup.find_all("a", href=True):
            href = urllib.parse.urljoin("https://artopportunities.org", a["href"])
            if href in vistos or "artopportunities.org" not in href:
                continue
            if any(x in href for x in ("login", "register", "about", "faq", "terms", "privacy", "contact", "sitemap", "#")):
                continue
            cont = a.find_parent(["div", "article", "li"]) or a.parent
            txt = cont.get_text(" ", strip=True) if cont else ""
            t_norm = normalizar(txt)
            if "deadline" not in t_norm:
                continue
            if "photography open call" in t_norm and "painting" not in t_norm:
                continue
            if "residency" in t_norm and "painting" not in t_norm:
                continue
            fecha = extraer_fecha_futura(txt, americano=True)
            if not fecha:
                continue
            titulo = a.get_text(" ", strip=True)
            if len(titulo) < 6:
                continue
            vistos.add(href)
            prov, com, pais = detectar_ubicacion(txt, forzar_internacional=True)
            encontrados.append({
                "titulo": titulo,
                "modalidad": "pintura_seca",
                "pais": pais,
                "fecha_concurso": fecha,
                "fecha_limite_inscripcion": fecha,
                "provincia": prov,
                "comunidad": com,
                "primer_premio": extraer_premio(txt),
                "fuente_url": href,
                "bases": href,
            })
    except Exception as e:
        print(f"Aviso ArtOpportunities: {e}")
    return encontrados


def scrapear_pinturarapida_net():
    encontrados = []
    vistos = set()
    urls_articulos = []

    # 1) Feed RSS de PinturaRapida.net
    try:
        r = requests.get("https://pinturarapida.net/feed/", headers=HEADERS_WEB, timeout=15)
        print(f"PinturaRapida.net RSS: HTTP {r.status_code}")
        if r.status_code == 200:
            feed = feedparser.parse(r.content)
            for entry in feed.entries[:25]:
                titulo = entry.get("title", "")
                link = entry.get("link", "")
                if not link or link in vistos or any(p in normalizar(titulo) for p in PALABRAS_DESCARTAR):
                    continue
                vistos.add(link)
                resumen = BeautifulSoup(entry.get("summary", ""), "html.parser").get_text(" ", strip=True)
                urls_articulos.append((titulo, link, resumen))
    except Exception as e:
        print(f"Aviso PinturaRapida.net RSS: {e}")

    # 2) Portada y sección "Próximos Concursos" de PinturaRapida.net
    try:
        r = requests.get("https://pinturarapida.net/", headers=HEADERS_WEB, timeout=15)
        print(f"PinturaRapida.net Web: HTTP {r.status_code}")
        if r.status_code == 200:
            soup = BeautifulSoup(r.text, "html.parser")
            paginas_extra = []
            for a in soup.find_all("a", href=True):
                txt_a = normalizar(a.get_text(" ", strip=True))
                href = urllib.parse.urljoin("https://pinturarapida.net", a["href"])
                if "pinturarapida.net" not in href:
                    continue
                if "proximos" in txt_a and "concurso" in txt_a and href not in paginas_extra:
                    paginas_extra.append(href)
                elif a.find_parent("article") and href not in vistos and not any(p in txt_a for p in PALABRAS_DESCARTAR):
                    if len(a.get_text(" ", strip=True)) > 12:
                        vistos.add(href)
                        urls_articulos.append((a.get_text(" ", strip=True), href, ""))

            for p_url in paginas_extra[:2]:
                rp = requests.get(p_url, headers=HEADERS_WEB, timeout=15)
                if rp.status_code == 200:
                    sp = BeautifulSoup(rp.text, "html.parser")
                    for a in sp.find_all("a", href=True):
                        txt_a = normalizar(a.get_text(" ", strip=True))
                        href = urllib.parse.urljoin("https://pinturarapida.net", a["href"])
                        if "pinturarapida.net" in href and href not in vistos and len(txt_a) > 15:
                            if any(w in txt_a for w in ("concurso", "certamen", "pintura", "aire libre")) and not any(p in txt_a for p in PALABRAS_DESCARTAR):
                                vistos.add(href)
                                urls_articulos.append((a.get_text(" ", strip=True), href, ""))
    except Exception as e:
        print(f"Aviso PinturaRapida.net Web: {e}")

    for titulo, link, resumen in urls_articulos[:25]:
        texto = f"{titulo} {resumen}"
        try:
            rf = requests.get(link, headers=HEADERS_WEB, timeout=10)
            if rf.status_code == 200:
                sf = BeautifulSoup(rf.text, "html.parser")
                for t in sf(["script", "style", "nav", "footer", "header"]):
                    t.decompose()
                cuerpo = " ".join(sf.get_text(" ", strip=True).split())[:5500]
                if len(cuerpo) > 200:
                    texto = f"{titulo} {cuerpo}"
        except Exception:
            pass

        if any(p in normalizar(titulo) for p in PALABRAS_DESCARTAR):
            continue
        fecha = extraer_fecha_futura(texto, preferir_primera=True)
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
            "horario_sellado": extraer_horario(texto, "sellado"),
            "horario_entrega": extraer_horario(texto, "entrega"),
            "primer_premio": extraer_premio(texto),
            "fuente_url": link,
            "bases": link,
        })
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

                es_en = "en-US" in rss_url
                mod = "pintura_rapida" if (mod_pista == "pintura_rapida" or "pintura rapida" in t_norm or "aire libre" in t_norm) else "pintura_seca"
                fecha = extraer_fecha_futura(texto_completo, americano=es_en, preferir_primera=(mod == "pintura_rapida"))
                if not fecha:
                    continue

                prov, com, pais = detectar_ubicacion(texto_completo, forzar_internacional=es_en)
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


def enviar_alerta_push(nuevos):
    if not nuevos:
        return
    if not ONESIGNAL_APP_ID or not ONESIGNAL_API_KEY:
        print("Aviso: faltan claves de OneSignal, no se envía push.")
        return

    destacados = [n for n in nuevos if n.get("destacado")]
    if len(nuevos) == 1:
        n = nuevos[0]
        titulo = "⭐ ¡Nuevo concurso en zona destacada!" if n.get("destacado") else "🎨 ¡Nuevo concurso de pintura!"
        mensaje = f"{n['titulo']} ({n.get('provincia') or n.get('pais')}) · {n['fecha_concurso']}"
    else:
        titulo = f"🎨 ¡{len(nuevos)} nuevos concursos de pintura!"
        if destacados:
            mensaje = f"Incluye {len(destacados)} en Galicia/Asturias/Zamora/León: {destacados[0]['titulo']}"
        else:
            mensaje = f"Destacado: {nuevos[0]['titulo']} y {len(nuevos)-1} más."

    headers = {
        "Authorization": f"Key {ONESIGNAL_API_KEY}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    for segmento in ("Total Subscriptions", "Subscribed Users"):
        payload = {
            "app_id": ONESIGNAL_APP_ID,
            "target_channel": "push",
            "included_segments": [segmento],
            "headings": {"en": titulo, "es": titulo},
            "contents": {"en": mensaje, "es": mensaje},
            "url": "https://serperegrino.github.io/pintura-app/",
        }
        r = requests.post("https://api.onesignal.com/notifications", headers=headers, json=payload, timeout=15)
        print(f"OneSignal ({segmento}): status={r.status_code} {r.text[:160]}")
        if r.status_code in (200, 201):
            break


def main():
    por_url, firmas_existentes = obtener_existentes()
    print(f"Concursos previos en Supabase: {len(firmas_existentes)}")

    bloques = [
        ("MundoArti (con ficha completa)", scrapear_mundoarti()),
        ("ArteInformado (España y Mundo)", scrapear_arteinformado()),
        ("ArtOpportunities.org (Mundo)", scrapear_artopportunities()),
        ("PinturaRapida.net (RSS + Web)", scrapear_pinturarapida_net()),
        ("Google News (<30 días)", scrapear_google_news_reciente()),
    ]

    nuevos_guardados = []
    for nombre, lista in bloques:
        print(f"\n📦 {nombre}: {len(lista)} candidatos válidos")
        guardados_bloque = 0
        for item in lista:
            if guardar_o_actualizar(item, por_url, firmas_existentes, nuevos_guardados):
                guardados_bloque += 1
        print(f"   Nuevos guardados de {nombre}: {guardados_bloque}")

    def enviar_alerta_push(nuevos):
    if not nuevos:
        return
    if not ONESIGNAL_APP_ID or not ONESIGNAL_API_KEY:
        print("Aviso: faltan claves de OneSignal, no se envía push.")
        return

    destacados = [n for n in nuevos if n.get("destacado")]
    if len(nuevos) == 1:
        n = nuevos[0]
        titulo = "⭐ ¡Nuevo concurso en zona destacada!" if n.get("destacado") else "🎨 ¡Nuevo concurso de pintura!"
        mensaje = f"{n['titulo']} ({n.get('provincia') or n.get('pais')}) · {n['fecha_concurso']}"
    else:
        titulo = f"🎨 ¡{len(nuevos)} nuevos concursos de pintura!"
        if destacados:
            mensaje = f"Incluye {len(destacados)} en Galicia/Asturias/Zamora/León: {destacados[0]['titulo']}"
        else:
            mensaje = f"Destacado: {nuevos[0]['titulo']} y {len(nuevos)-1} más."

    headers = {
        "Authorization": f"Key {ONESIGNAL_API_KEY}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    for segmento in ("Subscribed Users", "Total Subscriptions"):
        payload = {
            "app_id": ONESIGNAL_APP_ID,
            "target_channel": "push",
            "included_segments": [segmento],
            "headings": {"en": titulo, "es": titulo},
            "contents": {"en": mensaje, "es": mensaje},
            "url": "https://serperegrino.github.io/pintura-app/",
        }
        r = requests.post("https://api.onesignal.com/notifications", headers=headers, json=payload, timeout=15)
        print(f"OneSignal ({segmento}): status={r.status_code} {r.text[:160]}")
        resp_json = r.json() if r.text.strip().startswith("{") else {}
        if r.status_code in (200, 201) and not resp_json.get("errors"):
            break


def main():
    por_url, firmas_existentes = obtener_existentes()
    print(f"Concursos previos en Supabase: {len(firmas_existentes)}")

    bloques = [
        ("MundoArti (con ficha completa)", scrapear_mundoarti()),
        ("ArteInformado (España y Mundo)", scrapear_arteinformado()),
        ("ArtOpportunities.org (Mundo)", scrapear_artopportunities()),
        ("PinturaRapida.net (RSS + Web)", scrapear_pinturarapida_net()),
        ("Google News (<30 días)", scrapear_google_news_reciente()),
    ]

    nuevos_guardados = []
    for nombre, lista in bloques:
        print(f"\n📦 {nombre}: {len(lista)} candidatos válidos")
        guardados_bloque = 0
        for item in lista:
            if guardar_o_actualizar(item, por_url, firmas_existentes, nuevos_guardados):
                guardados_bloque += 1
        print(f"   Nuevos guardados de {nombre}: {guardados_bloque}")

    enviar_alerta_push(nuevos_guardados)
    print(f"\n🏁 Terminado. Total nuevos guardados hoy: {len(nuevos_guardados)}")


if __name__ == "__main__":
    main()
