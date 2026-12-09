# Přehled nastavení Portable Deck

Oblasti odpovídají roadmapě. Sloupec uložení popisuje aktuální implementaci.

- **N** znamená místní `configs/settings.json`. Čisté spuštění GUI použije schéma překryté hodnotami v `configs/default_settings.json`.
- **P** znamená pojmenovaný preset JSON (volby v objektu `settings`). Starší soubor může mít volby přímo v kořeni. Chybějící pravidla se doplní ze schématu. Načtení zachová současný počet hráčů a místní volby z `APP_SETTINGS`.
- **S** znamená rozehranou partii. Ukládají se účinná pravidla, stav a hráči; počet a jména jsou odvozeny ze seznamu hráčů a metadata mají podobu názvu a indikátoru změny.
- Více výchozích hodnot znamená **schéma / čisté GUI / nová CLI partie** u počtu hráčů, ruky a balíčku, jinak **schéma / čisté GUI**. Relativní cesta k demo balíčku ve schématu používá oddělovač platformy.
- Názvy kategorií v tabulce patří pod **Game Settings**, kromě **Basic Settings** a hlavního formuláře. Pomlčka v CLI znamená, že pro volbu chybí startovní přepínač. Některé příznaky současně zapínají předpoklady. Indexy účastníků, slotů a hromádek jsou v datech od nuly, v argumentech CLI od jedné.

CLI se spouští příkazem `python -m portable_deck.cli`. `--help` vypíše argumenty,
`--json` přepíná výstup na JSON Lines a `--load SAVE` načte uloženou partii se
zabudovanými pravidly. Ve výchozím stavu se zakládá nová partie s textovým
výstupem. `--confirm-next-turn` a `--confirm-skip` jsou volby klienta i při
načítání save. CLI nečte místní nastavení GUI a nemá přímé načtení presetu ani
automatické ukládání.

## Hra a preset

