#!/usr/bin/env python3
"""Robot ofert: pobiera oferty z Adzuna i Jooble, filtruje i tworzy strona/index.html.
Nie wymaga instalowania bibliotek. Podgląd bez kluczy: python robot.py --demo"""
import hashlib, html, json, os, re, sys, unicodedata
import urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

KATALOG = Path(__file__).resolve().parent
BAZA = KATALOG / "oferty.json"
STRONA = KATALOG / "strona" / "index.html"
USUN_PO_DNIACH = 7  # oferta niewidziana tyle dni znika
ADZUNA = "https://api.adzuna.com/v1/api/jobs/pl/search/1"
JOOBLE = "https://pl.jooble.org/api/"


def norm(t):
    t = str(t or "").lower().replace("ł", "l")
    t = "".join(c for c in unicodedata.normalize("NFD", t) if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", t).strip()


def czysty(t):
    t = html.unescape(re.sub(r"<[^>]+>", " ", str(t or "")))
    return re.sub(r"\s+", " ", t).strip()


def zawiera(tekst, slowo):
    """Słowo liczy się od początku wyrazu, więc 'zdaln' łapie 'zdalnie'."""
    return re.search(r"(?<!\w)" + re.escape(norm(slowo)), norm(tekst)) is not None


def pobierz(url, dane=None):
    req = urllib.request.Request(url, headers={"User-Agent": "robot-ofert/1.0", "Accept": "application/json"})
    if dane is not None:
        req.data = json.dumps(dane).encode()
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def z_adzuny(pytanie, profil, ust):
    p = {"app_id": os.environ["ADZUNA_APP_ID"], "app_key": os.environ["ADZUNA_APP_KEY"],
         "what": pytanie, "results_per_page": 50, "sort_by": "date",
         "max_days_old": ust["ile_dni_wstecz"]}
    if not profil["zdalnie"]:
        p.update(where=ust["miasto"], distance=ust["promien_km"])
    for o in pobierz(ADZUNA + "?" + urllib.parse.urlencode(p)).get("results", []):
        yield {"tytul": o.get("title"), "firma": (o.get("company") or {}).get("display_name"),
               "miejsce": (o.get("location") or {}).get("display_name"), "opis": o.get("description"),
               "placa": "", "link": o.get("redirect_url"), "data": o.get("created"), "zrodlo": "Adzuna"}


def z_jooble(pytanie, profil, ust):
    d = {"keywords": pytanie, "location": "Polska" if profil["zdalnie"] else ust["miasto"]}
    if not profil["zdalnie"]:
        # Jooble przyjmuje tylko te promienie
        d["radius"] = str(min((0, 4, 8, 16, 26, 40, 80), key=lambda x: abs(x - ust["promien_km"])))
    for o in pobierz(JOOBLE + urllib.parse.quote(os.environ["JOOBLE_KEY"]), d).get("jobs", []):
        yield {"tytul": o.get("title"), "firma": o.get("company"), "miejsce": o.get("location"),
               "opis": o.get("snippet"), "placa": o.get("salary"), "link": o.get("link"),
               "data": o.get("updated"), "zrodlo": "Jooble"}


def stawka_godzinowa(tekst):
    """Najwyższa stawka za godzinę podana w tekście albo None, gdy jej nie ma."""
    t = norm(tekst)
    wz = r"(\d{2,3}(?:[.,]\d{1,2})?)\s*(?:zl|pln)\s*(?:brutto|netto)?\s*(?:/|na|za)\s*(?:1\s*)?(?:h\b|godz)"
    w = [float(x.replace(",", ".")) for x in re.findall(wz, t)]
    return max(w) if w else None


def za_stara(data, dni, teraz):
    try:
        d = datetime.strptime(str(data)[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except ValueError:
        return False
    return teraz - d > timedelta(days=dni + 1)


def ocen(o, ust, teraz):
    """Zwraca ofertę z punktami albo None, gdy odpada."""
    o = {k: czysty(v) if k != "link" else str(v or "") for k, v in o.items()}
    if not o["tytul"] or not o["link"].startswith(("https://", "http://")):
        return None
    calosc = " ".join((o["tytul"], o["firma"], o["opis"], o["placa"]))
    if any(zawiera(o["tytul"], s) for s in ust["odrzuc_gdy_w_tytule"]):
        return None
    if any(zawiera(calosc, s) for s in ust["odrzuc_gdy_gdziekolwiek"]):
        return None
    if za_stara(o["data"], ust["ile_dni_wstecz"], teraz):
        return None
    st = stawka_godzinowa(calosc)
    if st is not None and st < ust["minimalna_stawka_za_godzine"]:
        return None
    traf = [s for s in ust["punkty_za_slowa"] if zawiera(calosc, s)]
    o["punkty"] = sum(ust["punkty_za_slowa"][s] for s in traf)
    if o["punkty"] < ust["minimalna_liczba_punktow"]:
        return None
    if st and not o["placa"]:
        o["placa"] = f"{st:g} zł/h".replace(".", ",")
    o["trafienia"] = traf
    o["opis"] = o["opis"][:300]
    o["data"] = o["data"][:10]
    klucz = norm(o["tytul"]) + "|" + norm(o["firma"] or o["miejsce"])
    o["id"] = hashlib.sha256(klucz.encode()).hexdigest()[:16]
    return o


def polacz(stare, swieze, dzis):
    """Łączy bazę z nowymi ofertami. Zwraca (baza, nowe)."""
    baza, nowe = {o["id"]: o for o in stare}, []
    for o in swieze:
        byla = baza.get(o["id"])
        o["pierwszy_raz"] = byla["pierwszy_raz"] if byla else dzis
        o["ostatnio"] = dzis
        if not byla:
            nowe.append(o)
        # ta sama oferta z dwóch źródeł: zostaje lepiej oceniona z dzisiaj
        if not byla or byla["ostatnio"] != dzis or o["punkty"] > byla["punkty"]:
            baza[o["id"]] = o
    granica = (datetime.fromisoformat(dzis) - timedelta(days=USUN_PO_DNIACH)).date().isoformat()
    wynik = [o for o in baza.values() if o["ostatnio"] >= granica]
    wynik.sort(key=lambda o: (o["pierwszy_raz"], o["punkty"], o["data"]), reverse=True)
    return wynik, nowe


def zapisz_strone(oferty, raport, teraz, demo=False):
    dane = json.dumps({"oferty": oferty, "raport": raport, "czas": teraz.isoformat(), "demo": demo},
                      ensure_ascii=False).replace("<", "\\u003c")
    STRONA.parent.mkdir(exist_ok=True)
    szablon = (KATALOG / "szablon.html").read_text(encoding="utf-8")
    STRONA.write_text(szablon.replace("/*DANE*/null", dane), encoding="utf-8")


def telegram(nowe):
    token, czat = os.environ.get("TELEGRAM_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not (token and czat and nowe):
        return
    top = sorted(nowe, key=lambda o: -o["punkty"])[:8]
    tekst = f"Nowe oferty: {len(nowe)}\n\n" + "\n\n".join(
        f"{o['tytul'][:120]} ({o['firma'][:60] or 'firma nieznana'})\n{o['link']}" for o in top)
    try:
        pobierz(f"https://api.telegram.org/bot{token}/sendMessage",
                {"chat_id": czat, "text": tekst[:4000], "disable_web_page_preview": True})
    except Exception as e:
        print("Telegram: nie udało się wysłać:", opis_bledu(e))


def opis_bledu(e):
    # celowo bez adresu, bo zawiera klucze
    if isinstance(e, urllib.error.HTTPError):
        return {401: "zły klucz (401)", 403: "zły klucz lub brak dostępu (403)",
                429: "limit zapytań wyczerpany (429)"}.get(e.code, f"błąd serwisu ({e.code})")
    return type(e).__name__


def demo(ust, teraz):
    d = teraz.date().isoformat()
    w = [("Pracownik sklepu, weekendy (przykład)", "Firma Przykładowa A", "Umowa zlecenie, elastyczny grafik, student mile widziany. 33 zł/h", "Adzuna"),
         ("Pomoc w magazynie (przykład)", "Firma Przykładowa B", "Praca dodatkowa, bez doświadczenia.", "Jooble"),
         ("Barista na część etatu (przykład)", "Firma Przykładowa C", "Szukamy studentów. Praca także w weekendy.", "Adzuna"),
         ("Staż w biurze (przykład)", "Firma Przykładowa D", "Płatny staż dla studentów, 3 dni w tygodniu.", "Jooble")]
    s = [ocen({"tytul": t, "firma": f, "miejsce": "Szczecin", "opis": o, "placa": "", "data": d,
               "link": "https://example.com/", "zrodlo": z}, ust, teraz) for t, f, o, z in w]
    for o in s:
        if o:
            o["profil"] = ust["profile"][0]["nazwa"]
    baza, _ = polacz([], [o for o in s if o], d)
    zapisz_strone(baza, [], teraz, demo=True)
    print("Zapisano podgląd: strona/index.html")


def main():
    ust = json.loads((KATALOG / "ustawienia.json").read_text(encoding="utf-8"))
    teraz = datetime.now(timezone.utc)
    if "--demo" in sys.argv:
        return demo(ust, teraz)
    zrodla = []
    if os.environ.get("ADZUNA_APP_ID") and os.environ.get("ADZUNA_APP_KEY"):
        zrodla.append(("Adzuna", z_adzuny))
    if os.environ.get("JOOBLE_KEY"):
        zrodla.append(("Jooble", z_jooble))
    if not zrodla:
        sys.exit("Brak kluczy. Dodaj ADZUNA_APP_ID i ADZUNA_APP_KEY (albo JOOBLE_KEY) w Settings > Secrets.")
    swieze, raport, udane = [], [], 0
    for nazwa, funkcja in zrodla:
        pobrane, blad = 0, ""
        for profil in (p for p in ust["profile"] if p["wlaczony"]):
            for pytanie in profil["zapytania"]:
                try:
                    lista = list(funkcja(pytanie, profil, ust))
                except Exception as e:
                    blad = opis_bledu(e)
                    continue
                udane += 1
                pobrane += len(lista)
                for surowa in lista:
                    o = ocen(surowa, ust, teraz)
                    if o:
                        o["profil"] = profil["nazwa"]
                        swieze.append(o)
        raport.append({"zrodlo": nazwa, "pobrane": pobrane, "blad": blad})
        print(f"{nazwa}: pobrano {pobrane}" + (f", problem: {blad}" if blad else ""))
    if not udane:
        sys.exit("Żadne źródło nie odpowiedziało. Stara lista zostaje bez zmian.")
    stare = json.loads(BAZA.read_text(encoding="utf-8")) if BAZA.exists() else []
    baza, nowe = polacz(stare, swieze, teraz.date().isoformat())
    BAZA.write_text(json.dumps(baza, ensure_ascii=False, indent=1), encoding="utf-8")
    zapisz_strone(baza, raport, teraz)
    telegram(nowe)
    print(f"Na liście: {len(baza)}, nowych: {len(nowe)}")


if __name__ == "__main__":
    main()
