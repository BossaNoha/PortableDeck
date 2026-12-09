# Audit závislostí nastavení

Přehled klíčů je v [nastavení](settings-scope.md). Výsledky tří zkušebních
partií a konkrétní kroky reprodukce jsou v [protokolu](playtest-report.md).
Potvrzené mezery a podmínky dokončení jsou v [backlogu](release-backlog.md).

## Akce dostupné v partii

Pro každý řádek byl přes `load_preset` načten dočasný preset se zapnutými
uvedenými pravidly. Potom se vždy změnilo jediné pravidlo (včetně volby
slotu a volby interakce) a založila se nová hra. Import zachoval explicitní
testované hodnoty. Sloupec UI počítá návraty `action_disabled` z jádra,
ověřené také přes `selected_action_available`, adaptér ovládání GUI.
Sloupec CLI počítá stejný výsledek vrácený skutečným příkazem přes
`CLIClient.command`. Nula znamená i nepřítomnost příkazu nebo odmítnutí
ještě před dispatch (viz níže). Matice zkoumá přepínače. Platný výběr,
přístup ke zdroji, volná pozice, kapacita, aktivní hráči a rozpracované
potvrzení se ověřují zvlášť při provedení.

| Akce | Podmínka povolení | Změn | Odepřeno UI | Odepřeno CLI |
| --- | --- | ---: | ---: | ---: |
| `accept_card_exchange` | `enable_interactions + interaction_options["request_card_exchange"]` | 2 | 2 | 2 |
| `bottom_draw_peek` | `enable_special_actions + allow_peek_draw_pile + allow_bottom_draw_peek` | 3 | 3 | 0 |
| `buy_chips` | `enable_chip_accounts` | 1 | 1 | 0 |
| `change_score` | `enable_score_counter + allow_custom_score_changes` | 2 | 2 | 2 |
| `clear_table` | `enable_table + allow_manual_table_cleanup + enable_discard_pile` | 3 | 3 | 0 |
| `deal_cards` | `enable_special_actions + allow_deal_cards` | 2 | 2 | 2 |
| `deal_draw_to_personal_pile` | `enable_special_actions + allow_deal_draw_to_personal_pile + enable_table + enable_personal_piles` | 4 | 4 | 4 |
| `deal_to_hand_size` | `enable_special_actions + allow_deal_to_hand_size` | 2 | 2 | 2 |
| `discard_card` | `enable_discard_pile` | 1 | 1 | 0 |
| `discard_cards` | `enable_discard_pile + allow_discard_multiple_cards` | 2 | 2 | 2 |
| `discard_draw_cards` | `enable_special_actions + allow_discard_draw_cards + enable_discard_pile` | 3 | 3 | 3 |
| `discard_personal_cards` | `enable_table + enable_personal_piles + enable_discard_pile + allow_discard_personal_cards` | 4 | 4 | 4 |
| `discard_random_card` | `enable_interactions + interaction_options["discard_random_card"] + enable_discard_pile` | 3 | 3 | 0 |
| `discard_table_card` | `enable_table + enable_discard_pile + allow_move_table_card_to_discard` | 3 | 3 | 0 |
| `discard_table_cards` | `enable_table + enable_discard_pile + allow_move_table_card_to_discard + allow_discard_multiple_table_cards` | 4 | 4 | 4 |
| `discard_whole_personal_pile` | `enable_table + enable_personal_piles + enable_discard_pile + allow_discard_whole_personal_pile` | 4 | 4 | 4 |
| `draw_cards` | `enable_special_actions + allow_draw_multiple_cards` | 2 | 2 | 2 |
| `draw_from_bottom` | `enable_special_actions + allow_draw_from_bottom` | 2 | 2 | 2 |
| `draw_from_discard` | `enable_discard_pile + allow_draw_from_discard` | 2 | 2 | 0 |
| `draw_random_cards` | `enable_special_actions + allow_draw_random_cards` | 2 | 2 | 2 |
| `draw_to_hand_size` | `enable_special_actions + allow_draw_to_hand_size` | 2 | 2 | 2 |
| `flip_hand_card` | `enable_flipping + allow_flip_hand` | 2 | 2 | 0 |
| `flip_table_card` | `enable_flipping + enable_table + allow_flip_table` | 3 | 3 | 0 |
| `give_card` | `enable_interactions + interaction_options["give_card"]` | 2 | 2 | 0 |
| `give_cards` | `enable_interactions + interaction_options["give_cards"]` | 2 | 2 | 2 |
| `insert_discard_pile` | `enable_special_actions + allow_insert_discard_pile + enable_discard_pile` | 3 | 3 | 0 |
| `insert_draw_deck` | `enable_special_actions + allow_insert_draw_deck` | 2 | 2 | 2 |
| `leave_session` | `enable_player_leaving` | 1 | 1 | 0 |
| `move_hand_card` | `allow_hand_reordering` | 1 | 1 | 1 |
| `move_table_card` | `enable_table + allow_move_cards_on_table` | 2 | 2 | 0 |
| `new_deal` | `enable_special_actions + allow_new_deal` | 2 | 2 | 2 |
| `peek_all_cards` | `enable_interactions + interaction_options["peek_all_cards"]` | 2 | 2 | 0 |
| `peek_draw_pile` | `enable_special_actions + allow_peek_draw_pile` | 2 | 2 | 2 |
| `peek_random_card` | `enable_interactions + interaction_options["peek_random_card"]` | 2 | 2 | 0 |
| `peek_table_card` | `enable_table + enable_special_actions + allow_peek_table_card` | 3 | 3 | 3 |
| `place_draw_face_down` | `enable_special_actions + allow_place_draw_face_down + enable_table` | 3 | 3 | 3 |
| `play_at_position` | `enable_table + (allow_positioned_play nebo allow_play_in_front_of_players)` | 3 | 1 | 0 |
| `play_cards` | `enable_table + allow_play_multiple_cards` | 2 | 2 | 2 |
| `play_chips` | `enable_chip_accounts` | 1 | 1 | 1 |
| `play_face_down` | `enable_table + allow_face_down_table_cards + enable_flipping` | 3 | 3 | 0 |
| `play_personal_pile` | `enable_table + enable_personal_piles` | 2 | 2 | 0 |
| `recycle_discard` | `enable_discard_pile + allow_recycle_discard_to_deck` | 2 | 2 | 2 |
| `reduce_score` | `enable_score_counter + allow_reduce_score` | 2 | 2 | 0 |
| `reorder_draw_peek` | `enable_special_actions + allow_peek_draw_pile + allow_reorder_draw_peek` | 3 | 3 | 0 |
| `request_card_exchange` | `enable_interactions + interaction_options["request_card_exchange"]` | 2 | 2 | 2 |
| `request_point` | `enable_score_counter` | 1 | 1 | 1 |
| `respond_card_exchange` | `enable_interactions + interaction_options["request_card_exchange"]` | 2 | 2 | 2 |
| `return_personal_cards` | `enable_special_actions + allow_return_personal_cards + enable_table + enable_personal_piles` | 4 | 4 | 4 |
| `return_table_cards` | `enable_special_actions + allow_return_table_cards + enable_table` | 3 | 3 | 3 |
| `reveal_many_to_table` | `enable_special_actions + allow_reveal_to_table + allow_reveal_multiple_cards + enable_table` | 4 | 4 | 4 |
| `reveal_to_table` | `enable_special_actions + allow_reveal_to_table + enable_table` | 3 | 3 | 3 |
| `reverse_turn_order` | `allow_reverse_turn_order` | 1 | 1 | 1 |
| `search_draw_pile` | `enable_special_actions + allow_search_draw_pile` | 2 | 2 | 2 |
| `shuffle_draw_deck` | `enable_special_actions + allow_shuffle_draw_deck` | 2 | 2 | 2 |
| `split_pot` | `enable_chip_accounts + allow_split_pot` | 2 | 2 | 2 |
| `start_shared_offer` | `enable_special_actions + allow_shared_offer` | 2 | 2 | 2 |
| `steal_chips` | `enable_interactions + interaction_options["steal_chips"] + enable_chip_accounts` | 3 | 3 | 0 |
| `swap_table_card` | `enable_table + allow_positioned_play + (occupied_slot_action == 'swap')` | 3 | 3 | 0 |
| `take_partial_pot` | `enable_chip_accounts + allow_partial_pot_withdrawal` | 2 | 2 | 2 |
| `take_personal_cards` | `enable_table + enable_personal_piles + allow_take_personal_cards` | 3 | 3 | 3 |
| `take_personal_pile` | `enable_table + enable_personal_piles` | 2 | 2 | 0 |
| `take_pot` | `enable_chip_accounts` | 1 | 1 | 1 |
| `take_random_card` | `enable_interactions + interaction_options["take_random_card"]` | 2 | 2 | 0 |
| `take_searched_card` | `enable_special_actions + allow_search_draw_pile` | 2 | 2 | 0 |
| `take_table_card` | `enable_table + allow_take_from_table` | 2 | 2 | 0 |
| `take_table_cards` | `enable_table + allow_take_from_table + allow_take_multiple_cards` | 3 | 3 | 3 |
| `take_whole_personal_pile` | `enable_table + enable_personal_piles + allow_take_whole_personal_pile` | 3 | 3 | 3 |
| `transfer_draw_cards` | `enable_special_actions + allow_transfer_draw_cards` | 2 | 2 | 2 |
| `transfer_personal_cards` | `enable_table + enable_personal_piles + allow_transfer_personal_cards` | 3 | 3 | 3 |
| `transfer_personal_pile` | `enable_table + enable_personal_piles + allow_transfer_personal_piles` | 3 | 3 | 3 |

