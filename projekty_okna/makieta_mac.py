"""Makieta okna KSeF-przelewy w stylu macOS: kolorowe ikony, wykres, mało tekstu. Tylko PySide6 (LGPL).

pip install PySide6
python makieta_mac.py [zrzut.png]           okno główne
python makieta_mac.py klucz [zrzut.png]     okno klucza API nad oknem głównym
python makieta_mac.py daty [zrzut.png]      wybór zakresu dat faktur
"""
import sys

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (QBrush, QColor, QFont, QFontDatabase, QLinearGradient, QPainter, QPainterPath, QPen,
                           QPixmap)
from PySide6.QtWidgets import QApplication, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QVBoxLayout, QWidget

# Kolory systemowe Apple
NIEBIESKI, FIOLET, POMARANCZ, ZIELONY, SZARY, CZERWONY, ZOLTY = (
    "#0a84ff", "#bf5af2", "#ff9f0a", "#30d158", "#8e8e93", "#ff5f57", "#febc2e")
TEKST, TEKST2 = "#1d1d1f", "#86868b"
RAPORT = [  # status, odbiorca, krótko, kwota
    ("ok", "ORLEN S.A.", "FV/11/0345", "1 234,56 zł"),
    ("ok", "TAURON Sprzedaż", "F/2026/8812", "412,30 zł"),
    ("juz", "Biuro Rachunkowe Abc", "numer był już w tytule", "615,00 zł"),
    ("uwaga", "Kowalski Transport", "pasuje tylko kwota", "2 890,00 zł"),
    ("ok", "Leasing Polska S.A.", "MPP · L/2026/11/77", "1 845,27 zł"),
    ("uwaga", "Media Expert", "brak faktury w KSeF", "129,99 zł"),
]
STATUS = {"ok": (ZIELONY, "✓"), "juz": (SZARY, "="), "uwaga": (POMARANCZ, "!")}


def krój():
    rodziny = set(QFontDatabase.families())
    return next((f for f in ("SF Pro Text", "Segoe UI Variable Text", "Inter", "Segoe UI") if f in rodziny), "Sans")


F = None


def font(rozmiar, waga=QFont.Normal):
    f = QFont(F)
    f.setPixelSize(rozmiar)
    f.setWeight(waga)
    return f


class Ikona(QWidget):
    """Kolorowy zaokrąglony kwadrat z prostym białym rysunkiem (jak ikony w Ustawieniach macOS)."""

    def __init__(self, kolor, rysunek, rozmiar=40):
        super().__init__()
        self.kolor, self.rysunek = QColor(kolor), rysunek
        self.setFixedSize(rozmiar, rozmiar)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        s = self.width()
        g = QLinearGradient(0, 0, 0, s)
        g.setColorAt(0, self.kolor.lighter(118))
        g.setColorAt(1, self.kolor)
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(QRectF(0, 0, s, s), s * 0.25, s * 0.25)
        p.setPen(QPen(QColor("white"), s * 0.07, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        u = s / 10
        if self.rysunek == "klucz":
            p.drawEllipse(QPointF(3.6 * u, 5 * u), 1.6 * u, 1.6 * u)
            p.drawLine(QPointF(5.2 * u, 5 * u), QPointF(8 * u, 5 * u))
            p.drawLine(QPointF(7.2 * u, 5 * u), QPointF(7.2 * u, 6.4 * u))
        elif self.rysunek == "plik":
            path = QPainterPath(QPointF(3 * u, 2.2 * u))
            for x, y in ((5.8, 2.2), (7.2, 3.6), (7.2, 7.8), (3, 7.8), (3, 2.2)):
                path.lineTo(x * u, y * u)
            p.drawPath(path)
            p.drawLine(QPointF(4.2 * u, 5 * u), QPointF(6 * u, 5 * u))
            p.drawLine(QPointF(4.2 * u, 6.4 * u), QPointF(6 * u, 6.4 * u))
        elif self.rysunek == "kalendarz":
            p.drawRoundedRect(QRectF(2.6 * u, 3 * u, 4.8 * u, 4.6 * u), u * 0.6, u * 0.6)
            p.drawLine(QPointF(2.6 * u, 4.5 * u), QPointF(7.4 * u, 4.5 * u))
            p.drawLine(QPointF(4 * u, 2.2 * u), QPointF(4 * u, 3.4 * u))
            p.drawLine(QPointF(6 * u, 2.2 * u), QPointF(6 * u, 3.4 * u))
        elif self.rysunek == "logo":
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("white"))
            p.setFont(font(int(s * 0.42), QFont.Bold))
            p.setPen(QColor("white"))
            p.drawText(QRectF(0, 0, s, s), Qt.AlignCenter, "K")


class Kolko(QWidget):
    """Wykres pierścieniowy: ile przelewów dopisano, ile już było, ile do sprawdzenia."""

    def __init__(self, czesci, srodek, podpis):
        super().__init__()
        self.czesci, self.srodek, self.podpis = czesci, srodek, podpis
        self.setFixedSize(150, 150)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(12, 12, 126, 126)
        p.setPen(QPen(QColor("#ececf0"), 16))
        p.drawEllipse(r)
        suma, kat = sum(n for _, n in self.czesci), 90 * 16
        for kolor, n in self.czesci:
            dl = -int(360 * 16 * n / suma)
            p.setPen(QPen(QColor(kolor), 16, Qt.SolidLine, Qt.FlatCap))
            p.drawArc(r, kat, dl + 3 * 16)
            kat += dl
        p.setPen(QColor(TEKST))
        p.setFont(font(34, QFont.Bold))
        p.drawText(QRectF(0, 40, 150, 46), Qt.AlignCenter, self.srodek)
        p.setPen(QColor(TEKST2))
        p.setFont(font(12))
        p.drawText(QRectF(0, 84, 150, 20), Qt.AlignCenter, self.podpis)


class Karta(QWidget):
    """Białe pole z zaokrągleniem i delikatnym cieniem."""

    def __init__(self, tlo="#ffffff", promien=14):
        super().__init__()
        self.tlo, self.promien = QColor(tlo), promien

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -2)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 14))
        p.drawRoundedRect(r.translated(0, 1.5), self.promien, self.promien)
        p.setBrush(self.tlo)
        p.drawRoundedRect(r, self.promien, self.promien)


