"""Dopisuje numery KSeF do tytułów przelewów w paczce Elixir-O wyeksportowanej z Comarch Betterfly.

Faktury (z numerami KSeF) pobiera z rejestru VAT zakupu przez publiczne API Betterfly.
Przelew zwykły: numer(y) KSeF w pierwszych liniach tytułu, dalej dotychczasowy opis.
Przelew MPP: numer KSeF zamiast numeru faktury w /INV/.
Przelewy do US/ZUS zostają bez zmian. Wszystko, czego program nie jest pewien, oznacza jako „uwaga”.
"""
import base64, json, re, urllib.error, urllib.parse, urllib.request
from datetime import timedelta
from pathlib import Path

API = "https://app.comarchbetterfly.pl/api2/public"
KSEF_RE = re.compile(r"\d{10}-\d{8}-[0-9A-F]{12}-[0-9A-F]{2}")
DOPISANO, JUZ, UWAGA = "dopisano", "już było", "uwaga"
BRAK = ("Nie znaleziono faktury. Jeśli jest w KSeF, przenieś ją w Betterfly do rejestru VAT zakupu "
        "i uruchom program ponownie (sprawdź też zakres dat faktur).")


def get_token(cid, secret):
    req = urllib.request.Request(
        f"{API}/token", data=b"grant_type=client_credentials",
        headers={"Content-Type": "application/x-www-form-urlencoded",
                 "Authorization": "Basic " + base64.b64encode(f"{cid}:{secret}".encode()).decode()})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            token = json.load(r).get("access_token")  # ważny 10 min - wystarczy na jedno uruchomienie
    except urllib.error.HTTPError as e:
        if e.code in (400, 401, 403):
            raise PermissionError("Betterfly odrzucił klucz API. Sprawdź Client ID i Client Secret.") from e
        raise
    if not token:
        raise RuntimeError("Betterfly nie zwrócił tokenu dostępu. Spróbuj za chwilę.")
    return token


def fetch_invoices(token, since, max_pages=500, until=None):
    """Faktury z rejestru VAT zakupu wystawione od daty since (i do daty until włącznie, jeśli podana).

    Także bez numeru KSeF - potrzebne do dopasowania.
    """
    flt = f"IssueDate ge datetime'{since}'"
    if until:  # "lt następny dzień" zamiast "le": data z godziną też łapie ostatni dzień
        flt += f" and IssueDate lt datetime'{until + timedelta(days=1)}'"
    out, ids, skip, last = [], set(), 0, None
    for _ in range(max_pages):
        q = urllib.parse.urlencode({"$filter": flt, "$skip": skip, "$top": 100})
        req = urllib.request.Request(f"{API}/v1.8/vatpurchasebooks?{q}", headers={"Authorization": f"Bearer {token}"})
        with urllib.request.urlopen(req, timeout=60) as r:
            page = json.load(r)
        if not isinstance(page, list):
            raise RuntimeError(f"Nieoczekiwana odpowiedź API Betterfly (klucze: {list(page)[:10]}).")
        if not page:
            return out
        page_ids = [i.get("Id") for i in page]
        if page_ids == last:
            raise RuntimeError("API Betterfly zwraca w kółko tę samą stronę faktur. Spróbuj za chwilę.")
        last = page_ids
        out += [i for i in page if i.get("Id") is None or i["Id"] not in ids]
        ids.update(page_ids)
        skip += len(page)  # nie 100: serwer może zwracać mniejsze strony
    raise RuntimeError("Za dużo faktur w rejestrze w tym okresie. Zawęź zakres dat.")


def norm(s):
    return re.sub(r"[^0-9A-Z]", "", (s or "").upper())


def acc(s):
    return re.sub(r"\D", "", s or "")[-26:]


