"""Makieta okna KSeF-przelewy w Qt (PySide6) ze stylem Windows 11 (Fluent).

pip install PySide6-Fluent-Widgets
python makieta_qt.py [jasny|ciemny] [zrzut.png]
"""
import sys

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication, QHBoxLayout, QHeaderView, QTableWidgetItem, QVBoxLayout, QWidget
from qfluentwidgets import (BodyLabel, CaptionLabel, CardWidget, ComboBox, FluentIcon as FI, IconWidget,
                            InfoBar, InfoBarIcon, InfoBarPosition, PrimaryPushButton, PushButton, StrongBodyLabel,
                            SubtitleLabel, TableWidget, Theme, TitleLabel, TransparentToolButton, setTheme,
                            setThemeColor)

RAPORT = [
    ("dopisano", "ORLEN S.A.", "1 234,56 zł", "FV/11/0345 → 5260009703-20261114-1A2B3C4D5E6F-7A"),
    ("dopisano", "TAURON Sprzedaż sp. z o.o.", "412,30 zł", "F/2026/8812 → 6762240990-20261120-0F1E2D3C4B5A-11"),
    ("juz", "Biuro Rachunkowe Abc", "615,00 zł", "Numer KSeF był już w tytule."),
    ("uwaga", "Kowalski Transport", "2 890,00 zł", "Dopasowane tylko po kwocie (FV 12/2026). Sprawdź."),
    ("dopisano", "Leasing Polska S.A.", "1 845,27 zł", "MPP: L/2026/11/77 → 5272523080-20261105-ABCDEF123456-3C"),
    ("uwaga", "Media Expert", "129,99 zł", "Brak faktury z numerem KSeF dla tego rachunku. Uzupełnij ręcznie."),
]
STATUS = {"dopisano": ("Dopisano", "#0f7b0f", "#6ccb5f"), "juz": ("Już był", "#5f5f5f", "#9d9d9d"),
          "uwaga": ("Sprawdź", "#9d5d00", "#fce100")}


def wiersz_karty(ikona, tytul, opis, *prawe):
    """Karta w stylu Ustawień Windows 11: ikona, tytuł z opisem, kontrolki po prawej."""
    karta = CardWidget()
    uk = QHBoxLayout(karta)
    uk.setContentsMargins(16, 12, 16, 12)
    uk.setSpacing(14)
    iw = IconWidget(ikona)
    iw.setFixedSize(20, 20)
    uk.addWidget(iw)
    teksty = QVBoxLayout()
    teksty.setSpacing(0)
    teksty.addWidget(BodyLabel(tytul))
    teksty.addWidget(CaptionLabel(opis))
    uk.addLayout(teksty, 1)
    for w in prawe:
        uk.addWidget(w)
    return karta


class Okno(QWidget):
    def __init__(self, ciemny):
        super().__init__()
        self.ciemny = ciemny
        self.setWindowTitle("Numery KSeF w paczce przelewów")
        self.resize(960, 760)
        self.setStyleSheet(f"Okno{{background:{'#202020' if ciemny else '#f3f3f3'}}}")
        uk = QVBoxLayout(self)
        uk.setContentsMargins(36, 28, 36, 28)
        uk.setSpacing(6)

        uk.addWidget(TitleLabel("Numery KSeF w paczce przelewów"))
        uk.addWidget(CaptionLabel("Dopisuje numery z rejestru VAT zakupu w Betterfly do tytułów przelewów · wersja 1.2"))
        uk.addSpacing(14)

        uk.addWidget(StrongBodyLabel("Ustawienia"))
        uk.addWidget(wiersz_karty(FI.FINGERPRINT, "Klucz API Betterfly", "Zapisany na tym komputerze (zaszyfrowany)",
                                  PushButton("Zmień")))
        plik = PushButton(FI.FOLDER, "Wybierz plik…")
        uk.addWidget(wiersz_karty(FI.DOCUMENT, "Paczka przelewów", "paczka_2026-12-09.txt · 6 przelewów · 7 127,12 zł",
                                  plik))
        okres = ComboBox()
        okres.addItems(["z ostatnich 3 miesięcy", "z ostatnich 6 miesięcy", "z ostatnich 12 miesięcy", "od daty…"])
        okres.setCurrentIndex(1)
        okres.setMinimumWidth(210)
        uk.addWidget(wiersz_karty(FI.CALENDAR, "Faktury do dopasowania", "Rejestr VAT zakupu w Betterfly", okres))
        uk.addSpacing(10)

        dol = QHBoxLayout()
        start = PrimaryPushButton(FI.PLAY, "Dodaj numery KSeF")
        start.setFixedHeight(38)
        start.setMinimumWidth(220)
        dol.addWidget(start)
        dol.addStretch(1)
        dol.addWidget(PushButton(FI.FOLDER, "Pokaż gotowy plik"))
        dol.addWidget(TransparentToolButton(FI.COPY))
        uk.addLayout(dol)
        uk.addSpacing(14)

        uk.addWidget(StrongBodyLabel("Wynik"))
        uk.addWidget(InfoBar(InfoBarIcon.WARNING, "Dopisano 3 z 6 przelewów",
                             "2 przelewy do sprawdzenia — popraw je w banku przed podpisaniem paczki.",
                             isClosable=False, duration=-1, position=InfoBarPosition.NONE, parent=self))
        tab = TableWidget()
        tab.setBorderVisible(True)
        tab.setBorderRadius(8)
        tab.setWordWrap(False)
        tab.setColumnCount(4)
        tab.setRowCount(len(RAPORT))
        tab.setHorizontalHeaderLabels(["Status", "Odbiorca", "Kwota", "Co zrobiono"])
        tab.verticalHeader().hide()
        for r, (st, kto, kw, opis) in enumerate(RAPORT):
            nazwa, jasny_kolor, ciemny_kolor = STATUS[st]
            for c, tekst in enumerate((("● " + nazwa), kto, kw, opis)):
                it = QTableWidgetItem(tekst)
                if c == 0:
                    it.setForeground(QColor(ciemny_kolor if ciemny else jasny_kolor))
                if c == 2:
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                tab.setItem(r, c, it)
        tab.setColumnWidth(0, 130)
        tab.setColumnWidth(1, 230)
        tab.setColumnWidth(2, 110)
        tab.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        uk.addWidget(tab, 1)



