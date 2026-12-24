# Robot ofert

Codziennie około 6:17 pobiera oferty z Adzuna i Jooble, filtruje je i aktualizuje Twoją stronę. Nie używa AI ani żadnej subskrypcji.

## Uruchomienie (raz, na komputerze)

1. **Klucz Adzuna.** Załóż darmowe konto na https://developer.adzuna.com i skopiuj `App ID` oraz `App Key`.
2. **Klucz Jooble (opcjonalnie).** Wypełnij formularz na https://pl.jooble.org/api/about. Klucz musi być z polskiej wersji serwisu.
3. **Repozytorium.** Na https://github.com wybierz **New repository**, ustaw **Public** i utwórz je. Kliknij **uploading an existing file** i przeciągnij rozpakowaną zawartość folderu `robot-ofert`. Zatwierdź przez **Commit changes**.
4. **Sprawdź plik harmonogramu.** W repozytorium musi być `.github/workflows/robot.yml`. Jeśli go brakuje (foldery z kropką bywają ukryte), wybierz **Add file > Create new file**, wpisz nazwę `.github/workflows/robot.yml` i wklej treść pliku `robot-harmonogram.txt`.
5. **Klucze.** Wejdź w **Settings > Secrets and variables > Actions > New repository secret** i dodaj:
   - `ADZUNA_APP_ID`
   - `ADZUNA_APP_KEY`
   - `JOOBLE_KEY` (jeśli go masz)

   Kluczy nie wpisuj w żadnym pliku, bo repozytorium jest publiczne.
6. **Strona.** W **Settings > Pages** ustaw **Source: GitHub Actions**.
7. **Start.** W zakładce **Actions** wybierz **Robot ofert > Run workflow**. Po zielonym znaczku adres strony jest w szczegółach uruchomienia i w **Settings > Pages**.

## Ustawienia (`ustawienia.json`)

Edytujesz na GitHubie ikoną ołówka. Zmiany zadziałają przy następnym uruchomieniu.

- `minimalna_stawka_za_godzine`: odrzuca oferty z niższą podaną stawką. Oferty bez stawki zostają.
- `profile`: `wlaczony` ustaw na `true` lub `false`. Tu włączysz zlecenia zdalne i zmienisz zapytania. Każde zapytanie zużywa limit serwisu, więc trzymaj ich kilka.
- `punkty_za_slowa`: im więcej punktów, tym wyżej oferta. Wystarczy początek słowa.
- `minimalna_liczba_punktow`: ustaw np. 2, gdy ofert jest za dużo.
- `odrzuc_gdy_w_tytule`, `odrzuc_gdy_gdziekolwiek`: słowa, które skreślają ofertę.

## Telegram (opcjonalnie)

Utwórz bota u `@BotFather` i napisz do niego dowolną wiadomość. Dodaj sekrety `TELEGRAM_TOKEN` i `TELEGRAM_CHAT_ID` (swój numer czatu).

## Dobrze wiedzieć

- Strona i ustawienia są publiczne. Oznaczenia „Wysłane” i „Odrzucone” widzisz tylko Ty, bo zapisują się w Twojej przeglądarce, osobno na każdym urządzeniu.
- Gdy coś nie działa, otwórz ostatnie uruchomienie w **Actions** i przeczytaj krok „Szukaj ofert”.
- Podgląd na komputerze z Pythonem: `python robot.py --demo`.
