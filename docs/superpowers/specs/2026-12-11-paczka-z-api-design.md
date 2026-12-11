# Punkt 2 (wariant C): paczka przelewów prosto z API Betterfly — projekt

Zatwierdzony 11.12.2026. Wydanie razem z punktem 1 jako wersja 1.3.

## Po co

Dziś użytkownik eksportuje paczkę z Betterfly (osobny format na każdy bank), a program dopisuje numery KSeF, dopasowując faktury po tytule. Wariant C pomija eksport i zgadywanie: program sam pobiera niezapłacone płatności za faktury zakupu, numer KSeF bierze wprost z faktury, tworzy plik paczki i pamięta, co już było w paczce. Po wysłaniu przelewów z banku użytkownik jednym przyciskiem oznacza je jako zapłacone w Betterfly.

## Cele / nie-cele

- Cel: lista niezapłaconych płatności za zakupy → zaznaczenie → plik Elixir-O z numerem KSeF w tytule → lokalny zapis, co było w paczce → osobny przycisk „Oznacz jako zapłacone w Betterfly”.
- Zostaje: obecne wczytywanie pliku z Betterfly (tryb „Z pliku”) bez zmian, jako zapas.
- Nie-cele: płatności US/ZUS, waluty inne niż PLN, korekty na naszą korzyść, łączenie kilku faktur w jeden przelew, odmiany pliku dla poszczególnych banków (czekamy na odpowiedź Comarch, w tym w sprawie Erste Bank Polska).
- Anty-cel: oznaczenie w Betterfly płatności jako zapłaconej bez wyraźnego kliknięcia i potwierdzenia przez użytkownika.

## Co wiemy z API (sprawdzone na koncie testowym 11.12.2026)

- `POST /token` — token ważny 600 s.
- `GET v1.5/paymentdetails` — pola: `PaymentId` (tekst), `PaymentType` (`OUTCOME` = zakup), `DocumentType` (`PurchaseInvoice`, `VatPurchaseBook`, …), `DocumentNumber`, `Amount` (dla zakupu ujemna), `Balance` (do zapłaty), `Payable`, `PaymentStatus` (0 nierozl., 1 częśc., 2 całk., 4, 5), `ExportStatus` (0 nie wysłana, 1 wysłana/utworzono przelew, 2 zrealizowana), `SplitPayment`, `VatAmount` (ujemna), `RecipientName`, `RecipientTaxId`, `RecipientAccountNumber` (IBAN z „PL” albo null), `DueDate`, `Title` (lista), `Currency`. **Brak `KsefNumber`.**
- Filtry serwera działają tylko na datach (`IssueDate`, `DueDate`, `CreationDate`, `UpdateDate`), `Balance`, `Amount` (porównuje wartość bez znaku) oraz `$top/$skip/$orderby`. Filtr na `PaymentType`, `Payable`, `PaymentStatus`, `DocumentType`, `PaymentId`, `ExportStatus`, `$fts` → błąd 400.
- Numer KSeF: `vatpurchasebooks.PaymentId` == `paymentdetails.PaymentId` (`DocumentId` ≠ `Id` rejestru). Rejestr ma też `CustomerBankAccountNumber`.
- `GET /bankaccounts` (bez wersji) — `AccountNumber`, `BankName`, `Primary`, `Id`. Bez rachunków VAT.
- `PUT v1.4/payments` — `PaymentIds`, `Cancelled: false`, `PaymentDate`, `AmountPaid` (znak = kierunek; do sprawdzenia na teście), `BankAccountNumber` (musi istnieć w Betterfly, inaczej ErrorCode 5). Odpowiedź: lista `{Updated, Message, PaymentId}`.
- API nie pozwala dodawać faktur zakupu (POST → 405): dane testowe dodaje się w Betterfly ręcznie.

## Projekt

**Okno.** Na górze przełącznik „Z Betterfly” / „Z pliku”. „Z pliku” = obecne okno.
W „Z Betterfly” kafle: Klucz API · Rachunek, z którego płacę (lista z `bankaccounts`, wybór zapamiętany; domyślnie `Primary`) · Termin płatności do (domyślnie dziś + 7 dni). Przycisk „Pobierz płatności”.

**Pobranie.** `paymentdetails` z `Balance gt 0` (stronicowanie jak w `fetch_invoices`), po stronie programu: `PaymentType == OUTCOME`, `DocumentType` w (`PurchaseInvoice`, `VatPurchaseBook`), `Payable`, `Currency == PLN`, `DueDate` ≤ wybrana data. Rejestr VAT zakupu (istniejące `fetch_invoices`, od najstarszej `IssueDate` płatności) łączony po `PaymentId` → `KsefNumber`, rachunek zapasowy.

**Lista.** Wiersz: dostawca, numer faktury, kwota do zapłaty (`Balance`, także przy częściowo zapłaconej), termin, numer KSeF. Domyślnie zaznaczone, oprócz: już w paczce (dopisek „w paczce z DD.MM”) albo `ExportStatus` ≥ 1. **!** = brak numeru KSeF (można zaznaczyć, tytuł bez KSeF). Bez rachunku dostawcy — nie da się zaznaczyć.

**„Utwórz paczkę”.** Plik Elixir-O w układzie takim jak eksport Betterfly (wiersz `110`, pola jak w `test_ksef.ln`), kodowanie cp1250, rachunki NRB 26 cyfr, nazwy i tytuł po 4×35 znaków. Jedna płatność = jeden przelew.
- Zwykły (`51`): linia 1 numer KSeF, dalej numer faktury.
- MPP (`53`, gdy `SplitPayment`): `/VAT/{VatAmount}/IDC/{NIP}/INV/{KSeF albo nr faktury}/TXT/{nr faktury}`, limit 140 znaków jak dziś.
Zapis lokalny `%APPDATA%\KSeF-przelewy\paczki.json`: PaymentId → data paczki, kwota, plik, rachunek, data oznaczenia jako zapłacone.

**„Oznacz jako zapłacone w Betterfly”.** Dostępny dla płatności z paczek, nieoznaczonych jeszcze w `paczki.json`. Okno potwierdzenia z listą i datą zapłaty (domyślnie dziś). Jeden PUT na płatność: `AmountPaid` = kwota z paczki (znak wg testu), `BankAccountNumber` = rachunek z paczki. Wynik dla każdej płatności na liście; udane zapisane w `paczki.json`.

**Kod.** Logika w `betterfly_ksef_przelewy.py` (pobranie, łączenie, zapis Elixir, PUT), okno w `ksef_przelewy_okno.py`, testy w `test_ksef.py` i `test_okno.py` na udawanych odpowiedziach o prawdziwych polach.

## Podejścia

- A (wybrane, wariant C): program sam tworzy Elixir-O z `paymentdetails`. Numer KSeF pewny, bez dopasowywania tytułów.
- B: eksport paczki przez API Betterfly — brak takiej metody (pytanie do Comarch otwarte).
- C (obecne): dopisywanie do eksportu z pliku — zostaje jako zapas.

## Zostawione budującemu (moje decyzje)

- Termin domyślny dziś + 7 dni; płatności po terminie też na liście.
- Płatność bez rachunku dostawcy w `paymentdetails` bierze rachunek z rejestru.
- Ten dokument usunąć z repozytorium przed wydaniem 1.3 (jak wcześniejsze notatki).
