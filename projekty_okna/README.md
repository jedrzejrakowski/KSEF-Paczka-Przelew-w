# Cztery projekty nowego okna KSeF-przelewy

Okno w wersji 1.1 ma szare ramki w stylu Windows XP i wypisuje wynik jako zwykły tekst.
Poniżej są cztery kierunki zmian. Każdy ma makietę z tymi samymi przykładowymi danymi:
6 przelewów, z których 3 mają dopisany numer, 1 miał go już wcześniej, a 2 trzeba sprawdzić.

Makiety są w `makiety.py`. Uruchamia się je poleceniem `python makiety.py 1` (albo `2`, `3a`, `3b`, `4`).
Nie łączą się z Betterfly. Zrzuty powstały na Linuksie z krojem Inter. W Windows będzie Segoe UI,
więc litery wyjdą trochę węższe.

Wszystkie projekty zmieniają tylko `ksef_przelewy_okno.py`. Logika dopasowania faktur
(`betterfly_ksef_przelewy.py`) i testy zostają bez zmian.

---

## 1. Odświeżony klasyk

![Projekt 1](projekt1.png)

To samo okno i ta sama kolejność kroków, tylko w nowym wyglądzie:

- białe karty na jasnoszarym tle;
- numerowane nagłówki kroków;
- jeden wyraźny niebieski przycisk;
- wynik jako tabela z kolorem wiersza zależnym od statusu: zielony, szary, żółty.

- **Zależności:** brak. Wystarczy wbudowany motyw `clam` i własne kolory.
- **Zmiana dla użytkownika:** najmniejsza, bo wszystko jest tam, gdzie było.
- **Słabe strony:** pola klucza API zajmują miejsce przy każdym uruchomieniu, choć wpisuje się
  je raz. Datę nadal trzeba wpisać ręcznie w formacie RRRR-MM-DD.
- **Nakład pracy:** mały, około 120 linii w oknie.

## 2. Windows 11 (motyw Sun Valley)

![Projekt 2](projekt2.png)

Gotowy motyw `sv-ttk`, który wygląda jak systemowe aplikacje Windows 11. Ma przełącznik trybu
jasnego i ciemnego. Klucz i paczka są obok siebie, więc okno jest niższe.

- **Zależności:** pakiet `sv-ttk`, około 1 MB grafik. Do budowania exe trzeba dodać
  `--collect-data sv_ttk`. W trybie ciemnym kolorowe tło wierszy trzeba zastąpić kolorowym tekstem.
- **Zmiana dla użytkownika:** wygląd „jak nowy Windows” przy tym samym układzie co projekt 1.
- **Słabe strony:** zależność od cudzego motywu. Wygląda nowocześnie, ale nie upraszcza pracy.
- **Nakład pracy:** mały, plus zmiana w `zbuduj_exe.bat` i w workflow.

## 3. Kreator 1-2-3

| Przed uruchomieniem | Po uruchomieniu |
| --- | --- |
| ![Projekt 3a](projekt3a.png) | ![Projekt 3b](projekt3b.png) |

Zmienia się sposób pracy, nie tylko wygląd:

- **Klucz API:** po zapisaniu znika i zostaje pasek „✓ Klucz zapisany · Zmień”.
- **Paczka:** duże pole wyboru pliku. Od razu pokazuje liczbę przelewów i łączną kwotę
  z paczki, zanim cokolwiek zostanie wysłane do Betterfly.
- **Data:** zamiast wpisywania przyciski „3 / 6 / 12 mies.”, więc znika błąd „Zła data”.
- **Wynik:** trzy kafle z liczbami i lista tylko tych przelewów, które trzeba poprawić w banku.
  Pełna lista otwiera się po kliknięciu.
- **Nowa paczka:** przycisk wraca do kroku 2 bez zamykania okna.

- **Zależności:** brak.
- **Zmiana dla użytkownika:** największa, ale w stronę prostoty. Przy typowym użyciu, gdy klucz
  jest już zapisany, robi się dwa kliknięcia: wybór pliku i „Dodaj numery KSeF”.
- **Słabe strony:** dwa ekrany zamiast jednego. Rzadko potrzebna własna data musi mieć osobne
  miejsce, np. „inna data…”.
- **Nakład pracy:** średni, około 200 linii. Podgląd liczby przelewów i kwoty wymaga małej
  funkcji czytającej paczkę.

## 4. Panel z wynikami

![Projekt 4](projekt4.png)

Ustawienia są w ciemnym pasku po lewej, wyniki zajmują resztę okna:

- kafle z liczbami;
- filtr „Wszystkie / Do sprawdzenia / Dopisane”;
- tabela;
- pasek z gotowym plikiem i przyciskami „Pokaż w folderze” i „Kopiuj ścieżkę”.

