# Výchozí audit Portable Deck

Audit vychází z worktree `vacation/group-vacation-plan` na commitu `f174783`.
`roadmap.txt` a ignorovaný backlog `game_features_todo.txt` byly k dispozici
v hlavním checkoutu PortableDeck. Scénáře níže pokrývají konkrétní kroky
partie přes herní jádro a existující testy.

## Kontroly

- `python -m unittest discover -s tests` → 1041 testů, 43,736 s, OK (kód 0).
- Samostatný průchod přes `Game` a `GameSession` ověřil scénáře F05 a F09
  se zkušebními kartami a odděleným dobíracím balíčkem.

## Vybrané scénáře z backlogu

| Scénář | Zjištění ve worktree | Výsledek |
| --- | --- | --- |
| The Resistance, anonymní odevzdání jednotlivých karet (F09, zaškrtnuto) | Dva hráči postupně položili po jedné kartě rubem nahoru. Výběr obou karet šel vrátit do prázdného sdíleného dobíracího balíčku a zamíchat. V balíčku zůstaly obě karty, veřejný log a výsledky návratu a míchání neobsahovaly jejich identity. | Regresní kandidát pro jednokaretní okliku. Pokrytí dílčích operací je v `tests/cards/test_tablereturn.py` a `tests/draw/test_shuffledrawdeck.py`. |
| Exploding Kittens, vrácení bomby po Defuse (F05, otevřeno) | Přímé vložení z ruky do třetí pozice vypsalo veřejně identitu i pozici. Oklika přes stůl rubem nahoru podporuje návrat na vrch nebo spodek a veřejně uvádí který konec. Míchání zase ruší zvolenou pozici. | Potvrzená mezera pro volbu tajné hloubky. Úkol je uveden níže. |
| Hanabi, skrytá vlastní ruka | Nastavení viditelnosti přiřazuje každé ruce samostatný seznam oprávněných hráčů, který může vynechat vlastníka. `tests/gui/test_cardsvisibility.py` kontroluje směrová oprávnění včetně skryté vlastní ruky. | Kontrolní scénář bez nového úkolu pro inverzní viditelnost. |

### Potvrzený úkol F05

Přidat volitelnou soukromou akci pro návrat vybrané karty z vlastní ruky
do libovolné platné mezery v dobíracím balíčku. Ostatní hráči se dozvědí,
že k návratu došlo. Identita karty ani poloha nesmějí být ve veřejném
logu, událostech a výsledcích dostupných ostatním. Ověřit krok po Defuse
s volbou vnitřní pozice ve větším balíčku a následným dobíráním z něj.

## Rozsah nastavení

Roadmapa odkazuje na `docs/settings-scope.md`. Soubor v tomto stromu ani
v hlavním checkoutu není. Původní návrh byl dohledán v reflogu a přečten
příkazem `git show 9e2c892:docs/settings-scope.md`. Pro aktuální stav
platí chování schématu, formulářů a presetů v tomto worktree.

- `portable_deck/core/settingsschema.py` poskytuje výchozí hodnoty.
  `portable_deck/app/settingswindow.py` má společný formulář pro počet
  hráčů, počáteční ruku, balíček a jména. Herní volby jsou v Game Settings
  a předvolby rozhraní v Basic Settings.
- `portable_deck/app/configurationinfo.py` vyjímá z pravidel presetu
  `APP_SETTINGS` a metadata konfigurace. `APP_SETTINGS` zahrnuje skutečný
  počet hráčů i předvolby jako Undo, autosave a potvrzení hotseat. Jména,
  přiřazení týmů, dealer, index pevného startu a `save_discard_on_exit`
  zůstávají v této verzi součástí hodnot ukládaných presetem. Schéma
  neobsahuje samostatné pole pro minimální či maximální počet hráčů v presetu.
- `portable_deck/app/settingspresets.py` při načtení ponechá aktuální
  `APP_SETTINGS`, ověří počet hráčů v rozsahu 1–20 a upraví podporované
  seznamy podle aktuálního počtu. Kompatibilitu starších presetů oznamuje
  při chybějících, neznámých nebo opravovaných hodnotách. Průchod od
  uložení přes načtení po založení hry ověřuje
  `tests/settings/test_presetlifecycle.py`. Další případy jsou v
  `tests/settings/test_settingspresets.py` a `tests/settings/test_settingsvalidation.py`.