| Klíč | Účel / popisek | Výchozí | Povolené hodnoty | UI | CLI | Uložení |
| --- | --- | --- | --- | --- | --- | --- |
| `allow_discard_multiple_cards` | Allow discarding multiple hand cards at once | `false` | true, false | Discard pile | `--discard-multiple-cards` | N, P, S |
| `allow_discard_multiple_table_cards` | Allow discarding multiple table cards at once | `false` | true, false | Table | `--discard-multiple-table-cards` | N, P, S |
| `allow_draw_from_discard` | Allow drawing from the discard pile | `false` | true, false | Discard pile | — | N, P, S |
| `allow_face_down_table_cards` | Allow playing face-down cards | `false` | true, false | Table | — | N, P, S |
| `allow_flip_hand` | allow flip hand | `false` | true, false | Flipping cards | — | N, P, S |
| `allow_flip_player_cards` | allow flip player cards | `false` | true, false | Flipping cards | — | N, P, S |
| `allow_flip_table` | allow flip table | `false` | true, false | Flipping cards | — | N, P, S |
| `allow_manual_table_cleanup` | Let the current player clear the table | `false` | true, false | Table | — | N, P, S |
| `allow_move_cards_on_table` | Move cards between table positions | `false` | true, false | Table | — | N, P, S |
| `allow_move_table_card_to_discard` | Discard a selected table card to discard pile | `false` | true, false | Table | `--discard-multiple-table-cards` | N, P, S |
| `allow_move_table_sequences` | Move face-up card sequences | `false` | true, false | Table | — | N, P, S |
| `allow_partial_pot_withdrawal` | Allow partial pot withdrawals | `false` | true, false | Chip accounts | `--partial-pot-withdrawal` | N, P, S |
| `allow_play_in_front_of_players` | Play cards in front of any player | `false` | true, false | Table | — | N, P, S |
| `allow_play_multiple_cards` | Allow playing multiple hand cards at once | `false` | true, false | Table | `--play-multiple-cards` | N, P, S |
| `allow_positioned_play` | Play cards at specific table positions | `false` | true, false | Table | — | N, P, S |
| `allow_split_pot` | Allow splitting the pot with custom amounts | `false` | true, false | Chip accounts | `--split-pot` | N, P, S |
| `allow_take_from_table` | Take a selected table card into the current hand | `false` | true, false | Table | `--take-multiple-cards` | N, P, S |
| `allow_take_multiple_cards` | Allow taking multiple table cards at once | `false` | true, false | Table | `--take-multiple-cards` | N, P, S |
| `clear_table_on_round_end` | Clear the table at round end | `false` | true, false | Table | — | N, P, S |
| `enable_table_limits` | Limit table rows and columns | `false` | true, false | Table | — | N, P, S |
| `limit_table_columns` | limit table columns | `true` | true, false | Table | — | N, P, S |
| `limit_table_rows` | limit table rows | `true` | true, false | Table | — | N, P, S |
| `require_pot_withdrawal_confirmation` | Require other players to approve taking the pot | `false` | true, false | Chip accounts | `--confirmations` | N, P, S |
| `cards_visibility` | Seznam hráčů a týmů s přístupem k jednotlivým rukám | `[]` | pro každou ruku players (indexy) a teams (ID); implicitně vidí vlastník | Cards visibility | — | N, P, S |
| `enable_cards_visibility` | Enable cards visibility | `false` | true, false | Cards visibility | — | N, P, S |
| `enable_chip_accounts` | Enable Chip Accounts | `false` | true, false | Chip accounts | `--confirmations`, `--partial-pot-withdrawal`, `--split-pot` | N, P, S |
| `minimum_bet` | minimum bet | `1` | celé číslo ≥ 1 | Chip accounts | — | N, P, S |
| `reset_chip_accounts_on_restart` | Reset chip accounts on game restart | `true` | true, false | Chip accounts | — | N, P, S |
| `share_team_chips` | Shared chips within team | `false` | true, false | Chip accounts | — | N, P, S |
| `starting_balance` | starting balance | `100` | celé číslo ≥ 0 | Chip accounts | — | N, P, S |
| `allow_recycle_discard_to_deck` | Allow manual recycling into an empty draw pile | `false` | true, false | Discard pile | `--linked-recycling` | N, P, S |
| `draw_from_discard_mode` | draw from discard mode | `"top"` | top, any | Discard pile | — | N, P, S |
| `enable_discard_pile` | Enable discard pile | `true` | true, false | Discard pile | — | N, P, S |
| `enable_initial_discard_piles` | Fill shared discard piles at game start | `false` | true, false | Discard pile | `--initial-discard-pile` | N, P, S |
| `initial_discard_piles` | Úvodní naplnění sdíleného odhazování | `[]` | záznamy pile, count, source pro sdílené odhazovací hromádky | Discard pile | `--initial-discard-pile` | N, P, S |
| `personal_discard_pile_count` | personal discard pile count | `0` | 0–20 | Discard pile | `--personal-discards` | N, P, S |
| `shared_discard_pile_count` | shared discard pile count | `1` | 1–20 | Discard pile | `--shared-discards` | N, P, S |
| `draw_pile_recycling` | Vazby dobírání na odhazování | `{}` | mapa ID na personal (true/false), pile_index, automatic a keep_top (true/false) | Draw piles | `--recycle-from`, `--auto-refill`, `--keep-top-discard` | N, P, S |
| `draw_pile_setup` | Definice dalších dobíracích zdrojů | `[]` | unikátní id, name, owner (místo/null), count; mode split/independent, u independent definice balíčku | Draw piles | `--draw-pile`, `--independent-draw-pile` | N, P, S |
| `enable_draw_pile_setup` | Enable additional draw piles | `false` | true, false | Draw piles | `--draw-pile`, `--independent-draw-pile` | N, P, S |
| `enable_linked_recycling` | Enable linked recycling (assigned discard only) | `false` | true, false | Draw piles | `--linked-recycling`, `--recycle-from` | N, P, S |
| `enable_flipping` | Enable flipping cards | `false` | true, false | Flipping cards | — | N, P, S |
| `allow_hand_reordering` | Allow rearranging cards in hand | `false` | true, false | Hand | `--reorder-hand` | N, P, S |
| `cards_per_player` | Společný počet karet v počáteční ruce | `5 / 3 / 3` | 0 a více, podle kapacity | Hlavní formulář | `--hand` | N, P, S |
| `deck_path` | Soubor s definicí balíčku | `"decks/demodeck.json" / "decks/demodeck.json" / "decks/demodeck.json"` | cesta k platné definici balíčku | Hlavní formulář | `--deck` | N, P, S |
| `enable_player_leaving` | Enable leaving session | `false` | true, false | Leaving session | — | N, P, S |
| `enable_player_return` | Enable player return to session | `false` | true, false | Leaving session | — | N, P, S |
| `leave_conditions` | Podmínky a způsob vyhodnocení odchodu | `{}` | mapa podmínek odchodu (viz níže) | Leaving session | — | N, P, S |
| `allow_discard_personal_cards` | Allow discarding selected personal-pile cards | `false` | true, false | Personal piles on table | `--discard-personal-cards` | N, P, S |
| `allow_discard_whole_personal_pile` | Allow discarding whole personal piles | `false` | true, false | Personal piles on table | `--discard-whole-personal-pile` | N, P, S |
| `allow_take_personal_cards` | Allow taking selected personal-pile cards into hand | `false` | true, false | Personal piles on table | `--take-personal-cards` | N, P, S |
| `allow_take_whole_personal_pile` | Allow taking whole personal piles into hand | `false` | true, false | Personal piles on table | `--take-whole-personal-pile` | N, P, S |
| `allow_transfer_personal_cards` | Allow transferring selected personal-pile cards | `false` | true, false | Personal piles on table | `--transfer-personal-cards` | N, P, S |
| `allow_transfer_personal_piles` | Allow transferring whole personal piles | `false` | true, false | Personal piles on table | `--transfer-personal-piles` | N, P, S |
| `enable_dealer` | Enable dealer | `false` | true, false | Roles/teams | — | N, P, S |
| `enable_initial_personal_piles` | Fill personal piles at game start | `false` | true, false | Personal piles on table | `--initial-personal-pile` | N, P, S |
| `enable_personal_piles` | Enable personal piles | `false` | true, false | Personal piles on table | odvozeno z příznaků akcí | N, P, S |
| `enable_roles_teams` | Enable roles/teams | `false` | true, false | Roles/teams | — | N, P, S |
| `enable_teams` | Enable teams | `false` | true, false | Roles/teams | — | N, P, S |
| `initial_personal_piles` | Úvodní naplnění osobních hromádek | `[]` | záznamy owner, pile, count, source pro existující osobní hromádky | Personal piles on table | `--initial-personal-pile` | N, P, S |
| `personal_pile_count` | personal pile count | `1` | 1–20 | Personal piles on table | odvozeno z příznaků akcí | N, P, S |
| `personal_pile_counts` | personal pile counts | `[]` | 0–20 pro každé místo | Personal piles on table | — | N, P, S |
| `personal_pile_settings` | Oprávnění a způsob řazení každé osobní hromádky | `[]` | pro každou hromádku access, ordered, order_by, new_card, size_order (viz níže) | Personal piles on table | — | N, P, S |
| `unequal_personal_piles` | Unequal amount of personal piles | `false` | true, false | Personal piles on table | — | N, P, S |
| `enable_interactions` | Enable interactions | `false` | true, false | Player interactions | `--give-multiple-cards`, `--card-exchange` | N, P, S |
| `interaction_options` | Povolené akce vůči jiným hráčům | `{}` | mapa identifikátorů akcí na true/false (viz níže) | Player interactions | `--give-multiple-cards`, `--card-exchange` | N, P, S |
| `enable_dealer_pile_access` | Enable dealer access to personal piles | `false` | true, false | Personal piles on table | — | N, P, S |
| `enable_team_pile_access` | Enable team access to Team personal piles | `false` | true, false | Personal piles on table | — | N, P, S |
| `team_count` | team count | `1` | 1 až počet hráčů, včetně dealera | Roles/teams | — | N, P, S |
| `team_names` | team names | `[]` | neprázdné názvy | Roles/teams | — | N, P, S |
| `allow_custom_score_changes` | Allow custom score changes | `false` | true, false | Scoring | `--custom-score-changes` | N, P, S |
| `allow_reduce_score` | Enable Reduce score | `false` | true, false | Scoring | `--allow-score-reduction` | N, P, S |
| `enable_score_counter` | Enable score counters and point requests | `false` | true, false | Scoring | `--confirmations`, `--custom-score-changes`, `--allow-score-reduction` | N, P, S |
| `enable_score_warning` | Enable score warning | `false` | true, false | Scoring | — | N, P, S |
| `enable_target_score` | Enable target score | `false` | true, false | Scoring | — | N, P, S |
| `enable_team_score` | Score for team | `false` | true, false | Scoring | — | N, P, S |
| `require_point_confirmation` | Require approval from the other players for a point | `false` | true, false | Scoring | `--confirmations` | N, P, S |
| `score_warning` | score warning | `80` | celé číslo ≥ 0, pod aktivním cílem | Scoring | — | N, P, S |
| `share_team_score` | Shared score within team | `false` | true, false | Scoring | — | N, P, S |
| `target_score` | target score | `100` | celé číslo ≥ 1 | Scoring | — | N, P, S |
| `allow_bottom_draw_peek` | Allow moving privately peeked cards to bottom | `false` | true, false | Special actions | `--bottom-draw-peek` | N, P, S |
| `allow_choose_deal_recipients` | Allow choosing recipients when dealing cards | `false` | true, false | Special actions | `--choose-deal-recipients`, `--individual-deal-counts` | N, P, S |
| `allow_deal_cards` | Allow dealing cards to all active players | `false` | true, false | Special actions | `--deal-cards`, `--choose-deal-recipients`, `--individual-deal-counts` | N, P, S |
| `allow_deal_draw_to_personal_pile` | Allow dealing top draw cards to a personal pile | `false` | true, false | Special actions | `--deal-draw-to-personal-pile` | N, P, S |
| `allow_deal_to_hand_size` | Allow dealing active hands up to a chosen size | `false` | true, false | Special actions | `--deal-to-hand-size`, `--individual-deal-targets` | N, P, S |
| `allow_discard_draw_cards` | Allow moving top draw cards to a discard pile | `false` | true, false | Special actions | `--discard-draw-cards` | N, P, S |
| `allow_draw_from_bottom` | Allow drawing from the bottom of a draw pile | `false` | true, false | Special actions | `--draw-from-bottom` | N, P, S |
| `allow_draw_multiple_cards` | Allow drawing multiple cards at once | `false` | true, false | Special actions | `--draw-multiple-cards` | N, P, S |
| `allow_draw_random_cards` | Allow random draws without shuffling the remaining pile | `false` | true, false | Special actions | `--draw-random-cards` | N, P, S |
| `allow_draw_to_hand_size` | Allow drawing to a chosen hand size | `false` | true, false | Special actions | `--draw-to-hand-size` | N, P, S |
| `allow_individual_deal_counts` | Allow individual card counts for deal recipients | `false` | true, false | Special actions | `--individual-deal-counts` | N, P, S |
| `allow_individual_deal_targets` | Allow individual targets when filling active hands | `false` | true, false | Special actions | `--individual-deal-targets` | N, P, S |
| `allow_insert_discard_pile` | Enable placing card at selected position in discard pile | `false` | true, false | Special actions | — | N, P, S |
| `allow_insert_draw_deck` | Enable placing card at selected position in draw deck | `false` | true, false | Special actions | `--insert-draw-deck` | N, P, S |
| `allow_new_deal` | Allow new deal keeping scores, chips and history | `false` | true, false | Special actions | `--new-deal` | N, P, S |
| `allow_peek_draw_pile` | Allow private peek at top draw cards | `false` | true, false | Special actions | `--peek-draw-pile`, `--reorder-draw-peek`, `--bottom-draw-peek` | N, P, S |
| `allow_peek_table_card` | Allow private peek at a face-down table card | `false` | true, false | Special actions | `--peek-table-card` | N, P, S |
| `allow_place_draw_face_down` | Allow placing top draw cards face down on the table | `false` | true, false | Special actions | `--place-draw-face-down` | N, P, S |
| `allow_reorder_draw_peek` | Allow reordering privately peeked draw cards | `false` | true, false | Special actions | `--reorder-draw-peek` | N, P, S |
| `allow_return_personal_cards` | Allow returning selected personal-pile cards to a draw pile | `false` | true, false | Special actions | `--return-personal-cards` | N, P, S |
| `allow_return_table_cards` | Allow returning selected table cards to a draw pile | `false` | true, false | Special actions | `--return-table-cards` | N, P, S |
| `allow_reveal_multiple_cards` | Allow revealing multiple top cards onto the table | `false` | true, false | Special actions | `--reveal-multiple-cards` | N, P, S |
| `allow_reveal_to_table` | Allow revealing top draw card onto the table | `false` | true, false | Special actions | `--reveal-to-table`, `--reveal-multiple-cards` | N, P, S |
| `allow_search_draw_pile` | Allow private draw-pile search and chosen card draw | `false` | true, false | Special actions | `--search-draw-pile` | N, P, S |
| `allow_shared_offer` | Allow shared offer (one public card per active player) | `false` | true, false | Special actions | `--shared-offer` | N, P, S |
| `allow_shuffle_draw_deck` | Allow shuffling the remaining draw deck | `false` | true, false | Special actions | `--shuffle-draw-deck` | N, P, S |
| `allow_transfer_draw_cards` | Allow moving top cards between draw piles | `false` | true, false | Special actions | `--transfer-draw-cards` | N, P, S |
| `enable_special_actions` | Enable special actions | `false` | true, false | Special actions | odvozeno z příznaků akcí | N, P, S |
| `deal_starting_hands_from_piles` | Deal starting hands from selected draw piles | `false` | true, false | Starting hands | `--initial-hand-source` | N, P, S |
| `enable_individual_initial_hands` | Individual starting hand sizes | `false` | true, false | Starting hands | `--initial-hand-count` | N, P, S |
| `initial_hand_counts` | Velikost úvodní ruky podle místa | `[]` | nezáporná celá čísla pro jednotlivá místa | Starting hands | `--initial-hand-count` | N, P, S |
| `initial_hand_sources` | Zdroj rozdání pro jednotlivá místa | `[]` | ID dostupného zdroje pro každé místo | Starting hands | `--initial-hand-source` | N, P, S |
| `enable_initial_table_cards` | Place cards at game start | `false` | true, false | Table | `--initial-table-cards`, `--initial-table-slot`, `--initial-table-source` | N, P, S |
| `enable_initial_table_layout` | Custom positions and facing | `false` | true, false | Table | `--initial-table-slot` | N, P, S |
| `enable_initial_table_sources` | Custom source per card | `false` | true, false | Table | `--initial-table-source` | N, P, S |
| `enable_table` | Enable table | `true` | true, false | Table | — | N, P, S |
| `initial_table_card_count` | Počet počátečních karet na stole | `0` | celé číslo ≥ 0, podle kapacity a geometrie | Table | `--initial-table-cards`, `--initial-table-slot`, `--initial-table-source` | N, P, S |
| `initial_table_layout` | Pozice a zakrytí počátečních karet | `[]` | pro každou kartu unikátní slot (řádek, sloupec) a face_up (true/false) | Table | `--initial-table-slot` | N, P, S |
| `initial_table_source` | Výchozí zdroj karet pro stůl | `"main"` | ID sdíleného zdroje (včetně main) | Table | `--initial-table-cards`, `--initial-table-cards` | N, P, S |
| `initial_table_sources` | Zdroj každé počáteční karty na stole | `[]` | ID sdíleného zdroje pro každou kartu | Table | `--initial-table-source` | N, P, S |
| `max_table_columns` | max table columns | `5` | 1–20 | Table | — | N, P, S |
| `max_table_rows` | max table rows | `3` | 1–20 | Table | — | N, P, S |
| `occupied_slot_action` | occupied slot action | `"invalid"` | invalid, swap | Table | — | N, P, S |
| `allow_choose_next_player` | Allow choosing the next player | `false` | true, false | Turn order | `--choose-next-player` | N, P, S |
| `allow_reverse_turn_order` | Allow reversing turn direction | `false` | true, false | Turn order | `--reverse-turn-order` | N, P, S |
| `allow_skip_next_player` | Allow skipping the next player | `false` | true, false | Turn order | `--skip-next-player` | N, P, S |
| `block_draw_after_play` | No drawing after playing a card | `false` | true, false | Turn order | `--no-draw-after-play` | N, P, S |
| `enable_end_turn_hand_limit` | Limit hand size when ending turn | `false` | true, false | Turn order | `--end-turn-hand-limit`, `--player-hand-limit` | N, P, S |
| `enable_individual_draw_limits` | Individual draw limits | `false` | true, false | Turn order | `--player-draw-limit` | N, P, S |
| `enable_individual_draw_minimums` | Individual draw minimums | `false` | true, false | Turn order | `--player-draw-minimum` | N, P, S |
| `enable_individual_hand_limits` | Individual end-turn hand limits | `false` | true, false | Turn order | `--player-hand-limit` | N, P, S |
| `enable_individual_play_limits` | Individual play limits | `false` | true, false | Turn order | `--player-play-limit` | N, P, S |
| `enable_turn_draw_limit` | Limit cards drawn per turn | `false` | true, false | Turn order | `--turn-draw-limit`, `--player-draw-limit` | N, P, S |
| `enable_turn_draw_minimum` | Require draws before ending turn | `false` | true, false | Turn order | `--turn-draw-minimum`, `--player-draw-minimum` | N, P, S |
| `enable_turn_play_limit` | Limit cards played per turn | `false` | true, false | Turn order | `--turn-play-limit`, `--player-play-limit` | N, P, S |
| `end_turn_hand_limit` | end turn hand limit | `7` | celé číslo ≥ 0 | Turn order | `--end-turn-hand-limit`, `--end-turn-hand-limit` | N, P, S |
| `individual_draw_limits` | individual draw limits | `[]` | nezáporné celé číslo nebo null (společná hodnota) pro každé místo | Turn order | `--player-draw-limit` | N, P, S |
| `individual_draw_minimums` | individual draw minimums | `[]` | nezáporné celé číslo nebo null (společná hodnota) pro každé místo | Turn order | `--player-draw-minimum` | N, P, S |
| `individual_hand_limits` | individual hand limits | `[]` | nezáporné celé číslo nebo null (společná hodnota) pro každé místo | Turn order | `--player-hand-limit` | N, P, S |
| `individual_play_limits` | individual play limits | `[]` | nezáporné celé číslo nebo null (společná hodnota) pro každé místo | Turn order | `--player-play-limit` | N, P, S |
| `require_draw_minimum_before_play` | Meet draw minimum before playing cards | `false` | true, false | Turn order | `--draw-minimum-before-play` | N, P, S |
| `rotate_starting_player_on_restart` | Rotate starter on restart / new deal | `false` | true, false | Turn order | `--rotate-starting-player-on-restart` | N, P, S |
| `starting_player_extra_cards` | Počet dalších karet pro začínajícího hráče | `0` | celé číslo ≥ 0, podle kapacity | Turn order | `--starting-player-extra-cards` | N, P, S |
| `starting_player_mode` | Způsob výběru začínajícího hráče | `"first"` | first, random, chosen | Turn order | `--starting-player` | N, P, S |
| `turn_draw_limit` | turn draw limit | `1` | celé číslo ≥ 0 | Turn order | `--turn-draw-limit`, `--turn-draw-limit` | N, P, S |
| `turn_draw_minimum` | turn draw minimum | `1` | celé číslo ≥ 0 | Turn order | `--turn-draw-minimum`, `--turn-draw-minimum` | N, P, S |
| `turn_play_limit` | turn play limit | `1` | celé číslo ≥ 0 | Turn order | `--turn-play-limit`, `--turn-play-limit` | N, P, S |
| `waive_draw_minimum_when_empty` | Waive minimum when no draw supply remains | `false` | true, false | Turn order | `--waive-draw-minimum-when-empty` | N, P, S |

