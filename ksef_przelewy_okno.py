"""KSeF-przelewy: okno, które dopisuje numery KSeF do paczki przelewów z Betterfly (PySide6, styl macOS)."""
import calendar, json, os, subprocess, sys, threading, urllib.error
from datetime import date, timedelta
from pathlib import Path

from PySide6.QtCore import QObject, QPointF, QRectF, QSize, Qt, QUrl, Signal
from PySide6.QtGui import (QColor, QCursor, QDesktopServices, QFont, QFontDatabase, QFontMetrics, QIcon,
                           QLinearGradient, QPainter, QPainterPath, QPen)
from PySide6.QtWidgets import (QAbstractButton, QApplication, QFileDialog, QGraphicsBlurEffect, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QMessageBox, QScrollArea, QSizePolicy,
                               QStackedWidget, QVBoxLayout, QWidget)

import betterfly_ksef_przelewy as core

ICON = Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "ikona.ico"  # _MEIPASS = wnetrze .exe
CONFIG = Path(os.environ.get("APPDATA", Path.home())) / "KSeF-przelewy" / "klucz.bin"  # ścieżki i formatu nie zmieniać
VERSION = "1.2"

# Kolory systemowe Apple
NIEBIESKI, FIOLET, POMARANCZ, ZIELONY, SZARY, CZERWONY, ZOLTY, ZIELONY_OKNA = (
    "#0a84ff", "#bf5af2", "#ff9f0a", "#30d158", "#8e8e93", "#ff5f57", "#febc2e", "#28c840")
TEKST, TEKST2, LINIA = "#1d1d1f", "#86868b", "#d2d2d7"
STATUS = {core.DOPISANO: (ZIELONY, "✓", "Dopisano"), core.JUZ: (SZARY, "=", "Już było"),
          core.UWAGA: (POMARANCZ, "!", "Do sprawdzenia")}
MIESIACE = ["Styczeń", "Luty", "Marzec", "Kwiecień", "Maj", "Czerwiec", "Lipiec", "Sierpień", "Wrzesień",
            "Październik", "Listopad", "Grudzień"]
KROJ = "Segoe UI"


# ---------------------------------------------------------------- klucz API (bez zmian względem 1.1)
def _dpapi(data: bytes, protect: bool) -> bytes:
    """Szyfrowanie Windows (DPAPI): plik odczyta tylko ten sam uzytkownik na tym samym komputerze."""
    if os.name != "nt":
        return data  # ponytail: bez szyfrowania poza Windows - tylko do testow
    import ctypes
    from ctypes import wintypes

    class BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    buf = ctypes.create_string_buffer(data, len(data))
    src, dst = BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), BLOB()
    fn = ctypes.windll.crypt32.CryptProtectData if protect else ctypes.windll.crypt32.CryptUnprotectData
    if not fn(ctypes.byref(src), None, None, None, None, 0, ctypes.byref(dst)):
        raise OSError("Nie udalo sie odczytac zapisanego klucza")
    try:
        return ctypes.string_at(dst.pbData, dst.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(dst.pbData)


def load_key():
    try:
        return json.loads(_dpapi(CONFIG.read_bytes(), False))
    except Exception:
        return {}


def save_key(cid, sec):
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CONFIG.write_bytes(_dpapi(json.dumps({"id": cid, "secret": sec}).encode(), True))


# ---------------------------------------------------------------- pomocnicze
def minus_miesiace(d, n):
    y, m = divmod(d.month - 1 - n, 12)
    y, m = d.year + y, m + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def zakres_tekst(od, do):
    return f"{od:%d.%m} – {do:%d.%m.%Y}" if od.year == do.year else f"{od:%d.%m.%Y} – {do:%d.%m.%Y}"


def zl(kwota):
    return f"{kwota:,.2f}".replace(",", " ").replace(".", ",") + " zł"


def krotko(status, msg):
    """Krótki podpis pod nazwą odbiorcy: przy dopisanych same numery faktur (pełny opis w dymku)."""
    if status != core.DOPISANO:
        return msg
    glowne, *uwagi = msg.split("; ")
    mpp = glowne.startswith("MPP: ")
    numery = ", ".join(x.split(" → ")[0] for x in glowne.removeprefix("MPP: ").split(", "))
    return ("MPP · " if mpp else "") + numery + ("; " + "; ".join(uwagi) if uwagi else "")


def przelewy_w_paczce(path):
    try:
        raw = Path(path).read_bytes()
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            text = raw.decode("cp1250")
        return sum(1 for ln in text.splitlines() if ln.startswith("110"))
    except OSError:
        return 0


def font(px, waga=QFont.Normal):
    f = QFont(KROJ)
    f.setPixelSize(px)
    f.setWeight(waga)
    return f


def etykieta(tekst, px=13, kolor=TEKST, waga=QFont.Normal, zawijaj=False):
    e = QLabel(tekst)
    e.setFont(font(px, waga))
    e.setStyleSheet(f"color:{kolor}; background:transparent")
    e.setWordWrap(zawijaj)
    return e


def kropka(znak, kolor, rozmiar=28):
    e = etykieta(znak, 13, "white", QFont.Bold)
    e.setAlignment(Qt.AlignCenter)
    e.setFixedSize(rozmiar, rozmiar)
    e.setStyleSheet(f"color:white; background:{kolor}; border-radius:{rozmiar // 2}px")
    return e


# ---------------------------------------------------------------- elementy rysowane
class Ikona(QWidget):
    """Kolorowy zaokrąglony kwadrat z prostym białym rysunkiem (jak ikony w Ustawieniach macOS)."""

    def __init__(self, kolor, rysunek, rozmiar=40):
        super().__init__()
        self.kolor, self.rysunek = QColor(kolor), rysunek
        self.setFixedSize(rozmiar, rozmiar)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        s, u = self.width(), self.width() / 10
        g = QLinearGradient(0, 0, 0, s)
        g.setColorAt(0, self.kolor.lighter(118))
        g.setColorAt(1, self.kolor)
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(QRectF(0, 0, s, s), s * 0.25, s * 0.25)
        p.setPen(QPen(QColor("white"), s * 0.07, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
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
        elif self.rysunek == "blad":
            p.drawLine(QPointF(5 * u, 2.8 * u), QPointF(5 * u, 5.6 * u))
            p.drawPoint(QPointF(5 * u, 7.2 * u))
        else:  # logo
            p.setPen(QColor("white"))
            p.setFont(font(int(s * 0.42), QFont.Bold))
            p.drawText(QRectF(0, 0, s, s), Qt.AlignCenter, "K")


class Kolko(QWidget):
    """Wykres pierścieniowy wyniku: dopisano / już było / do sprawdzenia."""

    def __init__(self):
        super().__init__()
        self.czesci, self.srodek = [], ""
        self.setFixedSize(150, 150)

    def ustaw(self, czesci, srodek):
        self.czesci, self.srodek = czesci, srodek
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(12, 12, 126, 126)
        p.setPen(QPen(QColor("#ececf0"), 16))
        p.drawEllipse(r)
        suma, kat = sum(n for _, n in self.czesci), 90 * 16
        for kolor, n in self.czesci:
            if not n:
                continue
            dl = -int(360 * 16 * n / suma)
            p.setPen(QPen(QColor(kolor), 16, Qt.SolidLine, Qt.FlatCap))
            p.drawArc(r, kat, dl + (3 * 16 if n != suma else 0))
            kat += dl
        p.setPen(QColor(TEKST))
        p.setFont(font(32, QFont.Bold))
        p.drawText(QRectF(0, 40, 150, 46), Qt.AlignCenter, self.srodek)
        p.setPen(QColor(TEKST2))
        p.setFont(font(12))
        p.drawText(QRectF(0, 84, 150, 20), Qt.AlignCenter, "dopisano")


class Karta(QWidget):
    """Białe pole z zaokrągleniem i delikatnym cieniem."""

    def __init__(self, tlo="#ffffff", promien=14):
        super().__init__()
        self.tlo, self.promien, self.ramka = QColor(tlo), promien, False

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -2)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 14))
        p.drawRoundedRect(r.translated(0, 1.5), self.promien, self.promien)
        p.setBrush(self.tlo)
        if self.ramka:
            p.setPen(QPen(QColor(NIEBIESKI), 1.5))
        p.drawRoundedRect(r, self.promien, self.promien)