class Przycisk(QWidget):
    def __init__(self, tekst, gradient=True, wysokosc=50, kolor=None):
        super().__init__()
        self.tekst, self.gradient, self.kolor = tekst, gradient, kolor
        self.setFixedHeight(wysokosc)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())
        if self.kolor:
            p.setBrush(QColor(self.kolor))
        elif self.gradient:
            g = QLinearGradient(0, 0, r.width(), 0)
            g.setColorAt(0, QColor(NIEBIESKI))
            g.setColorAt(1, QColor(FIOLET))
            p.setBrush(g)
        else:
            p.setBrush(QColor("#e8e8ed"))
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        p.setPen(QColor("white" if self.gradient or self.kolor else NIEBIESKI))
        p.setFont(font(16 if self.gradient and not self.kolor else 13, QFont.DemiBold))
        p.drawText(r, Qt.AlignCenter, self.tekst)


def etykieta(tekst, rozmiar=13, kolor=TEKST, waga=QFont.Normal):
    e = QLabel(tekst)
    e.setFont(font(rozmiar, waga))
    e.setStyleSheet(f"color:{kolor}; background:transparent")
    return e


class Okno(QWidget):
    def __init__(self):
        super().__init__()
        self.resize(860, 820)
        uk = QVBoxLayout(self)
        uk.setContentsMargins(28, 52, 28, 26)
        uk.setSpacing(16)

        # nagłówek: logo + nazwa
        g = QHBoxLayout()
        g.setSpacing(14)
        g.addWidget(Ikona(NIEBIESKI, "logo", 52))
        t = QVBoxLayout()
        t.setSpacing(0)
        t.addWidget(etykieta("Numery KSeF", 24, waga=QFont.Bold))
        t.addWidget(etykieta("do paczki przelewów z Betterfly", 13, TEKST2))
        g.addLayout(t, 1)
        uk.addLayout(g)

        # trzy kafle ustawień
        kafle = QHBoxLayout()
        kafle.setSpacing(12)
        for kolor, rys, tytul, wartosc, znak in (
                (FIOLET, "klucz", "Klucz API", "Zapisany", "✓"),
                (POMARANCZ, "plik", "Paczka · 6 przelewów", "paczka_12-09.txt", "›"),
                (NIEBIESKI, "kalendarz", "Faktury od – do", "12.06 – 09.12.2026", "›")):
            k = Karta()
            k.setFixedHeight(76)
            kl = QHBoxLayout(k)
            kl.setContentsMargins(14, 10, 14, 10)
            kl.setSpacing(12)
            kl.addWidget(Ikona(kolor, rys, 40))
            tx = QVBoxLayout()
            tx.setSpacing(1)
            tx.addWidget(etykieta(tytul, 11, TEKST2))
            tx.addWidget(etykieta(wartosc, 14, waga=QFont.DemiBold))
            kl.addLayout(tx, 1)
            kl.addWidget(etykieta(znak, 18, ZIELONY if znak == "✓" else "#c7c7cc", QFont.Bold))
            kafle.addWidget(k)
        uk.addLayout(kafle)

        uk.addWidget(Przycisk("Dodaj numery KSeF"))

        # wynik: wykres + liczby
        wyn = Karta()
        wl = QHBoxLayout(wyn)
        wl.setContentsMargins(20, 14, 24, 14)
        wl.setSpacing(24)
        wl.addWidget(Kolko([(ZIELONY, 3), (SZARY, 1), (POMARANCZ, 2)], "3/6", "dopisano"))
        liczby = QGridLayout()
        liczby.setHorizontalSpacing(12)
        liczby.setVerticalSpacing(10)
        for i, (kolor, znak, n, opis) in enumerate(((ZIELONY, "✓", 3, "Dopisano"), (SZARY, "=", 1, "Już było"),
                                                    (POMARANCZ, "!", 2, "Do sprawdzenia"))):
            kropka = etykieta(znak, 13, "white", QFont.Bold)
            kropka.setAlignment(Qt.AlignCenter)
            kropka.setFixedSize(26, 26)
            kropka.setStyleSheet(f"color:white; background:{kolor}; border-radius:13px")
            liczby.addWidget(kropka, i, 0)
            liczby.addWidget(etykieta(str(n), 22, kolor, QFont.Bold), i, 1)
            liczby.addWidget(etykieta(opis, 14, TEKST), i, 2)
        liczby.setColumnStretch(3, 1)
        wl.addLayout(liczby, 1)
        pr = QVBoxLayout()
        pr.addStretch(1)
        plik = Przycisk("Pokaż plik", gradient=False, wysokosc=36)
        plik.setFixedWidth(130)
        pr.addWidget(plik)
        wl.addLayout(pr)
        uk.addWidget(wyn)

        # lista przelewów
        lista = Karta()
        ll = QVBoxLayout(lista)
        ll.setContentsMargins(8, 8, 8, 8)
        ll.setSpacing(2)
        for st, kto, krotko, kwota in RAPORT:
            kolor, znak = STATUS[st]
            w = QWidget()
            w.setAttribute(Qt.WA_StyledBackground)
            w.setStyleSheet("background:#fff6e8; border-radius:10px" if st == "uwaga" else "background:transparent")
            r = QHBoxLayout(w)
            r.setContentsMargins(10, 6, 12, 6)
            r.setSpacing(12)
            k = etykieta(znak, 13, "white", QFont.Bold)
            k.setAlignment(Qt.AlignCenter)
            k.setFixedSize(28, 28)
            k.setStyleSheet(f"color:white; background:{kolor}; border-radius:14px")
            r.addWidget(k)
            tx = QVBoxLayout()
            tx.setSpacing(0)
            tx.addWidget(etykieta(kto, 14, waga=QFont.DemiBold))
            tx.addWidget(etykieta(krotko, 12, POMARANCZ if st == "uwaga" else TEKST2))
            r.addLayout(tx, 1)
            r.addWidget(etykieta(kwota, 14, waga=QFont.DemiBold))
            ll.addWidget(w)
        uk.addWidget(lista, 1)

    def paintEvent(self, _):
        """Tło okna i pasek tytułu w stylu macOS (okno bez ramki systemowej)."""
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        g = QLinearGradient(0, 0, 0, self.height())
        g.setColorAt(0, QColor("#f7f8fc"))
        g.setColorAt(1, QColor("#eef0fb"))
        p.fillRect(self.rect(), g)
        for i, kolor in enumerate((CZERWONY, ZOLTY, "#28c840")):
            p.setPen(QPen(QColor(kolor).darker(112), 0.8))
            p.setBrush(QColor(kolor))
            p.drawEllipse(QPointF(22 + i * 20, 20), 6, 6)
        p.setPen(QColor(TEKST2))
        p.setFont(font(13, QFont.DemiBold))
        p.drawText(QRectF(0, 8, self.width(), 24), Qt.AlignCenter, "KSeF-przelewy")


