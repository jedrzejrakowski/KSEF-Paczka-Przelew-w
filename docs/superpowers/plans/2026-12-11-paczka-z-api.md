# Paczka przelewów z API Betterfly — plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Tryb „Z Betterfly”: lista niezapłaconych płatności za zakupy z API → plik Elixir-O z numerem KSeF → lokalna historia paczek → „Oznacz jako zapłacone w Betterfly”.

**Architecture:** Logika (HTTP, łączenie, Elixir, historia) w `betterfly_ksef_przelewy.py`, bez Qt. Okno w `ksef_przelewy_okno.py` dostaje przełącznik trybu i drugą stronę. Testy bez sieci: podmieniony `urllib.request.urlopen` (jak `test_ksef.test_fetch`).

**Tech Stack:** Python 3.10+ stdlib, PySide6. Bez nowych zależności.

**Spec:** `docs/superpowers/specs/2026-12-11-paczka-z-api-design.md`

## Global Constraints

- Tylko stdlib + PySide6; testy: `python test_ksef.py` i `python test_okno.py` (bez pytest).
- Komunikaty po polsku, styl jak w istniejącym kodzie (krótkie zdania, co zrobić).
- Plik paczki: cp1250 (`errors="replace"`), wiersze `\r\n`, układ pól jak `test_ksef.ln()`: `110,RRRRMMDD,grosze,nasz_sort,0,"nasz_rach","ich_rach","nasza_nazwa","ich_nazwa",0,ich_sort,"tytuł","","","51|53",""`; nazwy i tytuł = 4 części po max 35 znaków złączone `|`; sort = cyfry 3–10 z NRB; rachunki = 26 cyfr (`core.acc`).
- Bez `"` w polach tekstowych (zamiana na `'`) — inaczej nasz własny `split_fields` nie przeczyta pliku.
- Żadne wywołanie PUT poza jawnym kliknięciem i potwierdzeniem; testy nigdy nie trafiają w prawdziwe API.
- `CONFIG` (`klucz.bin`) bez zmian; historia obok: `CONFIG.parent / "paczki.json"`.
- `VERSION = "1.3"`.

## Review Focus

1. Nazwa dostawcy / numer faktury z `"` lub przecinkiem → plik nadal czytany przez `split_fields` (test w Task 2).
2. Znaki spoza cp1250 (np. „ő” w nazwie) → zapis się udaje, znak zastąpiony (Task 2).
3. Częściowo zapłacona faktura MPP → kwota = `Balance`, `/VAT/` nie większy niż kwota przelewu (Task 2).
4. `PaymentId` tekstem w `paymentdetails`, liczbą w `vatpurchasebooks` → łączenie działa (Task 1).
5. Token wygasa po 600 s → każda akcja (pobierz, oznacz) bierze nowy token (Task 4).

---

### Task 1: Pobranie płatności i połączenie z rejestrem

**Files:**
- Modify: `betterfly_ksef_przelewy.py` (wspólne stronicowanie wyciągnięte z `fetch_invoices`)
- Test: `test_ksef.py`

**Interfaces:**
- Produces:
  - `_pages(token, path, flt, max_pages=500) -> list[dict]` — stronicowanie obecnego `fetch_invoices` (te same zabezpieczenia: powtórzona strona, odpowiedź nie-lista, limit stron), klucz unikalności podawany: `key="Id"`/`"PaymentId"`. `fetch_invoices` korzysta z niego, zachowanie bez zmian.
  - `fetch_payments(token) -> list[dict]` — `v1.5/paymentdetails` z `$filter=Balance gt 0`.
  - `payments_to_pay(payments, invoices, due_until) -> list[dict]` — każdy element: `{"id": str, "name", "number", "nip", "acc": 26 cyfr lub "", "cents": Balance w groszach, "vat_cents": |VatAmount| w groszach, "mpp": bool, "ksef": str, "due": date, "exported": ExportStatus >= 1}`. Filtr: `PaymentType == "OUTCOME"`, `DocumentType in ("PurchaseInvoice", "VatPurchaseBook")`, `Payable`, `Currency == "PLN"`, `DueDate.date() <= due_until`. `ksef` i zapasowy rachunek (`CustomerBankAccountNumber`) z faktury o `str(PaymentId)` równym. Sortowanie po `due`, potem `name`.