def number_re(number):
    """Wzorzec numeru faktury w tytule: separatory dowolne, ale bez sklejania cyfry z cyfrą i litery z literą.
    "1/2026" nie pasuje w "FV 11/2026", "FV 15/12/2026" pasuje do "FV15/12/2026". "|" (podział linii) wolno wszędzie."""
    toks = re.findall(r"[0-9A-Z]+", (number or "").upper())
    if len("".join(toks)) < 3:
        return None
    tok = lambda t: r"\|?".join(map(re.escape, t))
    pat = tok(toks[0])
    for a, b in zip(toks, toks[1:]):
        pat += ("[^0-9A-Z]+" if a[-1].isdigit() == b[0].isdigit() else "[^0-9A-Z]*") + tok(b)
    left = r"(?<![0-9/\-])" if toks[0][0].isdigit() else r"(?<![A-Z])"  # "12/2026" nie pasuje w "1/12/2026"
    right = r"(?![0-9])" if toks[-1][-1].isdigit() else r"(?![A-Z])"
    return re.compile(left + pat + right)


def prepare(invoices):
    """Raz na uruchomienie: znormalizowane faktury + NIP-y sprzedawców znane dla każdego rachunku."""
    out = []
    for i in invoices:
        number = i.get("Number") or ""
        ksef = (i.get("KsefNumber") or "").strip().upper()
        try:
            cents = round(float(i.get("GrossTotal")) * 100)
        except (TypeError, ValueError):
            cents = None
        out.append({"number": number, "key": norm(number), "re": number_re(number),
                    "longest": max(re.findall(r"[0-9A-Z]+", number.upper()) or [""], key=len),
                    "ksef": ksef, "nip": ksef[:10] if KSEF_RE.fullmatch(ksef) else "",
                    "acc": acc(i.get("CustomerBankAccountNumber")), "cents": cents,
                    "paid": i.get("PaymentStatus") == 1})
    nips = {}
    for i in out:
        if i["acc"] and i["nip"]:
            nips.setdefault(i["acc"], set()).add(i["nip"])  # numer KSeF zaczyna się od NIP sprzedawcy
    return out, nips


def split_fields(line):
    """Elixir-O: pola po przecinku, tekst w cudzysłowach (bez cudzysłowów w środku)."""
    fields, cur, q = [], "", False
    for ch in line:
        if ch == '"':
            q = not q
        if ch == "," and not q:
            fields.append(cur)
            cur = ""
        else:
            cur += ch
    fields.append(cur)
    return fields


def _by_amount(invoices, to_acc, amount):
    """Zapas: dokładnie jedna niezapłacona faktura na ten rachunek i tę kwotę."""
    c = [i for i in invoices if i["acc"] == to_acc and i["cents"] == amount and not i["paid"]]
    return c[0] if len(c) == 1 else None


def _names(invs):
    return ", ".join(dict.fromkeys(i["number"] for i in invs))


def _check(chosen, notes):
    """Wspólne sprawdzenia dla zwykłego i MPP. Zwraca (faktury z KSeF, komunikat_blokady)."""
    keys = {}
    for i in chosen:
        keys.setdefault(i["key"], set()).add(i["ksef"])
    dup = [k for k, v in keys.items() if len(v) > 1]
    if dup:
        return None, f"Kilka różnych faktur o numerze {_names([i for i in chosen if i['key'] in dup])}. Uzupełnij ręcznie."
    no_ksef = [i for i in chosen if not i["ksef"]]
    chosen = [i for i in chosen if i["ksef"]]
    if no_ksef:
        if not chosen:
            return None, f"Faktura {_names(no_ksef)} nie ma numeru KSeF w rejestrze VAT zakupu - zostawiam bez zmian."
        notes.append(f"faktura {_names(no_ksef)} nie ma numeru KSeF")
    if len({i["nip"] for i in chosen}) > 1:
        return None, "Faktury od różnych sprzedawców (różne NIP w numerach KSeF). Uzupełnij ręcznie."
    return chosen, None


