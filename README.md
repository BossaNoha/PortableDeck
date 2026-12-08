# Portable Deck

Portable Deck is a Python and Tkinter app for managing cards in tabletop games.
It provides a configurable deck, player hands, a shared table, turn actions,
and save/resume support. It does not enforce rules for a specific card game.

## Run

Use Python 3 with Tkinter available, then start the app from the project folder:

```bash
python main.py
```

On Windows, `py main.py` can be used if the Python launcher is installed.

### Sessions, games and presets

**New session** sets the session name and player count. Leave a player name blank
to generate one. **Manage session** changes the roster or session name. A session
keeps its game settings, Basic Settings and resume point under `saves/sessions/`.

**Game settings** configures the deck, setup and game rules. **Basic settings**
controls session preferences such as autosave, Undo and hotseat confirmations.

**Start new game** uses the session's current settings. **Resume game** opens its
most recently started, loaded or restarted game at the latest checkpoint.
Use **Load game** to open named saves and checkpoints from this session or another
game library. A game from another session requires confirmation. The player count
can differ. Assign a session player to each saved seat, and use **Edit session
players** to add missing players or remove players from the session. Extra players
can stay in the session without taking a seat in the loaded game. Names that match
ignoring case are preselected. The saved cards, scores and turn order stay with
their original seats.

**Load session** accepts files created by the new session menu. Older game files
are available through **Load game → Older game saves**. **Resume last session**
opens the menu for the most recently opened session.

**Presets → New preset** saves game settings, the required player count and written
rules. **Presets → Load preset** opens a preset for review or editing. In a session,
**Load preset** applies a matching preset to future games using the session roster.
Written rules appear in the game's rules overview. Older presets without a player
count use the application default and show a compatibility notice.

For hotseat privacy, enable **Hide cards until the next player confirms
(hotseat)** under **Basic Settings**, then use the current settings. Next Turn
hides the game and options before advancing. Pass the device to the next player,
who selects **Start next turn — show cards**. Any score/pot approval prompts run
while the game remains hidden; the refreshed screen is shown afterward.
**Cancel handoff** restores the current player's screen without advancing.
The option is off by default and is an application preference, preserved when
loading presets and applied to new/resumed games; it does not change game rules.

Enable **Game Settings → Special actions → Enable special actions** and
**Allow shared offer (one public card per active player)** for **Open shared
offer**, also in the contextual **Special actions** menu. This reveals one draw
card per active player. Starting with the current player and following the
current direction, each active player chooses one card into their hand. The
ordinary turn and draw counter do not advance. Enough cards for the whole offer
are required. Other gameplay waits until all choices are complete.

During this public phase, private hands are hidden. After the last pick, the
original player confirms **Resume turn — show cards** before hands reappear.
Opening and each pick have their own Undo step and autosave. An unfinished offer
survives saving/loading; restart clears it while preserving the enabled rule.
This rule defaults to off. CLI: `--shared-offer`, then `offer` and
`choose-offer 2` (offer card numbers start at 1). While pending, `show`/`offer`
displays only the public offer and the choosing player. The generic feature is
called **Shared offer**, or **Veřejná nabídka** in Czech.

Enable **Game Settings → Special actions → Enable special actions** and
**Allow dealing cards to all active players** for **Deal to active players…**,
also in the contextual **Special actions** menu. Enter the number per player.
Cards are dealt one at a time, starting with the current player and following
the current turn direction, skipping departed players. The entire deal must
fit in the draw deck or nothing moves. The current turn and ordinary per-turn
draw counter are unchanged. One deal has one Undo step and one autosave;
public logs never reveal dealt card identities. The rule defaults to off,
is stored in presets/saves and survives restart. CLI: `--deal-cards`, then `deal 2`.

Enable **Game Settings → Personal piles → Allow discarding whole personal
piles**, together with the table, personal piles and discard piles, for
**Discard whole personal pile…** (in the contextual **Table** menu). Select an
accessible nonempty personal pile and one shared or your own personal discard
destination. The group is appended in stored order, retaining its top card on
top. All input is validated before moving cards. The action has one Undo step
and one autosave, with source/destination/count only in public logs. This rule
defaults to off, is stored in presets/saves and survives restart. CLI:
`--discard-whole-personal-pile`, then `discard-pile 2 1 shared 1` or
`discard-pile 2 1 personal 1` (source player, source pile, destination type/index;
all numbers start at 1). Personal discard destinations belong to the current player.

Enable **Game Settings → Personal piles → Allow taking whole personal piles
into hand**, together with personal piles and the table, for **Take whole
personal pile…** (in the contextual **Table** menu). Choose an accessible,
nonempty pile. Its entire contents are appended to your hand in stored pile
order, from bottom to top, without marking received cards revealed. Public logs
show only the source and count. The action has one Undo step and one autosave.
This rule defaults to off, is stored in presets/saves and survives restart.
CLI: `--take-whole-personal-pile` enables the rule and personal piles for new
games; `take-pile 2 1` selects player 2's first pile, subject to access rules.

Enable **Game Settings → Personal piles → Allow transferring whole personal
piles**, together with personal piles and the table, for **Transfer personal
pile…** (in the contextual **Table** menu). Select a nonempty source and a
different destination. You must have access to both; the destination player must
be active. The whole group retains its internal order and is inserted at the
top or bottom according to the destination's time-order rule. A size-ordered
destination accepts the transfer only if its ordering remains valid without
reordering the group. Public logs contain names/counts, not card identities.
The rule defaults to off, is stored in presets/saves and survives restart.
Transfers have one Undo step and one autosave. CLI: `transfer-pile 1 1 2 1`
uses source player/pile and destination player/pile numbers, starting at 1.
`--transfer-personal-piles` enables the rule with two owner-only piles per player
for new CLI games; cross-player access follows the configured rules in loaded games.

Enable **Game Settings → Personal piles → Allow transferring selected personal-pile
cards** for **Transfer selected pile cards…** (in the contextual **Table** menu).
This is a separate option, off by default, and works without enabling whole-pile
transfer. Choose a source and destination, then select one or more cards. The GUI
shows the top card first and supports multiple, nonadjacent selections.

Moved cards retain their relative order; remaining source cards also keep their
order. The group goes to the destination's top or bottom according to its time
rule. A size-ordered destination rejects a merge that would require reordering.
One card or an explicit selection of all cards is allowed. Access to both piles
is required, the destination must differ from the source, and its player must be
active. The source may belong to a departed player if access permits.

The complete transfer is one Undo step and one checkpoint. A changed source,
revoked access or invalid destination rejects the action without moving cards;
reopen the selector to choose from the current source. Cancelling leaves the game
unchanged. Public event/log output records only participants, piles and count.
Presets, save/load and restart retain the option; saved Undo restores both piles.

CLI: `--transfer-personal-cards` enables the option and two personal piles per
player. `transfer-pile-cards 1 1 2 1 1 3` transfers cards 1 and 3 from player 1's
first pile to player 2's first pile, subject to access. Player/pile numbers start
at 1. CLI card numbers follow the stored pile order, **bottom first, top last**,
as shown in the JSON pile view. Input order does not reorder the selected group.

Enable **Game Settings → Personal piles → Allow taking selected personal-pile
cards into hand** for **Take selected pile cards…** (in the contextual **Table**
menu). This option is off by default and independent of whole-pile taking and
transfers between piles. It also works when only one pile is accessible.

Choose a nonempty accessible source, then one or more cards, including
nonadjacent selections or all cards. The GUI shows the top card first. The cards
are appended to the current player's hand in their original pile order, while
the remaining source keeps its order. Existing hand order and reveal markings
are retained; new cards are not marked as revealed. Configured hand-visibility
rules continue to apply. Access to a departed player's pile is still governed
by the existing access rules.

The full take has one Undo step and one checkpoint, with only source/count
metadata in public logs. Cancelling leaves the game unchanged. Changed source
contents, revoked access, or a different current turn reject the old selection.
Presets, save/load and restart retain the setting; saved Undo restores both the
hand and source pile. Taking cards also cancels a pending exchange if it changes
a hand that already committed cards, as other hand changes do.

CLI: enable `--take-personal-cards`, then use `take-pile-cards 1 1 1 3` to take
cards 1 and 3 from player 1's first pile into the current player's hand. Card
numbers are **bottom first, top last**, as in the stored/JSON pile order. The
order of command arguments does not reorder the selected cards.

Enable **Game Settings → Personal piles → Allow discarding selected personal-pile
cards** for **Discard selected pile cards…** (in the contextual **Table** menu).
This option defaults to off and requires both personal piles/table and discard
piles. It is independent of whole-pile discard, taking cards and transfers.

Choose a nonempty accessible source, a shared discard or one of the current
player's personal discards, and one or more cards. The GUI lists cards top first;
nonadjacent selections, a single card, and an explicit selection of all cards
are supported. The chosen cards are appended in their original source order,
so the topmost selected source card ends up on top of the discard. Unselected
source cards keep their order. Hands and their reveal markings are unchanged.
Access to the source is checked even when it belongs to a departed player.

Source contents, access and the selected discard destination are rechecked when
applying the selection. Failure or cancellation leaves both piles unchanged.
The entire discard creates one Undo step and one checkpoint. Public event/log
output records source, destination and count. The option survives presets,
save/load and restart; saved Undo restores both the source and discard pile.

CLI: enable `--discard-personal-cards`, then use
`discard-pile-cards 1 1 shared 1 1 3` to discard source player 1 / pile 1 cards 1
and 3 into shared discard 1. Use `personal` instead of `shared` for the current
player's own personal discard (enable those with `--personal-discards COUNT`).
All player/pile numbers start at 1; source card numbers are **bottom first, top
last**, consistent with the stored/JSON pile order. Argument order does not
reorder the selected cards.

Enable **Game Settings → Special actions → Enable special actions** and
**Allow drawing multiple cards at once** for **Draw multiple cards…**, also
available in the contextual **Special actions** menu. Enter a positive whole
number; all requested cards must remain in the draw deck. The batch uses the
same draw order and turn counter as individual draws, with one Undo step and
one autosave. Cancellation or insufficient cards leaves the game unchanged.
Public output never shows the drawn card identities. This rule defaults to off,
is stored in presets/saves and survives restart. CLI: `--draw-multiple-cards`,
then `draw-many 3`.

Enable **Game Settings → Special actions → Enable special actions** and
**Allow shuffling the remaining draw deck** for manual shuffling. Use **Shuffle
draw deck** (in the **Special actions** menu in contextual layout); no hand
selection is needed. Only remaining draw cards are shuffled. Public history and
logs never show their identities or order. At least two cards and no pending
approval are required. One shuffle creates one Undo step and one autosave;
Undo restores the previous order. The rule defaults to off, is stored in presets
and saves and survives restart. CLI: `--shuffle-draw-deck`, then `shuffle`.

Enable **Game Settings → Table → Table actions → Allow discarding multiple table
cards at once**, together with discarding individual table cards, to add
**Discard multiple table cards…**. Select at least two shared table cards with
Ctrl/Shift and one shared or your own personal discard destination. Cards move
in table order; the last selected card becomes the top card. Face-down cards
are unnamed in the selector and become public when discarded, like individual
table discards. The whole batch is validated before removal and creates one
Undo step and one autosave. The rule defaults to off, is stored in presets/saves
and survives restart. CLI: `--discard-multiple-table-cards` enables both table
discard rules for new games; use `discard-table-many shared 1 1 3` or
`discard-table-many personal 1 1 3` (pile/card numbers start at 1).

Enable **Game Settings → Table → Table actions → Allow taking multiple table
cards at once**, together with taking individual table cards, to add
**Take multiple table cards…**. Select at least two shared table cards with
Ctrl/Shift. They are appended to your hand in table order; remaining table
positions stay unchanged. Face-down cards are unnamed in the selector and public
logs. The entire selection is validated before moving any card and creates one
Undo step and one autosave. The rule defaults to off, is stored in presets/saves
and survives restart. CLI: `--take-multiple-cards` enables both taking rules for
new games; `take-many 1 3` uses table card numbers before the batch.

Enable **Game Settings → Player interactions → Enable interactions** and
**Give multiple selected cards to a chosen player** for batch handoff. In
**Player interactions**, choose that action and another active player, then
select at least two cards with Ctrl/Shift. Cards are appended to the recipient's
hand in original hand order; received cards are not marked revealed and follow
the configured hand visibility. Public logs show
only the count and recipient. The entire batch has one Undo step and one
autosave. This interaction defaults to off, is stored in presets/saves and
survives restart. CLI: enable `--give-multiple-cards` for new games and use
`give-many 2 1 3` (player and card numbers start at 1).

Enable **Game Settings → Discard pile → Allow discarding multiple hand cards
at once** to add **Discard multiple cards…**. Select at least two hand cards
with Ctrl/Shift and a shared or your own personal discard pile. Cards move in
hand order; the last selected card becomes the top card. The whole batch is
validated before removal and creates one Undo step and one autosave. The rule
defaults to off, is stored in presets/saves and survives restart. CLI: enable
`--discard-multiple-cards` for new games, then use `discard-many shared 1 1 3`
or `discard-many personal 1 1 3` (pile and card numbers start at 1).

Enable **Game Settings → Table → Table actions → Allow playing multiple hand
cards at once** to add **Play multiple cards…**. Select at least two cards in
the dialog with Ctrl/Shift. The group plays face up in hand order at automatic
positions, using the existing table placement rules. Every card must fit;
otherwise the entire action is rejected. Successful play creates one Undo step
and one autosave. The rule defaults to off, is stored in presets/saves and is
preserved by restart. CLI: enable `--play-multiple-cards` for new games, then
use `play-many 1 3 4` (card numbers refer to the hand before the batch).

Enable **Game Settings → Turn order → Limit hand size when ending turn** and set
**Maximum cards** to restrict the current player's hand when ending their turn.
The option defaults to off, with a saved default maximum of 7. Zero requires an
empty hand. All hand cards count, including revealed cards; table and personal
piles do not count as hand cards.

The limit applies to **Next turn**, manual passing (including passing to yourself)
and skipping the next player. Being exactly at the limit is allowed. Card-gaining
actions and initial dealing may exceed it; reduce the hand using the configured
play, give or discard actions before ending the turn. No cards are automatically
discarded. The destination player's hand size does not block the outgoing turn;
they must meet their own limit when their turn ends. Leaving the game remains
subject to the existing leaving rules and is not blocked by this hand limit.

The status panel shows the active maximum and how many cards must leave the hand.
Turn-ending controls and their refusal reasons refresh after actions and Undo.
The core also enforces the rule for direct turn-ending calls. Hotseat and skip
confirmation recheck the current hand before committing; a changed hand can
reject a pending handoff, which can then be cancelled to resume the current turn.
Revealing an already committed New deal remains possible above the limit, because
that reveal does not end a turn.

Presets, save/load, restart and New deal retain the option. Old presets and saves
default to no restriction. CLI: `--end-turn-hand-limit 2` enables the rule with a
maximum of two cards; `--end-turn-hand-limit 0` requires an empty hand. Commands
`end`, `end PLAYER` and `skip` use the same check and return a clear refusal above
the limit, without changing the turn, history or Undo stack. JSON status exposes
`end_turn_hand_limit` (null when off) and `hand_limit_excess`, without card names.

Enable **Game Settings → Turn order → Individual end-turn hand limits** to set
a different maximum for each player. The main **Limit hand size when ending
turn** switch must be on. Leave a player's field blank to inherit the common
**Maximum cards** value, or enter a nonnegative whole number. An explicit **0**
requires that player's hand to be empty. Changing the common maximum immediately
changes the effective limit for inherited entries.