def na_pulpicie(wnetrze):
    """Tylko do zrzutu: okno z zaokrąglonymi rogami i cieniem na kolorowej tapecie."""
    dpr = wnetrze.devicePixelRatio()
    w, h, m = wnetrze.width() / dpr, wnetrze.height() / dpr, 44
    obraz = QPixmap(int((w + 2 * m) * dpr), int((h + 2 * m) * dpr))
    obraz.setDevicePixelRatio(dpr)
    p = QPainter(obraz)
    p.setRenderHint(QPainter.Antialiasing)
    g = QLinearGradient(0, 0, w + 2 * m, h + 2 * m)
    for poz, kolor in ((0, "#7aa7ff"), (0.5, "#b78cf2"), (1, "#ffb38a")):
        g.setColorAt(poz, QColor(kolor))
    p.fillRect(QRectF(0, 0, w + 2 * m, h + 2 * m), g)
    for i in range(24, 0, -1):
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 4))
        p.drawRoundedRect(QRectF(m - i, m - i + 12, w + 2 * i, h + 2 * i), 12 + i, 12 + i)
    okno = QPainterPath()
    okno.addRoundedRect(QRectF(m, m, w, h), 12, 12)
    p.setClipPath(okno)
    p.drawPixmap(int(m), int(m), wnetrze)
    p.end()
    return obraz