## UI

| Klíč | Účel / popisek | Výchozí | Povolené hodnoty | UI | CLI | Uložení |
| --- | --- | --- | --- | --- | --- | --- |
| `autosave_count` | autosave count | `5` | 1–1000 | Basic Settings | — | N |
| `autosave_enabled` | Autosave | `true` | true, false | Basic Settings | — | N |
| `color_game_settings_categories` | Color enabled/disabled Game Settings categories | `false` | true, false | Basic Settings | — | N |
| `confirm_next_turn` | Hide cards until the next player confirms (hotseat) | `false` | true, false | Basic Settings | `--confirm-next-turn` | N |
| `confirm_skip` | Confirm before skipping a player | `false` | true, false | Basic Settings | `--confirm-skip` | N |
| `contextual_session_actions` | Use contextual actions and session menus | `false` | true, false | Basic Settings | — | N |
| `enable_undo` | Enable Undo | `false` | true, false | Basic Settings | zapnuto pro novou CLI partii | N, S |
| `require_exit_confirmation` | Require exit confirmation | `true` | true, false | Basic Settings | — | N |
| `show_game_log` | Show game log | `true` | true, false | Basic Settings | — | N |
| `save_discard_on_exit` | Save discard pile when the game window closes | `true` | true, false | Discard pile | — | N, P |