The individual option defaults to off. Switching it off uses the common maximum
for everyone while retaining the overrides. Switching the main limit off removes
all hand-size restrictions while preserving both options' saved values. The form
updates player names and preserves draft values when the player count is reduced
and then increased; newly added players inherit the common maximum.

All turn-ending paths and confirmation rechecks use the outgoing player's
effective limit. The status panel follows the current player, and JSON status
includes each player's resolved `end_turn_hand_limit` as well as the current
limit/excess. Presets, save/load, restart and New deal retain overrides. Old
presets and saves default to the common-limit behavior. Inherited entries are
stored as `null`; explicit zero remains distinct from inheritance.

CLI: combine `--end-turn-hand-limit 2 --player-hand-limit 1 0
--player-hand-limit 3 4` to use common maximum 2, require an empty hand for player
1, and allow four cards for player 3. Repeat `--player-hand-limit PLAYER COUNT`
for other overrides; player numbers start at 1. Unspecified players inherit the
common maximum. Specifying an override enables both limit switches; without
`--end-turn-hand-limit`, the common maximum is 7. Duplicate player overrides,
unknown players and negative values are rejected.

Enable **Game Settings → Turn order → Allow skipping the next player** to add
**Skip next player** in the GUI. This optional rule defaults to off. It ends the
current turn and skips one active player in the current direction; departed
players are ignored. With two active players, the current player takes another
turn. With fewer than two, skipping is unavailable. Crossing the seat boundary
on either step ends the round and performs any configured automatic cleanup once.
Skipping supports Undo and the optional hotseat handoff confirmation. The rule
is stored in presets and saves and preserved by restart. In the CLI, enable
`--skip-next-player` for new games and use `skip`.

Enable **Basic Settings → Confirm before skipping a player** for an additional
confirmation before a skip. It defaults to off and is an application preference
preserved when loading presets. Cancelling leaves the current turn unchanged.
With hotseat privacy enabled, accepting the skip opens the handoff screen;
the turn changes only when the next player is ready. In the CLI, use
`--confirm-skip`, then `confirm-skip` to accept or `cancel` to go back.
If `--confirm-next-turn` is also enabled, `ready` is required afterwards.

Enable **Game Settings → Turn order → Allow reversing turn direction** to add
**Reverse turn direction** in the GUI. This optional rule defaults to off. It
changes subsequent automatic turns without ending the current turn, skips
departed players, and supports Undo. The status panel shows the current direction.
An automatic wrap across the seat boundary ends the round in either direction;
manual handoff preserves the direction and does not end the round. Rules and
direction are saved; restart keeps the rule and resets the direction to forward.
In the CLI, enable `--reverse-turn-order` for new games and use `reverse`.

Enable **Game Settings → Turn order → Allow choosing the next player** to add
**Pass turn to…** beside Next Turn. Choose any active player, including the
current player for another turn. Ordinary Next Turn keeps its normal ordering.
A manual pass never ends a round or triggers automatic table cleanup; automatic
Next Turn retains the existing seat-wrap round behavior. The rule is off by
default, belongs to presets/saved sessions, supports Undo and uses the same
optional hotseat handoff. Older sessions default to disabled.

## Tests

Run the full suite from the project root using the standard-library `unittest` runner.

```bash
python -m unittest discover -s tests
```

For a focused run, pass one or more test directories to the discovery command in
separate invocations. For example, after changing draw and turn rules, run:

```bash
python -m unittest discover -s tests/draw -t .
python -m unittest discover -s tests/turns -t .
```

| Directory under `tests/` | Run after changing |
| --- | --- |
| `architecture` | Imports and boundaries between the core, application services, and GUI |
| `cards` | Hand and table actions, discards, and personal piles |
| `cli` | CLI startup, command loop, and text or JSON output |
| `draw` | Drawing, dealing during play, source and destination selection, and recycling |
| `gui` | Desktop controls, refreshes, selection, and player-facing views |
| `players` | Player interactions, exchanges, roles, teams, departure, and return |
| `resources` | Chips, pots, scores, and their notifications |
| `session` | Command execution, availability, undo, logs, saves, and checkpoints |
| `settings` | Preferences, validation, presets, and the rules overview |
| `setup` | Deck library, initial cards and layout, new games, and restart |
| `turns` | Turn order, limits, hotseat handoff, and turn-start work |

Feature groups also cover their GUI, CLI, and save behavior where applicable.
For changes to shared CLI command handling or save formats, run the full suite
to include those feature-specific cases. Add new tests to the directory for
the behavior they verify.

To run a single module, use its dotted name, for example
`python -m unittest tests.draw.test_drawsources`.


## Secret information and hidden moves

In Game Settings, enable personal piles to give a player named zones such as
Reserve or Code. Each zone has its own manipulation access and visibility.
Visibility can be public, private to the owner, hidden from everyone, or limited
to the top card. **Viewer and slot rules** optionally names the viewing seats
and overrides visibility or restricts manipulation for individual slots, indexed
from the bottom of the pile. Keep a reserve hidden and grant manipulation to
everyone when the game calls for blind swaps between players.

In **Special actions**, turn on the hidden actions you need. During play they
appear under **Options → Secret actions**. The private previews close when
dismissed. Use table slots (`t:1` for the first table entry in the CLI view)
or personal pile slots (`p:2:1:1` for player 2, pile 1, bottom card).
The active player can peek at a face-down table slot or their own hidden
reserve. Both slots must be hidden to everyone for a swap. Private insertion
and archive shuffling use the selected draw source. For insertion, positive
depth counts from the top and negative depth counts from the bottom. Depth
1 means the new top card and depth -1 means the new bottom card.

| CLI option | Command |
| --- | --- |
| `--personal-zone PLAYER PILE JSON` | `show` includes the named zones and their visible slots |
| `--peek-hidden-slot` | `peek-slot SLOT` |
| `--blind-swap` | `blind-swap SLOT SLOT` |
| `--disguised-swap` | `disguise-swap SLOT SLOT` prompts privately in a terminal. Scripts supply `swap` or `keep` as a third argument. |
| `--insert-private-draw` | `insert-private CARD DEPTH` |
| `--secret-archive` | `archive CARD` and `mix-archive` |
| `--secret-role-setup JSON` | `secret-role` |

For example, a personal zone can use
`{"name":"Code","access":"none","viewers":[1]}` to show the code only to
seat 2. CLI player, pile and card numbers start at 1. Seat indices inside
the JSON viewer list start at 0.

Use **Configure secret role deal** or `--secret-role-setup` to define a random
role deal and conditional knowledge, for example
`{"roles":{"Scout":1,"Guard":1},"rules":[{"viewer":"Scout","target":"Guard","indicator":"Ally","min":1,"max":1}]}`.
The role counts add up to the number of seats. A knowledge rule applies when
the number of other players with the target role is within its optional bounds.
The active player opens their own role and indicators through the private view.

Use the private screens and CLI output with only the active player looking.
CLI private replies are marked `private` in JSON mode. Treat CLI transcripts
and saved games containing private state as private.

## Development CLI

New games from application settings can be created without Tkinter using
`portable_deck.app.newgame.create_game(values)`. It validates an independent
settings copy, resolves the deck path from the project, prepares configuration
metadata and deals the starting hands once. It returns a started Game or raises
a validation/IO error, without saving or changing the supplied dictionary.
GUI and CLI New game use this service. CLI-relative deck paths retain their
working-directory meaning; application settings resolve relative paths from
the project. Restart uses the same core construction/start operations with the
current session's effective rules, rather than current application settings.
`game.restart(keep_scores=False)` resets cards, turns, confirmations and Undo;
scores are optionally retained, while chip balances/pot follow the existing
`reset_chip_accounts_on_restart` rule. The original session is not modified.

The core separates immutable `DeckDefinition` data (symbols and card groups)
from mutable `DrawPile` order. `Deck` currently combines one of each for existing
clients; `flat_deck` accesses that pile's live contents, while `types` and `cards`
return independent definition lists. Multiple independent piles can be created
from the same immutable definition.

The core session registry `draw_piles` now stores stable IDs, names, optional
player ownership and independent mutable contents. Its `main` pile is the same
object as `game.deck.draw_pile`; it remains the default source.
Public status exposes pile metadata/counts without card identities or order.
Saves and Undo include named piles. The default order remains in `remaining_deck`
and is not duplicated in `draw_piles`; old saves load with only `main`.
**Game Settings → Draw piles → Enable additional draw piles** configures initial
distribution from the current card set. Add entries with a stable ID (other than
`main`), name, Shared/player owner and nonnegative initial count. The set is
shuffled once, starting hands are dealt first, then piles receive cards in listed
order; the rest stays in `main`. The complete setup must fit before any shuffle
or dealing occurs. Cards are moved, not copied. The setting defaults to off.
Presets/saves retain the configuration; loading preserves live pile contents,
and restart refills configured piles. Extra runtime-only piles keep their
metadata but restart empty.

CLI supports repeated setup flags, for example:
`--draw-pile reserve "Reserve" shared 10 --draw-pile mine "My deck" 1 5`.
Owner numbers start at 1; zero-card entries create empty piles. This stage splits
one definition; copies of definitions and different card sets are later options.

When several accessible piles exist, GUI **Draw source** selects the source for
single/batch draws, shuffle, dealing to active players and Shared offer. It also
selects the destination for **Place in Draw Deck…** and the existing return-and-
shuffle behavior when table/discard/interactions are disabled. CLI:
`sources` lists available IDs and counts; `source reserve` selects one. Shared
piles are accessible to all active players; owned piles only to their owner.
The core validates source ID, ownership and capacity on every execution.
If the selected pile disappears on Undo or becomes inaccessible after a turn
change, clients fall back to `main`. Selection is local to the client and starts
at `main` on load. Enable `--insert-draw-deck` for new CLI games and use
`insert-draw 1 1` to insert hand card 1 on top of the selected pile; `-1` selects
the bottom, `X` a valid random middle position. Position ranges use the selected
pile's actual size. With table/discard/interactions disabled, `play CARD` returns
and shuffles into that selected pile. Explicit discard-to-deck associations for
recycling are described below.

**Game Settings → Draw piles → Enable linked recycling** enables explicit
associations. Set **Recycle from** and the discard pile number for `main` or each
configured draw pile. Enable **Discard pile → Allow manual recycling into an
empty draw pile** as well. Personal discards per player can be configured there.
Personal links require an owned draw pile and use that owner's discard; shared
draw piles can link shared discards. Choose a draw source, then **Recycle Discard
into Deck**. Only its assigned discard is moved and shuffled, and the target must
be empty. Other piles stay untouched. An unmapped target is unavailable in linked
mode. Manual recycling has one Undo/autosave. Each association also offers
**Automatically refill when drawing** (default off). Single/batch draws first
check the combined capacity of that pile and its assigned discard, consume
existing draw cards, then recycle only when empty. The entire draw/refill has
one Undo/autosave; insufficient total capacity changes nothing. Dealing and
Shared offer still require enough cards already in the draw pile. CLI adds
`--auto-refill mine` alongside `--recycle-from mine personal 1`.
Links persist in presets/saves and survive restart. With linked mode off, the
legacy `main` action still recycles all discards; named targets require linked mode.

CLI example: `--draw-pile mine "My deck" 1 0 --personal-discards 1 --recycle-from mine personal 1`.
Then `source mine` and `recycle`.
Use `--recycle-from main shared 1` for a shared association;
`--shared-discards N` configures the available shared piles.

Saves contain the session's deck definition as well as its remaining draw order.
Loading and restarting use this embedded definition without opening the original
deck file. Editing a deck file affects new games only. Older saves without an
embedded definition still require their external deck file.

`core.gamesession.export_session(game)` and `restore_session(Game, data)` convert
between a game and independent save data without file access. JSON files,
atomic writes, legacy external-deck lookup and named-save association belong to
`app.sessionstorage`. Use `save_session(game, path, client_state=...)` and
`load_session(Game, path)` from that module. The former Game persistence
methods have been removed; the save format is unchanged.
GUI load/resume, CLI load, named saves, table-view saves and checkpoints call
the application service directly.
GUI load/resume uses `load_session_with_view(Game, path)` to restore the game
and its separate table view from one file read. CLI still loads game state only.
Discard export on desktop exit uses `app.discardstorage.save_discard_pile`,
preserving the existing JSON list format and save-on-exit setting.

A small hotseat client exercises the shared core without Tkinter:

```bash
python -m portable_deck.cli --players 2 --hand 3
python -m portable_deck.cli --confirmations
python -m portable_deck.cli --load saves/session1.json
python -m portable_deck.cli --json --confirmations
python -m portable_deck.cli --confirm-next-turn
python -m portable_deck.cli --choose-next-player --confirm-next-turn
```

Commands are `show`, `draw`, `play CARD`, `end`, `ready`, `cancel`, `undo`, `pending`, `approve`,
`reject`, `point`, `bet AMOUNT`, `pot PLAYER`, `help` and `quit`. Card and player
numbers start at 1. `show` prints the current player's combined view as JSON;
action output prints public messages without internal events or private draw
results. `pending` displays the next core-ordered approval request. Score notices
are acknowledged after display. `--confirmations` enables score/chip approvals
for a new game; loaded sessions retain their saved rules. EOF also exits.
This development client has no save command or autosave and does not overwrite
a loaded session file. The regular `python main.py` GUI entry point is unchanged.

With `--confirm-next-turn` (also usable with `--load`), `end` requests a handoff
without advancing; `ready` commits the turn and `cancel` leaves it unchanged.
While pending, game commands and `show` are blocked; help/quit remain available.
`ready` is separate from `approve`/`reject` for score/pot votes. JSON results use
`handoff_required`, `handoff_pending`, `handoff_cancelled` and `handoff_not_pending`.
The CLI does not clear the terminal or its scrollback. Both clients share
`app.turnhandoff.TurnHandoffController`, independent of Tkinter/terminal handling.
With the manual-turn rule enabled, `end PLAYER` chooses a one-based player
(for example `end 3`); `end` remains automatic. `--choose-next-player` enables
the rule for new CLI games; loaded games retain their saved rule. With handoff
confirmation enabled, the choice is executed only on `ready` and revalidated.

`--json` switches command-stream output to JSON Lines. Each line has a `type`:
`message`, `result`, `error`, `view`, `notification`, `confirmation` or
`checkpoint_error`. Command results include `action`, `success`, `changed`,
`code`, `message` and, for executed commands, public `messages` and
`checkpoint_error`. Internal event/value payloads are excluded. Local input
errors use `invalid_command`; absent approvals use `confirmation_not_required`.
Score and pot confirmation actions accept only boolean `approved` values;
missing/non-boolean decisions return `invalid_confirmation` without changing
game state, Undo or checkpoints. Direct model calls reject these values too.
`Game.request_point(delta)` accepts only integer `-1` or `1`; invalid values
raise `ActionValidationError` with code `invalid_score_change` before mutation.
`Player.play_card` accepts only in-range one-based integer indices, excluding
booleans/floats. Invalid input returns `None` without changing hand/reveal state.
Controller card indices remain zero-based and retain `invalid_selection` errors.
Table-card take, flip, move, swap and discard operations also reject non-integer
or out-of-range indices before mutation, including direct model calls.
Discarding from hand/table validates the destination before removing a card:
`pile_index` must be an in-range integer excluding bool, and `personal` a bool.
Invalid destinations return `invalid_pile` through the controller or `None`
from direct model calls, preserving the source card and reveal state.
Personal-pile access validates owner, pile and viewer indices as in-range
integers excluding bool before permission checks or card transfers.

