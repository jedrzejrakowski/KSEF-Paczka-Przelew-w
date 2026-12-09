# KSeF-przelewy: usunięcie pozostałości cmd i naprawa dopasowania faktur

* **Autor:** jedrzejrakowski
* **Data:** 2026-12-09

## Overview

Program bierze paczkę przelewów wyeksportowaną z Comarch Betterfly (plik `.txt`, format Elixir-O) i dopisuje do tytułów numery KSeF faktur. Robi to, bo Betterfly nie wstawia numeru KSeF do paczki sam, a od 1 stycznia 2027 r. numer musi być w tytule przelewu. Użytkownicy to klienci biura rachunkowego na Windows, korzystający z `.exe` z okienkiem, bez konsoli.

Plan wyjściowy (zatwierdzony do recenzji): zostaje tylko program z okienkiem; usuwamy pozostałości wersji cmd; naprawiamy błędy B1–B6 z `przeglad_kodu.md`.

Plan oceniło 7 niezależnych recenzentów: architektura, szczegóły kodu, zakres, czytelność, gotowość do wdrożenia, struktura i „sprzeczności”. Wszyscy uznali, że **poprawka B1 w obecnym brzmieniu nie wystarcza**: program nadal może wpisać cudzy numer KSeF i pokazać ✔. Poniżej zebrane wnioski, bez powtórzeń.

## Analysis

### 1. Zapas „po kwocie” wpisuje zły numer i pokazuje ✔ (zgłosiło 7/7)

`fetch_invoices` (linia 50) wyrzuca faktury bez numeru KSeF **przed** dopasowaniem. Zapas „jedna faktura na ten rachunek i tę kwotę” (linie 98–103) widzi więc tylko faktury z KSeF.

Przykład: czynsz albo abonament co miesiąc na tę samą kwotę. Faktura za ten miesiąc nie jest jeszcze zaksięgowana w rejestrze VAT, jest spoza KSeF albo wystawiono ją przed datą „Faktury od”. Faktura za zeszły miesiąc jest w rejestrze. Przelew dostaje numer KSeF zeszłomiesięcznej faktury i ✔. W MPP ten numer zastępuje `/INV/`, który się nie zgadzał.

Wniosek:
- dopasowywać do **wszystkich** faktur, a numer KSeF sprawdzać dopiero u faktury, która wygrała. Faktura bez KSeF daje osobny komunikat („faktura nie ma numeru KSeF”) i przelew zostaje bez zmian;
- dopasowanie po kwocie **zawsze ⚠**, nigdy ✔;
- zapas po kwocie tylko wtedy, gdy w tytule nie rozpoznano żadnego numeru faktury.

### 2. „Dopasowanie po granicach” nie da się zrobić na wyniku `norm()` (7/7)

`norm()` usuwa wszystkie odstępy i znaki, więc „1/2026” → `12026`, „FV 11/2026” → `FV112026`. Granic już nie ma. Na dodatek „FV 1/12/2026” i „FV 11/2/2026” dają ten sam ciąg `FV1122026`. Naiwna granica na `norm()` zepsułaby najczęstszy tytuł: „Zapłata za FV 15/12/2026” → `ZAPATAZAFV15122026`, przed „FV” stoi litera.

Reguły, co do których recenzenci się zgadzają:
- szukać w oryginalnym tytule zamienionym na wielkie litery;
- znak `|` (podział linii co 35 znaków) przepuszczać w dowolnym miejscu, bo Betterfly tnie tytuł w środku numeru (test `FV 1|5/12/2026`);
- tam, gdzie numer faktury ma separator, w tytule wolno mieć dowolny ciąg separatorów (spacja, `/`, `-`, `.`); między literą a cyfrą separator jest opcjonalny, więc `FV15/12/2026` nadal pasuje do `FV 15/12/2026`;
- odrzucać tylko sklejenie cyfry z cyfrą albo litery z literą. Wtedy „1/2026” nie pasuje w „FV 11/2026”, ale „nr:15/2026” i „2026r.” pasują;
- przed numerem nie może stać `/` ani cyfra, bo „12/2026” pasowałoby w „1/12/2026”;
- wygrywa najdłuższe dopasowanie: korekta „FV 1/2026/K” nie może dociągać oryginału „FV 1/2026”;
- wyrażenia regularne kompilować raz na uruchomienie, nie dla każdej linii (500 przelewów × 5000 faktur zamroziłoby okienko).