## Konkrétní partie

| Klíč | Účel / popisek | Výchozí | Povolené hodnoty | UI | CLI | Uložení |
| --- | --- | --- | --- | --- | --- | --- |
| `num_players` | Skutečný počet hráčů v partii | `3 / 5 / 2` | 1–20 | Hlavní formulář | `--players` | N, S |
| `player_names` | Vlastní jména hráčů podle místa | `[]` | neprázdný název pro každé místo | Hlavní formulář | — | N, P, S |
| `use_custom_player_names` | use custom player names | `false` | true, false | Hlavní formulář | — | N, P |
| `dealer_players` | Přiřazení role dealera podle místa | `[]` | true/false pro každé místo | Roles/teams | — | N, P, S |
| `player_teams` | Přiřazení hráčů k týmům | `[]` | identifikátor existujícího týmu, dealer nebo null pro každé místo | Roles/teams | — | N, P, S |
| `starting_player_index` | Místo pevného začátku | `0` | 0 až počet hráčů − 1 | Turn order | `--starting-player` | N, P, S |

## Interní metadata

| Klíč | Účel / popisek | Výchozí | Povolené hodnoty | UI | CLI | Uložení |
| --- | --- | --- | --- | --- | --- | --- |
| `configuration_baseline` | Hodnoty pro indikátor změny konfigurace | `{}` | objekt porovnávaných hodnot | — | — | N, S |
| `configuration_name` | Název zdrojové konfigurace | `"Default"` | text názvu | — | — | N, S |