`app.deckcatalog.list_decks(directory)` supplies immutable deck-library entries
without Tkinter: filename/path, display name, card count, symbol names and any
read/validation error. Invalid decks remain entries; listing errors propagate.
Missing folders return an empty catalog without creating directories.
`app.deckfiles` handles validated import/export, JSON extension completion and
same-file rejection. Existing destinations require `overwrite=True`; GUI dialogs
collect consent. Transfers revalidate the source immediately before copying.
Deck editor saves use `app.deckstorage` for validated definition preparation
and atomic UTF-8 JSON writes. The editor collects fields and overwrite consent;
storage failures preserve the previous file and keep the editor open.
`app.settingspresets.load_preset` returns prepared settings, compatibility data
and notice text without displaying warnings. Settings GUI displays those notices
and applies the result; `read_preset` retains its legacy warning/callback API.
`save_preset` returns independent validated settings with the saved configuration
name/baseline after successful atomic writing; `write_preset` remains available.
`app.deckcheck.check_deck(path, players, cards_per_player)` returns immutable
available/required card counts without dealing or saving. It shares starting-hand
limits and capacity calculation with new-game validation (1–20 players,
non-negative integer hand size).
`app.settingsapplication` prepares validated form settings with independent
configuration metadata. Applying settings writes them before returning success;
preparing a named preset leaves current application settings untouched.
Restoring defaults uses the same validation/write service and only replaces
active/form settings after success. Missing default files retain built-in fallback.
Current settings are serialized before writing and replaced atomically, so a
failed write/replacement preserves the previous settings file.
Startup uses `load_settings_result()` to retain loaded/default values in memory
and warn if settings cannot be saved. The menu can still open; this does not
guarantee that other application directories are writable.
`tests/architecture/test_appboundary.py` guards extracted services against GUI imports,
including function-local imports, and imports them with GUI dependencies blocked
in a clean process. Add newly extracted services to its explicit service set.
`show` emits a structured player view rather than an encoded JSON string.
Argument-parser help/startup errors retain argparse's usual output.

## Main menu

- **New game** starts a new game using the current settings.
- **Resume game** restores the latest automatic checkpoint from `saves/last_session.json`.
- **Load save** opens a session library with player/turn details and actions to load,
  rename, or delete a named save. **Browse…** can open a JSON save elsewhere.
- **Settings** configures player count, starting hand size, deck, optional player
  names, and game actions.
- **Quit** closes the app.

## In a game

Players can draw, discard, play cards onto the table, and end their turn. The
table and action buttons depend on the options enabled in **Settings → Game
Settings → Table settings**. These options include taking table cards, moving
cards to the discard pile, clearing the table, placing cards in table positions,
moving cards between positions, and showing a separate card row in front of each
player. If player rows are enabled, **Play Selected Card** plays in front of the
current player; **Play at Selected Spot** can target another player's row.

In **Game Settings → Discard pile**, enable **Allow drawing from the discard
pile** to add **Take from Discard** during a game. Choose whether the action
always takes the top card or lets the current player choose any card.
Set the number of shared discard piles and the number of personal piles each
player gets. When there is more than one available destination, discarding a
card asks which pile to use. Players can draw from the selected pile; the
"any card" option lists cards across all shared and personal piles.

When enabled, **Play Selected Face Down** places a hidden card on the table and
**Flip Selected Table Card** reveals an eligible one. **Move Selected Table
Card** can move a face-up card together with the cards below it in its column.
**Recycle Discard into Deck** becomes available when the draw deck is empty.

Game Settings also provide general card-handling options for flexible table
layouts: play cards face down and reveal them, move face-up sequences together,
and recycle the discard pile into an empty draw deck. These are individual
actions for custom games. Portable Deck currently has no preconfigured game
rules or game presets.

**View Full Deck** shows every card from the deck definition, including cards
already dealt or drawn. The preview uses the deck's symbol order and sorts card
values within each symbol.

Game settings also offer optional score counters and point confirmation.
When **Enable Undo** is checked, the Undo button reverses the latest action that
changed the game state. Undo history is included in game saves and checkpoints.

**Enable Chip Accounts** gives every player a starting chip balance and shows
the configured minimum bet. **Play Chips** moves chips from the current
player's account into a shared pot and enforces that minimum. **Take Pot** moves
the full pot to a chosen player's account. Optionally, every other player must
approve the withdrawal on their turn. **Buy Chips** adds chips to any player's
account. Balances, the pot, and any pending approval are saved and can be
restored with Undo. The app does not implement poker rounds or decide who wins
the pot; players manage those decisions themselves.

The table window grows when more space is needed for cards. Restart starts a
fresh game with the same setup and can keep or reset scores when scoring is on.

## Saves and checkpoints

`portable_deck.app.sessioncatalog.list_sessions(directory, source="saves")`
returns immutable metadata entries; `source="autosaves"` includes the latest
checkpoint followed by archived saves. Entries contain filename/path, player
names, next player, configuration, modification flag, timestamp and a per-file
error. Corrupt files remain listed without hiding healthy sessions. Missing
folders produce an empty catalog and are not created; directory access errors
propagate. Metadata reading does not load or validate the full game or expose
card identities. The browser formats these values for display.

`portable_deck.app.namedsaves` provides GUI-independent named-save operations:
`next_session_number(directory)`, `validate_named_save_path(path)` and
`save_named_session(game, path, client_state=None, overwrite=False)` (the last
two arguments are keyword-only). Existing files require explicit overwrite
authorization. Reserved checkpoint destinations are rejected, and the game's
associated named-save path changes only after a successful write. Clients choose
paths and collect overwrite decisions; exceptions are left for clients to display.

`portable_deck.app.sessionfiles.rename_session(path, new_name)` renames within
the source directory, appends `.json` when needed and rejects invalid names,
collisions and the reserved `last_session.json` name. Archived autosaves can
still be renamed within their archive directory.
`delete_session(path, confirmed=True)` deletes one file; without explicit
confirmation it does nothing. Deleting an autosave after confirmation remains
available, as in the original browser. GUI dialogs collect these decisions.

Other clients can use `portable_deck.app.checkpoints.save_checkpoint(game, path,
enabled=True, count=5, client_state=None)` without Tkinter. Retention includes
the latest checkpoint. The service returns `None` on success or an error string
and can be attached to `game.session.checkpoint_callback` via a function that
supplies the destination path. Optional client metadata remains separate from
the game model.

**Save** creates a named JSON save in `saves/`. The suggested name is
`sessionX.json`, where `X` is one greater than the largest numbered session save.
The app asks before replacing an existing save.

**Load save** lists named sessions with their players, next player, and save time.
Sessions can be loaded, renamed, or deleted from this list; Browse can select a
JSON save outside the saves folder.

When Autosave is enabled, the app updates `saves/last_session.json` when a game starts,
after game actions, and when leaving a game. **Resume game** loads this checkpoint,
including the game log and available Undo history. It is separate from named
saves. With Require exit confirmation enabled, exit actions ask whether to create a named save; choosing No still
leaves the latest automatic checkpoint available for Resume if Autosave is enabled.

## Settings files

- `configs/settings.json` stores the current settings.
- `configs/default_settings.json` stores the values used by **Restore Defaults**.

Settings can also be changed in the in-app Settings screen. Relative deck paths
are resolved from the project folder.

## Deck format

Deck definitions are JSON files containing a `types` array and a `cards` array.
Each group in `cards` corresponds by index to one entry in `types`:

```json
{
  "types": ["Hearts", "Spades"],
  "cards": [
    ["2", "3", "A"],
    ["2", "3", "A"]
  ]
}
```

This produces cards such as `2 of Hearts` and `A of Spades`. The example deck is
`decks/demodeck.json`. **Check deck** in Settings validates the JSON structure
and card count before starting. Decks need at least one non-empty type name,
one card list per type, and at least one card overall. Card values can be text
or numbers. **Preview deck** shows every card in a responsive table-style grid,
with up to 10 cards per row, grouped in the deck's symbol order and sorted by
card value within each symbol.
**Create deck…** in Settings opens an editor where each symbol has
its own card list. Duplicate a group to reuse its cards with a different symbol;
the saved deck is selected automatically. **Manage decks…** lists available
decks with card counts and symbols, and lets you select, preview, edit, duplicate,
import, or export one.

## Project layout

- `main.py` starts the application; `portable_deck/` contains the Python package.
- `portable_deck/app/` contains the main menu, settings/configuration, and save
  management.
- `portable_deck/core/` contains game state and actions, players and decks,
  table placement, undo/scoring/chip logic, and save
  serialization.
- `portable_deck/ui/` contains the game window and its interface components,
  including hand, table, status, and chip controls.
- `portable_deck/data/` stores internal app data such as the optional discard
  pile output; it is not listed as a user deck.
- `configs/`, `decks/`, and `saves/` remain at the project root for user data.
- `portable_deck_documentation.txt` contains the longer project guide.


## Basic Settings

**Autosave** enables automatic checkpoints after game actions and when leaving a
game. **Autosaves to keep** (1–1000, default 5) includes the latest checkpoint
used by **Resume game**. Earlier versions are available under **Load game → Autosaves**
in the selected game library. Unchanged checkpoints do not create another version.
Disabling Autosave stops ongoing checkpoints while keeping existing saves available.

**Require exit confirmation** controls the save dialog when leaving a game.
Use **Save** during a game to create a named save manually.

## Table and discard pile

**Game Settings -> Table settings -> Enable table** shows the table and enables
playing cards onto it. **Game Settings -> Discard pile -> Enable discard pile**
enables discarding, discard draws and recycling. Both are enabled by default.
Disabling the discard pile also disables clearing the table into discard.
These choices are preserved in game saves and on restart.

## Personal piles on table

**Game Settings -> Personal piles on table** enables personal piles and sets
the number per player (1-20). Each player/pile has independent access and
ordering preferences. **Everyone** permits all players to play and take cards.
**Owner** and **Team** both give the pile owner access. **Team** also gives
teammates access when teams and **Enable team access to Team personal piles**
are enabled. **Enable dealer access to personal piles** grants dealers
access to **Owner** and **Team** piles.

Choose **Not ordered**, **Ordered by time**, or **Ordered by size**. Time ordering lets new cards
go on top or underneath the stack. Size ordering offers **up** (smallest at the bottom, largest on top)
and **down** (largest at the bottom, smallest on top) (J, Q, K, A follow 10). Unordered piles put new
cards on top. The game shows piles top first; use **Play to Personal Pile** to
play and **Take top card** to draw from an accessible pile.

Personal piles require an enabled table and remain separate from discard piles.
Discard recycling and table cleanup do not empty them. State, access rules and
ordering are included in saves, restart settings and Undo.

Enable **Unequal amount of personal piles** to set a separate count (0-20)
for each player. Disabling it returns to the shared count. Individual counts
and pile preferences remain available when switching back.

## Roles/teams

In **Game Settings -> Roles/teams**, enable the category to activate its
controls. **Enable dealer** creates the fixed **Dealer** team; assigned players
receive the dealer role without additional privileges. **Enable teams** allows
a total team count, including Dealer, up to the number of players. Each player
can belong to one regular team or remain unassigned. Dealer membership is
independent, so a dealer can also belong to a regular team. Dealer is listed first. With **Custom player names** on,
regular teams can also have custom names. Roles and memberships appear in game
status and survive save/load and restart.

## Player interactions

**Game Settings -> Player interactions -> Enable interactions** enables the
category. Allow each action separately: take a random card from a chosen player,
discard a random card from another randomly selected player, give the selected
hand card to a chosen player, steal a chosen amount of chips, or privately view
a random card/all cards of a chosen player. Discarding requires a discard pile;
stealing requires chip accounts. Players sharing an account cannot steal from
each other. Private card views are not included in logs or saved history.
Use **Player interactions** during a session. Permissions survive save/load and
restart; state-changing actions support Undo.

**Use current settings** applies the form for playing. **Save settings** stores
a named configuration (including player/team names) under `configs/presets/`
by default. **Load settings** fills the form from a saved configuration; apply
it with **Use current settings**. These files are separate from game saves.

Game-rule presets exclude Basic Settings (Autosave, retained autosaves, exit
confirmation and Undo) and the player count. Loading a preset preserves these
current values, and changing them does not mark the rule preset as modified.

**Basic Settings -> Use contextual actions and session menus** enables an
optional session layout. Draw Card, Next Turn and Undo stay visible. Selecting
a hand card, table card or empty spot reveals applicable card actions. Players,
Chips, Score, Table and View menus contain the other enabled actions. Turning
the option off keeps the original buttons. This UI preference is excluded from
game-rule presets.

Cards can be dragged from a hand onto a permitted empty table slot, or between
table positions when moving table cards is enabled. Empty targets highlight
during dragging. Escape cancels; dropping outside a valid slot leaves the card
in place. Dragging uses the usual game log, checkpoint and Undo actions.

## Action availability API

Action availability is independent of Tkinter and can be queried from a CLI:

```python
from portable_deck.core.actionavailability import ActionContext, action_availability

result = action_availability(game, "move_table_card",
    ActionContext(table_index=0, target_position=(0, 1)))
print("Available" if result.allowed else result.reason)
```

Card indices are zero-based. Queries do not execute an action or change game
state. Unknown action identifiers raise ValueError. GUI controls and tooltips
use this same API; the GUI layer only maps widgets and selection to action IDs
and ActionContext. Game model methods still enforce execution rules.

Chip controls and contextual give/move actions use shared availability checks.
`drop_availability(game, source, index, position)` resolves and checks a drag
proposal; `available_move_targets(game, table_index)` filters destination choices.
The GUI checks again when opening chip dialogs or dropping a card, and
`session.execute` always checks current availability before executing commands.
UI checks never replace execution validation, including after modal input.

## Shared session actions

GUI and non-graphical clients can use the same session controller:

```python
from portable_deck.core.game import Game

game = Game(2, "decks/demodeck.json", enable_undo=True)
result = game.session.execute("draw_card")
if result.success:
    print(result.value)
else:
    print(result.message)
game.session.undo()
```

`game.session.undo_result()` returns an `ActionResult` with refusal code/message
or successful restoration and `checkpoint_error`. `undo()` remains a boolean
compatibility wrapper. GUI and CLI use the structured result; CLI empty-history
failures use the core `empty_undo` code.
`game.session.checkpoint_result()` returns checkpoint status as `ActionResult`,
with `checkpoint_failed`/`checkpoint_error` on failure and no gameplay Undo step.
The original `checkpoint()` error-string/`None` API remains supported.
`game.session.log_snapshot()` returns an immutable ordered tuple of public log
messages; GUI rendering uses it instead of the mutable model list.
`tests/architecture/test_uistateboundary.py` prevents GUI access to `game_log`, `gui_log` and
`undo_stack`, directing clients to session log/Undo APIs instead.
`game.session.end_turn_availability()` supplies the same availability/reason used
by end-turn execution and the GUI Next turn button.
`game.session.return_player_options()` supplies immutable return choices and
availability shared by the GUI Return player button and dialog.

Card indices are zero-based. For example, `execute("play_card", card_index=0)`
plays the first card; `execute("move_table_card", card_index=0,
target_position=(0, 1))` moves a table card. Other actions include discard,
flipping, chips, scoring, confirmations, leaving/returning and ending a turn.
Availability is checked before execution. Results include `success`, `changed`,
`value`, `message` and `checkpoint_error`.

