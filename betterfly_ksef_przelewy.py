#!/usr/bin/env python3
"""Wpisuje numery KSeF do tytulow przelewow w paczce Elixir-O wyeksportowanej z Comarch Betterfly.

Klucz API: na koncie KLIENTA w Betterfly, Ustawienia > Konto i profil > Publiczne API.
Wpisz go w CLIENT_ID i CLIENT_SECRET ponizej (albo ustaw zmienne BETTERFLY_CLIENT_ID / _SECRET).

Uzycie (Windows, w cmd otwartym w folderze ze skryptem):
  python betterfly_ksef_przelewy.py paczka.txt            # faktury z ostatnich 180 dni
  python betterfly_ksef_przelewy.py paczka.pli --od 2026-06-01
  python betterfly_ksef_przelewy.py --test                # sprawdzenie logiki bez API

Wynik: plik <nazwa>_ksef.<rozszerzenie> obok oryginalu + raport na ekranie.
Przelew zwykly: numer(y) KSeF w pierwszych liniach tytulu (po 35 znakow), dalej dotychczasowy opis.
Przelew MPP: numer KSeF zamiast numeru faktury w /INV/.
Przelewy do US/ZUS i niedopasowane zostaja bez zmian.
"""
import argparse, base64, json, os, re, sys, urllib.parse, urllib.request
from datetime import date, timedelta
from pathlib import Path

# ====== WPISZ TUTAJ KLUCZ API KLIENTA (miedzy cudzyslowy) ======
CLIENT_ID = ""
CLIENT_SECRET = ""
# ===============================================================

API = "https://app.comarchbetterfly.pl/api2/public"


def get_token(cid, secret):
    req = urllib.request.Request(
        f"{API}/token", data=b"grant_type=client_credentials",
        headers={"Content-Type": "application/x-www-form-urlencoded",
                 "Authorization": "Basic " + base64.b64encode(f"{cid}:{secret}".encode()).decode()})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["access_token"]  # wazny 10 min - wystarczy na jedno uruchomienie


def fetch_invoices(token, since):
    out, skip = [], 0
    while True:
        q = urllib.parse.urlencode({"$filter": f"IssueDate ge datetime'{since}'", "$skip": skip, "$top": 100})
        req = urllib.request.Request(f"{API}/v1.8/vatpurchasebooks?{q}",
                                     headers={"Authorization": f"Bearer {token}"})
        with urllib.request.urlopen(req, timeout=60) as r:
            page = json.load(r)
        if not isinstance(page, list):
            raise RuntimeError(f"Nieoczekiwana odpowiedz API Betterfly (klucze: {list(page)[:10]}).")
        out += page
        if len(page) < 100:
            return [i for i in out if i.get("KsefNumber")]
        skip += 100


def norm(s):
    return re.sub(r"[^0-9A-Z]", "", (s or "").upper())


def acc(s):
    return re.sub(r"\D", "", s or "")[-26:]


def split_fields(line):
    """Elixir-O: pola po przecinku, tekst w cudzyslowach (bez cudzyslowow w srodku)."""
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


def process_line(line, invoices):
    """Zwraca (nowa_linia, komunikat). komunikat None = linia pominieta (naglowek, US/ZUS itp.)."""
    body = line.rstrip("\r\n")
    end = line[len(body):]
    f = split_fields(body)
    if len(f) < 15 or f[14].strip('"') not in ("51", "53"):  # 51 zwykly, 53 MPP; 71 = US
        return line, None
    mpp = f[14].strip('"') == "53"
    to_acc = acc(f[6])
    title = f[11].strip('"')
    flat_title = title.replace("|", "")

    if mpp:
        m = re.search(r"/INV/(.*?)(?=/TXT/|$)", flat_title)  # nr faktury moze miec "/"
        key = norm(m.group(1)) if m else ""
        cands = [i for i in invoices if key and norm(i["Number"]) == key]
    else:
        t = norm(title)
        # ponytail: dopasowanie po fragmencie tekstu - przy bardzo krotkich numerach faktur sprawdz raport
        cands = [i for i in invoices if len(norm(i["Number"])) >= 3 and norm(i["Number"]) in t]
    cands = [i for i in cands if not acc(i.get("CustomerBankAccountNumber")) or acc(i["CustomerBankAccountNumber"]) == to_acc]
    if not cands:  # zapasowo: dokladnie jedna faktura na ten rachunek i te kwote
        amount = int(f[2])
        cands = [i for i in invoices if acc(i.get("CustomerBankAccountNumber")) == to_acc
                 and round(float(i["GrossTotal"]) * 100) == amount]
        if len(cands) != 1:
            return line, "BRAK DOPASOWANIA - uzupelnij recznie"

    ksefs = list(dict.fromkeys(i["KsefNumber"] for i in cands))
    if all(k in flat_title for k in ksefs):
        return line, "juz ma numer KSeF"
    if mpp:
        if len(ksefs) != 1:
            return line, f"MPP: pasuje {len(ksefs)} faktur - zostawiam, sprawdz recznie"
        new = re.sub(r"/INV/.*?(?=/TXT/|$)", "/INV/" + ksefs[0], flat_title, count=1)[:140]
        parts = [new[i:i + 35] for i in range(0, len(new), 35)]
    else:
        if len(ksefs) > 4:
            return line, f"{len(ksefs)} faktur w jednym przelewie - potrzebny identyfikator zbiorczy, zostawiam"
        rest = [l[:35] for l in title.split("|") if l.strip()]
        parts = (ksefs + rest)[:4]
    new = "|".join(parts + [""] * (4 - len(parts)))  # Elixir: tytul zawsze 4 czesci po max 35 znakow
    f[11] = f'"{new}"'
    return ",".join(f) + end, ("MPP: " if mpp else "") + ", ".join(ksefs)