class Przelacznik(QWidget):
    """Przełącznik jak w macOS (włączony: zielony)."""

    def __init__(self, wlaczony=True):
        super().__init__()
        self.wlaczony = wlaczony
        self.setFixedSize(42, 24)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(ZIELONY if self.wlaczony else "#e5e5ea"))
        p.drawRoundedRect(QRectF(0, 0, 42, 24), 12, 12)
        p.setBrush(QColor("white"))
        p.drawEllipse(QPointF(30 if self.wlaczony else 12, 12), 10, 10)


def pole(tekst, ukryj=False, aktywne=False):
    e = QLineEdit(tekst)
    e.setFont(font(14))
    if ukryj:
        e.setEchoMode(QLineEdit.Password)
    obwodka = f"2px solid {NIEBIESKI}" if aktywne else "1px solid #d2d2d7"
    e.setStyleSheet(f"QLineEdit{{background:white; border:{obwodka}; border-radius:9px; padding:8px 10px;"
                    f" color:{TEKST}}}")
    e.setFixedHeight(40)
    return e


class OknoKlucza(QWidget):
    """Arkusz z kluczem API: pokazuje się przy pierwszym uruchomieniu i po kliknięciu kafla „Klucz API”."""

    def __init__(self):
        super().__init__()
        self.setFixedWidth(440)
        self.setAttribute(Qt.WA_StyledBackground)
        self.setStyleSheet("OknoKlucza{background:#fbfbfd}")
        uk = QVBoxLayout(self)
        uk.setContentsMargins(30, 26, 30, 24)
        uk.setSpacing(6)
        ik = Ikona(FIOLET, "klucz", 56)
        uk.addWidget(ik, 0, Qt.AlignHCenter)
        uk.addSpacing(6)
        t = etykieta("Klucz API Betterfly", 18, waga=QFont.Bold)
        t.setAlignment(Qt.AlignCenter)
        uk.addWidget(t)
        g = etykieta("Ustawienia  ›  Konto i profil  ›  Publiczne API", 12, TEKST2)
        g.setAlignment(Qt.AlignCenter)
        uk.addWidget(g)
        uk.addSpacing(14)
        uk.addWidget(etykieta("Client ID", 12, TEKST2, QFont.DemiBold))
        uk.addWidget(pole("3f9a1c2e-77b0-4d1e-9a51-0c2d8e6f1b44", aktywne=True))
        uk.addSpacing(6)
        uk.addWidget(etykieta("Client Secret", 12, TEKST2, QFont.DemiBold))
        uk.addWidget(pole("x" * 28, ukryj=True))
        uk.addSpacing(10)
        z = QHBoxLayout()
        z.addWidget(etykieta("Zapamiętaj na tym komputerze", 14))
        z.addStretch(1)
        z.addWidget(Przelacznik())
        uk.addLayout(z)
        uk.addWidget(etykieta("Klucz jest zaszyfrowany i działa tylko na Twoim koncie Windows.", 11, TEKST2))
        uk.addSpacing(16)
        b = QHBoxLayout()
        b.setSpacing(10)
        b.addWidget(Przycisk("Anuluj", gradient=False, wysokosc=40))
        b.addWidget(Przycisk("Zapisz", wysokosc=40, kolor=NIEBIESKI))
        uk.addLayout(b)