def z_ramka(wnetrze, tytul, ciemny):
    """Tylko do zrzutu: dorysowuje ramkę okna Windows 11 (pasek tytułu, zaokrąglenia, cień).

    W Windows tę ramkę rysuje system — program jej nie zawiera.
    """
    from pathlib import Path
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap

    dpr = wnetrze.devicePixelRatio()
    w, h = wnetrze.width() / dpr, wnetrze.height() / dpr
    pasek, m = 32, 40
    obraz = QPixmap(int((w + 2 * m) * dpr), int((h + pasek + 2 * m) * dpr))
    obraz.setDevicePixelRatio(dpr)
    obraz.fill(QColor("#c9d6e6" if not ciemny else "#1b2633"))
    p = QPainter(obraz)
    p.setRenderHint(QPainter.Antialiasing)
    for i in range(18, 0, -1):  # miękki cień
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 5))
        p.drawRoundedRect(QRectF(m - i, m - i + 8, w + 2 * i, h + pasek + 2 * i), 8 + i, 8 + i)
    okno = QPainterPath()
    okno.addRoundedRect(QRectF(m, m, w, h + pasek), 8, 8)
    p.setClipPath(okno)
    tlo = QColor("#202020" if ciemny else "#f3f3f3")
    p.fillRect(QRectF(m, m, w, pasek), tlo)
    p.drawPixmap(int(m), int(m + pasek), wnetrze)
    ikona = Path(__file__).resolve().parent.parent / "ikona.ico"
    if ikona.exists():
        p.drawPixmap(int(m + 12), int(m + 8), QIcon(str(ikona)).pixmap(16, 16))
    tekst = QColor("#ffffff" if ciemny else "#1a1a1a")
    p.setPen(tekst)
    p.setFont(QFont("Inter", 9))
    p.drawText(QRectF(m + 38, m, w, pasek), Qt.AlignVCenter, tytul)
    p.setPen(QPen(tekst, 1))
    x = m + w - 46 * 3  # przyciski: minimalizuj, maksymalizuj, zamknij
    cy = m + pasek / 2
    p.drawLine(int(x + 18), int(cy), int(x + 28), int(cy))
    p.drawRoundedRect(QRectF(x + 46 + 18, cy - 5, 10, 10), 1.5, 1.5)
    p.drawLine(int(x + 92 + 18), int(cy - 5), int(x + 92 + 28), int(cy + 5))
    p.drawLine(int(x + 92 + 28), int(cy - 5), int(x + 92 + 18), int(cy + 5))
    p.setClipping(False)
    p.setPen(QPen(QColor(0, 0, 0, 40 if not ciemny else 90), 1))
    p.setBrush(Qt.NoBrush)
    p.drawPath(okno)
    p.end()
    return obraz


if __name__ == "__main__":
    ciemny = len(sys.argv) > 1 and sys.argv[1] == "ciemny"
    app = QApplication(sys.argv)
    setTheme(Theme.DARK if ciemny else Theme.LIGHT)
    setThemeColor("#0067c0")
    okno = Okno(ciemny)
    okno.show()
    if len(sys.argv) > 2:
        QTimer.singleShot(1500, lambda: (z_ramka(okno.grab(), okno.windowTitle(), ciemny).save(sys.argv[2]), app.quit()))
    app.exec()
