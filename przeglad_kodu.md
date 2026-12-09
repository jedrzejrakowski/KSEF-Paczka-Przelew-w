# Przegląd kodu: KSeF-przelewy

> **Stan:** punkty A1–A7 i B1–B6 poprawione w wersji 1.1 (szczegóły w `concepts_brief.md`). B7 bez zmian.

* **Autor:** jedrzejrakowski
* **Data:** 2026-12-09
* **Zakres:** `betterfly_ksef_przelewy.py` (logika + dawna wersja cmd), `ksef_przelewy_okno.py` (okienko), `zbuduj_exe.bat`, `README.md`

Na obecnym kodzie `python betterfly_ksef_przelewy.py --test` przechodzi („Test OK”). Błąd z punktu B1 powtórzyłem na prawdziwym wywołaniu `process_line`. Pozostałe punkty wynikają z czytania kodu.

## A. Pozostałości po wersji cmd

| # | Gdzie | Co jest nie tak | Propozycja |
|---|---|---|---|
| A1 | `betterfly_ksef_przelewy.py:21-24` | Stałe `CLIENT_ID` / `CLIENT_SECRET` z napisem „WPISZ TUTAJ KLUCZ”. Ten moduł trafia do `.exe` (okienko go importuje). Jeśli ktoś je wypełni i zbuduje exe, klucz klienta jest w pliku, który wysyłasz dalej. | Usunąć. Wersja cmd (jeśli zostaje) bierze klucz tylko ze zmiennych środowiskowych. |
| A2 | `betterfly_ksef_przelewy.py:2-15` | Opis modułu mówi „wpisz klucz w CLIENT_ID… uruchom w cmd”. | Krótki opis tego, co moduł robi. |
| A3 | `betterfly_ksef_przelewy.py:145-152` | `run()` używane tylko przez cmd, z `sys.exit`. | Usunąć albo wchłonąć do bloku `__main__`. |
| A4 | Komunikaty w `process_line`, `convert`, `fetch_invoices` | Teksty bez polskich liter („BRAK DOPASOWANIA - uzupelnij recznie”, „juz ma numer KSeF”, „W pliku nie ma przelewow…”). To ślad konsoli cmd; dziś klient widzi je w okienku. | Polskie litery. |
| A5 | `ksef_przelewy_okno.py:133` | Okienko rozpoznaje ostrzeżenie po fragmencie tekstu (`"BRAK" in msg or "zostawiam" in msg`). Zmiana słowa w komunikacie po cichu zepsuje oznaczanie ⚠. | `process_line` zwraca też stan (np. `ok` / `uwaga` / `pominięty`), okienko patrzy na stan, nie na tekst. |
| A6 | `ksef_przelewy_okno.py:1` | Opis „okienko do betterfly_ksef_przelewy.py (dla klientów, bez cmd)”. | Kosmetyka. |
| A7 | `README.md`, sekcja „Wersja z wiersza poleceń” | Zależy od decyzji, czy cmd zostaje. | Usunąć albo zostawić jako „dla dewelopera: `--test`”. |

## B. Inne błędy (od najpoważniejszego)

### B1. Faktura bez rachunku pasuje do przelewu do innego dostawcy (POWTÓRZONE)

`betterfly_ksef_przelewy.py:97`: filtr po rachunku przepuszcza każdą fakturę, która w Betterfly nie ma numeru rachunku. Do tego numer faktury jest szukany jako fragment tytułu (linia 96).

Przykład: faktura „1/2026” od dostawcy X (bez rachunku) i faktura „FV 11/2026” od dostawcy Y (z rachunkiem). Przelew do Y z tytułem „FV 11/2026” dostaje **oba** numery KSeF, bo „12026” jest fragmentem „FV112026”. Program pokazuje to jako sukces (✔), bez ostrzeżenia. W banku idzie przelew z numerem KSeF cudzej faktury.

Propozycja: najpierw brać tylko faktury z tym samym rachunkiem. Faktury bez rachunku brać tylko wtedy, gdy nic innego nie pasuje, i wtedy oznaczać ⚠. Dopasowanie numeru po granicach (numer nie może być doklejony do innej cyfry/litery).