Błędy idą w bezpieczną stronę: tytuł, który przestanie pasować, kończy się „brak dopasowania”, nie złym numerem.

### 3. Numer KSeF zawiera NIP sprzedawcy: darmowa kontrola (4/7)

Pierwsze 10 cyfr numeru KSeF to NIP wystawcy. Kod tego nie wykorzystuje. Proponowane sprawdzenia, bez nowych pól z API:
- wszystkie numery KSeF w jednym przelewie muszą mieć ten sam NIP; inaczej przelew zostaje bez zmian z ⚠;
- MPP: NIP z numeru KSeF musi równać się `/IDC/` z tytułu;
- faktura bez rachunku w Betterfly jest traktowana jak „ten sam dostawca”, jeśli jej NIP ma któraś faktura z rachunkiem odbiorcy przelewu. To usuwa większość ⚠ dla faktur bez rachunku i zapobiega przypadkom „pensja 11/2026” albo „czynsz 12/2026” trafiającym na cudzą fakturę.

Do sprawdzenia: samofakturowanie i faktury wystawiane przez inny podmiot, gdzie NIP w numerze nie jest NIP-em dostawcy. Rachunek wspólny wielu dostawców (faktoring) nadal może dać fałszywą pewność.

### 4. Preferowanie faktur z rachunkiem gubi numery po cichu (5/7)

Przelew za „FV A, FV B”: A ma rachunek w Betterfly, B nie. Reguła „faktury bez rachunku tylko, gdy nic innego nie pasuje” wpisuje tylko A i pokazuje ✔. Dziś wpisuje oba. To samo, gdy dostawca zmienił rachunek: faktura znika bez słowa.

Wniosek: każda faktura rozpoznana w tytule, ale niewpisana, daje ⚠ z jej numerem. Reguła NIP z punktu 3 rozwiązuje większość takich przypadków bez ⚠.

### 5. Ten sam numer na kilku fakturach (5/7)

Dwóch dostawców bez rachunku z fakturą „1/2026”: w zwykłym przelewie oba numery KSeF wchodzą z ✔ (MPP już to odrzuca). Wniosek: jeśli jeden numer z tytułu pasuje do więcej niż jednej faktury, przelew zostaje bez zmian z ⚠.

### 6. Numery KSeF już obecne w tytule (5/7)

- Pliki zrobione obecną, błędną wersją mogą mieć cudzy numer KSeF. Po naprawie warunek „już ma numer KSeF” (linia 106) sprawdza tylko, czy właściwe numery są, i nie widzi obcego. Wniosek: znaleźć w tytule wszystkie ciągi o kształcie numeru KSeF (`\d{10}-\d{8}-[0-9A-F]{12}-[0-9A-F]{2}`); obcy numer → ⚠ i bez zmian.
- Numer KSeF zawiera cyfry daty, więc krótki numer faktury może „pasować” wewnątrz już wpisanego numeru KSeF. Wniosek: wycinać numery KSeF z tytułu przed szukaniem numerów faktur.
- Jeśli tytuł ma tylko część numerów, obecny kod dopisuje wszystkie ponownie (duplikaty). Wniosek: dopisywać tylko brakujące.

### 7. Stronicowanie: „do pustej strony” może zgubić faktury albo zawiesić program (7/7)

Jeśli API ogranicza `$top` do np. 50, a `skip` dalej rośnie o 100, giną pozycje 50–99 z każdej setki. Jeśli API ignoruje `$skip`, pusta strona nigdy nie przyjdzie i okienko wisi na zawsze („Nie odpowiada”). Wniosek: `skip += len(page)`, koniec na pustej stronie, błąd, gdy strona powtarza poprzednią albo po limicie stron. Opcjonalnie `$orderby`, żeby kolejność była stała.

### 8. Łapanie błędów w okienku (7/7)