class Przycisk(QAbstractButton):
    """Przycisk-pigułka: gradient (główny), kolor (np. niebieski) albo szary."""

    def __init__(self, tekst, styl="gradient", wysokosc=50):
        super().__init__()
        self.setText(tekst)
        self.styl = styl
        self.setFixedHeight(wysokosc)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover)

    def sizeHint(self):
        return QSize(QFontMetrics(self._font()).horizontalAdvance(self.text()) + 40, self.height())

    def _font(self):
        return font(16 if self.styl == "gradient" else 13, QFont.DemiBold)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())
        if self.styl == "gradient":
            g = QLinearGradient(0, 0, r.width(), 0)
            g.setColorAt(0, QColor(NIEBIESKI))
            g.setColorAt(1, QColor(FIOLET))
            p.setBrush(g)
        else:
            p.setBrush(QColor("#e8e8ed" if self.styl == "szary" else self.styl))
        if not self.isEnabled():
            p.setOpacity(0.5)
        elif self.isDown():
            p.setOpacity(0.8)
        elif self.underMouse():
            p.setOpacity(0.92)
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        p.setOpacity(1)
        p.setPen(QColor(NIEBIESKI if self.styl == "szary" else "white"))
        p.setFont(self._font())
        p.drawText(r, Qt.AlignCenter, self.text())


class Kafel(QAbstractButton):
    """Kafel ustawienia: ikona, mały tytuł, wartość, znak po prawej. Klik otwiera ustawienie."""

    def __init__(self, kolor, rysunek):
        super().__init__()
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(76)
        self.tlo = Karta()
        self.tlo.setParent(self)
        self.tlo.setAttribute(Qt.WA_TransparentForMouseEvents)
        uk = QHBoxLayout(self)
        uk.setContentsMargins(14, 10, 14, 10)
        uk.setSpacing(12)
        uk.addWidget(Ikona(kolor, rysunek, 40))
        tx = QVBoxLayout()
        tx.setSpacing(1)
        self.tytul = etykieta("", 11, TEKST2)
        self.wartosc = etykieta("", 14, waga=QFont.DemiBold)
        self.wartosc.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        tx.addWidget(self.tytul)
        tx.addWidget(self.wartosc)
        uk.addLayout(tx, 1)
        self.znak = etykieta("›", 18, "#c7c7cc", QFont.Bold)
        uk.addWidget(self.znak)
        for w in (self.tytul, self.wartosc, self.znak):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)

    def ustaw(self, tytul, wartosc, znak="›", kolor="#c7c7cc"):
        self.tytul.setText(tytul)
        self.wartosc.setText(wartosc)
        self.setToolTip(wartosc)
        self.znak.setText(znak)
        self.znak.setStyleSheet(f"color:{kolor}; background:transparent")

    def resizeEvent(self, e):
        self.tlo.setGeometry(self.rect())

    def enterEvent(self, e):
        self.tlo.ramka = True
        self.tlo.update()

    def leaveEvent(self, e):
        self.tlo.ramka = False
        self.tlo.update()

    def paintEvent(self, _):
        pass  # rysuje tło (Karta) i etykiety