- [ ] **Step 1: Testy** `test_payments()` w `test_ksef.py` na odpowiedzi skopiowanej z konta testowego (pola jak w spec), asercje:
  - płatność `"PaymentId": "7"` + faktura `"PaymentId": 7, "KsefNumber": K1` → `ksef == K1`;
  - `RecipientAccountNumber: None` + faktura z `CustomerBankAccountNumber: "PL"+A` → `acc == A`;
  - `Balance: 380.0`, `Amount: -400.0` → `cents == 38000`;
  - odrzucone: `PaymentType "VAT"`, `Currency "EUR"`, `Payable False`, `DueDate` po `due_until`, `DocumentType "CorrectivePurchaseInvoice"`;
  - `test_fetch_payments()`: podmieniony `urlopen` dostaje URL z `paymentdetails` i `Balance+gt+0`, dwie strony + pusta → wszystkie rekordy.
- [ ] **Step 2:** `python test_ksef.py` → FAIL (`AttributeError: fetch_payments`).
- [ ] **Step 3:** Implementacja jak w Interfaces; daty przez `datetime.fromisoformat(s[:19])`.
- [ ] **Step 4:** `python test_ksef.py` → `OK`, w tym stare `test_fetch*`.
- [ ] **Step 5:** Commit „Pobieranie niezapłaconych płatności z Betterfly”.

### Task 2: Plik Elixir-O z płatności

**Files:**
- Modify: `betterfly_ksef_przelewy.py`
- Test: `test_ksef.py`

**Interfaces:**
- Consumes: elementy z `payments_to_pay`.
- Produces: `elixir(rows, our_acc, our_name, day) -> str` (cały plik, `\r\n`), `save_elixir(text, path) -> None` (cp1250, `errors="replace"`).

Tytuł zwykły (`51`): `[ksef, number]` (bez ksef: `[number]`), każda część ucięta do 35, dopełnione do 4 `|`.
Tytuł MPP (`53`): `/VAT/{zł}/IDC/{nip}/INV/{ksef lub number}/TXT/{number}`, kwoty z przecinkiem (`12,34`), VAT = `min(vat_cents, cents)`, cięcie na części po 35; dłuższy niż 140 → `ValueError` z numerem faktury (okno pokaże to jako błąd tej płatności, Task 4 nie pozwala jej zaznaczyć — `elixir` dostaje tylko poprawne).

- [ ] **Step 1: Testy** `test_elixir()`:
  - `split_fields(linia)` daje 16 pól; `f[2] == "38000"`, `acc(f[6]) == A`, `f[14] == '"51"'`, `title(linia)[0] == K1`, `f[3] == A[2:10]`;
  - MPP: tytuł zawiera `/VAT/50,00/IDC/1111111111/INV/` + K1, `f[14] == '"53"'`;
  - MPP częściowo: `cents=1000, vat_cents=5000` → `/VAT/10,00/`;
  - nazwa `ABC "X", SP Z O O` → linia czytana przez `split_fields` z 16 polami, bez `"` w środku;
  - `save_elixir` z nazwą „Kőr” → plik się zapisuje i czyta cp1250;
  - plik z `elixir` przepuszczony przez `convert()` z fakturą K1 → stan `JUZ` (nasz plik jest zgodny z obecnym parserem).
- [ ] **Step 2:** `python test_ksef.py` → FAIL.
- [ ] **Step 3:** Implementacja.
- [ ] **Step 4:** `python test_ksef.py` → `OK`.
- [ ] **Step 5:** Commit „Tworzenie paczki Elixir-O z płatności Betterfly”.