Celkem 165 změn pravidel a 105 odmítnutí příkazů v CLI.

- `play_at_position` zůstane povolená, dokud zbývá jedna z alternativ.
  Běžné `draw` nemá hlavní přepínač. Běžné `play` vyžaduje stůl, nebo
  současně vypnuté odhazování a interakce (automatické zahození).
- `bottom-peek`, `reorder-peek` a `take-search` potřebují soukromý náhled
  nebo výsledek hledání. CLI bez něj vrátilo `invalid_command`; první
  `peek` nebo `search-deck` při vypnutém základním pravidle odmítne jádro.
- Otočení stolu přepne v režimu karet před hráči z `allow_flip_table`
  na `allow_flip_player_cards`. Soukromé nahlédnutí nevyžaduje otáčení,
  přesouvání, braní ze stolu ani globální povolení hraní rubem nahoru.
  Potřebuje vybranou zakrytou kartu. `place_draw_face_down` používá
  vlastní přepínač a stůl. Počáteční rozložení se zakrytými kartami
  také funguje při vypnutém otáčení. Přesun sekvencí zapíná běžný přesun
  a poziční hraní. Příznak hraní rubem nahoru zapne poziční hraní dokonce
  i tehdy, když vypnuté otáčení samotnou akci znepřístupní. Viz D05.