### B2. Niektóre błędy zostawiają okienko w stanie „Pobieram faktury…”

`ksef_przelewy_okno.py:119-125` łapie tylko `HTTPError`, `URLError`, `ValueError`, `RuntimeError`, `OSError`. Brak pola w odpowiedzi API (`KeyError`, np. brak `access_token` albo `Number`) albo `None` w `GrossTotal` (`TypeError`) nie jest złapany. W exe z `--windowed` nie ma konsoli, więc klient nie widzi żadnego komunikatu: tylko napis „Pobieram faktury…”.

Propozycja: ostatnie `except Exception as e` z komunikatem „Nieoczekiwany błąd: …”.

### B3. Stronicowanie może urwać się po pierwszej stronie

`fetch_invoices` kończy, gdy strona ma mniej niż 100 pozycji. Jeśli API Betterfly ma niższy limit `$top` (np. 50), program pobierze jedną stronę i nie zgłosi błędu: część faktur zostanie pominięta, przelewy dostaną „BRAK DOPASOWANIA”.

Propozycja: kończyć dopiero na pustej stronie (jedno zapytanie więcej) albo przesuwać `$skip` o faktyczną liczbę pozycji.

### B4. MPP: tytuł obcinany do 140 znaków bez ostrzeżenia

`betterfly_ksef_przelewy.py:111`: numer KSeF (35 znaków) jest zwykle dłuższy niż numer faktury. Jeśli tytuł przekroczy 140 znaków, koniec (`/TXT/…`) jest ucinany po cichu. Gorzej, gdy MPP nie ma `/INV/` i dopasowanie przyszło z zapasu po kwocie: tytuł się nie zmienia, a raport pokazuje sukces z numerem KSeF.

Propozycja: gdy wynik > 140 albo brak `/INV/`, zostawić przelew i dać ⚠.

### B5. Przelew zwykły: czwarta linia tytułu ginie bez ostrzeżenia

Linia 117: `(ksefs + rest)[:4]`. Przy 1 numerze KSeF i 4 liniach opisu ostatnia linia opisu wypada. Przy 2 numerach wypadają dwie. Raport tego nie mówi.

Propozycja: dopisać do komunikatu „ucięto opis” albo oznaczyć ⚠.

### B6. Licznik „dopisany w X z Y” liczy też przelewy, które już miały numer

`ksef_przelewy_okno.py:134-136`: „juz ma numer KSeF” trafia do `ok`. Przy drugim uruchomieniu na tym samym pliku licznik mówi, że dopisano numery, choć nic nie zmieniono.

### B7. Mniejsze

- **Kodowanie:** paczka nie w UTF-8 i nie w cp1250 (np. cp852, gdzie „ł” to bajt 0x88) kończy się `UnicodeDecodeError`, pokazanym jako techniczny komunikat. Do sprawdzenia, w jakim kodowaniu Betterfly naprawdę eksportuje.
- **Przycisk „Pokaż gotowy plik”** zostaje włączony po nieudanym kolejnym uruchomieniu i pokazuje stary plik.
- **Okienko zawiesza się** („Nie odpowiada”) na czas pobierania faktur, bo zapytania idą w głównym wątku. Przy kilku stronach wyników może to trwać kilkanaście sekund.
- **Wybranie pliku `_ksef`** tworzy `_ksef_ksef`; istniejący `_ksef` jest nadpisywany bez pytania.
- `zbuduj_exe.bat` instaluje najnowszy PyInstaller przy każdym budowaniu, bez przypiętej wersji: ten sam kod może dać inny exe (i częściej fałszywe alarmy antywirusa).

## C. Czego nie sprawdziłem

- Prawdziwego API Betterfly (brak klucza): format filtra `IssueDate ge datetime'RRRR-MM-DD'`, limit `$top`, nazwy pól.
- Prawdziwej paczki Elixir-O z Betterfly (kodowanie, czy tytuł MPP jest cięty dokładnie co 35 znaków).
- Działania na Windows (DPAPI, ikona, exe).
