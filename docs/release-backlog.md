# Backlog Portable Deck před prvním vydáním

Tento pracovní backlog zachycuje potvrzené nálezy z tohoto worktree.
Identifikátory F navazují na `game_features_todo.txt` v hlavním checkoutu.
Úplné postupy a výsledky jsou v [protokolu partií](playtest-report.md),
další podrobnosti v [auditu závislostí](settings-dependencies.md).

## Zkušební partie

| Scénář | Výsledek | První překážka |
| --- | --- | --- |
| Texas Hold’em, 3 hráči | Běžné rozdání skončilo 98 / 104 / 98. All-in s ručním vyúčtováním banků skončil 120 / 120 / 0. | Blindy a pořadí sázek se řídí ručně. F40 chybí při all-in. |
| Sushi Go!, 3 hráči | Dokončena tři kola, výsledek 40 / 32 / 41. | F12 vyžaduje tři samostatná otočení; F13 používá ruční předání přes společný stůl. |
| CABO, 2 hráči | Soukromé nahlédnutí po opravě F02 prošlo pro vlastní i soupeřovu kartu. Slepá výměna prošla přes volný slot ve třech akcích. | F03 chybí v jedné akci; F01 oprávnění řad hlídají hráči. |

## Závislosti a presety

| Úkol | Reprodukce | Podmínka dokončení |
| --- | --- | --- |
| D01 · Závislosti ve formuláři Special actions | Zapnout Special actions, povolit náhled na kartu stolu a vyložení z balíčku. Vypnout stůl. Oba checkboxy zůstávají dostupné. Založit hru nebo načíst stejnou kombinaci z presetu. `peek-table 1` a `reveal-table` jsou zakázané. | Formulář vysvětlí závislost na stole a podřízené ovládání znepřístupní. Po znovuzapnutí se uložené volby obnoví. Stejné chování ověřit pro vyložení více i skrytých karet, vracení ze stolu a akce vyžadující osobní hromádky. |
| D02a · Zdroj počáteční ruky a změna počtu hráčů | Uložit preset pro tři s `deal_starting_hands_from_piles: true` a `initial_hand_sources: ["main","main","main"]`. Načíst se dvěma hráči. Import selže s „Choose one starting hand source per player“. | Použít dvě odpovídající položky. Při zvětšení sestavy doplnit dostupný výchozí zdroj nebo zobrazit opravitelný konflikt. Ověřit i zdroj vlastněný odebraným hráčem a založení hry po importu. |
| D02b · Počty a limity po místech | Uložit `enable_individual_initial_hands: true`, `initial_hand_counts: [1,1,1]`, `enable_turn_draw_limit: true`, `enable_individual_draw_limits: true`, `individual_draw_limits: [1,2,3]` pro tři. Načíst pro dva. Import odstraní individuální rozdání a vypne i společné maximum dobrání. | Zachovat platné hodnoty zbývajících míst a společné pravidlo. Ověřit zmenšení a zvětšení sestavy pro počty karet a všechny čtyři individuální limity. Nové místo dostane dokumentovanou společnou hodnotu. |
| D03 · Místní preference a sestava v presetu | Načíst preset se `save_discard_on_exit: false`, třemi vlastními jmény a aktuálním počtem 2. Místní true se přepíše, jména se zkrátí na dvě. Nové uložení presetu zapíše místní volbu i sestavu, zatímco skutečný počet hráčů vynechá. | Při načtení zachovat místní preference. Nový preset nese pravidla a rozsah hráčů, starší sestava může předvyplnit formulář, save dál obnoví konkrétní sestavu. Přidat testy hranic rozsahu a historického výchozího rozsahu 1–20. |
| D04 · Text pravidel v presetu | Otevřít pojmenované uložení v GUI a prohlédnout JSON i herní přehled pravidel. Formulář a schéma nemají položku pro volný text; přehled se odvodí z modelu. | Volitelný text lze upravit, uložit do presetu a přečíst během partie, včetně načtení save a startu ze staršího presetu bez textu. |
| D05 · Poziční hraní po vypnutí otáčení | Načíst preset se zapnutým stolem, `allow_face_down_table_cards: true`, `enable_flipping: false` a `allow_positioned_play: false`. V založené partii hraní rubem nahoru chybí, ale poziční hraní se zapne. | Odvozovat poziční hraní jen z účinných pravidel. Při vypnutém otáčení se v této konfiguraci používá automatická pozice. Ověřit i to, že stále platí explicitní poziční hraní a poziční hraní vyžadované zapnutými sekvencemi. |

## Herní mechanismy