- `deal-counts` navíc potřebuje volbu příjemců a individuální počty.
  Při vypnuté volbě příjemců CLI potvrdilo `action_disabled`, i když
  základní `deal` zůstává povolené. Individuální cíle vyžadují
  `allow_deal_to_hand_size`. Přepínače CLI zapínají nadřazené volby,
  u presetu mohou podřízené příznaky zůstat uložené bez účinku.
- GUI Special actions při vypnutí stolu ponechá checkboxy soukromého
  náhledu a vyložení aktivní. Potvrzeno na instanci Tk po načtení presetu.
  Akce v partii s vypnutým stolem vrátí `action_disabled`. Viz D01.

## Pravidla přípravy a průběhu

Následující vazby doplňují kontrolu dostupnosti akcí. Předpoklady jsou
z kódu validace, formulářů a inicializace. Příklady načítání a založení
hry jsou uvedeny samostatně.

| Funkce | Předpoklady a stav bez nich |
| --- | --- |
| Místa, jména a start | Počet hráčů 1–20 a dostatek karet pro založení. Vlastní jména se použijí jen po zapnutí. Index se používá v režimu `chosen`; restart s rotací přebíjí volbu počátečního místa. Extra karty vyžadují kapacitu pro kteréhokoli možného začínajícího hráče. |
| Počáteční ruce po místech | Zapnutí individuálních počtů a počet pro každé místo, jinak společný počet. Rozdání ze zdrojů vyžaduje vlastní přepínač a dostupný zdroj pro každého hráče. Hlavní zdroj `main` existuje i bez nastavení dalších zdrojů. |
| Další dobírací zdroje | Zapnuté nastavení zdrojů, jedinečné ID, dostupná kapacita a platný vlastník. Při vypnutí zůstane jen hlavní zdroj. Přesun vyžaduje druhý přístupný zdroj. |
| Počáteční stůl | Stůl a nastavení počátečních karet. Vlastní zdroje a sloty vyžadují vlastní přepínače a shodný počet záznamů, jinak společný zdroj a automatické lícem nahoru. Zdroj sdílený, pozice unikátní a v mezích. Omezení rozměru vyžaduje zapnutí limitů stolu a odpovídající osy. |
| Počáteční osobní a odhazovací hromádky | Osobní potřebují stůl, osobní hromádky a počáteční plnění. Odhazovací potřebují odhazování, sdílený cíl a počáteční plnění. Neplatné cíle a zdroje kontroluje validace. |
| Osobní hromádky | Stůl a povolení hromádek, pro nestejné počty počet na každém místě. Přístup dle vlastníka a pravidla. Týmový přístup potřebuje role/týmy, aktivní týmy a týmový přístup; dealer potřebuje role, povolení dealera a jeho přiřazení. Přesun vyžaduje druhou přístupnou hromádku, aktivního příjemce a slučitelné řazení. |
| Odhazování a úklid | Dobírání z odhozu potřebuje odhazování a vlastní povolení; režim `top/any` mění výběr. Ruční i automatický úklid potřebují stůl a odhazování, automatický spouští konec kola. Ukládání odhozu při odchodu kontroluje místní volbu a povolené odhazování. |
| Recyklace | Ruční potřebuje odhazování a vlastní povolení. Vázaný režim vyžaduje platné spojení zdroje s odhozem, automatika navíc příznak `automatic` a prázdný zdroj při běžném dobírání. `keep_top` ponechá kartu v odhozu, dostupná zásoba se o ni zmenší. |
| Omezení tahu | Maximum ruky, maximum zahrání, minimum a maximum dobrání mají samostatné hlavní přepínače. Individuální hodnoty potřebují také přepínač příslušných výjimek a hodnotu či `null` pro každé místo. Validace porovnává účinné minimum a maximum. Zahrání po dobrání a výjimka pro prázdnou zásobu se uplatní s aktivním minimem. Zákaz dobrání po zahrání funguje samostatně. |
| Výběr, přeskočení a předání tahu | Volba jiného hráče a přeskočení mají vlastní povolení, vyžadují platný aktivní cíl a respektují omezení ukončení tahu. Potvrzení přeskočení a předání řídí klient. Otočení směru mění pořadí dalších tahů. |
| Skóre, varování a týmy | Počítadlo je předpokladem bodů a žádosti o souhlas. Varování vyžaduje aktivní cíl a nižší hranici. Týmové skóre nebo sdílení vyžaduje aktivní role a týmy, přiřazení a počítadlo skóre. |
| Žetony | Žetonové účty jsou předpokladem sázek, schválení výběru i sdílení účtu. Sdílení vyžaduje aktivní role a týmy a týmové zařazení. Hra kontroluje dostupný zůstatek, minimální sázku a dostupný bank. Při restartu lze zachovat účty a bank. |
| Viditelnost rukou | Přepínač viditelnosti a seznam diváků pro danou ruku. Bez konfigurace platí vlastník. Týmová část používá přiřazený tým a jeho povolení. Záměrné soukromé náhledy a odhalování jsou samostatné akce. |
| Odchod a návrat | Odchod má hlavní přepínač, volitelné skórové podmínky potřebují počítadlo a cíl (pro varování také varování), žetonová potřebuje žetonové účty. Návrat má vlastní přepínač a vyžaduje hráče, který odešel. |
| Undo a automatické uložení | Undo potřebuje místní přepínač a zaznamenanou akci, autosave místní přepínač a úspěšnou změnu stavu. CLI novou hru zakládá s Undo a bez autosave. |
| Výměna a veřejná nabídka | Výměna potřebuje povolenou interakci a dostupného soupeře; pokračování potřebuje otevřenou výměnu v odpovídající fázi. Nabídka potřebuje dost karet pro všechny aktivní hráče, během výběru blokuje jiné akce. |