`save_key` i `CONFIG.unlink()` są poza `try` (linie 129–132), `pick` i `reveal` nie mają obsługi błędów. W `.exe` bez konsoli taki błąd znika. Wniosek: jedno nadpisanie `App.report_callback_exception`, które pokazuje komunikat, obejmuje wszystkie przyciski. Do tego `i.get("Number")` i bezpieczne czytanie `GrossTotal`, żeby jeden uszkodzony rekord nie zatrzymał całej paczki. Błąd zapisu klucza nie powinien wyglądać jak porażka całego przebiegu, bo plik `_ksef` już jest zapisany.

### 9. Stany wyniku: trzy nie wystarczą (6/7)

„ok / uwaga / pominięty” nie odróżnia „dopisano” od „już było”, a to jest właśnie B6. „Pominięty” koliduje z dzisiejszym `None` (nagłówki, US, ZUS, niepokazywane w raporcie). Propozycje:
- stany: **dopisano / już było / uwaga**, a `None` zostaje dla linii, które nie są przelewem do dostawcy;
- prostsze rozwiązanie B6: licznik liczy linie, gdzie `nowa != stara`. Nie zależy od treści komunikatów;
- zmiana kształtu raportu wymaga zmiany `convert` i okienka w jednym kroku;
- zrobić to najpierw, bo punkty 1–6 z tego korzystają.

### 10. Użytkownik nie jest w stanie sprawdzić ⚠ (3/7)

Raport pokazuje tylko 35-znakowe numery KSeF. „Sprawdź tytuł w banku” nic nie daje, jeśli nie widać, której faktury dotyczy numer. Propozycje:
- przy każdym numerze KSeF pokazać numer faktury i sposób dopasowania (numer / bez rachunku / kwota);
- „brak dopasowania” z podpowiedzią: faktura niezaksięgowana w rejestrze, wystawiona przed „Faktury od” albo brak numeru w tytule;
- na górze: „Pobrano N faktur, w tym M z numerem KSeF, od …”. Ta informacja znika razem z wersją cmd, a bez niej zły klucz albo zła data wyglądają jak masa „brak dopasowania”;
- zamiast „potrzebny identyfikator zbiorczy”: „najwyżej 4 faktury w jednym przelewie”.

### 11. Źródło faktur: rejestr VAT nie ma faktur przed zapłatą (POTWIERDZONE przez autora)

Program pobiera faktury z rejestru VAT zakupu (`vatpurchasebooks`). Autor potwierdził: **klienci płacą przed zaksięgowaniem**. W chwili eksportu paczki większości płaconych faktur nie ma więc w rejestrze. Program kończy wtedy na „brak dopasowania” albo, co gorsze, na zapasie po kwocie (punkt 1), który dobiera starszą fakturę.

Co mówi dokumentacja API Betterfly (pomoc.comarchbetterfly.pl, strony „API – Informacje ogólne”, „API – Faktura zakupu”, „API – Rejestr VAT Zakupu”, „API – Filtrowanie zasobów”, stan na 2026-12-09):
- Numer KSeF (`KsefNumber`, `KsefDate`) ma tylko `v1.8/vatpurchasebooks`, czyli rejestr VAT.
- `v1.4/purchaseinvoices` (faktury zakupu w module handlowym) ma `Number` (numer wewnętrzny), `ReferenceNumber` (numer obcy, czyli numer faktury dostawcy), `GrossTotal`, `SellingPartyBankAccountNumber`, `PaymentStatus`. **Pola z numerem KSeF w dokumentacji nie ma.**
- API nie ma osobnego zasobu dla faktur odebranych z KSeF, które czekają na przeniesienie do rejestru albo do faktur zakupu.
- API obsługuje `$orderby`, `$skip` i `$top`. Limitu `$top` dokumentacja nie podaje.
- `vatpurchasebooks` ma pola `Correction` i `CorrectedDocumentNumber`, więc korektę da się rozpoznać.