class Miesiac(QWidget):
    """Kartka kalendarza z zaznaczonym zakresem dat (początek i koniec w kółkach)."""
    NAZWY = ["Styczeń", "Luty", "Marzec", "Kwiecień", "Maj", "Czerwiec", "Lipiec", "Sierpień", "Wrzesień",
             "Październik", "Listopad", "Grudzień"]

    def __init__(self, rok, miesiac, od, do):
        super().__init__()
        self.rok, self.miesiac, self.od, self.do = rok, miesiac, od, do
        self.setFixedSize(252, 246)

    def paintEvent(self, _):
        import calendar
        from datetime import date
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QColor(TEKST))
        p.setFont(font(14, QFont.Bold))
        p.drawText(QRectF(0, 0, 252, 24), Qt.AlignCenter, f"{self.NAZWY[self.miesiac - 1]} {self.rok}")
        p.setFont(font(11, QFont.DemiBold))
        p.setPen(QColor(TEKST2))
        for i, d in enumerate(("Pn", "Wt", "Śr", "Cz", "Pt", "So", "Nd")):
            p.drawText(QRectF(i * 36, 30, 36, 18), Qt.AlignCenter, d)
        for r, tydzien in enumerate(calendar.Calendar().monthdatescalendar(self.rok, self.miesiac)):
            y = 54 + r * 32
            for c, dzien in enumerate(tydzien):
                if dzien.month != self.miesiac:
                    continue
                x = c * 36
                w_zakresie = self.od <= dzien <= self.do
                if w_zakresie:  # pasek zakresu
                    lewo = x + (18 if dzien == self.od else 0)
                    prawo = x + (18 if dzien == self.do else 36)
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor("#dcebff"))
                    p.drawRect(QRectF(lewo, y + 2, prawo - lewo, 28))
                krancowy = dzien in (self.od, self.do)
                if krancowy:
                    p.setBrush(QColor(NIEBIESKI))
                    p.drawEllipse(QPointF(x + 18, y + 16), 14, 14)
                dzis = dzien == date(2026, 12, 9)
                p.setPen(QColor("white" if krancowy else (NIEBIESKI if w_zakresie else TEKST)))
                p.setFont(font(13, QFont.Bold if krancowy or dzis else QFont.Normal))
                p.drawText(QRectF(x, y, 36, 32), Qt.AlignCenter, str(dzien.day))


