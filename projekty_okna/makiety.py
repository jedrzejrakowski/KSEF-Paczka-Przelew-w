"""Makiety 4 projektów okna KSeF-przelewy z przykładowymi danymi (bez łączenia z Betterfly).

Uruchom:  python makiety.py 1|2|3a|3b|4   (2 wymaga: pip install sv-ttk)
"""
import sys
import tkinter as tk
from tkinter import font as tkfont, ttk

DOPISANO, JUZ, UWAGA = "dopisano", "juz", "uwaga"
RAPORT = [
    ("ORLEN S.A.", 1234.56, DOPISANO, "FV/11/0345 → 5260009703-20261114-1A2B3C4D5E6F-7A"),
    ("TAURON Sprzedaż sp. z o.o.", 412.30, DOPISANO, "F/2026/8812 → 6762240990-20261120-0F1E2D3C4B5A-11"),
    ("Biuro Rachunkowe Abc", 615.00, JUZ, "Numer KSeF był już w tytule."),
    ("Kowalski Transport", 2890.00, UWAGA, "Dopasowane tylko po kwocie (FV 12/2026). Sprawdź."),
    ("Leasing Polska S.A.", 1845.27, DOPISANO, "MPP: L/2026/11/77 → 5272523080-20261105-ABCDEF123456-3C"),
    ("Media Expert", 129.99, UWAGA, "Brak faktury z numerem KSeF dla tego rachunku. Uzupełnij ręcznie."),
]
LICZBY = {s: sum(r[2] == s for r in RAPORT) for s in (DOPISANO, JUZ, UWAGA)}
PLIK = "paczka_2026-12-09_ksef.txt"
KOLORY = {DOPISANO: ("#e6f4ea", "#1e6b34", "✔ Dopisano"), JUZ: ("#eef1f5", "#4a5565", "= Już był"),
          UWAGA: ("#fff4dc", "#8a5a00", "⚠ Sprawdź")}


def zl(kwota):
    """1234.5 -> '1 234,50 zł' (zapis polski)."""
    return f"{kwota:,.2f}".replace(",", " ").replace(".", ",") + " zł"


def czcionka(root):
    """Segoe UI w Windows; na innych systemach najbliższy dostępny krój."""
    rodziny = set(tkfont.families(root))
    for f in ("Segoe UI", "Inter", "DejaVu Sans"):
        if f in rodziny:
            return f
    return "TkDefaultFont"


def tabela(rodzic, styl_wiersza=True, wysokosc=7, style=None):
    t = ttk.Treeview(rodzic, columns=("st", "kto", "kwota", "opis"), show="headings", height=wysokosc,
                     style=style or "Treeview")
    for c, tekst, w, a in (("st", "Status", 110, "w"), ("kto", "Odbiorca", 190, "w"),
                           ("kwota", "Kwota", 110, "e"), ("opis", "Co zrobiono", 380, "w")):
        t.heading(c, text=tekst, anchor=a)
        t.column(c, width=w, anchor=a, stretch=c == "opis")
    for nazwa, kwota, st, opis in RAPORT:
        t.insert("", "end", values=(KOLORY[st][2], nazwa, zl(kwota), opis),
                 tags=(st,) if styl_wiersza else ())
    for st, (tlo, kolor, _) in KOLORY.items():
        t.tag_configure(st, background=tlo, foreground=kolor)
    return t


