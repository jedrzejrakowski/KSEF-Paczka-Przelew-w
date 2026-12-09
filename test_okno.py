"""Test okna bez ekranu: klucz, zakres dat, pełny przebieg z udawanym Betterfly, błąd. Uruchom: python test_okno.py"""
import os, sys, tempfile, time, urllib.error
from datetime import date
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
TMP = tempfile.mkdtemp()
os.environ["APPDATA"] = TMP  # klucz testowy nie trafia do prawdziwego profilu

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

import betterfly_ksef_przelewy as core
import ksef_przelewy_okno as okno
import test_ksef as T


def czekaj(w):
    for _ in range(100):
        QTest.qWait(30)
        if w.start.isEnabled():
            return


def polacz(w, odpowiedz):
    """Zapis klucza z udawaną odpowiedzią Betterfly na prośbę o token; zwraca tekst kafla klucza."""
    def token(cid, sec):
        time.sleep(0.05)
        if isinstance(odpowiedz, Exception):
            raise odpowiedz
        return "tok"
    core.get_token = token
    w.karta_klucza._zapisz()
    assert w.k_klucz.wartosc.text() == "Łączę z Betterfly…"
    for _ in range(100):
        QTest.qWait(20)
        if w.polaczenie is not None:
            break
    return w.k_klucz.wartosc.text()


def test():
    app = QApplication.instance() or QApplication([])
    stary_token = core.get_token
    core.get_token = lambda c, s: "tok"  # test nie łączy się z prawdziwym Betterfly
    w = okno.App()
    w.show()
    # klucz: pusty zapis nie zamyka arkusza, poprawny zapisuje
    w.pokaz_klucz()
    w.karta_klucza._zapisz()
    assert w.ark_klucz.isVisible() and w.tresc.graphicsEffect() is not None
    w.karta_klucza.cid.setText("id-1")
    w.karta_klucza.sec.setText("tajny")
    assert polacz(w, PermissionError("Betterfly odrzucił klucz API. Sprawdź Client ID i Client Secret.")) \
        == "Klucz odrzucony" and "Client Secret" in w.k_klucz.toolTip()
    assert not w.ark_klucz.isVisible() and w.tresc.graphicsEffect() is None
    assert w.klucz == ("id-1", "tajny") and okno.load_key() == {"id": "id-1", "secret": "tajny"}
    assert polacz(w, urllib.error.URLError("offline")) == "Brak połączenia" and "internet" in w.k_klucz.toolTip()
    assert polacz(w, None) == "Połączono z Betterfly"
    w._wynik_polaczenia(("stary", "klucz"), "Brak połączenia z Betterfly.")  # spóźniony wynik starego klucza
    assert w.polaczenie is True
    # daty: szybki zakres, ręczne pola, zła data, klik w kalendarz
    w.pokaz_daty()
    w.karta_dat._szybki(3)
    assert w.karta_dat.do == date.today() and w.karta_dat.od == okno.minus_miesiace(date.today(), 3)
    w.karta_dat.pole_od.setText("31.02.2026")
    assert not w.karta_dat._z_pol()
    w.karta_dat.pole_od.setText("01.07.2026")
    w.karta_dat.pole_do.setText("30.11.2026")
    assert w.karta_dat._z_pol()
    w.karta_dat.lewy.wybrano.emit(date(2026, 7, 15))
    w.karta_dat.zastosuj.emit(w.karta_dat.od, w.karta_dat.do)
    assert (w.od, w.do) == (date(2026, 7, 15), date(2026, 11, 30)) and not w.ark_daty.isVisible()
    # przebieg w osobnym wątku z udawanym Betterfly
    paczka = Path(TMP) / "paczka.txt"
    paczka.write_bytes((T.ln(12300, "Zapłata FV 15/12/2026") + T.ln(777, "nic")).encode("cp1250"))
    w.ustaw_plik(str(paczka))
    zapytanie = {}

    def pobierz(token, od, until=None):
        zapytanie["daty"] = (od, until)
        time.sleep(0.1)
        return T.BASE
    stare = core.get_token, core.fetch_invoices
    core.get_token, core.fetch_invoices = (lambda c, s: "tok"), pobierz
    try:
        w.uruchom()
        assert not w.start.isEnabled()
        czekaj(w)
        assert w.strony.currentIndex() == 1 and zapytanie["daty"] == (date(2026, 7, 15), date(2026, 11, 30))
        assert (Path(TMP) / "paczka_ksef.txt").exists() and "dopisany w 1 z 2" in w.raport, w.raport
        # zły plik -> strona błędu
        zly = Path(TMP) / "zly.txt"
        zly.write_text("cokolwiek")
        w.ustaw_plik(str(zly))
        w.uruchom()
        czekaj(w)
        assert w.strony.currentIndex() == 2 and "Elixir" in w.blad_tekst.text()
    finally:
        core.get_token, core.fetch_invoices = stare
        core.get_token = stary_token
    assert okno.krotko(core.DOPISANO, "MPP: FV 1 → 123-X") == "MPP · FV 1"
    assert okno.krotko(core.DOPISANO, "A → K1, B → K2; uwaga") == "A, B; uwaga"
    w.close()


if __name__ == "__main__":
    test()
    print("Test okna OK")