Możliwe kierunki (do decyzji autora):
- **A. Faktury z KSeF bezpośrednio** (API Krajowego Systemu e-Faktur, wyszukiwanie faktur otrzymanych). Faktura jest tam od razu po wystawieniu, niezależnie od księgowania. Wymaga tokenu KSeF klienta z prawem do przeglądania faktur. Dane: numer KSeF, numer faktury, NIP sprzedawcy, kwota brutto; rachunek dostawcy jest w treści faktury (XML), więc trzeba ją pobrać. To największa zmiana: nowe API, nowy klucz w okienku, dopasowanie po NIP zamiast po rachunku z Betterfly.
- **B. Zmiana procesu w Betterfly:** klient przed eksportem paczki przenosi faktury odebrane z KSeF do faktur zakupu albo do rejestru VAT (Betterfly ma na to funkcję). Kod zostaje prawie bez zmian, ale wymaga dyscypliny od każdego klienta. Do sprawdzenia: czy `purchaseinvoices` zwraca numer KSeF, mimo że dokumentacja go nie wymienia.
- **C. Bez zmiany źródła:** program działa tylko dla faktur już zaksięgowanych. Dla reszty każe uzupełnić ręcznie. Nie rozwiązuje problemu, o którym mówi autor.

### Ideal Final Result

Program nie zgaduje. ✔ pojawia się tylko wtedy, gdy zgadzają się numer faktury, dostawca (rachunek lub NIP) i jednoznaczność. Każda ścieżka zapasowa (kwota, faktura bez rachunku) daje ⚠ i mówi, której faktury dotyczy. Wszystkie potrzebne dane już są: wszystkie faktury z rejestru, NIP w numerze KSeF i w `/IDC/`, powiązanie rachunek–NIP.

## Goals vs. Non-Goals

* **In-Scope Goals:**
  - Usunięcie wersji cmd: `CLIENT_ID`/`CLIENT_SECRET`, `run()`, `argparse`, opis „uruchom w cmd”, nieużywane importy, sekcja w README.
  - Testy uruchamiane przed budowaniem `.exe` (`zbuduj_exe.bat` przerywa, gdy test nie przejdzie).
  - Stany wyniku (dopisano / już było / uwaga) zamiast szukania słów w komunikacie; polskie litery w komunikatach.
  - Dopasowanie: wszystkie faktury przed filtrem KSeF; regex z granicami na oryginalnym tytule; najdłuższe dopasowanie; kontrola NIP z numeru KSeF; ⚠ przy kwocie, braku rachunku, zgubionej fakturze, powtórzonym numerze, obcym numerze KSeF.
  - MPP: bez zmian i ⚠, gdy tytuł przekroczyłby 140 znaków, nie ma `/INV/` albo NIP ≠ `/IDC/`. Zwykły: ⚠, gdy ucięto linie opisu.
  - Stronicowanie z `skip += len(page)` i ochroną przed pętlą.
  - Obsługa wszystkich błędów w okienku przez `report_callback_exception`.
  - Raport: numer faktury przy numerze KSeF, liczba pobranych faktur, podpowiedzi przy „brak dopasowania”.
  - README: nowe zasady dopasowania i ⚠; uwaga, żeby nie przerabiać starych plików `_ksef`, tylko robić je od nowa z eksportu Betterfly.
  - Bez zmian: ścieżka i format klucza (`%APPDATA%\KSeF-przelewy\klucz.bin`, JSON `id`/`secret`), końcówka `_ksef`, nazwa exe.
* **Out-of-Scope Non-Goals:**
  - B7: kodowanie cp852, nieaktualny przycisk „Pokaż gotowy plik”, praca w osobnym wątku, nazwa `_ksef_ksef`, przypięcie wersji PyInstaller.
  - Zera wiodące w numerach („01/2026” vs „1/2026”) i skrócone kolejne numery w tytule („FV 15/12/2026, 16/12/2026”): dziś też nie działają; zostają jako znane ograniczenia w README.
  - Zapłata po korekcie, gdy tytuł podaje tylko oryginał.

## Alternatives Weighed