### Strukturované hodnoty

- `interaction_options` má nezadané přepínače vypnuté. `request_card_exchange`
  nabídne schvalovanou výměnu, `take_random_card` vezme náhodnou kartu soupeře,
  `discard_random_card` odhodí náhodnou kartu náhodného soupeře, `give_card` /
  `give_cards` předá jednu / více karet, `steal_chips` přesune žetony,
  `peek_random_card` / `peek_all_cards` soukromě ukáže náhodnou kartu / celou ruku.
- `leave_conditions` má `match` (`all` výchozí, nebo `any`),
  `own_score`, `opponent_score`, `no_chips` (true/false, výchozí false) a
  `own_score_at`, `opponent_score_at` (`target` výchozí, nebo `warning`).
  Starší `any_time: true` se převede na odchod bez podmínek.
- `personal_pile_settings.access`: `owner` (výchozí), `everyone`, `team`,
  `team_dealer`, `dealer_only`, `owner_dealer`, `everyone_but_owner`,
  `team_but_member`. `ordered` je boolean (výchozí false), `order_by`
  je `time` (výchozí) nebo `size`, `new_card` je `top` (výchozí) nebo
  `bottom`, `size_order` je `up` (výchozí) nebo `down`.
- Vlastní zdroje, počty a rozložení se ověřují proti obsazeným místům,
  vlastnictví, rozměrům stolu a kapacitě jednotlivých balíčků. Samostatný zdroj
  (`mode: independent`) obsahuje celou definici a její přesný počet karet.
  Rozdělený zdroj používá záznam bez `mode` a `definition`.
- Rozsah hráčů z roadmapy nemá pole v presetu. Platí společná mez 1–20 a
  kontroly kapacity. V GUI je dostupný odvozený přehled pravidel; pro volný
  text pravidel roadmapy nebylo v tomto worktree nalezeno pole ani editor.

[Audit závislostí](settings-dependencies.md) · [Backlog prvního vydání](release-backlog.md)