`ActionResult.code` is a stable machine-readable rejection code; successful
commands use an empty string, including a successful denial of an approval
request. `ActionAvailability.code` supplies the same identifiers for rule checks.
Existing `message`/`reason` text remains for display; clients should branch on
codes rather than translated wording. Examples include `empty_deck`,
`selection_required`, `invalid_selection`, `invalid_target`, `table_full`,
`confirmation_required` and `confirmation_not_required`. Shared rule checks also
identify disabled actions, inactive/departed players, empty resources and chip
balance restrictions. Model validation exceptions currently use the broader
`invalid_parameters`, other model refusals `action_rejected`, and unavailable
returns `return_unavailable`. Unknown action IDs still raise `ValueError`.
`checkpoint_error` remains separate: a successful move with a failed checkpoint
keeps an empty command error code. Newly added fields preserve previous positional
arguments, and GUI/CLI display text is unchanged.

Interactions also identify `target_left`, `target_hand_empty`,
`shared_chip_account`, `no_eligible_targets`, `invalid_target`, `invalid_amount`
and `insufficient_chips`. Target options expose `code` alongside their reasons;
the same target validation runs at execution time. Chip parameter validation
adds `minimum_bet_not_met` and distinguishes invalid amounts from overdrafts.
Global rule/turn restrictions are checked before command parameters.
Typed model validation exceptions remain subclasses of `ValueError`; existing
direct chip methods keep their tuple/optional-value return contracts.

Personal table piles use `execute("play_personal_pile", card_index=0, owner=0,
pile_index=0)` and `execute("take_personal_pile", owner=0, pile_index=0)`.
Player and pile indices are zero-based. Both commands enforce access permissions
and participate in Undo and checkpoints. Availability queries can include
`ActionContext(owner=0, pile_index=0)` to check a particular pile.

Player interactions use their interaction IDs as session commands, for example
`execute("give_card", target=1, card_index=0)` or
`execute("steal_chips", target=1, amount=5)`. Random discard chooses its own target.
Private peek commands return cards only in `ActionResult.value["cards"]`, outside
public events and messages. They still record that a peek occurred, so the
history change participates in Undo and checkpoints.

`portable_deck.core.interactions.build_interaction_options(game, action,
hand_index=None)` prepares immutable target IDs, names, eligibility reasons and
chip amount limits for the current player. No hand identities are included.
Random discard marks that its target is selected by the core. Dialogs refresh
these options before prompting; commands still revalidate targets and amounts
after input, so stale options cannot authorize execution.

Swap a hand card with an occupied table slot using
`execute("swap_table_card", card_index=0, table_index=1)`. Both indices are
zero-based and refer to different collections. The command requires an enabled
table, positioned play and the `swap` occupied-slot rule. It preserves the slot's
position and face orientation and returns `(played_card, returned_card)`.

Set `game.session.checkpoint_callback` to a function accepting the game to save
changed sessions automatically. A save failure is reported without reversing
the action. `session.run(operation)` groups nested operations and presentation
log updates into one Undo step and one checkpoint. Unexpected operation errors
restore the previous game state and are re-raised. The core controller imports
no Tkinter; dialogs and rendering remain in the GUI.

### Selection state

Returning-player dialogs use
`portable_deck.core.playerleaving.build_player_return_options(game)` for an
immutable list of departed player IDs/names and eligibility reasons. Pending
confirmations and disabled return rules are checked again by
`session.execute("return_player", player_index=...)`; stale options cannot
authorize a return. Returning the first player to an empty session resumes their
turn and participates in Undo and checkpoints.

`portable_deck.core.selection.SelectionState` holds transient hand/table indices
and the target table position without importing Tkinter. GUI controls share one
instance; the frames only render that selection. Use `select_hand`,
`select_table`, `select_target` and `clear` to control it. Selection methods
support toggling and keeping a table card selected while choosing its destination.
Call `synchronize(build_selection_snapshot(game))` after game changes, importing
`build_selection_snapshot` from `portable_deck.core.selectionsnapshot`.
Changing players or sessions clears selection,
and changing a card collection clears its selection to avoid targeting a different
card at the old index. The immutable snapshot carries only random opaque change
markers, player index and collection counts. It can be serialized with
`dataclasses.asdict`; synchronization needs no card identities or Game reference.
The core privately compares collections to refresh markers, including direct
model changes and Undo. Markers are transient and are not card hashes or stable
card IDs. The old `synchronize(game)` call remains a local compatibility adapter.
`SelectionSnapshot.contains("hand" or "table", index)` checks collection bounds
without exposing cards. Click handlers and context menus use this before changing
selection; boolean, stale out-of-range and unknown-location indices are rejected.
Selection is local input state and is excluded from saves,
Undo and game rules. A CLI can use it or pass action parameters directly.

### Settings validation and preset compatibility

`portable_deck.core.settingsvalidation.validate_settings(values)` validates a
settings dictionary without importing Tkinter and returns an independent copy
with missing defaults filled in. The settings form and preset loader share this
validation, including types, ranges, names, deck capacity and game configuration.

Loading presets compares their rule fields with the current schema. A warning
lists missing and unknown fields or fields with incorrect types. Missing fields
use application defaults and unknown fields are ignored. Invalid preset values
are replaced with defaults (or valid dependent defaults) and listed in the warning;
unrelated valid settings are retained. Manual form editing and saving remain strict.
Malformed JSON or a missing file still prevents loading. Basic settings, player count and configuration metadata are excluded
from the comparison. `read_preset(..., on_warning=callback)` supplies warning text
to another interface; without a callback it emits a Python warning.

### Shared rules overview

Overview rules reads a snapshot prepared by the core, including preset metadata
and enabled rule sections. The GUI only renders these values. Other clients can
use the structured data (`RulesOverview`, `RuleSection`, `RuleEntry`) or plain text:

```python
from portable_deck.core.rulesoverview import build_rules_overview, format_rules_overview

overview = build_rules_overview(game)
print(format_rules_overview(overview))
```

The snapshot is immutable, imports no Tkinter and does not change the session.
It lists rules and permissions without exposing cards in players' hands.

### Turn entry work

`portable_deck.core.turnstart.build_turn_start_view(game)` returns immutable
current-player work: `active`, `notifications` and ordered `confirmations`.
Clients display and acknowledge score notices first. Each confirmation contains
the session `action` and its structured `notice`; `next_confirmation` selects
score approval before pot approval. Submit the decision through
`session.execute(prompt.action, approved=...)` and rebuild the view after each
decision. Querying does not acknowledge notices or change game state, and an
inactive current player receives no work. The GUI follows this same protocol.

### Shared score notifications

`game.score_notifications()` prepares immutable notifications for the current
player, with title, message, recipient, kind, score and threshold. Querying does
not mark them as read. A client displays them and then calls
`game.session.acknowledge_score_notifications(notices)` (also with an empty sequence when
there is nothing to display). This removes expired events and allows later
threshold crossings to notify again. The GUI acknowledges after the user closes
the notice; CLI clients can use the same protocol without Tkinter.

Acknowledgment checkpoints changed read state without adding a gameplay Undo
step. Inside `session.run`, it shares the enclosing checkpoint and is restored
with that gameplay action on Undo. A transaction that only changes notification
read state also creates no Undo step. Results report `changed` and
`checkpoint_error`; an unchanged acknowledgment does not save again.
`game.acknowledge_score_notifications` remains a low-level compatibility method
without persistence orchestration.

`game.score_confirmation_notification()` prepares a pending score approval
prompt, including requester and delta. Submit the decision through
`game.session.execute("confirm_point", approved=True)` or `approved=False`.
The existing `turn_score_alerts()` method remains a compatibility adapter that
returns message strings and acknowledges them immediately.

`game.pot_confirmation_notification()` similarly returns an immutable pot
approval prompt, or `None` when the current player has nothing to approve.
It includes `kind`, `recipient` (the voter), `requester`, `beneficiary` (the player
receiving the pot), `amount`, `title` and `message`. Querying changes no state.
Submit the decision using `game.session.execute("confirm_pot", approved=True)`
or `approved=False`; the query does not authorize or execute the withdrawal.

### Core-owned game log

Game operations record structured events in `game.history` and public messages
in `game.game_log`, including when called directly without the GUI. The shared
formatter in `portable_deck.core.gamelog` owns message wording. GUI code only
renders the resulting log; CLI clients can print it or use `ActionResult.events`
and `ActionResult.messages` for output from a particular session action.

Hidden draws, face-down plays and private peek results are excluded from public
messages. Undo and failed transactions restore both history and messages. New
saves use `game_log`; older saves with `gui_log` remain readable, and the old
attribute is retained as a compatibility alias. Existing saved text is preserved.

### Combined player session view

`portable_deck.core.playersessionview.build_player_session_view(game, viewer,
hand_index=None)` combines `status`, `hands`, `table`, `personal_piles` and
`discard` into one immutable snapshot. It reuses the individual projections and
supports `json.dumps(dataclasses.asdict(view))`. The optional hand selection is
used for personal-pile play availability. Visible hands is the first GUI consumer.
Build the snapshot while game state is stable; the query does not add locking or
authenticate the viewer. Internal history, logs, private action results and draw
order are excluded. It is a presentation snapshot, not a save or command API.

### Player-specific hands

`portable_deck.core.playerview.build_player_hands_view(game, viewer)` returns an
immutable hand snapshot for a zero-based player index. Hidden card slots contain
`card=None`; individually revealed cards remain visible. Player, team and dealer
permissions determine full-hand access. Both hand interfaces render this shared
projection. It supports `dataclasses.asdict` and does not import Tkinter or change
the game. This is the first part of a player view, not a complete network payload
or authentication boundary; remote callers must not choose arbitrary viewers.

### Player-specific table

`build_player_table_view(game, viewer)` in the same module prepares immutable
table cards, positions, available targets and player lane names. Face-down cards
always have `card=None`, including for the player who played them. Card indices
retain their model meaning, including stacked cards. Disabled tables expose no
cards or targets. Both table layouts render this projection; it does not include
personal piles or public action history yet.

With positioned play and table movement disabled, the table view exposes only
the automatic next-card target instead of surrounding empty slots. Positioned
play, player lanes and table movement retain spatial targets. These display
choices do not replace command availability checks.

In ordinary play, dragging a hand card anywhere onto the table area (including
an occupied card) plays it at the automatic next position. Dropping outside the
table cancels. Positioned play and player lanes still require an explicit empty
slot; dragging an existing table card still uses the movement rules.

### Player-specific personal piles

`build_player_personal_piles_view(game, viewer, hand_index=None)` returns immutable
pile snapshots with owner, indices, ordering rules and cards in model order (top
last). Cards remain public regardless of manipulation access. `accessible` is
viewer-specific; `play` and `take` contain availability and reasons for the
current turn. Play availability uses the optional zero-based hand selection.
Disabled personal piles expose no entries. The GUI renders this view and uses
it to offer destinations; execution still revalidates through the controller.

### Discard browsing

`build_player_discard_view(game, viewer)` returns immutable shared and personal
discard pile snapshots. In `top` mode only the top identity is copied; `any`
mode lists cards top first with their original zero-based card indices.
`source_index` includes empty piles and can be passed to the session's
`draw_from_discard` command. The view does not grant permission to draw, and
execution rechecks the current rules. No draw-deck order is included.
The separate Full Deck preview displays the deck definition, not remaining order.

`portable_deck.core.deckpreview.build_deck_preview(deck)` prepares an immutable
definition snapshot with a card count and symbol groups. Symbol order and
duplicate values are preserved, while values are sorted for display. It never
reads the remaining draw order. The session, settings and library previews all
render this shared data without preparing their own card ordering.

### Shared session status

`portable_deck.core.chipoptions.build_chip_options(game)` prepares immutable
chip input data: player IDs/names and account references, unique accounts,
current player, bet bounds, default purchase amount, pot and shared action
availability. Shared team balances are represented once per account; player
rows reference that account. Chip dialogs consume this snapshot rather than
live Player objects. Submitted amounts and recipients are still revalidated
by session commands against the current state.

Pile dialogs use `portable_deck.core.pileoptions.discard_destinations(game, viewer)`
for shared and the viewer's personal discard destinations, and
`insertion_options(game, "draw")` or `"discard"` for insertion counts and ranges.
These immutable options contain no card identities and do not authorize actions;
the session controller revalidates submitted commands.

Table zoom and scroll offsets are client state, separate from `Game`. The desktop
app stores them under `client_state.table_view` in named saves and checkpoints,
and reads the legacy `table_view_state` field from older saves. Other clients can
save optional metadata using `app.sessionstorage.save_session(game, path, client_state=...)`;
`app.sessionstorage.load_session(Game, path)` restores game data only. View changes do not affect Undo.

`portable_deck.core.sessionstatus.build_session_status(game)` prepares an immutable
snapshot of player names, card counts, active/current state, roles, team membership,
scores, chip accounts, pot and pile counts. Shared chip accounts have stable IDs,
member indices and one balance per account; player rows reference those IDs.
`score_owner` distinguishes shared scores from personal scores and `team_score`
is the separate team counter. Disabled resources use `None`, distinct from zero.

The snapshot does not contain card identities or change the game. Tkinter only
renders the snapshot and retains display choices such as showing "many". A CLI
or another GUI can use the same data, for example `dataclasses.asdict(status)`.


Enable **Game Settings → Draw piles → Deal starting hands from selected draw
piles** to choose one accessible source per player. Piles are then filled first;
initial counts include cards subsequently dealt into hands. Shared sources must
cover combined demand. Other players' owned piles are unavailable. All counts
are checked before shuffle, without duplicating cards. Default mode stays
hands-first from main. Presets/saves/restart retain this configuration.
CLI repeats `--initial-hand-source p1 --initial-hand-source p2` once per player.


Independent card sets (core configuration)
-----------------------------------------
Additional draw piles can use a complete, independently shuffled card set instead
of taking cards from main. Keep `enable_draw_pile_setup` enabled and add an entry:

```json
{"id": "private", "name": "Private deck", "owner": 0, "count": 4,
 "mode": "independent", "definition": {"types": ["Example"], "cards": [[1, 2, 3, 4]]}}
```

`count` must equal the embedded definition's full size. The definition can match
main or describe a different set; each entry creates a separate copy. Existing
entries without `mode`/`definition` still split main. Mixed setups are supported.
Starting-hand sources and ownership rules apply to both kinds. Capacity checks
charge only split piles and main-sourced hands against main.

Saves and presets embed each independent definition; loading preserves live order,
and restart rebuilds and shuffles the full sets without reading their source files.
Undo restores the existing piles rather than creating new sets. In **Game Settings → Draw piles**, add a pile and set **Card source** to
**Independent card set**. Use **Choose card set…** to select its JSON definition
(the same file as main is allowed). The panel displays its full size and card
types. **Preview card set…** shows the embedded composition, with duplicate
cards grouped and their copy counts displayed. It works without the original
file and shows the complete set rather than the current draw order.
Choose **Split from main** to return to the existing count-based setup.
Changing other settings preserves the embedded copy; changing the original file
does not change it. Choose the file again to import updated contents.

CLI supports repeated `--independent-draw-pile ID NAME OWNER FILE` alongside
`--draw-pile ID NAME OWNER COUNT`. OWNER is `shared` or a player number starting
at 1. FILE is relative to the working directory; quote paths containing spaces.
For example, both players can start from a separate complete set:

```sh
python -m portable_deck.cli --players 2 --hand 3 --independent-draw-pile reserve "Reserve deck" shared decks/demodeck.json --initial-hand-source reserve --initial-hand-source reserve
```