class Przelacznik(QAbstractButton):
    """Przełącznik jak w macOS (włączony: zielony)."""

    def __init__(self, wlaczony=True):
        super().__init__()
        self.setCheckable(True)
        self.setChecked(wlaczony)
        self.setFixedSize(42, 24)
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(ZIELONY if self.isChecked() else "#e5e5ea"))
        p.drawRoundedRect(QRectF(0, 0, 42, 24), 12, 12)
        p.setBrush(QColor("white"))
        p.drawEllipse(QPointF(30 if self.isChecked() else 12, 12), 10, 10)


def pole(tekst="", ukryj=False):
    e = QLineEdit(tekst)
    e.setFont(font(14))
    if ukryj:
        e.setEchoMode(QLineEdit.Password)
    e.setFixedHeight(40)
    oznacz(e, False)
    return e


def oznacz(e, blad):
    obwodka = f"2px solid {CZERWONY}" if blad else f"1px solid {LINIA}"
    e.setStyleSheet(f"QLineEdit{{background:white; border:{obwodka}; border-radius:9px; padding:8px 10px;"
                    f" color:{TEKST}; lineedit-password-character:8226}}"
                    f"QLineEdit:focus{{border:2px solid {CZERWONY if blad else NIEBIESKI}}}")


# ---------------------------------------------------------------- pasek tytułu jak w macOS
class PasekTytulu(QWidget):
    """Czerwone zamyka, żółte minimalizuje, zielone maksymalizuje. Przeciąganie przesuwa okno."""

    def __init__(self, okno):
        super().__init__()
        self.okno = okno
        self.setFixedHeight(40)
        self.setMouseTracking(True)
        self.nad = False

    def _kolko(self, pos):
        for i in range(3):
            if (pos - QPointF(22 + i * 20, 20)).manhattanLength() <= 9:
                return i
        return None

    def mouseMoveEvent(self, e):
        nad = e.position().x() < 80
        if nad != self.nad:
            self.nad = nad
            self.update()

    def leaveEvent(self, e):
        self.nad = False
        self.update()

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        k = self._kolko(e.position())
        if k == 0:
            self.okno.close()
        elif k == 1:
            self.okno.showMinimized()
        elif k == 2:
            self.okno.przelacz_maksymalizacje()
        elif self.okno.windowHandle():
            self.okno.windowHandle().startSystemMove()

    def mouseDoubleClickEvent(self, e):
        if self._kolko(e.position()) is None:
            self.okno.przelacz_maksymalizacje()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        for i, (kolor, znak) in enumerate(((CZERWONY, "×"), (ZOLTY, "−"), (ZIELONY_OKNA, "+"))):
            c = QPointF(22 + i * 20, 20)
            p.setPen(QPen(QColor(kolor).darker(112), 0.8))
            p.setBrush(QColor(kolor))
            p.drawEllipse(c, 6, 6)
            if self.nad:
                p.setPen(QColor(0, 0, 0, 150))
                p.setFont(font(11, QFont.Bold))
                p.drawText(QRectF(c.x() - 6, c.y() - 7, 12, 13), Qt.AlignCenter, znak)
        p.setPen(QColor(TEKST2))
        p.setFont(font(13, QFont.DemiBold))
        p.drawText(QRectF(0, 0, self.width(), 40), Qt.AlignCenter, "KSeF-przelewy")


# ---------------------------------------------------------------- arkusze (klucz, daty)
class Arkusz(QWidget):
    """Przyciemnienie nad oknem z kartą na środku; okno pod spodem jest rozmyte."""
    zamknieto = Signal()

    def __init__(self, okno, karta):
        super().__init__(okno)
        self.karta = karta
        karta.setParent(self)
        karta.setAttribute(Qt.WA_StyledBackground)
        karta.setStyleSheet(f"{type(karta).__name__}{{background:#fbfbfd; border-radius:16px}}")
        self.hide()

    def pokaz(self):
        self.setGeometry(self.parent().obszar_arkusza())
        self.raise_()
        self.show()
        self.karta.adjustSize()
        self.ustaw_karte()
        self.parent().rozmyj(True)
        self.setFocus()

    def schowaj(self):
        self.hide()
        self.parent().rozmyj(False)
        self.zamknieto.emit()

    def ustaw_karte(self):
        k = self.karta
        k.move((self.width() - k.width()) // 2, max(10, min(80, (self.height() - k.height()) // 2)))

    def resizeEvent(self, e):
        self.ustaw_karte()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.schowaj()

    def mousePressEvent(self, e):
        pass  # klik obok karty nic nie robi (jak arkusze w macOS)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(30, 30, 50, 70))
        r = QRectF(self.karta.geometry())
        for i in range(16, 0, -1):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, 6))
            p.drawRoundedRect(r.adjusted(-i, -i + 8, i, i + 8), 16 + i, 16 + i)