### Task 3: Rachunki, historia paczek, oznaczanie zapłaty

**Files:**
- Modify: `betterfly_ksef_przelewy.py`
- Test: `test_ksef.py`

**Interfaces:**
- Produces:
  - `bank_accounts(token) -> list[dict]` — `GET {API}/bankaccounts` (bez wersji).
  - `load_history(path) -> dict` (brak/uszkodzony plik → `{}`), `save_history(path, hist)`; wpis: `hist[payment_id] = {"date": "RRRR-MM-DD", "cents", "file", "acc", "paid": None | "RRRR-MM-DD"}`.
  - `PAID_SIGN = -1` — `# ponytail:` znak `AmountPaid` dla zakupu, potwierdzić na koncie testowym (Task 6).
  - `mark_paid(token, payment_id, cents, acc, day) -> tuple[bool, str]` — `PUT v1.4/payments` z `{"PaymentIds": [int(id)], "Cancelled": False, "PaymentDate": day.isoformat(), "AmountPaid": f"{PAID_SIGN * cents / 100:.2f}", "BankAccountNumber": acc}`; zwraca `(Updated, Message)` z pierwszego elementu odpowiedzi; `HTTPError` → `(False, treść/kod)`.
- [ ] **Step 1: Testy** `test_history_and_paid()`: zapis→odczyt historii; uszkodzony JSON → `{}`; `mark_paid` z podmienionym `urlopen`: metoda `PUT`, body jak wyżej (`AmountPaid == "-123.45"`), odpowiedź `[{"Updated": true, "Message": "ok", "PaymentId": 7}]` → `(True, "ok")`, odpowiedź z `Updated: false` → `(False, komunikat)`.
- [ ] **Step 2:** FAIL. **Step 3:** implementacja. **Step 4:** `python test_ksef.py` → `OK`.
- [ ] **Step 5:** Commit „Historia paczek i oznaczanie zapłaty w Betterfly”.

### Task 4: Okno — tryb „Z Betterfly”

**Files:**
- Modify: `ksef_przelewy_okno.py`
- Test: `test_okno.py`

**Interfaces:**
- Consumes: Task 1–3.
- Produces (używa Task 5): `App.tryb` (`"api"`/`"plik"`), `App.platnosci: list[dict]`, `App.zaznaczone: set[str]`, `App.rachunek: str`, `HISTORIA = CONFIG.parent / "paczki.json"`.

Zakres:
- Przełącznik segmentowy pod nagłówkiem: „Z Betterfly” | „Z pliku”. „Z pliku” = dotychczasowe kafle, przycisk i strony bez zmian. Domyślnie „Z Betterfly”.
- Kafle trybu API: Klucz API (ten sam `k_klucz`), Rachunek (arkusz z listą z `bank_accounts`, domyślnie `Primary`; wybór w `paczki.json` pod kluczem `"_rachunek"`), Termin do (kliknięcie przełącza po kolei: „do dziś”, „+7 dni” (domyślnie), „+14 dni”, „+30 dni”, „wszystkie” = `date.max`; bez kalendarza).
- „Pobierz płatności” w wątku (wzorzec `Sygnaly`): `get_token` → `fetch_payments` → `fetch_invoices(token, min IssueDate)` → `payments_to_pay`. Nowy token przy każdym kliknięciu.
- Lista: wiersz z polem wyboru, dostawca, `numer · termin`, kwota, numer KSeF (szary) albo **!** „brak numeru KSeF”. Domyślnie zaznaczone poza: w historii (dopisek „w paczce z DD.MM”), `exported` („wysłana z Betterfly”), bez `acc` (wyłączone, „brak rachunku dostawcy”), MPP > 140 znaków (wyłączone, komunikat z `ValueError`).
- „Utwórz paczkę (N)”: `QFileDialog.getSaveFileName` (domyślnie `przelewy_RRRRMMDD.txt` w Dokumentach), `save_elixir`, wpisy w historii, info z „Pokaż plik”. Brak rachunku → komunikat „Wybierz rachunek, z którego płacisz”.
- [ ] **Step 1: Testy** `test_okno.py` z podmienionymi `core.get_token/fetch_payments/fetch_invoices/bank_accounts`: po „Pobierz” lista ma 3 wiersze; płatność z historii odznaczona; „Utwórz paczkę” (z podmienionym `QFileDialog.getSaveFileName`) zapisuje plik z 2 wierszami `110` i dopisuje 2 wpisy do `HISTORIA`; tryb „Z pliku” nadal przechodzi dotychczasowy test.
- [ ] **Step 2:** FAIL. **Step 3:** implementacja. **Step 4:** `python test_okno.py && python test_ksef.py` → oba `OK`.
- [ ] **Step 5:** Commit „Tryb Z Betterfly: lista płatności i tworzenie paczki”.