- **Zależności:** brak.
- **Zmiana dla użytkownika:** wygodne przy dużych paczkach (kilkadziesiąt przelewów), bo
  filtr pokazuje same problemy. Klucz jest stale widoczny w pasku.
- **Słabe strony:** okno jest szerokie (około 1040 px). Na laptopie 1366 px się mieści, ale
  przy pomniejszonym oknie tabela się ściska.
- **Nakład pracy:** średni, około 180 linii z filtrowaniem tabeli.

---

## Uwagi wspólne dla wszystkich projektów

- **Ikona 📄:** Tk 8.6 w Windows nie zawsze rysuje znaki spoza podstawowego zakresu Unicode.
  W wersji docelowej zastąpię ją znakiem z zakresu podstawowego albo małym obrazkiem PNG.
- **Kopiowanie z tabeli:** tabela zamiast tekstu oznacza, że nie da się zaznaczyć wyniku myszką
  i skopiować. W docelowej wersji trzeba dodać przycisk „Kopiuj raport”.
- **Teksty:** komunikaty o błędach i statusy zostają te same. Zmienia się tylko sposób ich pokazania.

## Rekomendacja

**Projekt 3, czyli kreator, w kolorach z projektu 1.** Uzasadnienie:

- Najczęstsza praca z programem to „wybierz plik → uruchom → popraw w banku to, co żółte”.
  Kreator skraca dokładnie tę ścieżkę.
- Usuwa dwa źródła pomyłek: ręcznie wpisywaną datę i przeoczenie ostrzeżeń w długim tekście.
- Nie wymaga nowych zależności, więc budowanie exe się nie zmienia.

Projekt 4 lepiej pasuje, jeśli paczki mają zwykle kilkadziesiąt przelewów i liczy się
przeglądanie całej tabeli. Projekt 2 tylko zmienia wygląd, bez uproszczenia pracy.

---

## 5. Qt z wyglądem Windows 11 (`makieta_qt.py`)

| Jasny | Ciemny |
| --- | --- |
| ![Qt jasny](qt_jasny.png) | ![Qt ciemny](qt_ciemny.png) |

Okno zamiast w tkinterze jest w Qt (PySide6) z kontrolkami Fluent, czyli w stylu aplikacji
Ustawienia z Windows 11: zaokrąglone karty, systemowe ikony, lista rozwijana zamiast wpisywania
daty i pasek z podsumowaniem nad tabelą. Motyw jasny i ciemny przełącza się razem z systemem.

- **Zależności:** `PySide6-Fluent-Widgets` (z nim PySide6). Exe urośnie z około 10 MB do 40–60 MB
  i będzie startować 2–3 s dłużej.
- **Licencja:** kontrolki Fluent są na GPLv3, więc cały program też musiałby być na GPLv3. Kod
  i tak jest publiczny. Alternatywą bez GPL jest sam PySide6 (LGPL) z wbudowanym stylem
  „windows11”. Wygląda prawie tak samo, ale ma mniej gotowych elementów.
- **Zmiana w kodzie:** nowy plik okna (około 200 linii) i zmiana w budowaniu exe. Logika
  i testy bez zmian.

---

## 6. Styl macOS (`makieta_mac.py`)

![macOS](mac.png)

Mniej tekstu, więcej grafiki, wyraźne kolory systemowe Apple:

- kolorowe ikony ustawień;
- przycisk z gradientem;
- wykres pierścieniowy z liczbami;
- lista przelewów z kolorowymi znaczkami statusu, w której problemy są podświetlone na pomarańczowo.

Pasek tytułu ma „światła” jak w macOS, więc okno jest bez systemowej ramki Windows.
Wystarczy sam PySide6 na licencji LGPL, bez kontrolek Fluent na GPL.

### Klucz API

![Klucz API](mac_klucz.png)

Pojawia się przy pierwszym uruchomieniu i po kliknięciu kafla „Klucz API”. Okno główne pod
spodem jest rozmyte, a karta z kluczem wysuwa się na środek, jak arkusze w macOS.

### Zakres dat faktur

![Zakres dat](mac_daty.png)

Po kliknięciu kafla „Faktury od – do” otwiera się okno wyboru zakresu dat:

- szybkie zakresy: ten miesiąc, 3, 6 i 12 miesięcy, ten rok;
- dwie kartki kalendarza z zaznaczonym zakresem;
- pola „Od” i „Do” do wpisania daty ręcznie.

W logice potrzebny jest dodatkowy warunek w zapytaniu do Betterfly:
`IssueDate le datetime'<do>'`, obok obecnego `IssueDate ge datetime'<od>'`.