class KartaKlucza(QWidget):
    zapisz = Signal(str, str, bool)
    anuluj = Signal()

    def __init__(self):
        super().__init__()
        self.setFixedWidth(440)
        uk = QVBoxLayout(self)
        uk.setContentsMargins(30, 26, 30, 24)
        uk.setSpacing(6)
        uk.addWidget(Ikona(FIOLET, "klucz", 56), 0, Qt.AlignHCenter)
        uk.addSpacing(6)
        for tekst, px, kolor, waga in (("Klucz API Betterfly", 18, TEKST, QFont.Bold),
                                       ("Ustawienia  ›  Konto i profil  ›  Publiczne API", 12, TEKST2, QFont.Normal)):
            e = etykieta(tekst, px, kolor, waga)
            e.setAlignment(Qt.AlignCenter)
            uk.addWidget(e)
        uk.addSpacing(14)
        uk.addWidget(etykieta("Client ID", 12, TEKST2, QFont.DemiBold))
        self.cid = pole()
        uk.addWidget(self.cid)
        uk.addSpacing(6)
        uk.addWidget(etykieta("Client Secret", 12, TEKST2, QFont.DemiBold))
        self.sec = pole(ukryj=True)
        uk.addWidget(self.sec)
        uk.addSpacing(10)
        z = QHBoxLayout()
        z.addWidget(etykieta("Zapamiętaj na tym komputerze", 14))
        z.addStretch(1)
        self.pamietaj = Przelacznik()
        z.addWidget(self.pamietaj)
        uk.addLayout(z)
        uk.addWidget(etykieta("Klucz jest zaszyfrowany i działa tylko na Twoim koncie Windows.", 11, TEKST2,
                              zawijaj=True))
        uk.addSpacing(16)
        b = QHBoxLayout()
        b.setSpacing(10)
        anuluj, zapisz = Przycisk("Anuluj", "szary", 40), Przycisk("Zapisz", NIEBIESKI, 40)
        anuluj.clicked.connect(self.anuluj)
        zapisz.clicked.connect(self._zapisz)
        self.sec.returnPressed.connect(self._zapisz)
        b.addWidget(anuluj)
        b.addWidget(zapisz)
        uk.addLayout(b)

    def wypelnij(self, cid, sec, pamietaj):
        self.cid.setText(cid)
        self.sec.setText(sec)
        self.pamietaj.setChecked(pamietaj)
        for e in (self.cid, self.sec):
            oznacz(e, False)
        (self.sec if cid else self.cid).setFocus()

    def _zapisz(self):
        cid, sec = self.cid.text().strip(), self.sec.text().strip()
        oznacz(self.cid, not cid)
        oznacz(self.sec, not sec)
        if cid and sec:
            self.zapisz.emit(cid, sec, self.pamietaj.isChecked())


class Miesiac(QWidget):
    """Kartka kalendarza z zakresem dat. Klik w dzień wybiera dzień, strzałki zmieniają miesiąc."""
    wybrano = Signal(object)

    def __init__(self):
        super().__init__()
        self.rok, self.miesiac = 2026, 1
        self.od = self.do = date.today()
        self.setFixedSize(252, 250)
        self.setCursor(Qt.PointingHandCursor)

    def pokaz(self, rok, miesiac, od, do):
        self.rok, self.miesiac, self.od, self.do = rok, miesiac, od, do
        self.update()

    def _dni(self):
        for r, tydzien in enumerate(calendar.Calendar().monthdatescalendar(self.rok, self.miesiac)):
            for c, dzien in enumerate(tydzien):
                if dzien.month == self.miesiac:
                    yield QRectF(c * 36, 58 + r * 32, 36, 32), dzien

    def mousePressEvent(self, e):
        pos = e.position()
        if pos.y() < 28:
            krok = -1 if pos.x() < 40 else 1 if pos.x() > self.width() - 40 else 0
            if krok:
                y, m = divmod(self.miesiac - 1 + krok, 12)
                self.rok, self.miesiac = self.rok + y, m + 1
                self.update()
            return
        for r, dzien in self._dni():
            if r.contains(pos):
                self.wybrano.emit(dzien)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QColor(TEKST))
        p.setFont(font(14, QFont.Bold))
        p.drawText(QRectF(0, 0, 252, 26), Qt.AlignCenter, f"{MIESIACE[self.miesiac - 1]} {self.rok}")
        p.setPen(QColor(NIEBIESKI))
        p.setFont(font(18, QFont.Bold))
        p.drawText(QRectF(4, 0, 30, 26), Qt.AlignCenter, "‹")
        p.drawText(QRectF(218, 0, 30, 26), Qt.AlignCenter, "›")
        p.setFont(font(11, QFont.DemiBold))
        p.setPen(QColor(TEKST2))
        for i, d in enumerate(("Pn", "Wt", "Śr", "Cz", "Pt", "So", "Nd")):
            p.drawText(QRectF(i * 36, 34, 36, 18), Qt.AlignCenter, d)
        dzis = date.today()
        for r, dzien in self._dni():
            w_zakresie = self.od <= dzien <= self.do
            krancowy = dzien in (self.od, self.do)
            if w_zakresie and self.od != self.do:
                lewo = r.left() + (18 if dzien == self.od else 0)
                prawo = r.left() + (18 if dzien == self.do else 36)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#dcebff"))
                p.drawRect(QRectF(lewo, r.top() + 2, prawo - lewo, 28))
            if krancowy:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(NIEBIESKI))
                p.drawEllipse(r.center(), 14, 14)
            p.setPen(QColor("white" if krancowy else NIEBIESKI if w_zakresie else TEKST2 if dzien > dzis else TEKST))
            p.setFont(font(13, QFont.Bold if krancowy or dzien == dzis else QFont.Normal))
            p.drawText(r, Qt.AlignCenter, str(dzien.day))


