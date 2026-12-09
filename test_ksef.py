"""Sprawdzenie logiki bez API Betterfly: python test_ksef.py"""
import io, json, tempfile, urllib.parse, urllib.request
from pathlib import Path

import betterfly_ksef_przelewy as core
from betterfly_ksef_przelewy import DOPISANO, JUZ, UWAGA, process_line, prepare, split_fields

K1, K2 = "1111111111-20261201-AAAAAAAAAAAA-01", "1111111111-20261202-BBBBBBBBBBBB-02"
K3 = "2222222222-20261203-CCCCCCCCCCCC-03"
K4 = "3333333333-20261204-DDDDDDDDDDDD-04"
A, B = "12345678901234567890123456", "99999999999999999999999999"


def inv(number, ksef, gross, account, **kw):
    return {"Number": number, "KsefNumber": ksef, "GrossTotal": gross, "CustomerBankAccountNumber": account, **kw}


BASE = [inv("FV 15/12/2026", K1, 123.00, "PL" + A),
        inv("FV 16/12/2026", K2, 50.00, A),
        inv("F/99", K3, 246.00, "")]


def ln(amount, title, kl="51", account=A):
    return (f'110,20261210,{amount},10201026,0,"{B}","{account}","FIRMA","DOSTAWCA SP Z O O",0,10201026,'
            f'"{title}","","","{kl}",""\r\n')


def run(line, invoices=BASE):
    return process_line(line, prepare(invoices))


def title(line):
    return split_fields(line)[11].strip('"').split("|")