def _zwykly(title, to_acc, amount, invoices, known_nips):
    up = title.upper()
    existing = set(KSEF_RE.findall(up))
    search = KSEF_RE.sub(" ", up)  # krótki numer faktury nie może pasować w środku numeru KSeF
    flat = search.replace("|", "")
    hits = []
    for i in invoices:
        if i["re"] and i["longest"] in flat:
            m = i["re"].search(search)
            if m:
                hits.append((m.span(), i))
    # najdłuższe dopasowanie wygrywa: tytuł "FV 1/2026/K" nie dociąga faktury "FV 1/2026"
    hits = [i for s, i in hits if not any(o[0] <= s[0] and s[1] <= o[1] and o[1] - o[0] > s[1] - s[0] for o, _ in hits)]
    notes = []
    if hits:
        chosen = [i for i in hits if i["acc"] == to_acc or (not i["acc"] and i["nip"] in known_nips)]
        unsure = [i for i in hits if not i["acc"] and i not in chosen]
        if unsure:
            notes.append(f"faktura {_names(unsure)} nie ma rachunku w Betterfly i nie wiadomo, czy jest od tego dostawcy - pominięta")
        if not chosen:
            if unsure:
                return UWAGA, "F" + notes[0][1:] + ". Uzupełnij ręcznie.", None
            return UWAGA, (f"Faktura {_names(hits)} ma w Betterfly inny rachunek niż ten przelew. "
                           "Sprawdź rachunek i uzupełnij ręcznie."), None
    else:
        one = _by_amount(invoices, to_acc, amount)
        if not one:
            if existing:
                ok = all(k[:10] in known_nips for k in existing)
                return (JUZ, "tytuł ma już numer KSeF", None) if ok else \
                    (UWAGA, "W tytule jest numer KSeF, którego nie umiem potwierdzić. Sprawdź ręcznie.", None)
            return UWAGA, BRAK, None
        chosen = [one]
        notes.append("w tytule nie ma numeru faktury - dopasowano tylko po kwocie i rachunku, sprawdź")
    chosen, stop = _check(chosen, notes)
    if stop:
        return UWAGA, stop, None
    ksefs = list(dict.fromkeys(i["ksef"] for i in chosen))
    foreign = existing - set(ksefs)
    if foreign:
        return UWAGA, f"W tytule jest numer KSeF {', '.join(sorted(foreign))}, który nie pasuje do faktur z tytułu. Sprawdź ręcznie.", None
    new = [k for k in ksefs if k not in existing]
    if not new:
        return JUZ, "tytuł ma już numer KSeF", None
    if len(ksefs) > 4:
        return UWAGA, f"{len(ksefs)} faktur w jednym przelewie - w tytule mieszczą się najwyżej 4 numery KSeF. Podziel przelew.", None
    parts = new + [l[:35] for l in title.split("|") if l.strip()]
    if len(parts) > 4:
        notes.append("ucięto koniec opisu: " + " ".join(parts[4:]))
        parts = parts[:4]
    msg = ", ".join(f"{i['number']} → {i['ksef']}" for i in chosen)
    return (UWAGA if notes else DOPISANO), "; ".join([msg] + notes), "|".join(parts + [""] * (4 - len(parts)))