class KartaDat(QWidget):
    zastosuj = Signal(object, object)
    anuluj = Signal()
    SZYBKIE = (("Ten miesiąc", "m"), ("3 mies.", 3), ("6 mies.", 6), ("12 mies.", 12), ("Ten rok", "r"))

    def __init__(self):
        super().__init__()
        self.setFixedWidth(600)
        self.od = self.do = date.today()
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
        self.chipy = []
        for tekst, klucz in self.SZYBKIE:
            b = Przycisk(tekst, "szary", 30)
            b.clicked.connect(lambda _=False, k=klucz: self._szybki(k))
            self.chipy.append((b, klucz))
            szybkie.addWidget(b)
        szybkie.addStretch(1)
        uk.addLayout(szybkie)
        kal = QHBoxLayout()
        kal.setSpacing(40)
        self.lewy, self.prawy = Miesiac(), Miesiac()
        self.lewy.wybrano.connect(lambda d: self._ustaw(d, max(d, self.do)))
        self.prawy.wybrano.connect(lambda d: self._ustaw(min(d, self.od), d))
        kal.addWidget(self.lewy)
        kal.addWidget(self.prawy)
        uk.addLayout(kal)
        pola = QHBoxLayout()
        pola.setSpacing(10)
        self.pole_od, self.pole_do = pole(), pole()
        for nazwa, e in (("Od", self.pole_od), ("Do", self.pole_do)):
            k = QVBoxLayout()
            k.setSpacing(4)
            k.addWidget(etykieta(nazwa, 12, TEKST2, QFont.DemiBold))
            k.addWidget(e)
            e.setPlaceholderText("DD.MM.RRRR")
            e.editingFinished.connect(self._z_pol)
            pola.addLayout(k)
            if nazwa == "Od":
                strz = etykieta("→", 18, TEKST2)
                strz.setAlignment(Qt.AlignBottom)
                pola.addWidget(strz)
        uk.addLayout(pola)
        self.dni = etykieta("", 12, TEKST2)
        uk.addWidget(self.dni)
        uk.addSpacing(6)
        b = QHBoxLayout()
        b.setSpacing(10)
        b.addStretch(1)
        anuluj, ok = Przycisk("Anuluj", "szary", 40), Przycisk("Zastosuj", NIEBIESKI, 40)
        for w in (anuluj, ok):
            w.setFixedWidth(150)
            b.addWidget(w)
        anuluj.clicked.connect(self.anuluj)
        ok.clicked.connect(lambda: self._z_pol() and self.zastosuj.emit(self.od, self.do))
        uk.addLayout(b)

    def _szybki(self, k):
        dzis = date.today()
        od = dzis.replace(day=1) if k == "m" else dzis.replace(month=1, day=1) if k == "r" else minus_miesiace(dzis, k)
        self._ustaw(od, dzis)

    def _ustaw(self, od, do, przewin=True):
        self.od, self.do = od, do
        if przewin:
            self.lewy.pokaz(od.year, od.month, od, do)
            self.prawy.pokaz(do.year, do.month, od, do)
        else:
            for m in (self.lewy, self.prawy):
                m.pokaz(m.rok, m.miesiac, od, do)
        self.pole_od.setText(f"{od:%d.%m.%Y}")
        self.pole_do.setText(f"{do:%d.%m.%Y}")
        oznacz(self.pole_od, False)
        oznacz(self.pole_do, False)
        n = (do - od).days + 1
        self.dni.setText(f"{n} {'dzień' if n == 1 else 'dni'}")
        dzis = date.today()
        for b, k in self.chipy:
            pasuje = do == dzis and od == (dzis.replace(day=1) if k == "m" else dzis.replace(month=1, day=1)
                                           if k == "r" else minus_miesiace(dzis, k))
            b.styl = NIEBIESKI if pasuje else "szary"
            b.update()

    def _z_pol(self):
        """Daty wpisane ręcznie; zła data = czerwona ramka i brak zmiany."""
        wynik = []
        for e in (self.pole_od, self.pole_do):
            try:
                d, m, r = (int(x) for x in e.text().strip().replace("-", ".").replace("/", ".").split("."))
                wynik.append(date(r, m, d))
                oznacz(e, False)
            except ValueError:
                oznacz(e, True)
        if len(wynik) == 2 and wynik[0] <= wynik[1]:
            if (self.od, self.do) != tuple(wynik):
                self._ustaw(*wynik)
            return True
        if len(wynik) == 2:
            oznacz(self.pole_do, True)
        return False


# ---------------------------------------------------------------- wiersz wyniku
class Wiersz(QWidget):
    def __init__(self, nazwa, kwota, status, msg):
        super().__init__()
        kolor, znak, _ = STATUS[status]
        uwaga = status == core.UWAGA
        self.setAttribute(Qt.WA_StyledBackground)
        self.setStyleSheet("Wiersz{background:#fff6e8; border-radius:10px}" if uwaga else
                           "Wiersz{background:transparent}")
        self.setToolTip(msg)
        r = QHBoxLayout(self)
        r.setContentsMargins(10, 6, 12, 6)
        r.setSpacing(12)
        r.addWidget(kropka(znak, kolor), 0, Qt.AlignTop)
        tx = QVBoxLayout()
        tx.setSpacing(0)
        n = etykieta(nazwa, 14, waga=QFont.DemiBold)
        n.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        tx.addWidget(n)
        opis = etykieta(krotko(status, msg), 12, "#b25f00" if uwaga else TEKST2, zawijaj=uwaga)
        if not uwaga:
            opis.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        tx.addWidget(opis)
        r.addLayout(tx, 1)
        r.addWidget(etykieta(zl(kwota), 14, waga=QFont.DemiBold), 0, Qt.AlignTop)


class Sygnaly(QObject):
    gotowe = Signal(object)
    blad = Signal(str)
    polaczenie = Signal(object, object)  # (klucz, True albo komunikat błędu)


def komunikat(e):
    """Błąd połączenia z Betterfly jako zdanie dla użytkownika."""
    if isinstance(e, urllib.error.HTTPError):
        return f"Błąd Betterfly (HTTP {e.code}). Spróbuj za chwilę."
    if isinstance(e, urllib.error.URLError):
        return "Brak połączenia z Betterfly. Sprawdź internet."
    if isinstance(e, (ValueError, RuntimeError, OSError)):
        return str(e)
    return f"Nieoczekiwany błąd: {type(e).__name__}: {e}"  # exe nie ma konsoli - każdy błąd musi trafić do okna