**Check deck** uses the current, unsaved **Draw piles** controls as well as player
and starting-hand counts. It checks combined demand on shared sources, ownership,
and independent-set capacity before any shuffle or dealing. The result reports
how many cards are needed from main, including split piles. Independent sets
supply their own cards. Checking does not save settings or start a game.


Initial personal piles
----------------------
In **Game Settings → Personal piles**, enable personal piles and **Fill personal
piles at game start**. Each pile then has **Starting cards** and **From** controls.
Choose main, a shared draw pile, or a draw pile owned by that player. Zero leaves
the pile empty. This setup is inactive while personal piles or the table are disabled.

Starting hands are dealt first (using the configured hand sources); extra draw
piles are created as usual. Personal piles are then filled in player/pile order.
Their existing time/size ordering rules apply. Combined demand from hands and
personal piles is checked before shuffling or dealing, including shared sources.
**Check deck** reads these unsaved controls too. Saves preserve the live contents;
restart reapplies the setup. Old saves default to no initial personal-pile setup.

CLI accepts repeated `--initial-personal-pile PLAYER PILE COUNT SOURCE`, with
player/pile numbers starting at 1. It enables personal piles and creates enough
piles per player for the chosen indexes. For example:

```sh
python -m portable_deck.cli --players 2 --hand 3 --initial-personal-pile 1 1 4 main --initial-personal-pile 2 1 4 main
```


Initial shared table cards
--------------------------
In **Game Settings → Table → Table settings → Initial table cards**, enable
**Place cards at game start**, set a count and choose a shared draw source.
Main and additional shared piles are supported; player-owned draw piles cannot
supply initial shared table cards. Zero places no cards. Disabling the table
also disables this initial placement without erasing the configuration.

Cards are placed after starting hands and personal piles, using the same automatic
positions as normal plays by default. Placement follows the existing table limits
and the player-row layout when enabled. Default cards are face up and marked as **Setup**.
Combined source demand and available positions are checked before any shuffle or
deal. **Check deck** includes both checks. Presets, saves, Undo and restart retain
this setup; loading a save preserves the live table rather than dealing again.

CLI uses `--initial-table-cards COUNT SOURCE`, for example:

```sh
python -m portable_deck.cli --players 2 --hand 3 --initial-table-cards 1 main
```

Enable **Custom positions and facing** to give each starting table card a fixed
row, column and facing. Enter one line per card, in draw order, for example:

```text
1 1 down
1 2 up
2 1 down
```

Rows and columns start at 1 in both the form and CLI. The example places three
cards in different slots, with only the second face up. The number of lines must
match the starting table count. Positions must be distinct and within enabled
table limits; player-row layouts also require an existing player's row. Explicit
slots may have gaps and do not need to be adjacent. Switching custom layout off
restores automatic face-up placement while retaining its saved configuration.

This controls the initial layout independently of permissions to play face down
or flip cards during play. Enable the existing flipping rules when players need
to reveal cards. Face-down identities stay hidden in table views and in public
move/swap events. Presets, save/load, restart and New deal retain the layout.
Loading preserves the current table and does not reapply the initial arrangement.

CLI: repeat `--initial-table-slot ROW COLUMN up|down` in draw order. For example:

```sh
python -m portable_deck.cli --players 2 --hand 0 --initial-table-slot 1 1 down --initial-table-slot 1 2 up --initial-table-slot 2 1 down
```

Without `--initial-table-cards`, the count is inferred from the slots and the
source is `main`. With `--initial-table-cards COUNT SOURCE`, slots use that
shared source unless per-card sources are enabled, and the explicit count must match. The option is off by default;
existing presets and saves continue using automatic face-up placement.

Enable **Custom source per card** in the same Initial table cards section to use
more than one shared draw source. Enter one source ID per line, in card order,
for example:

```text
main
reserve
main
```

This option is independent of **Custom positions and facing**. With both enabled,
source line 1 supplies layout slot 1, and so on. With automatic positions, the
cards keep that same dealing order. The number of sources must match the initial
table count; a source can appear more than once. Available shared IDs are shown
below the editor. Main, split shared piles and independent shared sets can be
mixed; player-owned sources cannot supply the shared table.

The single **From shared pile** setting is retained while custom sources are on
and becomes active again when they are switched off. Per-card sources default
to off and survive presets, save/load, restart and New deal. Loading a save keeps
the live table. Check deck validates the combined demand from starting hands,
personal piles, all table slots and initial discards before any shuffle/dealing.
A missing source, private source or short pile rejects the whole preparation.

CLI: repeat `--initial-table-source DRAW_ID` once per starting table card:

```sh
python -m portable_deck.cli --players 2 --hand 0 --draw-pile reserve Reserve shared 4 --initial-table-source main --initial-table-source reserve --initial-table-source main
```

Without an explicit count or layout, the source-list length determines the table
count. If a count or layout is supplied, all enabled lists must match it. These
source overrides take precedence over `SOURCE` in `--initial-table-cards`.



Initial shared discard cards
----------------------------
In **Game Settings → Discard pile → Initial discard cards**, enable **Fill shared
discard piles at game start**. Set a starting count and shared draw source for
each discard pile. Zero leaves it empty. Main and additional shared draw piles
are supported; player-owned sources are rejected. The feature is inactive while
discard piles are disabled, independently of the table switch.

This is the last preparation step, after hands, personal piles and table cards.
Discard piles are filled in pile-number order; the last dealt card is on top.
All initial destinations share one capacity check before any shuffle or dealing.
**Check deck** reads these unsaved controls. Presets, saves and restart keep the
configuration. Loading preserves the live discards, and Undo restores their
previous contents. Old saves default to no initial discard setup.

CLI accepts repeated `--initial-discard-pile PILE COUNT SOURCE`, with pile numbers
starting at 1. Use `--shared-discards` to create more destination piles:

```sh
python -m portable_deck.cli --players 2 --hand 3 --initial-discard-pile 1 1 main
```


Individual starting hand sizes
-----------------------------
In **Game Settings → Starting hands**, enable **Individual starting hand sizes**
and choose a nonnegative count for every player. Zero starts that player with an
empty hand. With this option off, the common **Starting hand** count still applies
to everyone. The individual sizes are independent of **Draw piles → Starting
hand sources** and work with main, shared and player-owned draw piles.

Cards are dealt one at a time around the players, skipping anyone who has already
received their configured count. All other initial destinations are filled as
before. Combined demand is validated before shuffling or dealing; **Check deck**
uses the individual counts too. Presets, saves, Undo and restart retain them,
and the rules overview lists each player's initial size. Old saves keep uniform
starting hands unless individual sizes are explicitly enabled.

CLI repeats `--initial-hand-count COUNT` once per player, in player order:

```sh
python -m portable_deck.cli --players 2 --initial-hand-count 5 --initial-hand-count 6
```


Starting player
---------------
In **Game Settings → Turn order → Starting player**, choose **First player
(default)**, **Choose player**, or **Random player**. A chosen player is a seat,
so changing a display name does not change the selection. Seats and initial
round-robin dealing stay in their original order; this setting selects whose
turn starts after preparation. Initial table placement also stays unchanged.

The round boundary follows the selected starter, so automatic round-end cleanup
runs after the normal forward turn order returns to that seat. Existing reverse,
skip, departed-player and manual-handoff rules still apply around this boundary.
Presets keep the selection rule. Saves retain the current turn and the resolved
round boundary, and loading/Undo never rerolls. By default, restart reapplies a chosen seat
or chooses randomly again; the optional starter rotation takes priority. Older saves retain the first-seat round boundary.

CLI accepts `--starting-player first`, `--starting-player random`, or a player
number starting at 1:

```sh
python -m portable_deck.cli --players 4 --starting-player 3
```


Rotate starting player on restart
---------------------------------
Enable **Game Settings → Turn order → Starting player → Rotate starter to next
seat on restart** to move the starter one seat forward for each restarted game,
wrapping back to the first seat. Rotation uses the previous game's initial
starter, not whoever is currently taking a turn, and is independent of turn
direction. Restart restores all players as usual, including departed players.

The original first/chosen/random selection still applies to a new game. With
rotation enabled, a restart uses the next seat instead of choosing randomly
again. The selection rule itself is retained, so a new game from the same preset
starts according to that rule. Round boundaries follow each new starter; dealing,
initial layout and score/chip retention keep their existing behavior. Saves retain
the rotation switch and the resolved previous starter; loading and Undo do not
advance the rotation. Older saves default to rotation disabled.

CLI adds `--rotate-starting-player-on-restart` for new games:

```sh
python -m portable_deck.cli --players 3 --starting-player random --rotate-starting-player-on-restart
```


Extra initial cards for the starter
----------------------------------
Set **Game Settings → Turn order → Starting player → Extra starting cards** to a
nonnegative count. Zero (the default) disables the bonus. The resolved starting
player receives this many cards in addition to their common or individual base
hand size, from their own configured initial hand source. This also works when
the base hand size is zero. Cards are dealt in the normal round-robin order using
the resulting hand sizes; seats and initial table placement stay unchanged.

The bonus follows chosen/random starters and starter rotation on restart.
Shared draw-source demand includes only one starter bonus, together with all
other initial destinations. For a random start, validation and **Check deck**
check every possible starter without rolling or shuffling; every candidate must
have sufficient capacity in their source. A restart with rotation validates the
specific next starter. If that source is too small, restart fails without changing
the original game. Saves and Undo preserve live hands; restart deals the bonus
fresh rather than increasing configured base counts. Old saves default to zero.

CLI uses `--starting-player-extra-cards COUNT`, for example:

```sh
python -m portable_deck.cli --players 3 --hand 5 --starting-player random --starting-player-extra-cards 1 --rotate-starting-player-on-restart
```


Keep the top discard card during recycling
------------------------------------------
In **Game Settings → Draw piles**, enable linked recycling and assign a discard
source to the desired draw pile. Enable **Keep top discard card when recycling**
for that link. The last (top) discard remains in place; only the cards below it
are moved and shuffled. This works for shared discards and for an owned draw
pile's personal discard. Other discard piles are untouched.

Manual recycling and **Automatically refill when drawing** use the same rule.
A discard containing zero or one card contributes no recyclable cards, so the
action stays unavailable and automatic draws cannot consume the retained card.
Batch draws include only actually movable cards in their capacity check. Saves,
presets, Undo and restart preserve the link option; older links default to moving
the entire discard. With linked recycling disabled, the legacy main-pile behavior
is unchanged. The retained card can still be drawn explicitly using the separate
Draw from discard action when that action is enabled.

CLI repeats `--keep-top-discard DRAW_ID` alongside an existing
`--recycle-from DRAW_ID TYPE PILE` association, optionally with `--auto-refill`:

```sh
python -m portable_deck.cli --players 2 --hand 3 --recycle-from main shared 1 --keep-top-discard main --auto-refill main
```


Custom score changes
--------------------
Enable **Game Settings → Scoring → Allow custom score changes** together with
score counters to add **Change score…** to the game's score controls (or the
**Score** menu in contextual layout). Enter a signed nonzero integer, for example
`+120` or `-30`. Negative changes also require **Enable Reduce score**. Existing
**Request Point** (+1) and **Reduce score** (-1) remain available as before.

The change applies to the current player's normal score account, including the
existing shared-team and team-counter behavior. With approval enabled, the exact
amount is shown to the other active players, and is applied only after all of
them approve. Rejection leaves scores unchanged. Logs record the actual amount;
Undo, thresholds, presets, saves and restart use the same scoring flow. A saved
pending request resumes with its original amount. Old saves default to custom
score changes disabled. No amount is applied when the input dialog is cancelled.

CLI enables `score DELTA` with `--custom-score-changes`; add
`--allow-score-reduction` for negative values and `--confirmations` if approval
is required:

```sh
python -m portable_deck.cli --players 3 --custom-score-changes --allow-score-reduction
```

Then use `score +120` or `score -30`. The existing `point` command still adds one.


Rearrange cards in hand
----------------------
Enable **Game Settings → Hand → Allow rearranging cards in hand**. Select a card
and use **Move card in hand…**, either from the hand action controls or its
right-click menu. Enter its final position (starting at 1). Other cards keep their
relative order. This moves the card within the current player's hand without
playing, discarding, drawing or transferring it. Revealed status follows the
specific moved card, including when several cards have the same label.

The moved card stays selected in the GUI. Cancellation does nothing, and a changed
hand/turn requires selecting the card again. Existing hand-to-table drag behavior
is unchanged. Same-position moves are rejected without creating an Undo entry.
Public logs contain no card identities. Presets, saves and restart keep the
permission; saved hands keep their actual order and Undo restores the previous
order and revealed states. Restart deals fresh hands as usual. Old saves default
to rearranging disabled.

CLI enables `move-hand CARD POSITION` with `--reorder-hand`. Both numbers start
at 1; POSITION is the final slot after moving the card:

```sh
python -m portable_deck.cli --players 2 --hand 5 --reorder-hand
```

For example, `move-hand 1 3` changes `[A, B, C, D]` to `[B, C, A, D]`.


Private peek at top draw cards
-----------------------------
Enable **Game Settings → Special actions → Allow private peek at top draw cards**
with special actions enabled. Select an accessible **Draw source**, then choose
**Peek at draw cards…** (also in the contextual **Special actions** menu). Enter
how many cards to view. A modal private preview shows the actual remaining cards,
top first, without drawing, reordering, shuffling or recycling. Main, shared and
the current player's owned piles are supported; other players' piles are denied.
Requests exceeding the remaining count are rejected rather than partially shown.

The preview is available only to the active player, outside pending confirmations
and shared offers. GUI previews close on further actions/full refresh or turn
handoff. Cancelling the count dialog reveals nothing. The core returns an immutable
private result: no card identities are added to public player snapshots, logs,
saves or Undo entries. Saves still contain the normal authoritative draw order;
they do not store a separate peek result. Existing Undo steps and checkpoints are
unchanged by peeking. Presets, saves and restart retain the permission; old saves
default to peeking disabled.

CLI enables `peek COUNT` with `--peek-draw-pile`. Use `source ID` to choose a named
pile. Plain output labels the private preview; JSON output emits the cards only
in a dedicated `private_draw_peek` response for the current client, separate from
the ordinary result record. This local terminal output remains visible in terminal
history, like the active player's hand. A pending hotseat handoff blocks peeking.

```sh
python -m portable_deck.cli --players 2 --hand 3 --peek-draw-pile
```

Then use `peek 2` to view the two top cards without moving them.


Reorder privately peeked top cards
---------------------------------
Enable **Special actions → Allow reordering privately peeked draw cards** together
with private peeking and special actions. In **Peek at draw cards…**, select a
card and use **Move up / Move down**. The list is a local draft: the pile changes
only after **Apply top-card order**. Closing the preview or pressing Escape
discards the draft. Only the viewed prefix changes; the remaining cards stay in
place. An unchanged order is rejected without an Undo step.

The core accepts only a complete permutation of the positions from a fresh
private preview. Its opaque, one-use preview token is bound to the player, source
and entire original draw order. A newer preview replaces the older one; gameplay
actions, turn changes and Undo invalidate it. Direct source-order changes are
also detected. Stale or invalid proposals leave all piles unchanged. Preview
tokens are transient and never saved or restored by Undo; after load/restart or
Undo, open a new preview before editing. Permissions still limit access to shared
or the current player's owned draw piles. Public history records only the count
and source metadata, never card names, the private permutation or the token.

A confirmed order creates one Undo step and checkpoint. Saves preserve the new
actual order, while presets/restart preserve the permission. Old saves default
to reordering disabled; ordinary peeking remains read-only.