# ---------------------------------------------------------------- 1. Odświeżony klasyk
def projekt1(root):
    F = czcionka(root)
    TLO, KARTA, AKCENT, RAMKA = "#f3f5f8", "#ffffff", "#1f5f8b", "#dde3ea"
    root.configure(bg=TLO)
    s = ttk.Style(root)
    s.theme_use("clam")
    s.configure(".", font=(F, 10), background=KARTA)
    s.configure("TEntry", fieldbackground="#fbfcfd", bordercolor=RAMKA, lightcolor=RAMKA, padding=5)
    s.configure("TButton", padding=(12, 6), background="#eef2f6", bordercolor=RAMKA)
    s.configure("Glowny.TButton", font=(F, 11, "bold"), background=AKCENT, foreground="white",
                bordercolor=AKCENT, padding=(12, 9))
    s.map("Glowny.TButton", background=[("active", "#174a6d")])
    s.configure("TCheckbutton", background=KARTA)
    s.configure("Treeview", rowheight=26, font=(F, 9), bordercolor=RAMKA)
    s.configure("Treeview.Heading", font=(F, 9, "bold"), background="#eef2f6", bordercolor=RAMKA)

    def karta(nr, tytul, opis):
        k = tk.Frame(root, bg=KARTA, highlightbackground=RAMKA, highlightthickness=1)
        k.pack(fill="x", padx=16, pady=(0, 10))
        g = tk.Frame(k, bg=KARTA)
        g.pack(fill="x", padx=14, pady=(10, 2))
        tk.Label(g, text=f" {nr} ", bg=AKCENT, fg="white", font=(F, 9, "bold")).pack(side="left")
        tk.Label(g, text=tytul, bg=KARTA, font=(F, 11, "bold")).pack(side="left", padx=8)
        tk.Label(g, text=opis, bg=KARTA, fg="#6b7684", font=(F, 9)).pack(side="left")
        w = tk.Frame(k, bg=KARTA)
        w.pack(fill="x", padx=14, pady=(4, 12))
        return w

    tk.Label(root, text="Numery KSeF w paczce przelewów", bg=TLO, font=(F, 15, "bold")).pack(
        anchor="w", padx=16, pady=(14, 0))
    tk.Label(root, text="Dopisuje numery KSeF z rejestru VAT zakupu w Betterfly do tytułów przelewów.",
             bg=TLO, fg="#6b7684", font=(F, 9)).pack(anchor="w", padx=16, pady=(0, 10))

    w = karta(1, "Klucz API", "Betterfly → Ustawienia → Konto i profil → Publiczne API")
    for i, (et, wart, ukryj) in enumerate((("Client ID", "3f9a1c2e-77b0-4d1e", ""), ("Client Secret", "x" * 24, "•"))):
        tk.Label(w, text=et, bg=KARTA, fg="#3d4652").grid(row=i, column=0, sticky="w", pady=3)
        e = ttk.Entry(w, show=ukryj)
        e.insert(0, wart)
        e.grid(row=i, column=1, sticky="we", padx=(10, 0), pady=3)
    ttk.Checkbutton(w, text="Zapamiętaj klucz na tym komputerze").grid(row=2, column=1, sticky="w", padx=8)
    w.columnconfigure(1, weight=1)

    w = karta(2, "Paczka przelewów", "plik .txt wyeksportowany z Betterfly")
    e = ttk.Entry(w)
    e.insert(0, r"C:\Users\Biuro\Pobrane\paczka_2026-12-09.txt")
    e.grid(row=0, column=0, sticky="we")
    ttk.Button(w, text="Wybierz plik…").grid(row=0, column=1, padx=(8, 0))
    tk.Label(w, text="Faktury od", bg=KARTA, fg="#3d4652").grid(row=0, column=2, padx=(16, 6))
    e = ttk.Entry(w, width=11)
    e.insert(0, "2026-06-12")
    e.grid(row=0, column=3)
    w.columnconfigure(0, weight=1)

    ttk.Button(root, text="Dodaj numery KSeF", style="Glowny.TButton").pack(fill="x", padx=16, pady=(2, 10))

    wyn = tk.Frame(root, bg=KARTA, highlightbackground=RAMKA, highlightthickness=1)
    wyn.pack(fill="both", expand=True, padx=16, pady=(0, 14))
    g = tk.Frame(wyn, bg=KARTA)
    g.pack(fill="x", padx=12, pady=10)
    tk.Label(g, text=f"Dopisano {LICZBY[DOPISANO]} z {len(RAPORT)} przelewów", bg=KARTA,
             font=(F, 11, "bold")).pack(side="left")
    tk.Label(g, text=f"   ⚠ do sprawdzenia: {LICZBY[UWAGA]}", bg=KARTA, fg="#8a5a00",
             font=(F, 10, "bold")).pack(side="left")
    ttk.Button(g, text="Pokaż gotowy plik").pack(side="right")
    tabela(wyn).pack(fill="both", expand=True, padx=12, pady=(0, 12))