# ---------------------------------------------------------------- okno główne
class App(QWidget):
    KRAWEDZ = 6

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"KSeF-przelewy {VERSION}")
        self.setWindowIcon(QIcon(str(ICON)))
        self.setWindowFlag(Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.setAcceptDrops(True)
        self.resize(880, 820)
        self.setMinimumSize(760, 600)
        zapisany = load_key()
        self.klucz = (zapisany.get("id", ""), zapisany.get("secret", ""))
        self.pamietaj = bool(zapisany) or not CONFIG.exists()
        self.polaczenie = None  # None: nie sprawdzono, True: połączono, tekst: błąd
        self.sciezka, self.wynik, self.raport = "", None, ""
        self.do = date.today()
        self.od = minus_miesiace(self.do, 6)

        uk = QVBoxLayout(self)
        uk.setContentsMargins(self.KRAWEDZ, 0, self.KRAWEDZ, self.KRAWEDZ)
        uk.setSpacing(0)
        uk.addWidget(PasekTytulu(self))
        self.tresc = QWidget()
        uk.addWidget(self.tresc, 1)
        t = QVBoxLayout(self.tresc)
        t.setContentsMargins(22, 8, 22, 18)
        t.setSpacing(16)

        g = QHBoxLayout()
        g.setSpacing(14)
        g.addWidget(Ikona(NIEBIESKI, "logo", 52))
        tx = QVBoxLayout()
        tx.setSpacing(0)
        tx.addWidget(etykieta("Numery KSeF", 24, waga=QFont.Bold))
        tx.addWidget(etykieta(f"do paczki przelewów z Betterfly · wersja {VERSION}", 13, TEKST2))
        g.addLayout(tx, 1)
        t.addLayout(g)

        kafle = QHBoxLayout()
        kafle.setSpacing(12)
        self.k_klucz, self.k_paczka, self.k_daty = (Kafel(FIOLET, "klucz"), Kafel(POMARANCZ, "plik"),
                                                    Kafel(NIEBIESKI, "kalendarz"))
        for k in (self.k_klucz, self.k_paczka, self.k_daty):
            kafle.addWidget(k, 1)
        t.addLayout(kafle)
        self.start = Przycisk("Dodaj numery KSeF")
        t.addWidget(self.start)

        self.strony = QStackedWidget()
        self.strony.addWidget(self._strona_pusta())
        self.strony.addWidget(self._strona_wyniku())
        self.strony.addWidget(self._strona_bledu())
        t.addWidget(self.strony, 1)

        self.karta_klucza, self.karta_dat = KartaKlucza(), KartaDat()
        self.ark_klucz, self.ark_daty = Arkusz(self, self.karta_klucza), Arkusz(self, self.karta_dat)
        self.karta_klucza.zapisz.connect(self._zapisz_klucz)
        self.karta_klucza.anuluj.connect(self.ark_klucz.schowaj)
        self.karta_dat.zastosuj.connect(self._zastosuj_daty)
        self.karta_dat.anuluj.connect(self.ark_daty.schowaj)

        self.k_klucz.clicked.connect(self.pokaz_klucz)
        self.k_paczka.clicked.connect(self.wybierz_plik)
        self.k_daty.clicked.connect(self.pokaz_daty)
        self.start.clicked.connect(self.uruchom)
        self.sygnaly = Sygnaly()
        self.sygnaly.gotowe.connect(self._gotowe)
        self.sygnaly.blad.connect(self._blad)
        self.sygnaly.polaczenie.connect(self._wynik_polaczenia)
        self._odswiez_kafle()
        self.sprawdz_polaczenie()

    # ---- strony obszaru wyniku
    def _strona_pusta(self):
        k = Karta()
        uk = QVBoxLayout(k)
        uk.addStretch(1)
        uk.addWidget(Ikona(POMARANCZ, "plik", 64), 0, Qt.AlignHCenter)
        uk.addSpacing(10)
        for tekst, px, kolor in (("Wybierz paczkę przelewów", 17, TEKST),
                                 ("kliknij kafel „Paczka” albo przeciągnij plik .txt na to okno", 13, TEKST2)):
            e = etykieta(tekst, px, kolor, QFont.DemiBold if px > 13 else QFont.Normal)
            e.setAlignment(Qt.AlignCenter)
            uk.addWidget(e)
        uk.addStretch(1)
        return k

    def _strona_wyniku(self):
        w = QWidget()
        uk = QVBoxLayout(w)
        uk.setContentsMargins(0, 0, 0, 0)
        uk.setSpacing(16)
        wyn = Karta()
        wl = QHBoxLayout(wyn)
        wl.setContentsMargins(20, 14, 20, 14)
        wl.setSpacing(24)
        self.kolko = Kolko()
        wl.addWidget(self.kolko)
        sr = QVBoxLayout()
        liczby = QGridLayout()
        liczby.setHorizontalSpacing(12)
        liczby.setVerticalSpacing(8)
        self.liczby = {}
        for i, (st, (kolor, znak, opis)) in enumerate(STATUS.items()):
            liczby.addWidget(kropka(znak, kolor, 26), i, 0)
            self.liczby[st] = etykieta("0", 22, kolor, QFont.Bold)
            liczby.addWidget(self.liczby[st], i, 1)
            liczby.addWidget(etykieta(opis, 14), i, 2)
        liczby.setColumnStretch(3, 1)
        sr.addLayout(liczby)
        self.info = etykieta("", 11, TEKST2, zawijaj=True)
        sr.addWidget(self.info)
        wl.addLayout(sr, 1)
        pr = QVBoxLayout()
        pr.addStretch(1)
        for tekst, akcja in (("Pokaż plik", self.pokaz_plik), ("Kopiuj raport", self.kopiuj)):
            b = Przycisk(tekst, "szary", 34)
            b.setFixedWidth(140)
            b.clicked.connect(akcja)
            pr.addWidget(b)
        wl.addLayout(pr)
        uk.addWidget(wyn)

        lista = Karta()
        ll = QVBoxLayout(lista)
        ll.setContentsMargins(6, 6, 6, 6)
        przewijanie = QScrollArea()
        przewijanie.setWidgetResizable(True)
        przewijanie.setFrameShape(QScrollArea.NoFrame)
        przewijanie.setStyleSheet("QScrollArea{background:transparent} QScrollArea > QWidget > QWidget"
                                  "{background:transparent}")
        self.wiersze = QWidget()
        self.wiersze_uk = QVBoxLayout(self.wiersze)
        self.wiersze_uk.setContentsMargins(2, 2, 2, 2)
        self.wiersze_uk.setSpacing(2)
        przewijanie.setWidget(self.wiersze)
        ll.addWidget(przewijanie)
        uk.addWidget(lista, 1)
        return w

    def _strona_bledu(self):
        k = Karta("#fff1f0")
        uk = QVBoxLayout(k)
        uk.addStretch(1)
        uk.addWidget(Ikona("#ff3b30", "blad", 56), 0, Qt.AlignHCenter)
        uk.addSpacing(8)
        self.blad_tekst = etykieta("", 15, "#a1261c", QFont.DemiBold, zawijaj=True)
        self.blad_tekst.setAlignment(Qt.AlignCenter)
        self.blad_tekst.setTextInteractionFlags(Qt.TextSelectableByMouse)
        uk.addWidget(self.blad_tekst)
        uk.addStretch(1)
        return k

    # ---- kafle
    def _odswiez_kafle(self):
        tytul = "Klucz API" if self.pamietaj else "Klucz API · do zamknięcia programu"
        if not all(self.klucz):
            self.k_klucz.ustaw("Klucz API", "Wpisz klucz", "!", POMARANCZ)
        elif self.polaczenie is None:
            self.k_klucz.ustaw(tytul, "Łączę z Betterfly…", "…", TEKST2)
        elif self.polaczenie is True:
            self.k_klucz.ustaw(tytul, "Połączono z Betterfly", "✓", ZIELONY)
        else:
            odrzucony = "odrzucił klucz" in self.polaczenie
            self.k_klucz.ustaw(tytul, "Klucz odrzucony" if odrzucony else "Brak połączenia", "!",
                               CZERWONY if odrzucony else POMARANCZ)
            self.k_klucz.setToolTip(self.polaczenie)
        if self.sciezka:
            n = przelewy_w_paczce(self.sciezka)
            self.k_paczka.ustaw(f"Paczka · {n} przelewów" if n else "Paczka", Path(self.sciezka).name)
        else:
            self.k_paczka.ustaw("Paczka przelewów", "Wybierz plik…")
        self.k_daty.ustaw("Faktury od – do", zakres_tekst(self.od, self.do))

    def pokaz_klucz(self):
        self.karta_klucza.wypelnij(*self.klucz, self.pamietaj)
        self.ark_klucz.pokaz()

    def _zapisz_klucz(self, cid, sec, pamietaj):
        self.klucz, self.pamietaj = (cid, sec), pamietaj
        try:
            if pamietaj:
                save_key(cid, sec)
            elif CONFIG.exists():
                CONFIG.unlink()
        except OSError:
            self.pamietaj = False
            QMessageBox.warning(self, "Klucz", "Nie udało się zapisać klucza na tym komputerze. "
                                               "Klucz działa do zamknięcia programu.")
        self.ark_klucz.schowaj()
        self.sprawdz_polaczenie()

    def sprawdz_polaczenie(self):
        """Pobiera token w tle: kafel pokazuje, czy klucz działa, zanim użytkownik coś uruchomi."""
        self.polaczenie = None
        self._odswiez_kafle()
        if all(self.klucz):
            threading.Thread(target=self._test_polaczenia, args=(self.klucz,), daemon=True).start()

    def _test_polaczenia(self, klucz):
        try:
            core.get_token(*klucz)
            self.sygnaly.polaczenie.emit(klucz, True)
        except Exception as e:
            self.sygnaly.polaczenie.emit(klucz, komunikat(e))

    def _wynik_polaczenia(self, klucz, wynik):
        if klucz == self.klucz:  # wynik dla klucza zmienionego w międzyczasie - pomiń
            self.polaczenie = wynik
            self._odswiez_kafle()

    def pokaz_daty(self):
        self.karta_dat._ustaw(self.od, self.do)
        self.ark_daty.pokaz()

    def _zastosuj_daty(self, od, do):
        self.od, self.do = od, do
        self.ark_daty.schowaj()
        self._odswiez_kafle()

    def wybierz_plik(self):
        p, _ = QFileDialog.getOpenFileName(self, "Paczka przelewów z Betterfly", str(Path(self.sciezka).parent)
                                           if self.sciezka else "", "Paczka przelewów (*.txt *.pli *.csv);;"
                                                                    "Wszystkie pliki (*.*)")
        if p:
            self.ustaw_plik(p)

    def ustaw_plik(self, p):
        self.sciezka = p
        self._odswiez_kafle()
        if self.strony.currentIndex() != 1:
            self.strony.setCurrentIndex(0)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        pliki = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if pliki:
            self.ustaw_plik(pliki[0])

    # ---- uruchomienie
    def uruchom(self):
        if not all(self.klucz):
            return self.pokaz_klucz()
        if not self.sciezka:
            return self.wybierz_plik()
        self.start.setEnabled(False)
        self.start.setText("Pobieram faktury z Betterfly…")
        QApplication.setOverrideCursor(Qt.BusyCursor)
        cid, sec = self.klucz
        threading.Thread(target=self._praca, args=(cid, sec, self.sciezka, self.od, self.do), daemon=True).start()

    def _praca(self, cid, sec, sciezka, od, do):
        """W osobnym wątku, żeby okno nie zamarzało podczas pobierania."""
        try:
            invoices = core.fetch_invoices(core.get_token(cid, sec), od, until=do)
            wynik, raport = core.convert(sciezka, invoices)
            self.sygnaly.gotowe.emit((invoices, wynik, raport, od, do))
        except Exception as e:
            self.sygnaly.blad.emit(komunikat(e))

    def _koniec(self):
        QApplication.restoreOverrideCursor()
        self.start.setEnabled(True)
        self.start.setText("Dodaj numery KSeF")

    def _blad(self, msg):
        self._koniec()
        self.blad_tekst.setText(msg)
        self.strony.setCurrentIndex(2)

    def _gotowe(self, dane):
        self._koniec()
        invoices, self.wynik, raport, od, do = dane
        self.polaczenie = True  # skoro faktury przyszły, klucz działa
        self._odswiez_kafle()
        self.pokaz_wynik(invoices, raport, od, do)

    def pokaz_wynik(self, invoices, raport, od, do):
        ile = {st: sum(r[2] == st for r in raport) for st in STATUS}
        zmienione = sum(r[4] for r in raport)
        self.kolko.ustaw([(STATUS[st][0], ile[st]) for st in STATUS], f"{zmienione}/{len(raport)}")
        for st, e in self.liczby.items():
            e.setText(str(ile[st]))
        z_ksef = sum(bool(i.get("KsefNumber")) for i in invoices)
        self.info.setText(f"Faktury {zakres_tekst(od, do)}: {len(invoices)} (z numerem KSeF: {z_ksef})\n"
                          f"Gotowy plik: {self.wynik.name}")
        while self.wiersze_uk.count():
            w = self.wiersze_uk.takeAt(0).widget()
            if w:
                w.deleteLater()
        for nazwa, kwota, st, msg, _ in sorted(raport, key=lambda r: r[2] != core.UWAGA):
            self.wiersze_uk.addWidget(Wiersz(nazwa, kwota, st, msg))
        self.wiersze_uk.addStretch(1)
        self.raport = (f"Faktury {zakres_tekst(od, do)}: {len(invoices)} (z numerem KSeF: {z_ksef}).\n"
                       f"Numer KSeF dopisany w {zmienione} z {len(raport)} przelewów. Gotowy plik: {self.wynik}\n\n"
                       + "\n".join(f"{STATUS[r[2]][1]}  {r[0]}  {zl(r[1])}  {r[3]}" for r in raport))
        self.strony.setCurrentIndex(1)

    def pokaz_plik(self):
        if not self.wynik:
            return
        if os.name == "nt":
            subprocess.run(["explorer", "/select,", str(self.wynik)])
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.wynik.parent)))

    def kopiuj(self):
        QApplication.clipboard().setText(self.raport)

    # ---- okno bez ramki: tło, rozmycie, zmiana rozmiaru
    def obszar_arkusza(self):
        return self.tresc.geometry()

    def rozmyj(self, tak):
        if tak:
            self._rozmycie = QGraphicsBlurEffect(self.tresc)  # referencja: inaczej Python usuwa efekt
            self._rozmycie.setBlurRadius(14)
            self.tresc.setGraphicsEffect(self._rozmycie)
        else:
            self.tresc.setGraphicsEffect(None)
            self._rozmycie = None

    def resizeEvent(self, e):
        for a in (getattr(self, "ark_klucz", None), getattr(self, "ark_daty", None)):
            if a:
                a.setGeometry(self.obszar_arkusza())

    def przelacz_maksymalizacje(self):
        self.showNormal() if self.isMaximized() else self.showMaximized()

    def changeEvent(self, e):
        m = 0 if self.isMaximized() else self.KRAWEDZ
        if self.layout():
            self.layout().setContentsMargins(m, 0, m, m)
        super().changeEvent(e)

    def _krawedzie(self, pos):
        if self.isMaximized():
            return Qt.Edge(0)
        k, kr = Qt.Edge(0), self.KRAWEDZ + 2
        if pos.x() <= kr:
            k |= Qt.LeftEdge
        if pos.x() >= self.width() - kr:
            k |= Qt.RightEdge
        if pos.y() <= 4:
            k |= Qt.TopEdge
        if pos.y() >= self.height() - kr:
            k |= Qt.BottomEdge
        return k

    def mouseMoveEvent(self, e):
        k = self._krawedzie(e.position())
        poziom, pion = bool(k & (Qt.LeftEdge | Qt.RightEdge)), bool(k & (Qt.TopEdge | Qt.BottomEdge))
        if poziom and pion:
            skos = bool(k & Qt.LeftEdge) == bool(k & Qt.TopEdge)
            self.setCursor(Qt.SizeFDiagCursor if skos else Qt.SizeBDiagCursor)
        elif poziom or pion:
            self.setCursor(Qt.SizeHorCursor if poziom else Qt.SizeVerCursor)
        else:
            self.unsetCursor()

    def mousePressEvent(self, e):
        k = self._krawedzie(e.position())
        if k and e.button() == Qt.LeftButton and self.windowHandle():
            self.windowHandle().startSystemResize(k)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())
        promien = 0 if self.isMaximized() else 12
        g = QLinearGradient(0, 0, 0, r.height())
        g.setColorAt(0, QColor("#f7f8fc"))
        g.setColorAt(1, QColor("#eef0fb"))
        p.setBrush(g)
        p.setPen(QPen(QColor(0, 0, 0, 45), 1))
        p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), promien, promien)


def main():
    global KROJ
    app = QApplication(sys.argv)
    rodziny = set(QFontDatabase.families())
    KROJ = next((f for f in ("Segoe UI Variable Text", "Segoe UI", "SF Pro Text", "Inter") if f in rodziny),
                app.font().family())
    app.setFont(font(13))
    okno = App()

    def wyjatek(typ, wartosc, tb):  # każdy nieprzewidziany błąd: komunikat zamiast cichego zamknięcia
        QApplication.restoreOverrideCursor()
        okno.start.setEnabled(True)
        okno.start.setText("Dodaj numery KSeF")
        QMessageBox.critical(okno, "Nie udało się", f"Nieoczekiwany błąd: {typ.__name__}: {wartosc}")

    sys.excepthook = wyjatek
    okno.show()
    if not all(okno.klucz):
        okno.pokaz_klucz()
    if os.environ.get("KSEF_AUTOTEST"):  # CI: czy zbudowany exe w ogóle startuje
        from PySide6.QtCore import QTimer
        QTimer.singleShot(2000, app.quit)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