def test():
    # zwykły, jedna faktura
    new, st, msg = run(ln(12300, "FV 15/12/2026"))
    assert (st, title(new)) == (DOPISANO, [K1, "FV 15/12/2026", "", ""]) and new.endswith("\r\n"), (st, new)
    assert "FV 15/12/2026 → " + K1 in msg, msg
    # dwie faktury w jednym przelewie
    new, st, _ = run(ln(17300, "FV 15/12/2026, FV 16/12/2026"))
    assert (st, title(new)) == (DOPISANO, [K1, K2, "FV 15/12/2026, FV 16/12/2026", ""]), new
    # numer sklejony z prefiksem i tytuł z Betterfly (puste linie)
    new, st, _ = run(ln(12300, "Zapłata za FV15/12/2026|||"))
    assert (st, title(new)) == (DOPISANO, [K1, "Zapłata za FV15/12/2026", "", ""]), new
    # MPP, numer faktury przecięty podziałem linii
    new, st, _ = run(ln(12300, "/VAT/23,00/IDC/1111111111/INV/FV 1|5/12/2026/TXT/zaplata", "53"))
    assert st == DOPISANO and "".join(title(new)) == f"/VAT/23,00/IDC/1111111111/INV/{K1}/TXT/zaplata", new
    assert all(len(x) <= 35 for x in title(new))
    # MPP: NIP w numerze KSeF inny niż /IDC/
    new, st, _ = run(ln(12300, "/VAT/23,00/IDC/5555555555/INV/FV 15/12/2026/TXT/zaplata", "53"))
    assert st == UWAGA and new == ln(12300, "/VAT/23,00/IDC/5555555555/INV/FV 15/12/2026/TXT/zaplata", "53")
    # MPP bez /INV/ i MPP za długie -> bez zmian, uwaga
    l = ln(12300, "/VAT/23,00/IDC/1111111111/TXT/zaplata", "53")
    assert run(l)[:2] == (l, UWAGA)
    l = ln(12300, "/VAT/23,00/IDC/1111111111/INV/FV 15/12/2026/TXT/" + "x" * 80, "53")
    assert run(l)[:2] == (l, UWAGA)
    # brak numeru w tytule -> zapas po rachunku i kwocie, zawsze z uwagą
    new, st, _ = run(ln(5000, "zaplata za towar"))
    assert st == UWAGA and title(new)[0] == K2, new
    # zapas pomija faktury już zapłacone
    paid = BASE[:1] + [inv("FV 16/12/2026", K2, 50.00, A, PaymentStatus=1)]
    l = ln(5000, "zaplata za towar")
    assert run(l, paid)[:2] == (l, UWAGA)
    # niedopasowane i US zostają bez zmian
    l = ln(777, "cos innego")
    assert run(l) == (l, UWAGA, core.BRAK)
    l = ln(777, "/TI/N1111111111/OKR/26M12/SFP/VAT-7/TXT/VAT", "71")
    assert run(l) == (l, None, None)
    # ponowne uruchomienie nic nie psuje
    once = run(ln(12300, "FV 15/12/2026"))[0]
    assert run(once)[:2] == (once, JUZ)

    # B1: faktura bez rachunku od innego dostawcy, krótki numer będący fragmentem innego
    b1 = [inv("1/2026", K4, 10, ""), inv("FV 11/2026", K1, 20, A)]
    new, st, _ = run(ln(2000, "FV 11/2026"), b1)
    assert (st, title(new)) == (DOPISANO, [K1, "FV 11/2026", "", ""]), new
    # krótki numer nie pasuje w dłuższym tego samego dostawcy
    same = [inv("1/12/2026", K2, 10, A), inv("FV 11/12/2026", K1, 20, A)]
    new, st, _ = run(ln(2000, "FV 11/12/2026"), same)
    assert (st, title(new)[0], title(new)[1]) == (DOPISANO, K1, "FV 11/12/2026"), new
    # korekta "/K": wygrywa dłuższy numer
    kor = [inv("FV 1/2026", K1, 100, A), inv("FV 1/2026/K", K2, -20, A)]
    new, st, _ = run(ln(2000, "korekta FV 1/2026/K"), kor)
    assert (st, title(new)[0]) == (DOPISANO, K2) and K1 not in new, new
    # faktura bez rachunku: NIP z numeru KSeF znany dla tego rachunku -> wpisana
    noacc = [inv("FV 15/12/2026", K1, 123, A), inv("FV 20/12/2026", K2, 50, "")]
    new, st, _ = run(ln(5000, "FV 20/12/2026"), noacc)
    assert (st, title(new)[0]) == (DOPISANO, K2), new
    # ... NIP nieznany -> bez zmian, uwaga
    l = ln(5000, "FV 20/12/2026")
    assert run(l, [inv("FV 20/12/2026", K4, 50, "")])[:2] == (l, UWAGA)
    # dwie faktury w przelewie, jedna bez rachunku od nieznanego sprzedawcy -> wpisana jedna, uwaga
    new, st, msg = run(ln(17300, "FV 15/12/2026, FV 20/12/2026"), [BASE[0], inv("FV 20/12/2026", K4, 50, "")])
    assert st == UWAGA and K1 in new and K4 not in new and "FV 20/12/2026" in msg, msg
    # ten sam numer na dwóch różnych fakturach tego dostawcy -> bez zmian
    l = ln(5000, "FV 20/12/2026")
    assert run(l, [inv("FV 20/12/2026", K1, 50, A), inv("FV 20/12/2026", K2, 50, A)])[:2] == (l, UWAGA)
    # ten sam wpis dwa razy w rejestrze (ten sam KSeF) -> normalnie
    assert run(l, [inv("FV 20/12/2026", K1, 50, A)] * 2)[1] == DOPISANO
    # faktura dopasowana po numerze, ale bez KSeF -> bez zmian, bez zapasu po kwocie
    l = ln(5000, "FV 20/12/2026")
    assert run(l, [inv("FV 20/12/2026", None, 50, A), inv("FV 19/12/2026", K2, 50, A)])[:2] == (l, UWAGA)
    # obcy numer KSeF w tytule (np. z poprzedniej wersji programu) -> bez zmian
    l = ln(12300, f"{K4}|FV 15/12/2026")
    assert run(l)[:2] == (l, UWAGA)
    # pełny tytuł: dopisany numer wypycha ostatnią linię opisu -> uwaga
    new, st, msg = run(ln(12300, "FV 15/12/2026|linia2|linia3|linia4"))
    assert st == UWAGA and title(new) == [K1, "FV 15/12/2026", "linia2", "linia3"] and "linia4" in msg, new
    # więcej niż 4 faktury -> bez zmian
    five = [inv(f"FV {n}/12/2026", f"1111111111-2026120{n}-AAAAAAAAAAAA-0{n}", 1, A) for n in range(1, 6)]
    l = ln(500, "FV 1/12/2026 FV 2/12/2026 FV 3/12/2026 FV 4/12/2026 FV 5/12/2026")
    assert run(l, five)[:2] == (l, UWAGA)
    # cudzysłów w nazwie (jak w prawdziwej paczce z Betterfly) - odczytany poprawnie
    l = ln(12300, "FV 15/12/2026|||").replace('"FIRMA"', '""ABC" JAN NOWAK ul|. Polna 1||"')
    new, st, _ = run(l)
    assert st == DOPISANO and title(new)[0] == K1 and new.replace(K1 + "|", "").replace("2026||", "2026|||") == l, new
    # ... ale z przecinkiem w środku pola przesuwają się - uwaga zamiast cichego pominięcia
    l = ln(12300, "FV 15/12/2026").replace('"FIRMA"', '""ABC, X" JAN NOWAK"')
    assert run(l)[:2] == (l, UWAGA)
    # brakujące / puste pola w odpowiedzi API nie wywracają programu
    assert run(ln(100, "x"), [{"Number": None, "GrossTotal": None}, {}])[1] == UWAGA