# ---------------------------------------------------------------- 2. Windows 11 (Sun Valley)
def projekt2(root, ciemny=True):
    import sv_ttk
    sv_ttk.set_theme("dark" if ciemny else "light")
    F = czcionka(root)
    s = ttk.Style(root)
    for el in ("TLabel", "TButton", "TCheckbutton", "TEntry", "TLabelframe.Label"):
        s.configure(el, font=(F, 10))
    s.configure("Tytul.TLabel", font=(F, 16, "bold"))
    s.configure("Opis.TLabel", font=(F, 9), foreground="#9aa4b1")
    s.configure("Accent.TButton", font=(F, 11, "bold"))
    s.configure("Treeview", rowheight=28, font=(F, 9))
    s.configure("Treeview.Heading", font=(F, 9, "bold"))

    c = ttk.Frame(root, padding=18)
    c.pack(fill="both", expand=True)
    g = ttk.Frame(c)
    g.pack(fill="x")
    ttk.Label(g, text="Numery KSeF w paczce przelewów", style="Tytul.TLabel").pack(side="left")
    root.ciemny = tk.BooleanVar(value=ciemny)
    ttk.Checkbutton(g, text="Tryb ciemny", style="Switch.TCheckbutton", variable=root.ciemny).pack(side="right")
    ttk.Label(c, text="Wersja 1.2 · rejestr VAT zakupu z Betterfly", style="Opis.TLabel").pack(anchor="w",
                                                                                            pady=(0, 12))
    r = ttk.Frame(c)
    r.pack(fill="x")
    k = ttk.LabelFrame(r, text="Klucz API Betterfly", padding=12)
    k.pack(side="left", fill="both", expand=True, padx=(0, 8))
    for i, (et, wart, ukryj) in enumerate((("Client ID", "3f9a1c2e-77b0-4d1e", ""), ("Client Secret", "x" * 20, "•"))):
        ttk.Label(k, text=et).grid(row=i, column=0, sticky="w", pady=4)
        e = ttk.Entry(k, show=ukryj)
        e.insert(0, wart)
        e.grid(row=i, column=1, sticky="we", padx=(10, 0), pady=4)
    ttk.Checkbutton(k, text="Zapamiętaj na tym komputerze").grid(row=2, column=1, sticky="w", padx=6)
    k.columnconfigure(1, weight=1)
    p = ttk.LabelFrame(r, text="Paczka przelewów", padding=12)
    p.pack(side="left", fill="both", expand=True)
    ttk.Button(p, text="📄  paczka_2026-12-09.txt").grid(row=0, column=0, columnspan=2, sticky="we", pady=4)
    ttk.Label(p, text="Faktury od").grid(row=1, column=0, sticky="w", pady=4)
    e = ttk.Entry(p, width=12)
    e.insert(0, "2026-06-12")
    e.grid(row=1, column=1, sticky="w", padx=(10, 0))
    ttk.Label(p, text="12 przelewów w paczce", style="Opis.TLabel").grid(row=2, column=0, columnspan=2,
                                                                          sticky="w")
    ttk.Button(c, text="Dodaj numery KSeF", style="Accent.TButton").pack(fill="x", pady=14, ipady=4)
    g = ttk.Frame(c)
    g.pack(fill="x", pady=(0, 8))
    ttk.Label(g, text=f"✔ {LICZBY[DOPISANO]} dopisano    = {LICZBY[JUZ]} już było    "
                      f"⚠ {LICZBY[UWAGA]} do sprawdzenia", font=(F, 10, "bold")).pack(side="left")
    ttk.Button(g, text="Pokaż gotowy plik").pack(side="right")
    t = tabela(c, styl_wiersza=False)
    for st, kolor in ((DOPISANO, "#6ccb85"), (JUZ, "#9aa4b1"), (UWAGA, "#f0b54a")):
        t.tag_configure(st, foreground=kolor, background="#232323" if ciemny else "#ffffff")
    for i, iid in enumerate(t.get_children()):
        t.item(iid, tags=(RAPORT[i][2],))
    t.pack(fill="both", expand=True)