| Úkol | Reprodukce | Podmínka dokončení |
| --- | --- | --- |
| F01a · Vlastnictví či zóny karet | V CABO založit dvě zakryté řady; se zapnutým braním nebo přesunem může aktuální hráč manipulovat v obou. | Rozlišit vlastní a cizí zónu; povolení k přesunu nezmění viditelnost. Ověřit přes uložení a restart. |
| F01b · Směrové oprávnění Peek a Spy | Po F02 může P1 i P2 nahlédnout do stejné karty, pokud je povolen společný stůl a soukromé nahlédnutí. | Samostatně lze povolit vlastní a soupeřův soukromý náhled. Zamítnutí kartu neodhalí, nezmění tah a neuloží událost s kartou. |
| F03 · Slepá výměna dvou slotů | V CABO zapnout Swap a přesunout kartu na obsazený slot. Přesun selže; výměna z ruky řeší jinou operaci. | Dva platné skryté sloty se prohodí jednou atomickou akcí. Veřejný stav a log neprozradí hodnoty, Undo vrátí obě pozice. Ověřit i odmítnutý cíl bez změny. |
| F05 · Soukromý návrat karty do zvolené hloubky | Po Defuse vložit z ruky do třetí pozice přes stávající volbu vložení; veřejný log uvede kartu a pozici. Viz [výchozí audit](baseline-audit.md). | Volitelná akce umožní jakoukoli platnou mezeru. Veřejný výsledek neobsahuje identitu ani hloubku. Následné dobrání ověří pozici a nezměněné pořadí ostatních karet. |
| F12a · Uzamčení výběru | V Sushi Go! vyložit tři skryté volby a zkusit otočit první před odevzdáním třetí. Běžné otočení je možné. | Po výběru je karta zamčená, odhalení čeká na všechny aktivní hráče. Ověřit soukromí před odhalením a obnovu rozpracované fáze ze save. |
| F12b · Společné odhalení | Po třetí volbě otočit první kartu. Zbylé jsou stále zakryté. | Všechny zamčené volby se odhalí v jedné změně stavu, s jedním bodem Undo a bez částečného logu. |
| F13a · Atomická rotace rukou | Po prvním výběru mají v Sushi Go! všichni osm karet. Ruční přesun potřebuje vyložit tři skupiny a potom je převzít. | Jedna akce přesune každou zbylou ruku k následujícímu aktivnímu hráči zvoleným směrem, zachová pořadí a neukáže obsah veřejně. Undo obnoví všechny tři ruce. |
| F13b · Předání a další výběr | Po ručním převzetí může první hráč začít další výběr, i když ještě zbývají skupiny na stole. | Následující výběr je dostupný až po celé rotaci, příchozí karty vidí jen oprávnění hráči i po obnovení save. Ověřit jedno úplné kolo. |
| Hold’em a · Blindy a první hráč | Založit tři hráče, dvě karty a účty. Po rozdání je bank prázdný a aplikace nevybere blindy. | Pro volitelný režim zaznamenat button a blindy 1/2 jako vklady a určit první akci po big blindu. Ověřit rotaci buttonu mezi rozdáními. |
| Hold’em b · Sázkové ulice | Po blindech a dorovnání musí hráči ručně rozhodnout, zda lze vyložit flop. | Ověřit přechody preflop–flop–turn–river a showdown, check/call a ukončení sázek před odhalením další ulice. |
| F40a · Evidence vkladů | Vsadit 100 / 40 / 100 podle protokolu. Aplikace má bank 240 bez rozlišení vkladů pro výplatu. | Evidence pořídí příspěvky 100 / 40 / 100, rozlišuje aktivní a složené ruce a přežije save/restore a Undo. |
| F40b · Výpočet banků | Po třech all-inech spočítat hlavní a vedlejší bank ručně. | Výpočet dá hlavní bank 120 pro P1/P2/P3 a vedlejší 120 pro P1/P3. Samostatně ověřit vrácení nesrovnaného přebytku a vklad složené ruky. |
| F40c · Výplaty | Vyplatit P2 120 a P1 zbytek pomocí obecných akcí. | Výplata kontroluje způsobilost pro konkrétní bank, zachová celkových 240 a zvládne dělení při remíze. Zakázaná výplata nezmění stav. |

F02 je ve worktree opraveno. U F12 a F13 existují odehrané ruční postupy,
které stačí k dokončení základní zkušební partie. Úkoly výše zachycují
zbývající kroky pro samostatné mechanismy.

## Po prvním vydání

- **v2** přidává nové GUI, další balíčky a presety.
- **v3/v4** pokryjí síťové hraní a další platformy. Pořadí zůstává otevřené.
- **v5** umožní nákup presetů.