def _mpp(title, to_acc, amount, invoices, known_nips):
    flat = title.replace("|", "")
    m = re.search(r"/INV/(.*?)(?=/TXT/|$)", flat)  # nr faktury może mieć "/"
    if not m:
        return UWAGA, "Przelew MPP bez pola /INV/. Uzupełnij ręcznie.", None
    idc = re.search(r"/IDC/([^/]*)", flat)
    idc = re.sub(r"\D", "", idc.group(1)) if idc else ""
    inv = m.group(1).strip().upper()
    if KSEF_RE.fullmatch(inv):
        if idc and inv[:10] != idc:
            return UWAGA, "W /INV/ jest numer KSeF innego sprzedawcy niż /IDC/. Sprawdź ręcznie.", None
        return JUZ, "tytuł ma już numer KSeF", None
    key, notes = norm(inv), []
    chosen = [i for i in invoices if key and i["key"] == key and
              (i["acc"] == to_acc or (not i["acc"] and i["nip"] and (i["nip"] == idc or i["nip"] in known_nips)))]
    if not chosen:
        one = _by_amount(invoices, to_acc, amount)
        if not one:
            return UWAGA, BRAK, None
        chosen = [one]
        notes.append("numer z /INV/ nie pasuje do żadnej faktury - dopasowano tylko po kwocie i rachunku, sprawdź")
    chosen, stop = _check(chosen, notes)
    if stop:
        return UWAGA, stop, None
    ksefs = list(dict.fromkeys(i["ksef"] for i in chosen))
    if len(ksefs) != 1:
        return UWAGA, f"MPP: pasuje {len(ksefs)} faktur - zostawiam, sprawdź ręcznie.", None
    if idc and ksefs[0][:10] != idc:
        return UWAGA, f"MPP: NIP w numerze KSeF faktury {_names(chosen)} jest inny niż /IDC/ w tytule. Sprawdź ręcznie.", None
    new = flat[:m.start(1)] + ksefs[0] + flat[m.end(1):]
    if len(new) > 140:
        return UWAGA, "MPP: z numerem KSeF tytuł miałby ponad 140 znaków. Skróć /TXT/ w Betterfly albo popraw ręcznie.", None
    parts = [new[i:i + 35] for i in range(0, len(new), 35)]
    msg = f"MPP: {_names(chosen)} → {ksefs[0]}"
    return (UWAGA if notes else DOPISANO), "; ".join([msg] + notes), "|".join(parts + [""] * (4 - len(parts)))


def process_line(line, index):
    """Zwraca (nowa_linia, stan, komunikat). stan None = linia nie jest przelewem do dostawcy (nagłówek, US/ZUS)."""
    invoices, nips_by_acc = index
    body = line.rstrip("\r\n")
    end = line[len(body):]
    f = split_fields(body)
    # cudzysłów wewnątrz nazwy (np. ""ABC, X" SP Z O O") przesuwa pola - lepiej ostrzec niż pominąć po cichu
    if f[0].strip('﻿" ') == "110" and any('"' in x and not (len(x) > 1 and x[0] == x[-1] == '"') for x in f):
        return line, UWAGA, ("Nie umiem odczytać tego wiersza (cudzysłów albo przecinek w nazwie lub tytule). "
                             "Sprawdź przelew ręcznie.")
    if len(f) < 15 or f[14].strip('"') not in ("51", "53"):  # 51 zwykły, 53 MPP; 71 = US
        return line, None, None
    to_acc = acc(f[6])
    handler = _mpp if f[14].strip('"') == "53" else _zwykly
    status, msg, new_title = handler(f[11].strip('"'), to_acc, int(f[2]), invoices, nips_by_acc.get(to_acc, set()))
    if new_title is None:
        return line, status, msg
    f[11] = f'"{new_title}"'  # Elixir: tytuł zawsze 4 części po max 35 znaków
    return ",".join(f) + end, status, msg


def convert(path, invoices):
    """Zapisuje <nazwa>_ksef obok paczki. Zwraca (plik_wynikowy, [(odbiorca, kwota, stan, komunikat, zmieniono)])."""
    raw = Path(path).read_bytes()
    try:
        enc, text = "utf-8", raw.decode("utf-8")
    except UnicodeDecodeError:
        enc, text = "cp1250", raw.decode("cp1250")
    index = prepare(invoices)
    out, report = [], []
    for line in text.splitlines(keepends=True):
        new, status, msg = process_line(line, index)
        out.append(new)
        if status:
            f = split_fields(line.rstrip("\r\n"))
            report.append((f[8].strip('"').split("|")[0], int(f[2]) / 100, status, msg, new != line))
    if not report:
        raise ValueError("W pliku nie ma przelewów do dostawców w formacie Elixir-O. "
                         "Sprawdź, czy to paczka przelewów z Betterfly.")
    p = Path(path)
    dst = p.with_name(f"{p.stem}_ksef{p.suffix}")
    dst.write_bytes("".join(out).encode(enc))
    return dst, report