# ---------------------------------------------------------------- 3. Kreator 1-2-3 (ekran startu i wyniku)
def projekt3(root, wynik=False):
    F = czcionka(root)
    TLO, AKCENT, SZARY = "#ffffff", "#2563eb", "#64748b"
    root.configure(bg=TLO)
    s = ttk.Style(root)
    s.theme_use("clam")
    s.configure("Treeview", rowheight=30, font=(F, 9), background="white", fieldbackground="white",
                bordercolor="#e2e8f0")
    s.configure("Treeview.Heading", font=(F, 9, "bold"), background="#f8fafc", bordercolor="#e2e8f0")

    pas = tk.Frame(root, bg=AKCENT)
    pas.pack(fill="x")
    tk.Label(pas, text="KSeF-przelewy", bg=AKCENT, fg="white", font=(F, 16, "bold")).pack(
        anchor="w", padx=22, pady=(14, 0))
    tk.Label(pas, text="Numery KSeF do paczki przelewów z Betterfly — w trzech krokach",
             bg=AKCENT, fg="#dbe7ff", font=(F, 10)).pack(anchor="w", padx=22, pady=(0, 14))

    kroki = tk.Frame(root, bg=TLO)
    kroki.pack(fill="x", padx=22, pady=14)
    for i, (nazwa, zrobiony) in enumerate((("Klucz API", True), ("Paczka", True), ("Wynik", wynik))):
        kol = AKCENT if zrobiony or i < 2 else "#cbd5e1"
        tk.Label(kroki, text="✓" if zrobiony else str(i + 1), bg=kol, fg="white", width=3,
                 font=(F, 10, "bold")).pack(side="left")
        tk.Label(kroki, text=nazwa, bg=TLO, fg="#0f172a" if zrobiony or i < 2 else SZARY,
                 font=(F, 10, "bold")).pack(side="left", padx=(6, 0))
        if i < 2:
            tk.Frame(kroki, bg=kol, height=2, width=90).pack(side="left", padx=10)

    tresc = tk.Frame(root, bg=TLO)
    tresc.pack(fill="both", expand=True, padx=22)

    def przycisk(rodzic, tekst, glowny=True):
        return tk.Label(rodzic, text=tekst, bg=AKCENT if glowny else "#f1f5f9", fg="white" if glowny else "#0f172a",
                        font=(F, 11 if glowny else 10, "bold"), padx=18, pady=10 if glowny else 7, cursor="hand2")

    if not wynik:
        klucz = tk.Frame(tresc, bg="#f0fdf4", highlightbackground="#bbf7d0", highlightthickness=1)
        klucz.pack(fill="x", pady=(0, 14))
        tk.Label(klucz, text="✓  Klucz API zapisany na tym komputerze", bg="#f0fdf4", fg="#166534",
                 font=(F, 10, "bold")).pack(side="left", padx=12, pady=10)
        tk.Label(klucz, text="Zmień", bg="#f0fdf4", fg=AKCENT, font=(F, 10, "underline"),
                 cursor="hand2").pack(side="right", padx=12)
        strefa = tk.Frame(tresc, bg="#f8fafc", highlightbackground="#93c5fd", highlightthickness=2)
        strefa.pack(fill="x", ipady=18)
        tk.Label(strefa, text="📄", bg="#f8fafc", font=(F, 28)).pack(pady=(10, 0))
        tk.Label(strefa, text="paczka_2026-12-09.txt", bg="#f8fafc", font=(F, 12, "bold")).pack()
        tk.Label(strefa, text="12 przelewów · 48 210,40 zł  ·  kliknij, aby wybrać inny plik",
                 bg="#f8fafc", fg=SZARY, font=(F, 9)).pack()
        okres = tk.Frame(tresc, bg=TLO)
        okres.pack(fill="x", pady=16)
        tk.Label(okres, text="Szukaj faktur z ostatnich:", bg=TLO, fg="#0f172a", font=(F, 10)).pack(side="left")
        for i, t in enumerate(("3 mies.", "6 mies.", "12 mies.")):
            tk.Label(okres, text=t, bg=AKCENT if i == 1 else "#f1f5f9", fg="white" if i == 1 else "#0f172a",
                     font=(F, 9, "bold"), padx=12, pady=5).pack(side="left", padx=(8 if i == 0 else 2, 0))
        przycisk(tresc, "Dodaj numery KSeF  →").pack(fill="x", pady=(4, 20))
        return

    kafle = tk.Frame(tresc, bg=TLO)
    kafle.pack(fill="x", pady=(0, 12))
    for st, opis in ((DOPISANO, "dopisano"), (JUZ, "już było"), (UWAGA, "do sprawdzenia")):
        tlo, kol, _ = KOLORY[st]
        k = tk.Frame(kafle, bg=tlo)
        k.pack(side="left", fill="x", expand=True, padx=(0, 8 if st != UWAGA else 0))
        tk.Label(k, text=str(LICZBY[st]), bg=tlo, fg=kol, font=(F, 22, "bold")).pack(anchor="w", padx=14,
                                                                                      pady=(8, 0))
        tk.Label(k, text=opis, bg=tlo, fg=kol, font=(F, 10)).pack(anchor="w", padx=14, pady=(0, 10))
    tk.Label(tresc, text="⚠  Popraw te tytuły w banku przed podpisaniem paczki:", bg=TLO, fg="#8a5a00",
             font=(F, 10, "bold")).pack(anchor="w")
    for nazwa, kwota, st, opis in RAPORT:
        if st == UWAGA:
            w = tk.Frame(tresc, bg="#fffbeb", highlightbackground="#fde68a", highlightthickness=1)
            w.pack(fill="x", pady=3)
            tk.Label(w, text=f"{nazwa} · {zl(kwota)}", bg="#fffbeb",
                     font=(F, 10, "bold")).pack(anchor="w", padx=10, pady=(6, 0))
            tk.Label(w, text=opis, bg="#fffbeb", fg="#713f12", font=(F, 9)).pack(anchor="w", padx=10, pady=(0, 6))
    tk.Label(tresc, text="▸ Pokaż wszystkie przelewy (6)", bg=TLO, fg=AKCENT, font=(F, 10),
             cursor="hand2").pack(anchor="w", pady=8)
    dol = tk.Frame(tresc, bg=TLO)
    dol.pack(fill="x", pady=(4, 18))
    przycisk(dol, "Pokaż gotowy plik").pack(side="left")
    przycisk(dol, "Nowa paczka", glowny=False).pack(side="left", padx=8)