def test_convert():
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "paczka.txt"
        p.write_bytes((ln(12300, "Zapłata FV 15/12/2026") + ln(777, "nic") + ln(1, "/TI/x", "71")).encode("cp1250"))
        dst, report = core.convert(p, BASE)
        assert dst.name == "paczka_ksef.txt" and K1 in dst.read_bytes().decode("cp1250")
        assert [(r[2], r[4]) for r in report] == [(DOPISANO, True), (UWAGA, False)], report


def test_fetch():
    pages = {0: [{"Id": n} for n in range(50)], 50: [{"Id": n} for n in range(50, 80)], 80: []}
    calls = []

    def fake(req, timeout):
        skip = int(req.full_url.split("%24skip=")[1].split("&")[0])
        calls.append(skip)
        return io.BytesIO(json.dumps(pages[skip]).encode())
    orig, urllib.request.urlopen = urllib.request.urlopen, fake
    try:
        assert len(core.fetch_invoices("t", "2026-01-01")) == 80 and calls == [0, 50, 80], calls
        pages[50] = pages[0]  # serwer ignoruje $skip
        pages[100] = pages[0]
        try:
            core.fetch_invoices("t", "2026-01-01")
            raise AssertionError("powinien być błąd")
        except RuntimeError:
            pass
    finally:
        urllib.request.urlopen = orig


def test_fetch_until():
    from datetime import date
    seen = []

    def fake(req, timeout):
        seen.append(urllib.parse.unquote_plus(req.full_url))
        return io.BytesIO(b"[]")
    orig, urllib.request.urlopen = urllib.request.urlopen, fake
    try:
        core.fetch_invoices("t", date(2026, 6, 12), until=date(2026, 12, 9))
        core.fetch_invoices("t", date(2026, 6, 12))
    finally:
        urllib.request.urlopen = orig
    assert "IssueDate ge datetime'2026-06-12' and IssueDate lt datetime'2026-12-10'" in seen[0], seen[0]
    assert " and " not in seen[1].split("$filter=")[1].split("&")[0], seen[1]


if __name__ == "__main__":
    test()
    test_convert()
    test_fetch()
    test_fetch_until()
    print("Test OK")