CLI enables both peeking and editing with `--reorder-draw-peek`. After `peek 3`,
use `reorder-peek 3 1 2` to put the original third card on top, followed by the
original first and second. Every preview position must appear exactly once.
The command uses the most recent preview of the currently selected source:

```sh
python -m portable_deck.cli --players 2 --hand 3 --reorder-draw-peek
```


Move privately peeked cards to the bottom
----------------------------------------
Enable **Special actions → Allow moving privately peeked cards to bottom** with
private peeking enabled. The private preview adds **Move previewed cards to bottom**.
Confirmation moves the entire previewed group below the remaining draw cards,
preserving the group's top-to-bottom order. For example, peeking at `[A, B]` in
`[A, B, C, D]` and moving them to the bottom produces `[C, D, A, B]`.

This permission is independent of **Allow reordering privately peeked draw cards**.
Without reordering, the group stays in its original order. With both permissions,
use Move up/Move down first to choose the group's order. Other remaining cards
keep their relative order. Moving the whole pile in its unchanged order is a
no-op and creates no Undo entry. Single peeked cards can be moved when at least
one other card remains. No cards are drawn, copied or shuffled.

The same fresh-preview, source ownership and stale-state checks apply. The move
is one transaction, checkpoint and Undo step; public logs contain no private card
names or permutation. Cancelling the preview does not change the pile. Saves keep
the actual new order, while presets/restart retain the permission. Old saves
have this option disabled.

CLI enables peeking and the move with `--bottom-draw-peek`. After `peek 2`, use
`bottom-peek` to preserve the original order. An explicit order such as
`bottom-peek 2 1` additionally requires `--reorder-draw-peek` and must include
every preview position exactly once:

```sh
python -m portable_deck.cli --players 2 --hand 3 --bottom-draw-peek
```


Partial pot withdrawals
-----------------------
Enable **Game Settings → Chip accounts → Allow partial pot withdrawals** with
chip accounts enabled. **Pay from pot…** lets the current player choose a recipient
and a positive whole-number amount up to the current pot. Only that amount moves
to the recipient's existing chip account; the remainder stays in the pot. Shared
team accounts behave as with the existing **Take Pot** action. A payout need not
meet the minimum bet, and the explicit amount may also equal the whole pot.
**Take Pot** still requests the entire pot and works independently of this option.

If pot approval is enabled, the request freezes the selected amount and recipient.
Each other active player sees the exact amount, and no chips move until all approve.
Rejection leaves the pot and balances unchanged. Bets and further withdrawals stay
blocked during approval as before. Final approval rechecks available chips rather
than allowing a negative pot. The requested amount is never replaced by the full
pot at completion. Old pending full-pot requests keep their original behavior.

One payout or approval is one transaction and Undo step. Saves resume pending
partial requests with their original amount; presets/restart retain the permission
and existing chip-retention settings. Old saves default to partial withdrawals
disabled. Cancelling the dialog does nothing, and a changed turn requires reopening it.

CLI enables chip accounts and `pay-pot PLAYER AMOUNT` with
`--partial-pot-withdrawal`. Player numbers start at 1. Add `--confirmations` to
require approval; the existing `pot PLAYER` command still takes the full pot:

```sh
python -m portable_deck.cli --players 3 --partial-pot-withdrawal
```

For example, after `bet 50`, `pay-pot 2 20` pays player 2 and leaves 30 in the pot.


### Custom pot splits

Enable **Chip accounts → Allow splitting the pot with custom amounts** to show
**Split pot…**. Enter a separate whole-number amount for each recipient; blank
or zero rows receive nothing. At least two different players must receive chips.
Amounts may differ, and any unpaid remainder stays in the pot. The sum cannot
exceed the pot. Shared team accounts receive the sum of their members' payouts.

When pot approval is enabled, every other active player approves the entire
fixed distribution. No chips move until everyone approves; rejection cancels
the request. The distribution survives save/load, and payment is one Undo action.
The feature is off by default and independent of partial single-player payouts.

CLI: `--split-pot` enables chip accounts and the feature. For example,
`split-pot 1 60 3 25` pays 60 chips to player 1 and 25 to player 3.


### Private draw-pile search

Enable **Special actions → Allow private draw-pile search and chosen card draw**
to show **Search draw pile…**. This option is off by default and independent of
private top-card peeks. Search the selected accessible draw source, filter by
card name, and take one selected card into the current player's hand. Duplicate
names remain separate choices. Other cards keep their order; search does not
shuffle, recycle, or refill the source. An empty source cannot be searched.

Opening, filtering, and cancelling a search do not change game state. Taking a
card is one Undo/checkpoint action. Search results are private: public events and
logs announce only that a chosen card was taken. A change to the turn or game
invalidates the preview; open a fresh search to choose again. The option survives
save/load and restart; private search previews are transient and are not saved.

CLI: `--search-draw-pile` enables this special action. Use `source ID` to select an
accessible source, `search-deck` to list remaining cards, or `search-deck "card name"`
to filter names (case-insensitive substring). `take-search 2` takes the second
result. Results are emitted as `private_draw_search` in JSON mode; generic result
messages never include card names. After taking a card, search again before
choosing another. `undo` returns the selected card to its original position.


### Confirmed two-way card exchanges

Enable **Player interactions → Offer cards in a confirmed two-way exchange**.
The option is off by default. In **Player interactions**, choose the exchange
and a recipient, then select one or more cards from your own hand to offer.

The recipient reviews the offer privately on their turn and selects one or more
of their own cards in return. On the requester's next turn, they review both
sides and accept or reject. The sides may contain different numbers of cards.
No cards move before final acceptance; both transfers then happen as one action
and one Undo/checkpoint. Received cards are hidden, and untouched hand cards
retain their relative order and reveal state. Either participant may cancel on
their turn. Only one exchange may be pending at a time.

The normal turn order continues during negotiation. Changing a hand that has
already committed cards (including drawing or reordering), or a participant
leaving, automatically cancels the offer in the same action. Undo restores it.
The recipient may change their hand before making a return offer. Other players'
actions do not cancel the exchange. A pending pot or score approval must finish
before proposing or accepting offers; cancellation remains available.

Use **Review card exchange…** to reopen the negotiation. Only the participants
see the offered cards, each on their own turn; public logs show names and counts.
Hotseat handoff closes the private dialog. Pending offers survive save/load;
restarting a game clears them while retaining the configured option.

CLI: enable `--card-exchange`. For example, `exchange-offer 2 1 3` offers hand
cards 1 and 3 to player 2. On their turn, `exchange` displays the private offer
and their own numbered hand; `exchange-return 2` proposes their second card in
return. The requester uses `exchange` to review both offers on their turn, then
`exchange-accept` to settle. Either participant can use `exchange-cancel` to
reject or cancel. JSON mode emits private contents only in `private_card_exchange`.


### New deal within the current match

Enable **Special actions → Allow new deal keeping scores, chips and history**
(default off). **New deal…** confirms before collecting the current cards and
reapplying the original starting setup. Scores, team scores, chip balances, the
pot, turn direction, departed-player status, and history remain in the same
session. This is separate from restarting the game; the chip-reset-on-restart
option does not reset chips here.

The embedded main and independent card sets are shuffled and restored, including
configured starting hands/sources, personal piles, table cards and discard piles.
The original per-player hand sizes and starter bonus apply. Departed players get
no new hand. Configured table and personal-pile setup still applies. Additional
runtime draw-pile metadata is retained as empty piles, as on restart; configured
piles refill from their original setup. External deck files are not reread.

The starting-player rules apply again. Starter rotation takes precedence and
skips departed seats; otherwise a chosen departed seat falls through to the next
active seat, or random selection uses only active players. Pending score/pot
approvals, shared offers and card exchanges must finish or be cancelled first.
The entire new deal creates one Undo step and one checkpoint. Undo restores the
previous cards, turn and round boundary, while history records each completed
deal. Private card previews and old card selections are invalidated.

With hotseat handoff confirmation enabled, the new hand stays behind the privacy
curtain until the named starter is ready. This reveal step does not advance the
turn again. The deal is already committed, so the reveal cannot be cancelled;
after revealing, Undo can restore the previous deal.

CLI: `--new-deal` enables the option; `new-deal` applies the configured deal.
With `--confirm-next-turn`, use `ready` to reveal the starter's hand. `undo`
restores the previous deal. Both clients use the same core action.


Optional per-turn draw limit
----------------------------
Enable **Game Settings → Turn order → Limit cards drawn per turn** and set
**Maximum draws** (zero blocks drawing). This rule is disabled by default.
The shared budget counts ordinary draws, multi-card draws, cards taken through
private draw-pile search, and draws from discard piles, across all sources.
An oversized multi-card request is rejected before any cards are drawn.
Starting hands, manual dealing to players, shared offers, and transfers from
hands, the table or personal piles do not consume this budget.

The GUI shows the used and remaining draws and disables drawing when exhausted.
A new turn or new deal resets the budget; Undo and saved sessions preserve it.
The setting is also stored in presets. In CLI, use **--turn-draw-limit COUNT**;
omitting this option leaves the rule disabled. The same core checks apply to
both interfaces, including zero and changes of draw source.


Individual turn draw limits
---------------------------
Enable **Game Settings → Turn order → Individual draw limits** beneath
**Limit cards drawn per turn** to override the maximum for each player.
A blank entry inherits **Maximum draws**; zero blocks that player's drawing.
The main draw-limit switch must be enabled for overrides to apply.
All draw sources share the current player's effective maximum. The status shows
that maximum and the remaining budget. Saved sessions, presets, restart and new
deals retain the individual settings; Undo restores the previous turn's usage.

CLI: **--turn-draw-limit 2 --player-draw-limit 1 0 --player-draw-limit 3 4**
sets a common maximum of two, zero for player 1 and four for player 3.
Repeat **--player-draw-limit PLAYER COUNT** for different players (numbered from
one). This option enables the draw limit; without **--turn-draw-limit**, players
without overrides inherit the default maximum of one.


Minimum draws before ending a turn
---------------------------------
Enable **Game Settings → Turn order → Require draws before ending turn** and
set **Minimum draws**. The rule is disabled by default; zero adds no requirement.
The minimum works independently of the optional maximum. If both are enabled,
the minimum cannot exceed any player's effective maximum, including overrides.

Ordinary draws, multi-card draws, cards taken through private draw-pile search,
and draws from discard piles all count. Starting hands, dealing to players,
shared offers and card transfers do not count. The GUI displays the outstanding
requirement and disables Next turn, manual handoff and Skip until it is met.
The core also checks these actions for CLI and when confirming hotseat handoff.
By default the requirement remains in force when draw sources are empty. Enable
the optional empty-supply waiver below to allow ending the turn in that case.
The check never draws or recycles cards automatically. Leaving the game remains governed
by the existing leaving settings.

Undo and saved sessions retain the draw count. A new turn, restart or new deal
starts a fresh count. Presets retain the minimum setting. CLI:
**--turn-draw-minimum 2**; optionally combine with **--turn-draw-limit 3**.


Optional draw-minimum waiver for exhausted sources
--------------------------------------------------
Under **Game Settings → Turn order → Require draws before ending turn**, enable
**Waive minimum when no draw supply remains**. This option is disabled by default
and applies only while a positive draw minimum remains unmet.

The player may end the turn, choose the next player or skip when no reachable
source can provide another draw. Every shared and current-player draw pile is
checked, regardless of the selected source. Other players' private draw piles do
not count. Discard cards count when drawing from discard is allowed, or when
permitted manual or automatic recycling can return cards to an accessible draw
pile. Recycling links and retained top cards are respected. Transfers from hands,
the table and personal piles are not draw sources.

The status shows when the minimum is waived; its outstanding count is preserved.
If a source becomes available again, the minimum applies again. All checks are
read-only, and hotseat confirmation checks again before ending the turn. Other
restrictions, including the end-turn hand limit and pending confirmations, still
apply. Undo, saved sessions and presets preserve the relevant state and setting.

CLI: **--turn-draw-minimum 2 --waive-draw-minimum-when-empty**.


Individual turn draw minimums
-----------------------------
Enable **Game Settings → Turn order → Individual draw minimums** alongside
**Require draws before ending turn**. A blank entry inherits **Minimum draws**;
zero removes the draw requirement for that player. The main minimum switch must
be enabled for individual values to apply.

Each player's effective minimum is checked against that same player's effective
maximum when maximum limits are enabled. The current player's minimum appears
in the status and applies to Next turn, manual handoff and Skip. All existing
counted draw sources and the optional empty-supply waiver apply unchanged.
Undo and saved sessions retain turn usage; presets, restart and new deals retain
the individual settings. Player names and rows follow the settings player list.

CLI: **--turn-draw-minimum 2 --player-draw-minimum 1 0 --player-draw-minimum 3 3**
sets a common minimum of two, zero for player 1 and three for player 3.
Repeat **--player-draw-minimum PLAYER COUNT** for different players, numbered
from one. This enables the minimum rule; without **--turn-draw-minimum**, players
without overrides inherit the default minimum of one.


Draw to a chosen hand size
--------------------------
Enable **Game Settings → Special actions → Allow drawing to a chosen hand size**
with **Enable special actions**. The option is disabled by default and is
independent of **Allow drawing multiple cards at once**.

Use **Draw to hand size…** (also in the contextual **Special actions** menu),
choose the desired total number of cards in your hand, and draw the difference
from the selected draw source. For example, a hand of two with a target of five
draws three cards. This action never discards excess cards. A target already met
is reported without changing state.

The full difference must fit the current player's remaining draw budget and
the selected source's capacity, including configured automatic recycling.
Otherwise the whole request is refused before drawing. Manual recycling and
other draw sources are not used automatically. Each drawn card counts toward
turn draw minimums and maximums. The end-turn hand limit still applies when
ending the turn; it does not prevent temporarily holding more cards.

The GUI bounds its target prompt by current supply and budget, and asks the user
to reopen it if the player or hand changes during the dialog. Successful draws
form one Undo step and one checkpoint. Public history contains draw events
without private card names. Presets, saves, restart and new deals retain the
setting. CLI: enable **--draw-to-hand-size**, then use **draw-to SIZE**; choose
a named source first with **source ID** when needed.


Optional per-turn play limit
----------------------------
Enable **Game Settings → Turn order → Limit cards played per turn** and set
**Maximum plays**. The rule is disabled by default; zero blocks playing cards.
CLI: **--turn-play-limit COUNT**.

The shared budget counts cards played from the current hand onto the table,
including positioned and face-down play, swaps with table cards, and cards
played into accessible personal piles. When the table, discard and interactions
are all disabled, playing back into a draw pile also consumes one play.
A multi-card play consumes one play per card and is refused in full before
placing the first card if it would exceed the remaining budget.

Discarding, giving/exchanging cards with players, drawing, taking cards,
rearranging existing table cards and special placement into a draw/discard pile
are separate actions and do not consume this budget. Taking a card back does
not refund a play. Normal selection, placement and access rules still apply.

The status shows plays used and remaining; play controls and drag-and-drop
respect the same core checks in GUI and CLI. A new turn (including manual
handoff or skip), restart or new deal resets the count; reversing direction
does not. Failed actions and rejected turn endings preserve it. Undo and saved
sessions restore it, while presets retain the limit setting. Older saves default
to the rule disabled and zero recorded plays in the current turn.


Individual turn play limits
---------------------------
Enable **Game Settings → Turn order → Individual play limits** alongside
**Limit cards played per turn**. Blank entries inherit **Maximum plays**; zero
blocks that player's plays. The main play-limit switch must be enabled for
individual values to apply.