# ---------------------------------------------------------------- 4. Panel z wynikami
def projekt4(root):
    F = czcionka(root)
    BOK, BOK2, AKCENT, TLO = "#13293d", "#1d3a55", "#14b8a6", "#f4f6f8"
    root.configure(bg=TLO)
    s = ttk.Style(root)
    s.theme_use("clam")
    s.configure("Bok.TEntry", fieldbackground=BOK2, foreground="white", bordercolor=BOK2, lightcolor=BOK2,
                darkcolor=BOK2, insertcolor="white", padding=6)
    s.configure("Treeview", rowheight=28, font=(F, 9), background="white", fieldbackground="white",
                bordercolor="#e5e7eb")
    s.configure("Treeview.Heading", font=(F, 9, "bold"), background="#f9fafb", bordercolor="#e5e7eb")

    bok = tk.Frame(root, bg=BOK, width=270)
    bok.pack(side="left", fill="y")
    bok.pack_propagate(False)
    tk.Label(bok, text="KSeF ⇄ przelewy", bg=BOK, fg="white", font=(F, 14, "bold")).pack(anchor="w", padx=18,
                                                                                        pady=(18, 2))
    tk.Label(bok, text="wersja 1.2", bg=BOK, fg="#7f9bb5", font=(F, 9)).pack(anchor="w", padx=18, pady=(0, 18))

    def pole(et, wart, ukryj=""):
        tk.Label(bok, text=et.upper(), bg=BOK, fg="#7f9bb5", font=(F, 8, "bold")).pack(anchor="w", padx=18)
        e = ttk.Entry(bok, style="Bok.TEntry", show=ukryj)
        e.insert(0, wart)
        e.pack(fill="x", padx=18, pady=(2, 12))

    pole("Client ID", "3f9a1c2e-77b0-4d1e")
    pole("Client Secret", "x" * 20, "•")
    tk.Label(bok, text="☑ Zapamiętaj klucz", bg=BOK, fg="#c9d6e2", font=(F, 9)).pack(anchor="w", padx=18,
                                                                                     pady=(0, 18))
    tk.Label(bok, text="PACZKA PRZELEWÓW", bg=BOK, fg="#7f9bb5", font=(F, 8, "bold")).pack(anchor="w", padx=18)
    tk.Label(bok, text="📄 paczka_2026-12-09.txt", bg=BOK2, fg="white", font=(F, 10), anchor="w",
             padx=10, pady=8).pack(fill="x", padx=18, pady=(2, 12))
    pole("Faktury od", "2026-06-12")
    tk.Label(bok, text="Dodaj numery KSeF", bg=AKCENT, fg="#042f2e", font=(F, 11, "bold"),
             pady=10).pack(fill="x", padx=18, pady=(8, 0))
    tk.Label(bok, text="Klucz: Betterfly → Ustawienia →\nKonto i profil → Publiczne API", bg=BOK, fg="#7f9bb5",
             font=(F, 8), justify="left").pack(side="bottom", anchor="w", padx=18, pady=16)

    praw = tk.Frame(root, bg=TLO)
    praw.pack(side="left", fill="both", expand=True, padx=20, pady=18)
    tk.Label(praw, text="Wynik", bg=TLO, font=(F, 15, "bold")).pack(anchor="w")
    tk.Label(praw, text="Faktury z rejestru VAT zakupu od 2026-06-12: 214 (z numerem KSeF: 198)",
             bg=TLO, fg="#6b7280", font=(F, 9)).pack(anchor="w", pady=(0, 12))
    kafle = tk.Frame(praw, bg=TLO)
    kafle.pack(fill="x", pady=(0, 14))
    for st, opis in ((DOPISANO, "Dopisano"), (JUZ, "Już było"), (UWAGA, "Do sprawdzenia")):
        _, kol, _ = KOLORY[st]
        k = tk.Frame(kafle, bg="white", highlightbackground="#e5e7eb", highlightthickness=1)
        k.pack(side="left", fill="x", expand=True, padx=(0, 10 if st != UWAGA else 0))
        tk.Frame(k, bg=kol, height=4).pack(fill="x")
        tk.Label(k, text=opis, bg="white", fg="#6b7280", font=(F, 9)).pack(anchor="w", padx=12, pady=(8, 0))
        tk.Label(k, text=str(LICZBY[st]), bg="white", fg=kol, font=(F, 20, "bold")).pack(anchor="w", padx=12,
                                                                                         pady=(0, 8))
    filtr = tk.Frame(praw, bg=TLO)
    filtr.pack(fill="x", pady=(0, 8))
    for i, t in enumerate(("Wszystkie (6)", f"Do sprawdzenia ({LICZBY[UWAGA]})", "Dopisane")):
        tk.Label(filtr, text=t, bg="#13293d" if i == 0 else "white", fg="white" if i == 0 else "#374151",
                 font=(F, 9, "bold"), padx=12, pady=5, highlightbackground="#e5e7eb",
                 highlightthickness=0 if i == 0 else 1).pack(side="left", padx=(0, 6))
    tabela(praw, wysokosc=6).pack(fill="both", expand=True)
    dol = tk.Frame(praw, bg="white", highlightbackground="#e5e7eb", highlightthickness=1)
    dol.pack(fill="x", pady=(12, 0))
    tk.Label(dol, text=f"✔ Gotowy plik:  {PLIK}", bg="white", font=(F, 10)).pack(side="left", padx=12, pady=10)
    tk.Label(dol, text="Kopiuj ścieżkę", bg="white", fg="#0f766e", font=(F, 10, "bold")).pack(side="right",
                                                                                            padx=12)
    tk.Label(dol, text="Pokaż w folderze", bg="#0f766e", fg="white", font=(F, 10, "bold"), padx=12,
             pady=5).pack(side="right")


if __name__ == "__main__":
    wybor = sys.argv[1] if len(sys.argv) > 1 else "1"
    root = tk.Tk()
    root.title("Numery KSeF w paczce przelewów")
    rozmiar = {"1": "820x690", "2": "860x640", "3a": "720x470", "3b": "720x470", "4": "1040x640"}[wybor]
    root.geometry(rozmiar + "+0+0")
    {"1": projekt1, "2": projekt2, "3a": projekt3, "3b": lambda r: projekt3(r, wynik=True),
     "4": projekt4}[wybor](root)
    if len(sys.argv) > 2:  # zrzut ekranu: makiety.py 1 plik.png (pod Xvfb)
        import subprocess
        root.update()
        root.after(400, lambda: (subprocess.run(["import", "-window", "root", "-crop",
                                                 f"{rozmiar}+0+0", sys.argv[2]]), root.destroy()))
    root.mainloop()