- **Faktury bez rachunku dopasowywane tylko, gdy nic innego nie pasuje, zawsze z ⚠** (plan wyjściowy). Odrzucone przez recenzentów: gubi po cichu drugą fakturę w przelewie za dwie faktury i nadal wpisuje cudzy numer, gdy jest jedyny. Zastąpione kontrolą NIP z numeru KSeF plus ⚠.
- **Granica dopasowania na wyniku `norm()`.** Odrzucone: `norm()` usuwa wszystkie granice; naiwna wersja psuje „Zapłata za FV …”.
- **Granica „żadnej litery ani cyfry obok”.** Odrzucone: psuje „FV15/12/2026”, gdy w rejestrze jest „15/12/2026”. Przyjęta wersja odrzuca tylko sklejenie cyfry z cyfrą i litery z literą.
- **Stronicowanie „do pustej strony” bez innych zmian.** Odrzucone: przy limicie `$top` < 100 gubi faktury, przy ignorowanym `$skip` wisi bez końca.
- **Szeroki `except Exception` tylko w `run()`.** Odrzucone: nie obejmuje `save_key`, `pick`, `reveal`. Zamiast tego `report_callback_exception`.
- **Trzy stany ok / uwaga / pominięty.** Odrzucone: nie naprawiają B6 i kolidują z `None`.
- **Sprawdzanie sumy kwot faktur z kwotą przelewu (⚠ przy różnicy).** Do decyzji, nie odrzucone. Jedna linia, wyłapuje wiele przypadków złego dopasowania. Wadą jest ⚠ przy każdej płatności częściowej, potrąceniu albo skoncie, co może wyuczyć użytkownika ignorowania ⚠.
- **Zostawienie przelewu MPP bez zmian przy > 140 znakach vs skracanie części `/TXT/`.** Do decyzji. Bez zmian jest bezpieczniej, ale od 2027 taki przelew trzeba poprawić ręcznie.
- **Test w osobnym `test_ksef.py` vs `if __name__ == "__main__": selftest()` w module.** Recenzenci: oba w porządku; wersja w module to jeden plik mniej.

## Key Decisions & Staging for Next Steps

Ustalone:
1. Zostaje tylko program z okienkiem (decyzja autora).
2. Program ma pobierać numery KSeF do paczki `.txt`, bo Betterfly nie robi tego sam (decyzja autora).
3. Klienci płacą faktury **przed** zaksięgowaniem (odpowiedź autora). Rejestr VAT nie wystarcza jako źródło (punkt 11).
4. Faktury bez rachunku zdarzają się **rzadko** (odpowiedź autora). Faktura bez rachunku, ale z NIP-em pasującym do dostawcy, może być wpisana bez ⚠. Faktura z nieznanym NIP-em: ⚠ i bez zmian.

5. **Źródło faktur: wstępnie B** (odpowiedź autora: „może B”). Klient przed eksportem paczki przenosi faktury odebrane z KSeF do rejestru VAT zakupu w Betterfly. Program dalej czyta `vatpurchasebooks`, bo tylko ten zasób ma numer KSeF. Faktur zakupu (`purchaseinvoices`) nie dodajemy jako drugiego źródła, dopóki ktoś nie sprawdzi prawdziwym kluczem, że zwracają numer KSeF. Komunikat „brak dopasowania” ma mówić wprost: „Jeśli faktura jest w KSeF, przenieś ją do rejestru VAT zakupu i uruchom program ponownie”.

Otwarte, do decyzji przed wdrożeniem:
1. **Czy w B klient może sam przenieść fakturę z KSeF do rejestru VAT zakupu, czy robi to tylko biuro?** Jeśli tylko biuro, B oznacza, że biuro musi to zrobić przed każdą płatnością klienta, a to jest ten sam problem w innym miejscu. Sprawdzić na jednym kliencie: przenieść fakturę do rejestru, wyeksportować paczkę, uruchomić program.
2. Sprawdzanie sumy kwot: tak / nie.
3. MPP > 140 znaków: zostawić bez zmian czy skracać `/TXT/`.
4. Test: osobny plik czy w module.

Kolejność wdrożenia (każdy krok z testem):
1. Usunięcie cmd + stany wyniku + licznik (B6) + polskie komunikaty + `report_callback_exception`.
2. Dopasowanie: wszystkie faktury przed filtrem KSeF, regex z granicami, najdłuższe dopasowanie, wycinanie istniejących numerów KSeF, ⚠ dla kwoty, braku rachunku, powtórzeń, obcych numerów.
3. Kontrola NIP (ustalone w punkcie 4).
4. MPP 140 / brak `/INV/`, ucięty opis.
5. Stronicowanie.
6. Raport w okienku + README + test w `zbuduj_exe.bat` + numer wersji w tytule okna.

Nie sprawdzono: prawdziwe API Betterfly (limit `$top`, zachowanie `$skip`, nazwy pól, sposób zapisu korekt), prawdziwa paczka Elixir-O z Betterfly, działanie na Windows.