class OknoDat(QWidget):
    """Arkusz wyboru zakresu dat: szybkie zakresy, dwie kartki kalendarza, pola Od i Do."""

    def __init__(self):
        super().__init__()
        from datetime import date
        self.setFixedWidth(600)
        self.setAttribute(Qt.WA_StyledBackground)
        self.setStyleSheet("OknoDat{background:#fbfbfd}")
        uk = QVBoxLayout(self)
        uk.setContentsMargins(28, 22, 28, 22)
        uk.setSpacing(12)
        g = QHBoxLayout()
        g.setSpacing(12)
        g.addWidget(Ikona(NIEBIESKI, "kalendarz", 40))
        t = QVBoxLayout()
        t.setSpacing(0)
        t.addWidget(etykieta("Faktury z okresu", 18, waga=QFont.Bold))
        t.addWidget(etykieta("data wystawienia w rejestrze VAT zakupu", 12, TEKST2))
        g.addLayout(t, 1)
        uk.addLayout(g)
        szybkie = QHBoxLayout()
        szybkie.setSpacing(6)
        for tekst, wybrany in (("Ten miesiąc", False), ("3 mies.", False), ("6 mies.", True), ("12 mies.", False),
                               ("Ten rok", False), ("Własny", False)):
            e = etykieta(tekst, 12, "white" if wybrany else TEKST, QFont.DemiBold)
            e.setAlignment(Qt.AlignCenter)
            e.setFixedHeight(30)
            e.setStyleSheet(f"color:{'white' if wybrany else TEKST}; background:{NIEBIESKI if wybrany else '#ececf0'};"
                            " border-radius:15px; padding:0 12px")
            szybkie.addWidget(e)
        szybkie.addStretch(1)
        uk.addLayout(szybkie)
        od, do = date(2026, 6, 12), date(2026, 12, 9)
        kal = QHBoxLayout()
        kal.setSpacing(40)
        kal.addWidget(Miesiac(2026, 6, od, do))
        kal.addWidget(Miesiac(2026, 12, od, do))
        uk.addLayout(kal)
        pola = QHBoxLayout()
        pola.setSpacing(10)
        for nazwa, wartosc, aktywne in (("Od", "12.06.2026", True), ("Do", "09.12.2026", False)):
            k = QVBoxLayout()
            k.setSpacing(4)
            k.addWidget(etykieta(nazwa, 12, TEKST2, QFont.DemiBold))
            k.addWidget(pole(wartosc, aktywne=aktywne))
            pola.addLayout(k)
            if nazwa == "Od":
                strz = etykieta("→", 18, TEKST2)
                strz.setAlignment(Qt.AlignBottom)
                pola.addWidget(strz)
        uk.addLayout(pola)
        uk.addWidget(etykieta("181 dni", 12, TEKST2))
        uk.addSpacing(6)
        b = QHBoxLayout()
        b.setSpacing(10)
        b.addStretch(1)
        for w in (Przycisk("Anuluj", gradient=False, wysokosc=40), Przycisk("Zastosuj", wysokosc=40, kolor=NIEBIESKI)):
            w.setFixedWidth(150)
            b.addWidget(w)
        uk.addLayout(b)


def z_arkuszem(tlo, arkusz):
    """Tylko do zrzutu: rozmyte okno główne, nad nim arkusz klucza (jak arkusze w macOS)."""
    dpr = tlo.devicePixelRatio()
    w, h = tlo.width() / dpr, tlo.height() / dpr
    maly = tlo.scaled(int(tlo.width() / 10), int(tlo.height() / 10), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    rozmyte = maly.scaled(tlo.width(), tlo.height(), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    rozmyte.setDevicePixelRatio(dpr)
    wynik = QPixmap(tlo.size())
    wynik.setDevicePixelRatio(dpr)
    p = QPainter(wynik)
    p.setRenderHint(QPainter.Antialiasing)
    p.drawPixmap(0, 0, rozmyte)
    p.fillRect(QRectF(0, 0, w, h), QColor(30, 30, 50, 70))
    p.drawPixmap(QRectF(0, 0, w, 40), tlo, QRectF(0, 0, tlo.width(), 40 * dpr))  # pasek tytułu ostry
    aw, ah = arkusz.width() / arkusz.devicePixelRatio(), arkusz.height() / arkusz.devicePixelRatio()
    x, y = (w - aw) / 2, max(60, min(120, (h - ah) / 2))
    for i in range(20, 0, -1):
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 6))
        p.drawRoundedRect(QRectF(x - i, y - i + 10, aw + 2 * i, ah + 2 * i), 16 + i, 16 + i)
    sciezka = QPainterPath()
    sciezka.addRoundedRect(QRectF(x, y, aw, ah), 16, 16)
    p.setClipPath(sciezka)
    p.drawPixmap(int(x), int(y), arkusz)
    p.end()
    return wynik


if __name__ == "__main__":
    app = QApplication(sys.argv)
    F = krój()
    argumenty = sys.argv[1:]
    tryb = argumenty[0] if argumenty and argumenty[0] in ("klucz", "daty") else ""
    if tryb:
        argumenty = argumenty[1:]
    okno = Okno()
    okno.setWindowFlag(Qt.FramelessWindowHint)
    okno.show()
    arkusz = {"klucz": OknoKlucza, "daty": OknoDat}.get(tryb, QWidget)()
    if tryb:
        arkusz.show()

    def zrzut():
        obraz = okno.grab()
        if tryb:
            obraz = z_arkuszem(obraz, arkusz.grab())
        na_pulpicie(obraz).save(argumenty[0])
        app.quit()

    if argumenty:
        QTimer.singleShot(800, zrzut)
    app.exec()