Each player's effective maximum uses the same shared counter and counted play
actions as the common limit, including multi-card plays and drag-and-drop.
The status follows the current player and JSON status includes each player's
resolved limit. Undo and saved sessions retain turn usage; presets, restart and
new deals retain the individual settings. Player rows and names follow the
settings player list.

CLI: **--turn-play-limit 2 --player-play-limit 1 0 --player-play-limit 3 3**
sets a common maximum of two, zero for player 1 and three for player 3.
Repeat **--player-play-limit PLAYER COUNT** for different players, numbered
from one. This enables play limits; without **--turn-play-limit**, players
without overrides inherit the default maximum of one.


Optional draw minimum before playing
------------------------------------
Under **Game Settings → Turn order → Require draws before ending turn**, enable
**Meet draw minimum before playing cards**. This option is disabled by default
and has no effect when the main minimum rule is off or the player's effective
minimum is zero. It does not enable the optional maximum-play rule.

Every counted play action must wait until the current player's draw minimum is
met: normal, positioned, face-down and multi-card table play, swaps with table
cards, personal-pile play, and fallback play back into the draw pile. The full
batch is refused before its first card. Buttons and drag-and-drop use the same
core restriction, while the status displays **draw before playing** when blocked.

The existing draw counter and individual minimums apply. If the empty-supply
waiver is enabled and no reachable draw supply remains, playing is allowed.
If supply returns while the minimum is still unmet, the restriction applies
again. Draws, discards, card transfers, table rearrangement and special placement
are separate actions. Meeting the minimum does not disable further drawing.
The optional play maximum and other action restrictions continue to apply.

A new turn resets draw usage; Undo and saved sessions restore it. The setting is
retained in presets, restart and new deals. Older saves default to disabled.
CLI: **--turn-draw-minimum 2 --draw-minimum-before-play**. The second option alone
does not enable the main minimum rule.


Optional no drawing after playing
---------------------------------
Enable **Game Settings → Turn order → No drawing after playing a card**.
The setting is disabled by default and independent of maximum draw/play limits.
CLI: **--no-draw-after-play**.

The first successful counted play from the current hand closes drawing for the
rest of that turn. All previously documented play paths count, including table
swaps, personal-pile plays and fallback play back into the draw pile. Discarding,
transfers, special placement and rearrangement of existing table cards do not
close drawing. Failed plays do not close it either.

Once closed, ordinary draws, multi-card draws, drawing to a target hand size,
search-result taking and draws from discard are refused before changing cards
or recycling automatically. Switching sources does not reopen drawing. Private
search and peek remain available, with taking disabled. Dealing to all active
players and shared offers remain separate distribution actions.

If a positive draw minimum applies, it must be met (or waived under the enabled
empty-supply rule) before the first play. This prevents closing drawing while
still owing mandatory draws. After a waived first play closes drawing, that
minimum remains waived for the turn even if cards return to a source: they are
no longer legally drawable. Other turn-ending requirements still apply.

The status shows **drawing closed after playing**. A new turn, including manual
handoff or skip, reopens drawing; reversing direction does not. Undo restores
the phase using the existing play count. New deals and restart reset the count;
saves and presets preserve the setting. Older saves default to disabled.


Deal active hands up to a chosen size
-------------------------------------
Enable **Game Settings → Special actions → Allow dealing active hands up to a
chosen size** with **Enable special actions**. The option is disabled by default
and independent of fixed-count dealing and individual draw-to-hand-size actions.

Use **Deal to hand size…**, also available in the contextual **Special actions**
menu, to choose a target hand size for all active players. Each receives only
what is missing. Players already at or above the target retain their cards;
departed players receive none. Cards are dealt one at a time in the current turn
direction, beginning with the current player and skipping hands already filled.
For hands of one, three and zero, a target of three deals two, zero and three.

The full distribution must fit the current contents of the selected accessible
draw pile; otherwise it is refused before moving the first card. Like fixed-count
dealing, it does not automatically recycle or switch sources. The GUI offers
only feasible target sizes and rejects a dialog whose player list, hand counts,
turn owner or direction changed before confirmation. Targets already met are
reported without changing state.

This is a distribution action: it neither consumes nor fulfills individual turn
draw budgets/minimums and remains available after drawing has closed due to play.
Existing pending-confirmation and source-access restrictions still apply.
One distribution forms one Undo step and one checkpoint. Public history records
counts and recipients without card identities. Saves, presets, restart and new
deals retain the setting. CLI: enable **--deal-to-hand-size**, then use
**deal-to SIZE**, optionally after **source ID**.


Individual targets when filling active hands
--------------------------------------------
Under **Game Settings → Special actions**, enable **Allow individual targets
when filling active hands**, together with **Allow dealing active hands up to a
chosen size** and **Enable special actions**. The new option is disabled by default.

**Deal to hand size…** then opens one form with a common target and an optional
entry for each active player. Blank entries inherit the common target; zero
adds no cards to that player. Targets below the current hand count never remove
cards. Only current hand counts are displayed, without card identities.

The core calculates each shortage and validates their sum against the selected
source before dealing anything. Round-robin order, direction, departed-player
handling and separation from individual draw budgets remain unchanged. A custom
distribution can succeed even if that source cannot raise every smallest hand
by one, provided the selected individual targets fit. Failed requests change
nothing; successful requests remain one Undo step and one checkpoint.

The dialog checks the session, turn owner, active seats, hand counts and direction
again when submitted. Invalid or oversized targets can be corrected in place.
Saves and presets retain the permission; per-action targets are entered for each
distribution and recorded in its public count-only history. Restart and new deals
retain the permission; older saves default it to disabled.

CLI: enable **--individual-deal-targets** (also enables target dealing), then use
**deal-to 2 1 3 2 0** to set a common target of two, three for player 1 and zero
for player 2. Repeat **PLAYER TARGET** pairs after the common target; players are
numbered from one, cannot repeat, and omitted players inherit the common value.
Without pairs, **deal-to SIZE** still applies one common target.


Choose fixed-count deal recipients
-----------------------------------
Enable **Game Settings → Special actions → Allow choosing recipients when dealing
cards** with **Allow dealing cards to all active players** and **Enable special
actions**. This option is disabled by default; existing fixed-count dealing
continues to deal to all active players unless recipients are explicitly chosen.

With the option enabled, **Deal cards…** opens one form for a positive number of
cards per selected player and active-player checkboxes, initially all selected.
Choose at least one recipient. The current player may be omitted. Departed,
nonexistent and duplicate recipients are rejected by the core. Selection order
does not change dealing order: cards go one at a time in the current turn
direction, beginning from the current seat and skipping unselected seats.

The full request must fit the current selected draw pile; source access is still
checked and automatic recycling is not used. Selecting one recipient can succeed
even when there are too few cards to deal to every active player. Insufficient
capacity or invalid selection changes nothing. The dialog rechecks turn owner,
active seats and direction before submitting; errors can be corrected in place.

Like other distribution actions, this does not consume or fulfill individual
draw limits/minimums and remains separate from the no-drawing-after-play rule.
One deal remains one Undo step and one checkpoint. Public history identifies
recipients and counts without exposing cards. Saves, presets, restart and new
deals retain the permission; older saves default to disabled.

CLI: **--choose-deal-recipients** also enables fixed-count dealing. Then use
**deal 2 1 3** to give two cards each to players 1 and 3. Player numbers start at
one; **deal 2** without recipients retains the original all-active-player action.


Individual counts for deal recipients
-------------------------------------
Under **Game Settings → Special actions**, enable **Allow individual card counts
for deal recipients**, together with recipient selection and fixed-count dealing.
The new option is disabled by default.

The **Deal cards…** form retains a positive common count and recipient checkboxes,
with an optional count beside each active player. Blank values inherit the common
count. Zero sends that selected player no cards. Counts for unselected players
are ignored, and at least one card must be dealt in total. These are additional
cards, independent of current hand sizes; use target-hand-size dealing when the
intent is to fill each hand to a total size instead.

The core validates all counts and total capacity before moving any cards. Cards
are dealt one per round in the existing turn direction until each selected
recipient has received their count. Insufficient capacity and invalid counts
change nothing. The action remains separate from individual turn draw budgets
and forms one Undo step and one checkpoint. Public history records actual
recipient counts without card identities.

Saves and presets retain the permission; per-action counts are entered anew and
recorded in history. Restart and new deals retain the permission, while older
saves default it to disabled. CLI: enable **--individual-deal-counts** (also enables
dealing and recipient selection), then use **deal-counts 1 3 2 0 3 2** to send
three cards to player 1, none to player 2 and two to player 3. Pairs are
**PLAYER COUNT**, with player numbers starting at one. Only listed players are
recipients; each player may appear once. Existing **deal COUNT [PLAYER ...]**
continues to use one common count.


Reveal a top draw card onto the table
-------------------------------------
Enable **Game Settings → Special actions → Allow revealing top draw card onto
the table**, together with **Enable special actions** and an enabled table.
The option is disabled by default. Use **Reveal top card to table**, also in the
contextual **Special actions** menu, to reveal the selected draw pile's top card
at the next default table position. It never passes through a player's hand.

The core checks source access, source contents and the available table position
before removing the card. Existing positioned, player-row and bounded-table
layouts apply. The card is placed face up and its identity is intentionally
included in public history. An empty source is refused without automatic
recycling or switching sources. A full table or invalid destination leaves the
source unchanged.

This is a public reveal action, separate from individual drawing and playing.
It neither consumes nor fulfills turn draw minimums/maximums, does not consume
a play, and does not close individual drawing after play. Existing pending
confirmations and shared-offer restrictions still apply. One reveal forms one
Undo step and one checkpoint. Saves and presets retain the permission; restart
and new deals retain it, and older saves default to disabled.

CLI: enable **--reveal-to-table**, choose **source ID** if needed, then use
**reveal-table**. The resulting face-up card is visible in the table view and
public event history.


Reveal multiple top cards onto the table
----------------------------------------
Under **Game Settings → Special actions**, enable **Allow revealing multiple top
cards onto the table**, together with single-card revealing and special actions.
The new option is disabled by default; single-card reveal remains available.

Use **Reveal multiple cards…**, also in the contextual **Special actions** menu,
to choose a positive card count. The core first checks that the selected source
contains the whole batch and plans all default table positions using the current
layout and limits. If any card would lack a destination, nothing is removed or
revealed. No automatic recycling or source switching occurs.

Cards then move directly to the table face up, in top-first order. The entire
batch is one Undo step and one checkpoint, with public reveal events for each
card. Individual hands, draw counters and play counters stay unchanged, just as
for single-card revealing. Pending confirmations and source access still apply.

The GUI bounds the count by source and table capacity and asks for a fresh dialog
if the table, session or turn owner changes while it is open. Saves and presets
retain the permission; restart and new deals retain it, and older saves default
to disabled. CLI: **--reveal-multiple-cards** also enables public revealing; use
**reveal-many COUNT**, optionally after **source ID**.


Place top draw cards face down on the table
------------------------------------------
Enable **Game Settings → Special actions → Allow placing top draw cards face down
on the table**, with special actions and the table enabled. This permission is
disabled by default and independent of public reveals or face-down play from a
hand. Use **Place draw cards face down…**, also in the contextual **Special actions**
menu, to choose a positive number of cards from the selected accessible source.

The core plans every default table position and checks the entire source batch
before removing any cards. Layout and table limits apply; insufficient cards or
space refuse the whole action. No automatic recycling or source switching occurs.
Cards move directly to the table in top-first order without entering a hand.
They do not consume or fulfill individual draw/play limits or close drawing.

Card identities are hidden from every player, including the acting player. The
action result contains only the placed count; public events and logs record the
source and positions without card names. Existing authorized table-flipping
rules can reveal a card later. A placement batch is one Undo step and one
checkpoint. Saves retain the actual hidden cards and orientation for restoration,
while player views and CLI output continue to hide them. Presets, restart and new
deals retain the permission; older saves default to disabled.

CLI: **--place-draw-face-down**, then **place-hidden COUNT**, optionally after
**source ID**. The GUI count prompt is bounded by the source and table capacity
and rechecks the table/session/turn before submitting.


Move top draw cards directly to a discard pile
-----------------------------------------------
Enable **Game Settings → Special actions → Allow moving top draw cards to a
discard pile**, together with special actions and discard piles. The option is
disabled by default. **Discard top draw cards…**, also in the contextual
**Special actions** menu, opens one dialog for a positive count and destination.
The source is the currently selected accessible draw pile.

Destinations are shared discard piles and the current player's own personal
discard piles. The core validates the destination and checks that the source
contains the entire requested batch before removing any card. No automatic
recycling or source switching occurs. Cards move top-first, one at a time onto
the destination, so the final moved card becomes its top card.

This action does not pass through a hand or table and neither consumes nor
fulfills individual turn draw/play limits. It remains separate from the
no-drawing-after-play rule. Discarded identities are public in the same way as
normal discards, and public history records each moved card and its destination.
Existing pending-confirmation and source-access restrictions still apply.

The dialog rechecks turn owner/session and available destinations on submission.
An invalid target or insufficient source changes nothing. A successful batch
forms one Undo step and one checkpoint. Saves and presets retain the permission;
restart and new deals retain it, and older saves default to disabled.

CLI: **--discard-draw-cards**, then **discard-draw COUNT shared|personal PILE**,
with pile numbers starting at one. Use **source ID** first for a named draw pile.
For example, **discard-draw 2 shared 1** moves two top cards to shared discard 1.


Deal top draw cards directly to a personal pile
-----------------------------------------------
Enable **Game Settings → Special actions → Allow dealing top draw cards to a
personal pile**, together with special actions, table and personal piles.
The option is disabled by default. **Deal draw cards to personal pile…**, also
in the contextual **Special actions** menu, opens a count and target selector.
The currently selected accessible draw pile provides the cards.

Targets are personal piles owned by active players that the current player can
access, including other players' piles when access rules permit. The core checks
the target and entire source batch before removing any card. Invalid or
inaccessible targets, departed owners and insufficient source cards refuse the
whole action. Empty sources are not automatically recycled or switched.

Each top card is inserted using the same rules as normal hand-to-pile play:
append at top, insert at bottom for time-ordered bottom placement, or sort by
size and direction. Existing cards remain in the destination. Card identities
are public like other personal table-pile cards; history records each card and
target. Cards never enter a hand, and the distribution neither consumes nor
fulfills individual turn draw/play limits or closes drawing after play.

The dialog rechecks turn owner/session and available target piles on submission.
A successful batch forms one Undo step and one checkpoint. Saves and presets
retain the permission; restart and new deals retain it, and older saves default
to disabled. CLI: **--deal-draw-to-personal-pile** also enables personal piles;
use **deal-pile COUNT PLAYER PILE**, with player and pile numbers starting at one.
Choose **source ID** first to use a named draw pile.


Move top cards between draw piles
---------------------------------
Enable **Game Settings → Special actions → Allow moving top cards between draw
piles**, together with special actions. The option is disabled by default.
**Move cards between draw piles…**, also in the contextual **Special actions**
menu, opens a count, destination and top/bottom selector. The source is the
currently selected draw pile; at least one other accessible draw pile is required.

Both endpoints must be shared or owned by the current player. The source and
destination must differ. The core validates access, a positive count, insertion
end and the entire source batch before moving anything. Empty sources are not
automatically recycled, and no pile is shuffled. Empty destinations are valid.

