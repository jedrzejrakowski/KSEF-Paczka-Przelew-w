# KSeF-przelewy

Program dopisuje numery KSeF do tytułów przelewów w paczce wyeksportowanej z Comarch Betterfly. Numery pobiera z rejestru VAT zakupu przez API Betterfly. Od płatności z 1 stycznia 2027 r. numer KSeF faktury trzeba podawać w tytule przelewu.

> Program nie jest produktem firmy Comarch i nie jest z nią powiązany. Nazwa Betterfly służy tylko do opisu, z czym program współpracuje.

## Jak używać

1. Pobierz `KSeF-przelewy.exe` z zakładki **Releases** i uruchom go. Przy pierwszym uruchomieniu Windows może pokazać ostrzeżenie: kliknij **Więcej informacji → Uruchom mimo to**.
2. Wpisz **Client ID** i **Client Secret** z Betterfly (Ustawienia → Konto i profil → Publiczne API). Program zapamięta je zaszyfrowane na tym komputerze.
3. W Betterfly wyeksportuj paczkę przelewów do pliku i wskaż ją przyciskiem **Wybierz plik…**.
4. Kliknij **Dodaj numery KSeF**. Obok paczki powstanie plik z dopiskiem `_ksef`, np. `przelewy_ksef.txt`.
5. Wgraj plik `_ksef` w bankowości. **Przed podpisaniem sprawdź tytuły przelewów**, zwłaszcza te oznaczone w programie znakiem ⚠.

## Co program zmienia

- **Przelew zwykły:** numer KSeF trafia do pierwszej linii tytułu, a dotychczasowy opis przesuwa się niżej. Przy kilku fakturach w jednym przelewie każdy numer dostaje osobną linię (najwyżej 4).
- **Przelew MPP:** numer KSeF zastępuje numer faktury w polu `/INV/`.
- **Bez zmian zostają:** przelewy do US i ZUS, przelewy bez dopasowanej faktury oraz przelewy, które mają już numer KSeF.

Faktura jest dopasowywana po numerze faktury w tytule i rachunku odbiorcy. Jeśli w tytule nie ma numeru, program szuka jednej faktury od tego odbiorcy na dokładnie tę kwotę.

Obsługiwany format paczki: Elixir-O (plik tekstowy, pola rozdzielone przecinkami).

## Budowanie `.exe` ze źródeł

Wymagany Windows 10 lub nowszy i Python 3.10+. Kliknij dwa razy `zbuduj_exe.bat`. Gotowy program pojawi się w folderze `dist`.

Wersja z wiersza poleceń, bez okienka:

```
python betterfly_ksef_przelewy.py paczka.txt --od 2026-06-01
python betterfly_ksef_przelewy.py --test
```

## Licencja

MIT. Program jest dostarczany „tak jak jest”, bez żadnej gwarancji. Za sprawdzenie przelewów przed ich podpisaniem odpowiada użytkownik.