def convert(path, invoices):
    """Zapisuje <nazwa>_ksef obok paczki. Zwraca (plik_wynikowy, [(odbiorca, kwota, komunikat)])."""
    raw = Path(path).read_bytes()
    try:
        enc, text = "utf-8", raw.decode("utf-8")
    except UnicodeDecodeError:
        enc, text = "cp1250", raw.decode("cp1250")
    out, report = [], []
    for line in text.splitlines(keepends=True):
        new, msg = process_line(line, invoices)
        out.append(new)
        if msg:
            f = split_fields(line.rstrip("\r\n"))
            report.append((f[8].strip('"').split("|")[0], int(f[2]) / 100, msg))
    if not report:
        raise ValueError("W pliku nie ma przelewow w formacie Elixir-O. Sprawdz, czy to paczka przelewow z Betterfly.")
    p = Path(path)
    dst = p.with_name(f"{p.stem}_ksef{p.suffix}")
    dst.write_bytes("".join(out).encode(enc))
    return dst, report


def run(path, invoices):
    try:
        dst, report = convert(path, invoices)
    except ValueError as e:
        sys.exit(str(e))
    for n, (name, amount, msg) in enumerate(report, 1):
        print(f"{n:>3}. {name[:30]:<30} {amount:>12,.2f}  {msg}")
    print(f"\nZapisano: {dst}")


def selftest():
    K1, K2 = "1111111111-20261201-AAAAAAAAAAAA-01", "1111111111-20261202-BBBBBBBBBBBB-02"
    K3 = "2222222222-20261203-CCCCCCCCCCCC-03"
    A = "12345678901234567890123456"
    inv = [{"Number": "FV 15/12/2026", "KsefNumber": K1, "GrossTotal": 123.00, "CustomerBankAccountNumber": "PL" + A},
           {"Number": "FV 16/12/2026", "KsefNumber": K2, "GrossTotal": 50.00, "CustomerBankAccountNumber": A},
           {"Number": "F/99", "KsefNumber": K3, "GrossTotal": 246.00, "CustomerBankAccountNumber": ""}]
    def ln(amount, title, kl="51"):
        return f'110,20261210,{amount},10201026,0,"99999999999999999999999999","{A}","FIRMA","DOSTAWCA SP Z O O",0,10201026,"{title}","","","{kl}",""\r\n'
    # zwykly, jedna faktura
    new, msg = process_line(ln(12300, "FV 15/12/2026"), inv)
    assert split_fields(new)[11] == f'"{K1}|FV 15/12/2026||"' and new.endswith("\r\n"), new
    # zwykly, dwie faktury w jednym przelewie
    new, msg = process_line(ln(17300, "FV 15/12/2026, FV 16/12/2026"), inv)
    assert split_fields(new)[11] == f'"{K1}|{K2}|FV 15/12/2026, FV 16/12/2026|"', new
    # MPP
    mpp_title = "/VAT/23,00/IDC/1111111111/INV/FV 1|5/12/2026/TXT/zaplata"
    new, msg = process_line(ln(12300, mpp_title, "53"), inv)
    flat = split_fields(new)[11].strip('"').replace("|", "")
    assert flat == f"/VAT/23,00/IDC/1111111111/INV/{K1}/TXT/zaplata", flat
    assert all(len(x) <= 35 for x in split_fields(new)[11].strip('"').split("|"))
    # tytul z Betterfly (puste linie) -> zawsze 4 czesci
    new, msg = process_line(ln(12300, "Zapłata za FS 15/12/2026|||".replace("FS ", "FV ")), inv)
    t = split_fields(new)[11].strip('"').split("|")
    assert t == [K1, "Zapłata za FV 15/12/2026", "", ""], t
    # brak numeru w tytule -> zapas po rachunku i kwocie
    new, msg = process_line(ln(5000, "zaplata za towar"), inv)
    assert K2 in new, msg
    # niedopasowane i US zostaja bez zmian
    l = ln(777, "cos innego"); assert process_line(l, inv) == (l, "BRAK DOPASOWANIA - uzupelnij recznie")
    l = ln(777, "/TI/N1111111111/OKR/26M12/SFP/VAT-7/TXT/VAT", "71"); assert process_line(l, inv) == (l, None)
    # powtorne uruchomienie nic nie psuje
    once, _ = process_line(ln(12300, "FV 15/12/2026"), inv)
    assert process_line(once, inv) == (once, "juz ma numer KSeF")
    print("Test OK")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plik", nargs="?", help="paczka przelewow Elixir-O z Betterfly")
    ap.add_argument("--od", default=str(date.today() - timedelta(days=180)), help="faktury od daty RRRR-MM-DD")
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args()
    if a.test:
        selftest()
    elif not a.plik:
        ap.error("podaj plik paczki albo --test")
    else:
        cid = CLIENT_ID or os.environ.get("BETTERFLY_CLIENT_ID")
        sec = CLIENT_SECRET or os.environ.get("BETTERFLY_CLIENT_SECRET")
        if not (cid and sec):
            sys.exit("Brak klucza API - wpisz CLIENT_ID i CLIENT_SECRET na gorze pliku.")
        invoices = fetch_invoices(get_token(cid, sec), a.od)
        print(f"Pobrano {len(invoices)} faktur zakupu z numerem KSeF (od {a.od}).\n")
        run(a.plik, invoices)
