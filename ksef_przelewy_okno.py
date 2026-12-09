"""KSeF-przelewy: okienko, które dopisuje numery KSeF do paczki przelewów z Betterfly."""
import json, os, subprocess, sys, urllib.error
import tkinter as tk
from datetime import date, timedelta
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import betterfly_ksef_przelewy as core

ICON = Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "ikona.ico"  # _MEIPASS = wnetrze .exe
CONFIG = Path(os.environ.get("APPDATA", Path.home())) / "KSeF-przelewy" / "klucz.bin"  # ścieżki i formatu nie zmieniać
VERSION = "1.1"
ICONS = {core.DOPISANO: "✔", core.JUZ: "=", core.UWAGA: "⚠"}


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


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"Numery KSeF w paczce przelewów (wersja {VERSION})")
        self.minsize(640, 520)
        try:
            self.iconbitmap(default=str(ICON))
        except tk.TclError:
            pass  # .ico dziala tylko w Windows
        self.result = None
        key = load_key()
        pad = {"padx": 10, "pady": 4}

        f1 = ttk.LabelFrame(self, text="1. Klucz API z Betterfly (Ustawienia → Konto i profil → Publiczne API)")
        f1.pack(fill="x", padx=10, pady=(10, 4))
        self.cid, self.sec = tk.StringVar(value=key.get("id", "")), tk.StringVar(value=key.get("secret", ""))
        self.remember = tk.BooleanVar(value=True)
        ttk.Label(f1, text="Client ID").grid(row=0, column=0, sticky="w", **pad)
        ttk.Entry(f1, textvariable=self.cid, width=60).grid(row=0, column=1, sticky="we", **pad)
        ttk.Label(f1, text="Client Secret").grid(row=1, column=0, sticky="w", **pad)
        ttk.Entry(f1, textvariable=self.sec, width=60, show="•").grid(row=1, column=1, sticky="we", **pad)
        ttk.Checkbutton(f1, text="Zapamiętaj klucz na tym komputerze", variable=self.remember).grid(
            row=2, column=1, sticky="w", **pad)
        f1.columnconfigure(1, weight=1)

        f2 = ttk.LabelFrame(self, text="2. Paczka przelewów wyeksportowana z Betterfly")
        f2.pack(fill="x", padx=10, pady=4)
        self.path = tk.StringVar()
        ttk.Entry(f2, textvariable=self.path, state="readonly").grid(row=0, column=0, sticky="we", **pad)
        ttk.Button(f2, text="Wybierz plik…", command=self.pick).grid(row=0, column=1, **pad)
        ttk.Label(f2, text="Faktury od daty (RRRR-MM-DD)").grid(row=1, column=0, sticky="e", **pad)
        self.since = tk.StringVar(value=str(date.today() - timedelta(days=180)))
        ttk.Entry(f2, textvariable=self.since, width=12).grid(row=1, column=1, sticky="w", **pad)
        f2.columnconfigure(0, weight=1)

        self.go = ttk.Button(self, text="3. Dodaj numery KSeF", command=self.run)
        self.go.pack(fill="x", padx=10, pady=8, ipady=6)

        self.out = tk.Text(self, height=12, wrap="word", state="disabled")
        self.out.pack(fill="both", expand=True, padx=10)
        self.show = ttk.Button(self, text="Pokaż gotowy plik", command=self.reveal, state="disabled")
        self.show.pack(pady=8)

    def report_callback_exception(self, exc, val, tb):
        """Każdy nieprzewidziany błąd w okienku: komunikat zamiast cichego zawieszenia (exe nie ma konsoli)."""
        self.configure(cursor="")
        self.go.configure(state="normal")
        self.fail(f"Nieoczekiwany błąd: {type(val).__name__}: {val}")

    def pick(self):
        p = filedialog.askopenfilename(title="Paczka przelewów z Betterfly",
                                       filetypes=[("Paczka przelewów", "*.txt *.pli *.csv"), ("Wszystkie pliki", "*.*")])
        if p:
            self.path.set(p)

    def write(self, text):
        self.out.configure(state="normal")
        self.out.delete("1.0", "end")
        self.out.insert("end", text)
        self.out.configure(state="disabled")

    def run(self):
        cid, sec, path = self.cid.get().strip(), self.sec.get().strip(), self.path.get()
        if not (cid and sec):
            return messagebox.showwarning("Brak klucza", "Wpisz Client ID i Client Secret z Betterfly.")
        if not path:
            return messagebox.showwarning("Brak paczki", "Wybierz plik z paczką przelewów.")
        try:
            since = date.fromisoformat(self.since.get().strip())
        except ValueError:
            return messagebox.showwarning("Zła data", "Wpisz datę w formacie RRRR-MM-DD, np. 2026-06-01.")
        self.write("Pobieram faktury z Betterfly…")
        self.configure(cursor="watch")
        self.go.configure(state="disabled")
        self.show.configure(state="disabled")
        self.update()
        try:
            invoices = core.fetch_invoices(core.get_token(cid, sec), since)
            self.result, report = core.convert(path, invoices)
        except urllib.error.HTTPError as e:
            return self.fail(f"Błąd Betterfly (HTTP {e.code}). Spróbuj za chwilę.")
        except urllib.error.URLError:
            return self.fail("Brak połączenia z Betterfly. Sprawdź internet.")
        except (ValueError, RuntimeError, OSError) as e:
            return self.fail(str(e))
        finally:
            self.configure(cursor="")
            self.go.configure(state="normal")
        key_note = ""
        try:
            if self.remember.get():
                save_key(cid, sec)
            elif CONFIG.exists():
                CONFIG.unlink()
        except OSError:
            key_note = "Nie udało się zapamiętać klucza na tym komputerze (plik z numerami jest gotowy).\n"
        changed = sum(r[4] for r in report)
        warn = sum(r[2] == core.UWAGA for r in report)
        with_ksef = sum(bool(i.get("KsefNumber")) for i in invoices)
        lines = [f"{ICONS[r[2]]}  {r[0][:35]:<35} {r[1]:>12,.2f} zł   {r[3]}" for r in report]
        self.write(f"Faktury z rejestru VAT zakupu od {since}: {len(invoices)} (z numerem KSeF: {with_ksef}).\n"
                   + (f"Numer KSeF dopisany w {changed} z {len(report)} przelewów.\n" if changed
                      else "Nie dopisano żadnego numeru KSeF.\n")
                   + f"Gotowy plik: {self.result.name}\n"
                   + (f"⚠ Do sprawdzenia: {warn}. Popraw te tytuły w banku przed podpisaniem.\n" if warn else "")
                   + key_note + "\n" + "\n".join(lines))
        self.show.configure(state="normal")

    def fail(self, msg):
        self.write(msg)
        messagebox.showerror("Nie udało się", msg)

    def reveal(self):
        if os.name == "nt":
            subprocess.run(["explorer", "/select,", str(self.result)])


if __name__ == "__main__":
    App().mainloop()