### Ověřené importy

- `configs/presets/test1.json` s aktuálním počtem 2 a zapnutým předáním
  tahu obě místní hodnoty zachoval. Chybějící `allow_peek_table_card`
  se ohlásilo a doplnilo na false, tedy starší preset akci neodemkl.
- Ze tří jmen se při importu pro dva hráče zachovala první dvě.
  `save_discard_on_exit: false` z presetu přepsalo aktuální true.
- Tři explicitní počty počátečních karet při importu pro dva hráče
  vypnuly individuální rozdání a odstranily seznam. U individuálního
  maxima dobrání se navíc vypnulo i společné maximum. Při třech zdrojích
  počátečních rukou import pro dva hráče skončil chybou. Viz D02.
- Přímý start CLI doplňuje nadřazené příznaky např. u `--reveal-multiple-cards`,
  `--peek-table-card` a `--individual-deal-counts`. Pro otestování vypnutých
  předpokladů byl proto příkaz spuštěn v partii založené ze změněného presetu.

Celá testovací sada `python -m unittest discover -s tests` prošla
(1 044 testů). Matice a cílené importy byly samostatné kontroly. Kontrola GUI
použila adaptér dostupnosti a widgety Special actions, nikoli odehrání
tří zkušebních partií v Tkinteru.