### Task 5: Okno — „Oznacz jako zapłacone w Betterfly”

**Files:**
- Modify: `ksef_przelewy_okno.py`
- Test: `test_okno.py`

- Przycisk widoczny w trybie API, aktywny gdy w historii są wpisy z `paid is None`. Liczba w nazwie: „Oznacz jako zapłacone w Betterfly (N)”.
- Arkusz potwierdzenia: lista (dostawca, numer, kwota, data paczki) z polami wyboru, data zapłaty (domyślnie dziś), przyciski „Anuluj” / „Oznacz N płatności”.
- W wątku: nowy token, `mark_paid` po kolei; wynik na liście (✓ / ! z `Message`); udane → `paid = dziś` w historii; na koniec odśwież listę płatności.
- [ ] **Step 1: Testy**: podmieniony `core.mark_paid` zlicza wywołania; „Anuluj” → 0 wywołań; 3 wpisy w historii, użytkownik odznacza 1 i potwierdza → 2 wywołania; jedno odpowiada `(False, "ErrorCode 5")` → `paid` ustawione tylko przy udanym, tekst „ErrorCode 5” widoczny w wierszu.
- [ ] **Step 2:** FAIL. **Step 3:** implementacja. **Step 4:** oba testy `OK`.
- [ ] **Step 5:** Commit „Oznaczanie zapłaty w Betterfly po wysłaniu przelewów”.

### Task 6: Sprawdzenie na koncie testowym, README, wersja 1.3

**Files:**
- Modify: `README.md`, `ksef_przelewy_okno.py` (`VERSION`), ewentualnie `PAID_SIGN`
- Delete: `docs/superpowers/` (przed wydaniem)

- [ ] **Step 1:** Skrypt w scratchpadzie (nie w repo) na koncie testowym: `fetch_payments` + `payments_to_pay` dla faktur dodanych przez użytkownika → wypisz listę; `elixir` → plik do obejrzenia. Oczekiwane: każda dodana niezapłacona faktura na liście z właściwym KSeF i kwotą `Balance`.
- [ ] **Step 2 (za zgodą użytkownika):** `mark_paid` na jednej fakturze częściowo (np. 10,00 zł) → `GET v1.4/payments/{id}` pokazuje `Balance` mniejsze o 10,00 i `PaymentStatus 1`. Jeśli błąd kierunku (ErrorCode 3) → `PAID_SIGN = 1`, powtórzyć.
- [ ] **Step 3:** README: sekcja „Co nowego w wersji 1.3” (status połączenia na kafelku, tryb Z Betterfly, oznaczanie zapłaty), „Jak używać” dla obu trybów, uwaga: plik w standardzie Elixir-O, sprawdź import w swoim banku. `VERSION = "1.3"`.
- [ ] **Step 4:** `python test_ksef.py && python test_okno.py` → `OK`.
- [ ] **Step 5:** Commit „Wersja 1.3”; usunięcie `docs/superpowers/` osobnym commitem przed PR.
