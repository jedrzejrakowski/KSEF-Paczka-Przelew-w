# KSeF-przelewy

Program dopisuje numery KSeF do tytułów przelewów w paczce wyeksportowanej z Comarch Betterfly. Numery pobiera z rejestru VAT zakupu przez API Betterfly. Od płatności z 1 stycznia 2027 r. numer KSeF faktury trzeba podawać w tytule przelewu.

> Program nie jest produktem firmy Comarch i nie jest z nią powiązany. Nazwa Betterfly służy tylko do opisu, z czym program współpracuje.

## Jak używać

1. Pobierz **[KSeF-przelewy.exe](https://github.com/jedrzejrakowski/KSEF-Paczka-Przelew-w/releases/latest/download/KSeF-przelewy.exe)** (zawsze najnowsza wersja, obecnie [1.2](https://github.com/jedrzejrakowski/KSEF-Paczka-Przelew-w/releases/download/v1.2/KSeF-przelewy.exe); wcześniejsze w zakładce [Releases](https://github.com/jedrzejrakowski/KSEF-Paczka-Przelew-w/releases)) i uruchom go. Przy pierwszym uruchomieniu Windows może pokazać ostrzeżenie: kliknij **Więcej informacji → Uruchom mimo to**.
2. Przy pierwszym uruchomieniu wpisz **Client ID** i **Client Secret** z Betterfly (Ustawienia → Konto i profil → Publiczne API). Program zapamięta je zaszyfrowane na tym komputerze. Klucz zmienisz później kafelkiem **Klucz API**.
3. W Betterfly wyeksportuj paczkę przelewów do pliku. Wskaż ją kafelkiem **Paczka** albo przeciągnij plik na okno programu.
4. Kafelkiem **Faktury od – do** wybierz okres wystawienia faktur (domyślnie ostatnie 6 miesięcy).
5. Kliknij **Dodaj numery KSeF**. Obok paczki powstanie plik z dopiskiem `_ksef`, np. `przelewy_ksef.txt`.
6. Wgraj plik `_ksef` w bankowości. **Przed podpisaniem sprawdź tytuły przelewów**, zwłaszcza te oznaczone w programie pomarańczowym znakiem **!** (są na górze listy).

## Co nowego w wersji 1.2

- Nowe okno: kafelki z kluczem API, paczką i zakresem dat, wykres wyniku i lista przelewów (te do sprawdzenia na górze).
- Zakres dat faktur **od – do** wybierany w kalendarzu (wcześniej tylko „od daty”).
- Paczkę można przeciągnąć na okno, a raport skopiować przyciskiem **Kopiuj raport**.
- Okno nie zamarza podczas pobierania faktur. Zapisany klucz API z wersji 1.1 działa dalej.

## Zanim wyeksportujesz paczkę

Program bierze numery KSeF z **rejestru VAT zakupu** w Betterfly. Faktura odebrana z KSeF, której jeszcze nie przeniesiono do rejestru, nie zostanie znaleziona. Przed eksportem paczki przenieś do rejestru VAT zakupu faktury, które płacisz.

## Co program zmienia

- **Przelew zwykły:** numer KSeF trafia do pierwszej linii tytułu, a dotychczasowy opis przesuwa się niżej. Przy kilku fakturach w jednym przelewie każdy numer dostaje osobną linię (najwyżej 4). Jeśli opis się nie zmieści, jego koniec jest ucinany, a przelew dostaje **!**.
- **Przelew MPP:** numer KSeF zastępuje numer faktury w polu `/INV/`.
- **Bez zmian zostają:** przelewy do US i ZUS, przelewy, które mają już numer KSeF, i wszystkie przelewy oznaczone **!** z dopiskiem „uzupełnij ręcznie” albo „sprawdź ręcznie”.

## Jak program dopasowuje faktury

1. Szuka w tytule numeru faktury z rejestru. Numer musi stać osobno: faktura „1/2026” nie pasuje do tytułu „FV 11/2026”.
2. Faktura musi mieć ten sam rachunek co przelew. Fakturę bez rachunku w Betterfly program przyjmuje tylko wtedy, gdy NIP sprzedawcy (początek numeru KSeF) należy do innej faktury z tym rachunkiem. W przelewie MPP NIP musi się zgadzać z polem `/IDC/`.
3. Jeśli w tytule nie ma numeru faktury, program szuka jednej niezapłaconej faktury na ten rachunek i dokładnie tę kwotę. Taki przelew zawsze dostaje **!**.

**!** oznacza też: kilka różnych faktur o tym samym numerze, faktura bez numeru KSeF, numer KSeF w tytule, który nie pasuje do faktur, tytuł MPP dłuższy niż 140 znaków po wpisaniu numeru, więcej niż 4 faktury w jednym przelewie.

**Pliki `_ksef` zrobione wersją 1.0 zrób od nowa z oryginalnego eksportu Betterfly.** Wersja 1.0 mogła wpisać numer KSeF faktury innego dostawcy, jeśli ta faktura nie miała rachunku w Betterfly.

Znane ograniczenia: numer z zerem na początku („01/2026” zamiast „1/2026”) i skrócony drugi numer („FV 15/12/2026, 16/12/2026”) nie zostaną rozpoznane.

Obsługiwany format paczki: Elixir-O (plik tekstowy, pola rozdzielone przecinkami).

## Budowanie `.exe` ze źródeł

Wymagany Windows 10 lub nowszy i Python 3.10+. Kliknij dwa razy `zbuduj_exe.bat`. Skrypt zainstaluje PySide6 i PyInstaller, a gotowy program pojawi się w folderze `dist`.

Przed budowaniem skrypt uruchamia testy (`python test_ksef.py` i `python test_okno.py`). Jeśli test nie przejdzie, `.exe` nie powstanie.

Uruchomienie ze źródeł bez budowania: `pip install PySide6-Essentials`, potem `python ksef_przelewy_okno.py`.

Nowa wersja dla klientów: zmień `VERSION` w `ksef_przelewy_okno.py`, potem w GitHub **Releases → Draft a new release** z tagiem `v` + ta sama wersja (np. `v1.2`) → **Publish release**. GitHub sam zbuduje `.exe` i dołączy go do wydania.

## Licencja

MIT. Program jest dostarczany „tak jak jest”, bez żadnej gwarancji. Za sprawdzenie przelewów przed ich podpisaniem odpowiada użytkownik.