The moved block preserves its top-first order: moving A then B to the top of
[X, Y] produces [A, B, X, Y], while placing it at bottom produces [X, Y, A, B].
The action returns only the moved count. Public history records source, target,
count and insertion end without exposing card identities; private search and
peek selections are invalidated by the resulting state change as usual.

No cards enter hands, table or discards, and individual turn draw/play limits
are unaffected. One transfer forms one Undo step and one checkpoint. The dialog
rechecks turn owner/session and available target piles before submission. Saves
retain both orders; presets, restart and new deals retain the permission, and
older saves default to disabled.

CLI: **--transfer-draw-cards**, select **source ID** if needed, then use
**transfer-draw COUNT TARGET top|bottom**. For example,
**transfer-draw 2 reserve bottom** moves two top cards to the bottom of reserve.


Draw cards from the bottom of a draw pile
----------------------------------------
Enable **Game Settings → Special actions → Allow drawing from the bottom of a
draw pile**, with special actions enabled. The option is disabled by default and
independent of ordinary multi-card drawing. **Draw from bottom…**, also in the
contextual **Special actions** menu, lets the player choose a positive count.

Cards enter the current player's hand from the bottom inward: a top-first pile
[A, B, C] drawn twice from bottom gives C then B and leaves A. Named-source access
rules apply. The whole batch must fit the remaining turn draw budget and source
capacity before the first draw. The same linked automatic recycling rules as
ordinary draws apply, including retained discard-top cards. Refilling happens
only when the source becomes empty; it is not done for a rejected batch.

Bottom draws share the existing draw counter with top draws, discard draws and
private search taking. They fulfill the current player's effective draw minimum,
consume their effective draw maximum and respect the no-drawing-after-play rule.
Public history records that a bottom draw occurred without card identities;
only the normal authorized hand view shows the drawn cards. A batch forms one
Undo step and one checkpoint, including any recycling. The GUI count prompt is
bounded by supply and remaining budget and rechecks the turn before submitting.

Saves and presets retain the permission; restart and new deals retain it, and
older saves default to disabled. CLI: **--draw-from-bottom**, then
**draw-bottom COUNT**, optionally after **source ID**.


Random draws without shuffling the remaining pile
--------------------------------------------------
Enable **Game Settings → Special actions → Allow random draws without shuffling
the remaining pile**, with special actions enabled. The option is disabled by
default and independent of ordinary multi-card drawing or bottom drawing.
Use **Draw random cards…**, also in the contextual **Special actions** menu, to
choose a positive count from the selected accessible draw source.

Each draw selects a uniformly random current card position, removes that card
and leaves the relative order of every remaining card unchanged. A batch samples
without replacement; distinct cards with identical names remain distinct cards.
The entire count is checked against source capacity and the remaining turn draw
budget before the first random selection or mutation.

Random draws share normal draw counters, individual minimums/maximums and the
no-drawing-after-play restriction. Linked automatic recycling follows the same
rules as top and bottom draws, including retained discard-top cards. Recycling
may shuffle the recycled cards under its existing rule; a random draw itself
does not shuffle any remaining source cards. Public history records the random
draw without its identity, while the authorized hand view shows the card.

A successful batch forms one Undo step and one checkpoint, including any refill.
Undo restores the exact source order and hand. The GUI prompt is bounded by
supply and remaining budget and rechecks the turn before submitting. Saves and
presets retain the permission; restart and new deals retain it, and older saves
default to disabled. CLI: **--draw-random-cards**, then **draw-random COUNT**,
optionally after **source ID**.


Return selected table cards to a draw pile
------------------------------------------
Enable **Game Settings → Special actions → Allow returning selected table cards
to a draw pile**, with special actions and the table enabled. This permission is
disabled by default and independent of taking cards into a hand.

**Return table cards to draw pile…**, also in the contextual **Special actions**
menu, opens a multi-selection of the common table, a destination draw pile and
a top/bottom choice. Select one or more cards (Ctrl/Shift). The destination must
be accessible to the current player and may be empty. Personal table piles are
separate from this common-table selector.

The returned block follows the table's existing card-index order, regardless
of selection click order. It is inserted at the top or bottom without shuffling,
with the first selected index becoming the first drawable card within the block.
Unselected table cards and their positions remain as under normal table removal.
The core validates the entire selection, target and optional table-revision
marker before removing anything; the GUI also rejects changed turns or tables.

Face-down identities remain hidden in the selector, action result, public log and
CLI output. The public event contains only count, target and insertion end.
Returning a face-up card hides it in the draw pile without erasing its earlier
public history. A batch forms one Undo step and one checkpoint; Undo restores
positions, face orientation and exact draw order. Draw/play counters and phase
rules are unaffected, and no card passes through a hand or discard pile.

Saves and presets retain the permission; restart and new deals retain it, and
older saves default to disabled. CLI: **--return-table-cards**, select the target
using **source ID** if needed, then **return-table top|bottom CARD [CARD ...]**.
Card numbers are the existing one-based table indices, including hidden slots.


Return selected personal-pile cards to a draw pile
--------------------------------------------------
Enable **Game Settings → Special actions → Allow returning selected personal-pile
cards to a draw pile**, with special actions, table and personal piles enabled.
The permission is disabled by default and independent of taking pile cards into
a hand or transferring them between personal piles.

**Return personal-pile cards to draw pile…**, also in the contextual **Special
actions** menu, reuses the existing personal-pile card selector. Choose an
accessible nonempty source, one or more cards, an accessible draw destination
and top/bottom placement. Source access rules apply even for another player's
pile. Empty draw destinations are valid.

Personal piles are stored bottom first; the returned block follows their
visible top-first order. For a bottom-first source [A, B, C, D], selecting A and C
returns [C, A] into the draw pile, leaving [B, D] in the source. It is inserted as
one block without shuffling. The entire selection, expected source contents and
destination are checked before any card is removed. Stale selections or denied
access change nothing.

One action forms one Undo step and one checkpoint. Cards never enter a hand or
discard pile, and turn draw/play counters and phase restrictions are unaffected.
Public history records only count, source pile, target and insertion end; it
does not repeat card identities. Personal-pile cards remain public under their
existing view rules until moved into the hidden draw pile. Undo restores both
orders. Saves and presets retain the permission; restart and new deals retain
it, and older saves default to disabled.

CLI: **--return-personal-cards** also enables personal piles. Select the draw
destination with **source ID** if needed, then use
**return-pile PLAYER PILE top|bottom CARD [CARD ...]**. Player/pile numbers start
at one; card numbers follow the existing bottom-first source-pile indices.

### Anonymous submissions (F09)

Open **Options → Group choices → Open anonymous submissions** or enter
`open-anonymous`. Each active player submits one unrevealed card from their
owner-only hand using `submit-card CARD` and passes the turn as usual.
In an interactive terminal, enter `submit-card` alone for a no-echo prompt.
`reveal-group` waits for all eligible submissions and logs the shuffled cards
without authors. `close-group` shuffles the used cards into the selected shared
draw source. Unfinished rounds resume from session saves. Undo is unavailable
during the round, and group actions clear earlier Undo history.

### Ordered anonymous responses (F10)

Use `open-responses SIZE` and `submit-response CARD CARD [...]` to submit the
same number of cards per player in the specified order. `reveal-group` shuffles
whole responses. `choose-response RESPONSE` publishes just the winning
response's author. Identical responses retain separate numbers and authors.

### Secret ballots (F11)

Use `open-ballot number|player|yes-no summary|named` to choose the ballot
type and disclosure. Each player locks one `vote CHOICE` before passing
the turn. Player choices use seat numbers. Enter `vote` without arguments
for the interactive no-echo prompt. `reveal-group` publishes totals or
named votes, according to the policy selected when the ballot opened.

### Joint card selection (F12)

With the table enabled, use `open-selection SIZE` and `select-cards CARD
[CARD ...]` to lock each player's cards privately. Pass the turn between
selections. `reveal-group` places all selections face up on the table at
once, attributed to their players and in their lanes when enabled.
`close-group` ends the selection round. The played cards stay on the table.

### Pass remaining hands (F13)

After closing the joint selection, use `pass-hands left` or `pass-hands right`.
Left sends each remaining hand to the next active seat in ascending order.
Right sends it the other way. Seats that have left are skipped. The move
replaces all hands together and preserves card order and revealed markers.

### Reusable phase sets (F14)

Give each player a private personal pile with their phase cards. Use
`open-phases SIZE`, then `phase-cards PILE` to view your set and
`select-phases PILE CARD [CARD ...]` to lock choices by position from the
bottom of that pile. `reveal-group` shows the selected phases together.
The original cards stay in their owner's separate pile, ready for the next
round. Resolve phase effects manually after the reveal.

### Manual table objects

Open **Options → Cards and reactions** or use the commands listed by CLI `help`.
Card numbers are one-based in table order, including face-down slots.
`inspect-card CARD` shows the card's public details.

Use `create-token NAME` and `copy-card CARD` to put a new object directly on the
table. Use `remove-object CARD` to remove a generated object. Copies get their own
identity and retain the source definition.

Use `card-control CARD PLAYER` to assign a face-up card to another controller
and `return-control CARD` to return control to the recorded owner. Control
is public and independent of the card's table position.

Use `react-as PLAYER` to let another active player take temporary actions, then
`return-reaction` to resume the suspended player's turn and counters. The
configured hotseat handoff applies in both directions.

### Table geometry (F25)

Use the same commands in the CLI and under **Cards and reactions** in the GUI.
Card numbers refer to the current table. `rotate-card CARD DEGREES` sets an
absolute clockwise orientation of 0, 90, 180 or 270 degrees. Rotation follows
the card instance and is independent of its face. `inspect-card CARD` reports
its orientation.

**F26.** `place-card CARD X Y LAYER` sets the visual offset from the
card's grid slot and its drawing order. Positive X goes right, positive Y
goes down. Grid centers are 160 units apart and an upright card is 100 × 140
units. Higher layers cover lower layers. Within a layer, later cards cover
earlier ones. Use `place-card CARD 0 0 0` to reset the offset and layer.

**F27.** `card-part CARD NAME X Y WIDTH HEIGHT` creates or replaces a
named rectangle in the card's unrotated coordinate system. Coordinates
are percentages measured right and down from the top-left corner. Define
multiple rectangles on one card for blocks, paths or printed symbols.
`remove-part CARD NAME` deletes one. Quote names containing spaces.

**F28.** `active-part CARD top|bottom|left|right|part:NAME|all`
sets the active area in the printed card's orientation. The GUI shades
inactive areas and inspection reports the selection. Use `all` to clear it.
Flipping the card preserves the selection and hides it while face down.

**F29.** `splay-pile left|right|up CARD,CARD,...` fans the listed cards
in bottom-to-top order around the top card's slot. The GUI draws the
overlap. `visible-parts CARD` counts named parts with some uncovered active
area, including on lower cards. `unsplay-pile CARD` clears the group and
restores the cards' individual visual placements.

**F30.** `relate SOURCE TARGET link open|blocked` records a directed
connection and whether it is passable. `relate OBJECT LOCATION in` records
containment. `relate SOURCE TARGET distance NUMBER` records a nonnegative
integer distance. Use `spatial-relations [CARD]` for all relations or for
those involving one current table object, and `remove-relation SOURCE TARGET
KIND` to remove one. Relations follow card instances and are displayed while both objects are
on the table. Players decide how to apply the relations.

### Random aids

Use `roll 6 2` for two independent six-sided rolls or `roll "Hit|Hit|Miss" 3`
for symbolic dice. Repeated labels weight a face. Rolls are public and recorded in
the game log. In Tk, open **Options → Random aids**.

Fill or replace a named bag with `bag-fill chaos "Skull|Skull|Star"`. Draw with
`bag-draw chaos return public` or `bag-draw chaos keep private`. Private tokens
are shown to the current player and omitted from the public log. Use `bags` to
see counts. Bag contents are saved with the session and restored by Undo.

### Named resources

`resource-define energy 10 4 12` creates a type with ten units in stock, a
per-player cap of four and a stock cap of twelve. Omit the stock cap for
unlimited capacity. Use `resource-transfer energy stock 1 3` to move three
units to player 1, `resource-change energy 1 -2` to spend two units, and
`resources` to see balances and caps. The same operations are under
**Options → Named resources**. Successful changes are logged, saved and undoable.

### Campaigns

Campaign files keep their own progress and journal across separate sessions. In
Tk the commands are under **Options → Campaigns**. In the CLI, try:

```text
campaign-create journey.campaign.json "The Journey"
campaign-xp journey.campaign.json Ada 3
campaign-story journey.campaign.json gate_open true
campaign-story journey.campaign.json next_location '"Old Mill"'
campaign-deck journey.campaign.json introduction
campaign-deck journey.campaign.json finale decks/alternate.json
campaign-show journey.campaign.json
campaign-export journey.campaign.json finale finale.json
```

With no deck path, `campaign-deck` stores the current game's original card
definition. Supply a deck file to store a revised set for any scenario. To play
an exported set, start the CLI with `--deck finale.json` or import the file
through the Tk Deck Library and select it for a new game. Campaign changes
are written immediately and tracked in the campaign's own journal.

### Live games (F35)

Start a shared table with `python -m portable_deck.live host Alice Bob`. The host
prints its port and one private ticket per seat. Give each player only their
own ticket. On the host machine, connect a separate client for each player:

```text
python -m portable_deck.live cli http://127.0.0.1:8765 ALICE_TICKET
python -m portable_deck.live gui http://127.0.0.1:8765 BOB_TICKET
```

Use `show`, `draw` or `play CARD SLOT HAND_VERSION SLOT_VERSION` in the CLI.
Card and slot numbers start at 1. Copy the versions from the most recent
`view`, for example `play 2 1 0 0` for the second card and first slot at their
initial versions.
In Tk, select a card and a slot and press **Play**. Both players can draw and
play independently. Every client sees its own hand, public hand counts, the
shared table and the game log. The host can choose a deck, starting hand
size and slot count with `--deck`, `--hand` and `--slots`. Live games are held
in memory while the host is running. To connect across a trusted private
network, set `--bind` to the host's LAN address and use that address in client
URLs. The live protocol uses HTTP without encryption.

#### Simultaneous plays (F36)

For plays targeting the same observed slot version, the first valid command
admitted by the host wins. A rejected request includes the current table and
the requesting player's current hand. It leaves both unchanged. The slot can
accept another play based on its new version. The host processes connections
in accept order with no client timestamps or latency compensation. For
latency-sensitive play, use a local host on the same network as the players.

#### Shared play window (F37)

The first player named on the host controls the clock. Start with `start` or
`start SECONDS` (1 to 86400), then use `pause` and `resume`. Tk shows these
controls for that seat and the countdown for everybody. The server rejects
card actions while waiting, paused or expired. A pause preserves the remaining
time. After expiry the host can start another window on the current table.
The public log records start, pause, resume and expiry.

#### Claims and penalties (F38)

Any player can use `claim SLOT SLOT_VERSION` or select a table slot and press
**Claim** while the window is running. The first valid claim on the observed
top card reserves it and identifies the claimant publicly. The first seat
adjudicates under the rules of the game being played. In CLI, use
`judge SLOT SLOT_VERSION accept|reject` with the current version after the
claim. In Tk, select the slot and use **Accept claim** or **Reject claim**.
Pending claims block new plays on that slot and can be judged during a pause
or after expiry. Acceptance marks the top card as claimed until another card
is played there. Rejection adds one public penalty point and lets players
claim that card again using the new version. The log records the claimant,
verdict and any penalty.
