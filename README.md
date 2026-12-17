# Elegant Snake

**Polski** · [English](README.en.md)

[![CI](https://github.com/Pawel123j/SNAKE/actions/workflows/ci.yml/badge.svg)](https://github.com/Pawel123j/SNAKE/actions/workflows/ci.yml)

Klasyczny Snake w C# i Avalonia. Gra ma planszę 26×26, trzy poziomy trudności,
różne rodzaje jedzenia, przeszkody, tabelę wyników i ekran wygranej po zajęciu
ostatniego wolnego pola.

![Rozgrywka uruchomiona na Linuksie](docs/screenshots/gameplay.png)

## Pobierz i zagraj

Gotowe paczki są w [Releases](https://github.com/Pawel123j/SNAKE/releases).
Nie wymagają instalacji .NET.

- **Linux x64** (sprawdzone na czystym Ubuntu 24.04 z X11):
  `unzip snake-linux-x64.zip && ./linux-x64/Snake`
- **Windows x64** (sprawdzane automatycznie w CI na runnerze GitHub
  `windows-latest`, Windows Server 2025): rozpakuj `snake-win-x64.zip`
  i uruchom `win-x64\Snake.exe`. Gra nie była uruchamiana ręcznie na
  fizycznym komputerze z Windows.

Każda paczka zawiera jeden plik wykonywalny (`Snake.exe` albo `Snake`)
i opcjonalnie `Snake.pdb` z symbolami do diagnostyki. Gra zapisuje wyniki
w katalogu danych użytkownika (`%APPDATA%\ElegantSnake` na Windows), więc
rozpakowany folder można przenieść lub usunąć bez utraty rekordów.

Sumy SHA-256 są w `SHA256SUMS.txt`. Sprawdzenie po pobraniu:

```bash
sha256sum -c SHA256SUMS.txt --ignore-missing          # Linux
```

```powershell
Get-FileHash snake-win-x64.zip -Algorithm SHA256       # Windows; porównaj z SHA256SUMS.txt
```

Pochodzenie paczki potwierdza
`gh attestation verify snake-win-x64.zip --repo Pawel123j/SNAKE`
(analogicznie dla `snake-linux-x64.zip`).

### Jak powstaje wydanie

Workflow [Release](.github/workflows/release.yml) na każdym PR i pushu na
`main` buduje obie paczki (self-contained, single-file), sprawdza ich
zawartość i uruchamia je:

- `scripts/check_package.py` — paczka zawiera dokładnie samodzielną binarkę
  właściwej architektury (PE x64 z GUI / ELF x86-64 z bitem wykonywania)
  i ewentualnie `Snake.pdb`, bez luźnych bibliotek;
- `scripts/clean_linux_package_test.sh` — paczka Linux w czystym kontenerze
  Ubuntu 24.04 bez .NET, test GUI w Xvfb;
- `scripts/windows_package_smoke.py` — paczka Windows na pulpicie runnera
  z ukrytym .NET: okno, siatka i HUD, wybór poziomu klawiaturą, start,
  ruch węża, pauza (plansza stoi), wznowienie, restart i zamknięcie okna
  z kodem 0. Zrzuty, `app.log` i `result.json` są artefaktem
  `windows-package-test`.

Wydanie powstaje z tagu: `git tag v0.1.0-beta.1 && git push origin v0.1.0-beta.1`.
Tag z myślnikiem daje wydanie testowe (prerelease). Publikacja rusza tylko
wtedy, gdy przeszły testy obu paczek. Do wydania trafiają wyłącznie
`snake-win-x64.zip`, `snake-linux-x64.zip` i `SHA256SUMS.txt` z sumami obu.

## Uruchomienie i sprawdzanie

Wymagany jest .NET 10 SDK (LTS).

```bash
dotnet run
dotnet test tests/SnakeGame.Tests/SnakeGame.Tests.csproj -c Release
dotnet build Snake.csproj -c Release
```

Okno można zmieniać rozmiarem; `Viewbox` skaluje planszę i HUD z zachowaniem
proporcji. Test GUI sprawdza rozstaw linii siatki w oknach 660×738, 400×450
i 800×450. Wyniki są zapisywane atomowo.

## Sterowanie

| Klawisze | Działanie |
|---|---|
| Strzałki / `WASD` | Ruch węża |
| `1` / `2` / `3` | Wybór poziomu w menu: łatwy / normalny / trudny |
| `Enter` / `Spacja` | Start lub nowa gra |
| `P` / `Esc` | Pauza / wznowienie |
| `R` | Restart |
| `M` | Ograniczenie animacji / przywrócenie animacji |

Na łatwym poziomie wąż przechodzi przez krawędzie. Trudny poziom dodaje
przeszkody. Jedzenie daje 5, 10 albo 30 punktów; zajęcie całej planszy kończy
grę stanem zwycięstwa.

## Zrzuty i demo

Zrzuty wykonano z działającego okna Linux X11/Xvfb. Obejmują jedzenie,
zakończenie gry, zapisany rekord po ponownym uruchomieniu oraz mniejsze okno.

| Obraz | Co pokazuje |
|---|---|
| [gameplay.png](docs/screenshots/gameplay.png) | Plansza w trakcie gry |
| [food-collected.png](docs/screenshots/food-collected.png) | Zebrane jedzenie i wynik 10 |
| [game-over.png](docs/screenshots/game-over.png) | Koniec gry i zapisany rekord |
| [best-score-after-restart.png](docs/screenshots/best-score-after-restart.png) | Rekord odczytany w nowym procesie |
| [small-window.png](docs/screenshots/small-window.png) | Widok w oknie 400×450 |

`scripts/smoke_gui.py` sprawdza wybór poziomu, położenie węża podczas pauzy,
wznowienie, restart i skalowanie okna. `scripts/scored_gui.py` prowadzi węża
do jedzenia i porównuje punkty na ekranie końcowym z plikiem wyników oraz
rekordem widocznym po ponownym uruchomieniu.

Oba scenariusze można uruchomić po buildzie Release na Linuksie z Pythonem,
Pillow 12.1 lub nowszym, Xvfb, xauth, xdotool i Tesseract. Każdy przebieg używa
własnego katalogu z wynikami gry.

```bash
demo_dir=$(mktemp -d)
xvfb-run -a python scripts/smoke_gui.py --output "$demo_dir/smoke"
xvfb-run -a python scripts/scored_gui.py --output "$demo_dir/scored"
```

## Zakres walidacji

Na Linuksie z SDK .NET 10.0.404 przeszły 44 testy xUnit oraz oba scenariusze
GUI w X11/Xvfb. W niezależnych rundach gra zapisała i ponownie wyświetliła
wyniki 5, 10 i 30 punktów. Rundy ukończono bez urządzenia audio.
Odtwarzanie dźwięku jest zaimplementowane tylko dla Windows.

Paczka Windows przechodzi w CI test uruchomienia opisany wyżej. Nie obejmuje
on dźwięku, zapisu tabeli wyników ani ekranu końca gry; te elementy
sprawdza na razie tylko przebieg linuksowy.

## Struktura

- `SnakeGame.cs` — logika ruchu, kolizji, jedzenia i zwycięstwa.
- `GameControl.cs` / `GameRenderer.cs` — wejście, przebieg gry i rysowanie.
- `Scoreboard.cs` — odczyt i atomowy zapis wyników.
- `tests/SnakeGame.Tests/` — testy logiki i regresja pełnej planszy.
- `scripts/` — testy GUI sterujące uruchomioną aplikacją i testy paczek gracza.

Wszelkie prawa zastrzeżone. © 2026 Paweł Jankowicz. Bez pisemnej zgody autora nie wolno używać, kopiować, modyfikować ani rozpowszechniać kodu. Szczegóły: [LICENSE](LICENSE).
