"""Small development hotseat client: python -m portable_deck.cli."""
import argparse
import getpass
import json
import shlex
import sys
from dataclasses import asdict
from pathlib import Path

from .core.game import Game
from .core.deck import Deck
from .app.newgame import create_game
from .app.sessionstorage import load_session
from .app.turnhandoff import TurnHandoffController
from .core.session import ActionResult
from .core.playersessionview import build_player_session_view
from .core.turnstart import build_turn_start_view
from .core.sharedoffer import shared_offer_view
from .core.drawpiles import uses_draw_source, draw_pile_options, resolve_draw_pile


HELP = "Commands: return-pile PLAYER PILE top|bottom CARD [CARD ...], return-table top|bottom CARD [CARD ...], draw-random COUNT, draw-bottom COUNT, transfer-draw COUNT TARGET top|bottom, deal-pile COUNT PLAYER PILE, discard-draw COUNT shared|personal PILE, place-hidden COUNT, reveal-many COUNT, reveal-table, new-deal, exchange, exchange-offer PLAYER CARD [CARD ...], exchange-return CARD [CARD ...], exchange-accept, exchange-cancel, sources, source ID, offer, choose-offer CARD, discard-pile PLAYER PILE shared|personal DISCARD_PILE, discard-pile-cards PLAYER PILE shared|personal DISCARD_PILE CARD [CARD ...] (pile card numbers bottom first), take-pile PLAYER PILE, take-pile-cards PLAYER PILE CARD [CARD ...] (pile card numbers bottom first), transfer-pile SOURCE_PLAYER SOURCE_PILE TARGET_PLAYER TARGET_PILE, transfer-pile-cards SOURCE_PLAYER SOURCE_PILE TARGET_PLAYER TARGET_PILE CARD [CARD ...] (pile card numbers bottom first), show, draw, recycle, insert-draw CARD POSITION, draw-many COUNT, draw-to SIZE, deal-to SIZE [PLAYER TARGET ...], deal COUNT [PLAYER ...], deal-counts PLAYER COUNT [PLAYER COUNT ...], shuffle, play CARD, play-many CARD CARD [...], discard-many shared|personal PILE CARD CARD [...], discard-table-many shared|personal PILE CARD CARD [...], give-many PLAYER CARD CARD [...], take-many CARD CARD [...], end [PLAYER], skip, reverse, confirm-skip, ready, cancel, undo, pending, approve, reject, point, bet AMOUNT, pot PLAYER, pay-pot PLAYER AMOUNT, split-pot PLAYER AMOUNT PLAYER AMOUNT [...], score DELTA, move-hand CARD POSITION, search-deck [QUERY], take-search CARD, peek COUNT, reorder-peek POSITION POSITION [...], bottom-peek [POSITION ...], help, quit. Card/player numbers start at 1."


from .secretcommands import COMMANDS, PRIVATE_GROUP_COMMANDS, SLOT_HELP, execute_secret_command


from .app.campaigns import COMMANDS as CAMPAIGN_COMMANDS, execute_campaign
from .tablecommands import COMMANDS as TABLE_COMMANDS, HANDOFF_COMMANDS, execute_table_command


class CLIClient:
    def __init__(self, game, output, structured=False, confirm_next_turn=False, confirm_skip=False):
        self.game = game
        self.session = game.session
        self.draw_pile_id = "main"
        self.draw_search_preview = None
        self.draw_peek_preview = None
        self.output = output
        self.structured = structured
        self.turn_flow = TurnHandoffController(self.session, enabled=confirm_next_turn, confirm_skip=confirm_skip)

    def emit(self, kind, **values):
        print(json.dumps({"type": kind, **values}, ensure_ascii=False), file=self.output)

    def write(self, text):
        if self.structured:
            self.emit("message", message=text)
        else:
            print(text, file=self.output)

    def sync_draw_source(self):
        if not any(pile.id == self.draw_pile_id for pile in draw_pile_options(self.game)):
            self.draw_pile_id = "main"

    def turn_work(self):
        self.sync_draw_source()
        if self.turn_flow.pending:
            return
        if self.game.pending_shared_offer is not None:
            self.show_shared_offer()
            return
        if self.game.pending_card_exchange is not None:
            self.write("A card exchange is pending. Use exchange to review it privately on your turn.")
        work = build_turn_start_view(self.game)
        for notice in work.notifications:
            if self.structured:
                self.emit("notification", notice=asdict(notice))
            else:
                self.write(f"{notice.title}: {notice.message}")
        result = self.session.acknowledge_score_notifications(work.notifications) if work.active else None
        if result and result.checkpoint_error:
            if self.structured:
                self.emit("checkpoint_error", code="checkpoint_failed", message=result.checkpoint_error)
            else:
                self.write(f"Checkpoint failed: {result.checkpoint_error}")
        prompt = work.next_confirmation
        if prompt:
            if self.structured:
                self.emit("confirmation", action=prompt.action, notice=asdict(prompt.notice))
            else:
                self.write(f"{prompt.notice.title}: {prompt.notice.message}")
                self.write("Use approve or reject for this request.")

    @staticmethod
    def positive(value):
        number = int(value)
        if number < 1:
            raise ValueError("Use a positive whole number.")
        return number

    def show_shared_offer(self):
        view = shared_offer_view(self.game)
        if self.structured:
            self.emit("shared_offer", offer=asdict(view))
        elif view.active:
            self.write(f"Shared offer — {view.player_name} chooses:")
            for index, card in enumerate(view.cards, 1):
                self.write(f"{index}. {card}")
            self.write("Use choose-offer CARD.")
        else:
            self.write("No shared offer is pending.")

    def report_result(self, action, result):
        if result.success and (result.changed or result.code in {"handoff_required", "skip_confirmation_required"}):
            self.draw_search_preview = None
            self.draw_peek_preview = None
        # Internal values/events may contain private cards: never print them.
        if self.structured:
            self.emit("result", action=action, success=result.success, changed=result.changed,
                      code=result.code, message=result.message, messages=result.messages,
                      checkpoint_error=result.checkpoint_error)
        elif result.success:
            for message in result.messages or (result.message,):
                self.write(message)
        else:
            self.write(f"Unavailable: {result.message}")
        if result.success and action not in {"peek_draw_pile", "search_draw_pile"} and result.code not in {"handoff_required", "handoff_cancelled", "skip_confirmation_required", "skip_cancelled"}:
            self.turn_work()
        if result.checkpoint_error and not self.structured:
            self.write(f"Checkpoint failed: {result.checkpoint_error}")

    def command(self, line):
        """Return False only for quit; command errors keep the client running."""
        try:
            parts = shlex.split(line)
            if not parts:
                return True
            command, args = parts[0].lower(), parts[1:]
            if command in CAMPAIGN_COMMANDS:
                if self.turn_flow.pending:
                    raise ValueError("Confirm the pending handoff first.")
                self.report_result(command, execute_campaign(self.game, command, args))
                return True
            if command in TABLE_COMMANDS:
                if self.turn_flow.pending:
                    raise ValueError("Confirm the pending handoff first.")
                result = execute_table_command(self.session, command, args)
                handoff = None
                if result.success and command in HANDOFF_COMMANDS and self.turn_flow.enabled:
                    name = self.game.players[self.game.current_player_index].name
                    handoff = self.turn_flow.request_reveal(name, reaction=True)
                self.report_result(command, result)
                if command == "bag-draw" and result.success and result.value is not None:
                    if self.structured:
                        self.emit("private", viewer=self.game.current_player_index, token=result.value)
                    else:
                        self.write(f"Private token: {result.value}")
                if handoff:
                    self.report_result(command, handoff)
                return True
            if command in COMMANDS:
                if self.turn_flow.pending:
                    raise ValueError("Confirm the pending handoff first.")
                choice = None
                if command in PRIVATE_GROUP_COMMANDS and not args and sys.stdin.isatty():
                    try:
                        args = shlex.split(getpass.getpass("Private choice: "))
                    except EOFError:
                        return True
                if command == "disguise-swap":
                    if len(args) == 3:
                        choice = args.pop()
                    elif len(args) == 2 and sys.stdin.isatty():
                        try:
                            choice = getpass.getpass("Private choice (swap/keep): ").strip().lower()
                        except EOFError:
                            return True
                result = execute_secret_command(self.session, command, args, self.draw_pile_id, choice=choice)
                if command == "secret-role" and result.success:
                    if self.structured:
                        self.emit("private", viewer=self.game.current_player_index, **result.value)
                    else:
                        self.write(f"Private role: {result.value['role']}")
                        for note in result.value["knowledge"]:
                            self.write(f"{note['player']} — {note['indicator']}")
                elif command == "phase-cards" and result.success:
                    if self.structured:
                        self.emit("private", viewer=self.game.current_player_index, phase_cards=result.value)
                    else:
                        for index, card in enumerate(result.value, 1):
                            self.write(f"{index}. {card}")
                elif command == "peek-slot" and result.success:
                    if self.structured:
                        self.emit("private", viewer=self.game.current_player_index, card=result.value)
                    else:
                        self.write(f"Private preview: {result.value}")
                else:
                    self.report_result(command, result)
                return True
            if command == "deal-to" and (not args or len(args) % 2 != 1):
                raise ValueError("Use deal-to SIZE [PLAYER TARGET ...].")
            arity = {"draw-random": 1, "draw-bottom": 1, "transfer-draw": 3, "deal-pile": 3, "discard-draw": 3, "place-hidden": 1, "reveal-many": 1, "reveal-table": 0, "recycle": 0, "insert-draw": 2, "sources": 0, "source": 1, "offer": 0, "choose-offer": 1,  "discard-pile": 4, "take-pile": 2, "transfer-pile": 4, "draw-many": 1, "draw-to": 1, "shuffle": 0, "confirm-skip": 0, "skip": 0, "reverse": 0, "show": 0, "draw": 0, "play": 1, "end": 0, "undo": 0,
                     "pending": 0, "approve": 0, "reject": 0, "point": 0, "score": 1, "move-hand": 2, "peek": 1,
                     "bet": 1, "pot": 1, "pay-pot": 2, "take-search": 1, "exchange": 0, "new-deal": 0, "exchange-accept": 0, "exchange-cancel": 0, "help": 0, "quit": 0, "ready": 0, "cancel": 0}
            if command == "discard-pile-cards":
                if len(args) < 5 or args[2] not in {"shared", "personal"}:
                    raise ValueError("Use discard-pile-cards PLAYER PILE shared|personal DISCARD_PILE CARD [CARD ...].")
            elif command == "take-pile-cards":
                if len(args) < 3:
                    raise ValueError("Use take-pile-cards PLAYER PILE CARD [CARD ...].")
            elif command == "transfer-pile-cards":
                if len(args) < 5:
                    raise ValueError("Use transfer-pile-cards SOURCE_PLAYER SOURCE_PILE TARGET_PLAYER TARGET_PILE CARD [CARD ...].")
            elif command == "exchange-offer":
                if len(args) < 2:
                    raise ValueError("Use exchange-offer PLAYER CARD [CARD ...].")
            elif command == "exchange-return":
                if not args:
                    raise ValueError("Use exchange-return CARD [CARD ...].")
            elif command == "search-deck":
                if len(args) > 1:
                    raise ValueError('Use search-deck [QUERY]; quote a query containing spaces.')
            elif command == "split-pot":
                if len(args) < 4 or len(args) % 2:
                    raise ValueError("Use split-pot PLAYER AMOUNT PLAYER AMOUNT [...].")
            elif command == "reorder-peek":
                if len(args) < 2:
                    raise ValueError("Use reorder-peek with all preview positions in the desired order.")
            elif command == "deal-to":
                pass
            elif command == "return-pile":
                if len(args) < 4:
                    raise ValueError("Use return-pile PLAYER PILE top|bottom CARD [CARD ...].")
            elif command == "return-table":
                if len(args) < 2:
                    raise ValueError("Use return-table top|bottom CARD [CARD ...].")
            elif command == "deal-counts":
                if len(args) < 2 or len(args) % 2:
                    raise ValueError("Use deal-counts PLAYER COUNT [PLAYER COUNT ...].")
            elif command == "deal":
                if not args:
                    raise ValueError("Use deal COUNT [PLAYER ...].")
            elif command == "bottom-peek":
                pass
            elif command == "give-many":
                if len(args) < 3:
                    raise ValueError("Use give-many PLAYER CARD CARD [...].")
            elif command in {"discard-many", "discard-table-many"}:
                if len(args) < 4 or args[0] not in {"shared", "personal"}:
                    raise ValueError(f"Use {command} shared|personal PILE CARD CARD [...].")
            elif command in {"play-many", "take-many"}:
                if len(args) < 2:
                    raise ValueError(f"Use {command} with at least two card numbers.")
            elif command not in arity or (len(args) != arity[command] and not (command == "end" and len(args) == 1)):
                raise ValueError("Unknown command or incorrect arguments. Use help.")
            if command == "quit":
                return False
            if command == "help":
                for name, (usage, _operation, _types) in TABLE_COMMANDS.items():
                    self.write(f"{name} {usage}".rstrip())
                for name, usage in CAMPAIGN_COMMANDS.items():
                    self.write(f"{name} {usage}")
                self.write(HELP)
                self.write("; ".join(f"{name} {usage}" for name, (_, _, usage) in COMMANDS.items()))
                self.write(SLOT_HELP)
                return True
            if self.game.pending_shared_offer is not None and command not in {"show", "offer", "choose-offer", "undo"}:
                self.report_result(command, ActionResult(False, message="Finish the shared offer first.", code="shared_offer_pending"))
                return True
            if self.game.pending_shared_offer is not None and command in {"show", "offer"}:
                self.show_shared_offer()
                return True
            if command in {"ready", "cancel", "confirm-skip"}:
                result = (self.turn_flow.confirm_skip() if command == "confirm-skip" else
                          self.turn_flow.confirm() if command == "ready" else self.turn_flow.cancel())
                self.report_result("end_turn" if command != "cancel" else "cancel_handoff", result)
                return True
            if self.turn_flow.pending:
                self.report_result(command, ActionResult(False, code="handoff_pending",
                    message="Use confirm-skip or cancel first." if self.turn_flow.awaiting_skip else
                            "Confirm with ready or cancel the pending handoff first."))
                return True
            self.sync_draw_source()
            if command == "exchange":
                from .core.cardexchange import card_exchange_view
                view = card_exchange_view(self.game)
                if self.structured:
                    self.emit("private_card_exchange", exchange=asdict(view))
                else:
                    self.write(view.message or "No card exchange is pending.")
                    if view.offered:
                        self.write("Offered: " + ", ".join(view.offered))
                    if view.returned:
                        self.write("In return: " + ", ".join(view.returned))
                    if view.hand:
                        self.write("Your hand:")
                        for index, card in enumerate(view.hand, 1):
                            self.write(f"{index}. {card}")
                return True
            if command == "sources":
                options = draw_pile_options(self.game)
                if self.structured:
                    self.emit("draw_sources", selected=self.draw_pile_id, piles=[asdict(pile) for pile in options])
                else:
                    for pile in options:
                        self.write(f"{pile.id}: {pile.name} ({pile.card_count} cards)" + (" [selected]" if pile.id == self.draw_pile_id else ""))
                return True
            if command == "source":
                resolve_draw_pile(self.game, args[0])
                self.draw_pile_id = args[0]
                self.write(f"Draw source: {self.draw_pile_id}")
                return True
            if command == "show":
                viewer = build_turn_start_view(self.game).player
                view = asdict(build_player_session_view(self.game, viewer))
                if self.structured:
                    self.emit("view", view=view)
                else:
                    self.write(json.dumps(view, indent=2, ensure_ascii=False))
                return True
            if command == "pending":
                self.turn_work()
                return True
            if command == "undo":
                result = self.session.undo_result()
                if self.structured:
                    self.emit("result", action="undo", success=result.success, changed=result.changed,
                              code=result.code, message=result.message, checkpoint_error=result.checkpoint_error)
                else:
                    self.write(result.message)
                    if result.checkpoint_error:
                        self.write(f"Checkpoint failed: {result.checkpoint_error}")
                self.turn_work()
                return True
            parameters = {}
            actions = {"return-pile": "return_personal_cards", "return-table": "return_table_cards", "draw-random": "draw_random_cards", "draw-bottom": "draw_from_bottom", "transfer-draw": "transfer_draw_cards", "deal-pile": "deal_draw_to_personal_pile", "discard-draw": "discard_draw_cards", "place-hidden": "place_draw_face_down", "reveal-many": "reveal_many_to_table", "reveal-table": "reveal_to_table", "recycle": "recycle_discard", "insert-draw": "insert_draw_deck", "offer": "start_shared_offer", "choose-offer": "choose_shared_offer", "deal": "deal_cards", "deal-counts": "deal_cards", "deal-to": "deal_to_hand_size", "discard-pile": "discard_whole_personal_pile", "discard-pile-cards": "discard_personal_cards", "take-pile": "take_whole_personal_pile", "take-pile-cards": "take_personal_cards", "transfer-pile": "transfer_personal_pile", "transfer-pile-cards": "transfer_personal_cards", "draw-many": "draw_cards", "draw-to": "draw_to_hand_size", "shuffle": "shuffle_draw_deck", "discard-table-many": "discard_table_cards", "take-many": "take_table_cards", "give-many": "give_cards", "discard-many": "discard_cards", "play-many": "play_cards", "skip": "end_turn", "reverse": "reverse_turn_order", "draw": "draw_card", "play": "play_card", "end": "end_turn",
                       "point": "request_point", "score": "change_score", "move-hand": "move_hand_card", "peek": "peek_draw_pile", "reorder-peek": "reorder_draw_peek", "bottom-peek": "bottom_draw_peek", "bet": "play_chips", "pot": "take_pot", "new-deal": "new_deal", "exchange-offer": "request_card_exchange", "exchange-return": "respond_card_exchange", "exchange-accept": "accept_card_exchange", "exchange-cancel": "cancel_card_exchange", "search-deck": "search_draw_pile", "take-search": "take_searched_card", "pay-pot": "take_partial_pot", "split-pot": "split_pot"}
            if command in {"approve", "reject"}:
                prompt = build_turn_start_view(self.game).next_confirmation
                if prompt is None:
                    if self.structured:
                        self.emit("result", action=command, success=False, changed=False,
                                  code="confirmation_not_required", message="No confirmation is required from this player.")
                        return True
                    raise ValueError("No confirmation is required from this player.")
                action, parameters = prompt.action, {"approved": command == "approve"}
            else:
                action = actions[command]
                if command == "discard-pile-cards":
                    parameters = {"owner": self.positive(args[0]) - 1, "pile_index": self.positive(args[1]) - 1,
                                  "discard_pile_index": self.positive(args[3]) - 1, "personal": args[2] == "personal",
                                  "card_indices": [self.positive(value) - 1 for value in args[4:]]}
                elif command == "take-pile-cards":
                    parameters = {"owner": self.positive(args[0]) - 1, "pile_index": self.positive(args[1]) - 1,
                                  "card_indices": [self.positive(value) - 1 for value in args[2:]]}
                elif command == "transfer-pile-cards":
                    parameters = dict(zip(("source_owner", "source_pile", "target_owner", "target_pile"),
                                          [self.positive(value) - 1 for value in args[:4]]))
                    parameters["card_indices"] = [self.positive(value) - 1 for value in args[4:]]
                elif command == "exchange-offer":
                    parameters = {"target": self.positive(args[0]) - 1,
                                  "card_indices": [self.positive(value) - 1 for value in args[1:]]}
                elif command in {"exchange-return", "exchange-accept", "exchange-cancel"}:
                    pending = self.game.pending_card_exchange
                    parameters = {"exchange_id": pending["id"] if pending else None}
                    if command == "exchange-return":
                        parameters["card_indices"] = [self.positive(value) - 1 for value in args]
                elif command == "search-deck":
                    parameters["query"] = args[0] if args else ""
                elif command == "take-search":
                    view = self.draw_search_preview
                    if view is None or view.draw_pile_id != self.draw_pile_id:
                        raise ValueError("Search the selected draw pile before choosing a card.")
                    parameters = {"preview_token": view.token, "card_index": self.positive(args[0]) - 1}
                elif command in {"reorder-peek", "bottom-peek"}:
                    view = self.draw_peek_preview
                    if view is None or view.draw_pile_id != self.draw_pile_id:
                        raise ValueError("Peek at the selected draw source before reordering it.")
                    parameters = {"preview_token": view.token, "order": [self.positive(value) - 1 for value in args] if args else None}
                elif command == "peek":
                    parameters["count"] = self.positive(args[0])
                elif command == "move-hand":
                    parameters = {"card_index": self.positive(args[0]) - 1, "target_index": self.positive(args[1]) - 1}
                elif command == "score":
                    parameters["delta"] = int(args[0])
                elif command == "insert-draw":
                    parameters = {"card_index": self.positive(args[0]) - 1, "position": args[1]}
                elif command == "discard-pile":
                    if args[2] not in {"shared", "personal"}:
                        raise ValueError("Use discard-pile PLAYER PILE shared|personal DISCARD_PILE.")
                    parameters = {"owner": self.positive(args[0]) - 1, "pile_index": self.positive(args[1]) - 1,
                                  "personal": args[2] == "personal", "discard_pile_index": self.positive(args[3]) - 1}
                elif command == "take-pile":
                    parameters = {"owner": self.positive(args[0]) - 1, "pile_index": self.positive(args[1]) - 1}
                elif command == "transfer-pile":
                    parameters = dict(zip(("source_owner", "source_pile", "target_owner", "target_pile"),
                                          [self.positive(arg) - 1 for arg in args]))
                elif command == "choose-offer":
                    parameters["card_index"] = self.positive(args[0]) - 1
                elif command in {"draw-to", "deal-to"}:
                    parameters["target_size"] = int(args[0])
                    if command == "deal-to" and len(args) > 1:
                        targets = [None] * len(self.game.players)
                        seen = set()
                        for offset in range(1, len(args), 2):
                            owner = self.positive(args[offset]) - 1
                            if owner >= len(targets) or owner in seen:
                                raise ValueError("Choose each existing player at most once.")
                            seen.add(owner)
                            targets[owner] = int(args[offset + 1])
                        parameters["player_targets"] = targets
                elif command == "deal-counts":
                    recipients = [self.positive(args[offset]) - 1 for offset in range(0, len(args), 2)]
                    counts = [None] * len(self.game.players)
                    for offset, owner in zip(range(0, len(args), 2), recipients):
                        if owner >= len(counts):
                            raise ValueError("Choose existing recipients.")
                        counts[owner] = int(args[offset + 1])
                    parameters.update(count=1, recipients=recipients, player_counts=counts)
                elif command == "return-pile":
                    parameters.update(owner=self.positive(args[0]) - 1, pile_index=self.positive(args[1]) - 1,
                                      destination_end=args[2], card_indices=[self.positive(value) - 1 for value in args[3:]])
                elif command == "return-table":
                    parameters.update(destination_end=args[0], card_indices=[self.positive(value) - 1 for value in args[1:]])
                elif command == "transfer-draw":
                    parameters.update(count=self.positive(args[0]), target_pile_id=args[1], destination_end=args[2])
                elif command == "deal-pile":
                    parameters.update(count=self.positive(args[0]), owner=self.positive(args[1]) - 1, pile_index=self.positive(args[2]) - 1)
                elif command == "discard-draw":
                    if args[1] not in {"shared", "personal"}:
                        raise ValueError("Choose shared or personal as the discard destination.")
                    parameters.update(count=self.positive(args[0]), personal=args[1] == "personal", pile_index=self.positive(args[2]) - 1)
                elif command in {"draw-random", "draw-bottom", "place-hidden", "reveal-many", "draw-many", "deal"}:
                    parameters["count"] = self.positive(args[0])
                    if command == "deal" and len(args) > 1:
                        parameters["recipients"] = [self.positive(value) - 1 for value in args[1:]]
                elif command == "give-many":
                    parameters = {"target": self.positive(args[0]) - 1,
                                  "card_indices": [self.positive(arg) - 1 for arg in args[1:]]}
                elif command in {"discard-many", "discard-table-many"}:
                    parameters = {"personal": args[0] == "personal", "pile_index": self.positive(args[1]) - 1,
                                  "card_indices": [self.positive(arg) - 1 for arg in args[2:]]}
                elif command in {"play-many", "take-many"}:
                    parameters["card_indices"] = [self.positive(arg) - 1 for arg in args]
                elif command == "skip":
                    parameters["skip_next"] = True
                elif command == "play":
                    parameters["card_index"] = self.positive(args[0]) - 1
                elif command == "bet":
                    parameters["amount"] = self.positive(args[0])
                elif command == "split-pot":
                    parameters["payouts"] = [[self.positive(args[i]) - 1, self.positive(args[i+1])] for i in range(0, len(args), 2)]
                elif command == "pay-pot":
                    parameters = {"player_index": self.positive(args[0]) - 1, "amount": self.positive(args[1])}
                elif command == "pot":
                    parameters["player_index"] = self.positive(args[0]) - 1
                elif command == "end" and args:
                    parameters["next_player"] = self.positive(args[0]) - 1
            if uses_draw_source(self.game, action) and self.draw_pile_id != "main":
                parameters["draw_pile_id"] = self.draw_pile_id
            if action == "end_turn":
                result = self.turn_flow.request(lambda: self.session.execute(action, **parameters),
                                                next_player=parameters.get("next_player"),
                                                skip_next=parameters.get("skip_next", False))
            else:
                result = self.session.execute(action, **parameters)
            handoff = None
            if action == "new_deal" and result.success and self.turn_flow.enabled:
                handoff = self.turn_flow.request_reveal(self.game.players[self.game.current_player_index].name)
            self.report_result(action, result)
            if handoff:
                self.report_result("new_deal_ready", handoff)
            if action == "search_draw_pile" and result.success:
                view = result.value
                self.draw_search_preview = view
                if self.structured:
                    self.emit("private_draw_search", preview=asdict(view))
                else:
                    self.write(f"Private search for {self.game.players[view.viewer].name} — {view.pile_name}:")
                    for index, card in enumerate(view.cards, 1):
                        self.write(f"{index}. {card}")
                    self.write(f"Matches: {len(view.cards)}. Use take-search CARD to take one, or search again.")
            if action == "peek_draw_pile" and result.success:
                view = result.value
                self.draw_peek_preview = view
                if self.structured:
                    self.emit("private_draw_peek", preview=asdict(view))
                else:
                    self.write(f"Private peek for {self.game.players[view.viewer].name} — {view.pile_name} (top first):")
                    for index, card in enumerate(view.cards, 1):
                        self.write(f"{index}. {card}")
        except ValueError as error:
            if self.structured:
                self.emit("error", code="invalid_command", message=str(error))
            else:
                self.write(f"Error: {error}")
        return True


def run_cli(game, source, output, structured=False, confirm_next_turn=False, confirm_skip=False):
    client = CLIClient(game, output, structured=structured, confirm_next_turn=confirm_next_turn, confirm_skip=confirm_skip)
    client.write(HELP)
    client.turn_work()
    for line in source:
        if not client.command(line):
            break
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Development hotseat client; no automatic saves.")
    parser.add_argument("--peek-hidden-slot", action="store_true")
    parser.add_argument("--blind-swap", action="store_true")
    parser.add_argument("--disguised-swap", action="store_true")
    parser.add_argument("--insert-private-draw", action="store_true")
    parser.add_argument("--secret-archive", action="store_true")
    parser.add_argument("--secret-role-setup", default="{}", metavar="JSON")
    parser.add_argument("--personal-zone", nargs=3, action="append", default=[], metavar=("PLAYER", "PILE", "JSON"),
                        help="Configure an independently named personal pile with its own access and visibility.")
    parser.add_argument("--load", help="Load a session without modifying its save file")
    parser.add_argument("--json", action="store_true", help="Emit command-stream output as JSON Lines")
    parser.add_argument("--deck", default=str(Path(__file__).resolve().parents[1] / "decks/demodeck.json"))
    parser.add_argument("--players", type=int, default=2)
    parser.add_argument("--hand", type=int, default=3)
    parser.add_argument("--confirmations", action="store_true", help="Enable score/chip accounts and approval requests")
    parser.add_argument("--confirm-next-turn", action="store_true", help="Require ready after end before advancing the turn")
    parser.add_argument("--waive-draw-minimum-when-empty", action="store_true",
                        help="Waive the draw minimum if no reachable draw or recyclable cards remain")
    parser.add_argument("--no-draw-after-play", action="store_true",
                        help="Close drawing after the first card played each turn")
    parser.add_argument("--draw-minimum-before-play", action="store_true",
                        help="Require the enabled turn draw minimum before playing cards")
    parser.add_argument("--turn-play-limit", type=int, default=None, metavar="COUNT",
                        help="Limit cards played from hand per turn")
    parser.add_argument("--turn-draw-minimum", type=int, default=None, metavar="COUNT",
                        help="Require this many draws before ending a turn")
    parser.add_argument("--player-draw-minimum", nargs=2, action="append", default=[], metavar=("PLAYER", "COUNT"),
                        help="Override a player draw minimum (1-based player); enables turn draw minimum")
    parser.add_argument("--player-play-limit", nargs=2, action="append", default=[], metavar=("PLAYER", "COUNT"),
                        help="Override a player play limit (1-based player); enables turn play limits")
    parser.add_argument("--player-draw-limit", nargs=2, action="append", default=[], metavar=("PLAYER", "COUNT"),
                        help="Override a player draw limit (1-based player); enables turn draw limits")
    parser.add_argument("--player-hand-limit", nargs=2, action="append", default=[], metavar=("PLAYER", "COUNT"),
                        help="Override one player's end-turn hand limit; unspecified players use the common maximum")
    parser.add_argument("--turn-draw-limit", type=int, metavar="COUNT", help="Limit ordinary draw-pile cards per turn across sources; zero forbids drawing")
    parser.add_argument("--end-turn-hand-limit", type=int, metavar="COUNT", help="Require at most COUNT hand cards to end a turn; zero requires an empty hand")
    parser.add_argument("--choose-next-player", action="store_true", help="Allow end PLAYER for new games")
    parser.add_argument("--reverse-turn-order", action="store_true", help="Allow reverse for new games")
    parser.add_argument("--skip-next-player", action="store_true", help="Allow skip for new games")
    parser.add_argument("--confirm-skip", action="store_true", help="Require confirm-skip before skipping a player")
    parser.add_argument("--play-multiple-cards", action="store_true", help="Allow play-many for new games")
    parser.add_argument("--discard-multiple-cards", action="store_true", help="Allow discard-many for new games")
    parser.add_argument("--new-deal", action="store_true", help="Enable a new deal retaining match scores, chips and history")
    parser.add_argument("--card-exchange", action="store_true", help="Enable confirmed two-way card exchanges")
    parser.add_argument("--give-multiple-cards", action="store_true", help="Allow give-many for new games")
    parser.add_argument("--take-multiple-cards", action="store_true", help="Allow take-many for new games")
    parser.add_argument("--discard-multiple-table-cards", action="store_true", help="Allow discard-table-many for new games")
    parser.add_argument("--shuffle-draw-deck", action="store_true", help="Allow shuffle for new games")
    parser.add_argument("--individual-deal-targets", action="store_true", help="Allow per-player overrides for deal-to; enables target dealing")
    parser.add_argument("--individual-deal-counts", action="store_true", help="Allow deal-counts PLAYER COUNT ...; enables recipient selection and dealing")
    parser.add_argument("--choose-deal-recipients", action="store_true", help="Allow deal COUNT PLAYER ...; enables fixed-count dealing")
    parser.add_argument("--deal-to-hand-size", action="store_true", help="Allow deal-to SIZE for new games")
    parser.add_argument("--reveal-multiple-cards", action="store_true", help="Allow reveal-many COUNT; enables public reveals")
    parser.add_argument("--place-draw-face-down", action="store_true", help="Allow place-hidden COUNT from selected draw source")
    parser.add_argument("--discard-draw-cards", action="store_true", help="Allow discard-draw COUNT shared|personal PILE")
    parser.add_argument("--deal-draw-to-personal-pile", action="store_true", help="Allow deal-pile COUNT PLAYER PILE; enables personal piles")
    parser.add_argument("--transfer-draw-cards", action="store_true", help="Allow transfer-draw COUNT TARGET top|bottom")
    parser.add_argument("--draw-from-bottom", action="store_true", help="Allow draw-bottom COUNT from selected draw source")
    parser.add_argument("--draw-random-cards", action="store_true", help="Allow draw-random COUNT without shuffling the remaining pile")
    parser.add_argument("--return-table-cards", action="store_true", help="Allow return-table top|bottom CARD ... to the selected draw pile")
    parser.add_argument("--return-personal-cards", action="store_true", help="Allow return-pile PLAYER PILE top|bottom CARD ...; enables personal piles")
    parser.add_argument("--reveal-to-table", action="store_true", help="Allow reveal-table from selected draw source")
    parser.add_argument("--draw-to-hand-size", action="store_true", help="Allow draw-to SIZE for new games")
    parser.add_argument("--draw-multiple-cards", action="store_true", help="Allow draw-many for new games")
    parser.add_argument("--transfer-personal-cards", action="store_true", help="Allow moving selected personal-pile cards atomically")
    parser.add_argument("--transfer-personal-piles", action="store_true", help="Enable whole-pile transfers with two owner-only piles per player for new games")
    parser.add_argument("--take-personal-cards", action="store_true", help="Allow taking selected personal-pile cards into hand")
    parser.add_argument("--take-whole-personal-pile", action="store_true", help="Enable take-pile and personal piles for new games")
    parser.add_argument("--discard-personal-cards", action="store_true", help="Allow discarding selected personal-pile cards")
    parser.add_argument("--discard-whole-personal-pile", action="store_true", help="Enable discard-pile and personal piles for new games")
    parser.add_argument("--deal-cards", action="store_true", help="Allow deal COUNT for new games")
    parser.add_argument("--shared-offer", action="store_true", help="Enable offer and choose-offer for new games")
    parser.add_argument("--draw-pile", nargs=4, action="append", default=[],
                        metavar=("ID", "NAME", "OWNER", "COUNT"),
                        help="Split remaining cards into a pile; OWNER is shared or a player number. Repeat for more piles.")
    parser.add_argument("--independent-draw-pile", nargs=4, action="append", default=[],
                        metavar=("ID", "NAME", "OWNER", "FILE"),
                        help="Create a complete independent card set from FILE; OWNER is shared or a player number. Repeat as needed.")
    parser.add_argument("--insert-draw-deck", action="store_true", help="Allow insert-draw CARD POSITION for new games")
    parser.add_argument("--linked-recycling", action="store_true", help="Recycle only explicitly assigned discards")
    parser.add_argument("--recycle-from", nargs=3, action="append", default=[], metavar=("DRAW_ID", "TYPE", "PILE"), help="Assign shared or personal discard to a draw pile; repeat as needed")
    parser.add_argument("--personal-discards", type=int, default=0)
    parser.add_argument("--shared-discards", type=int, default=1)
    parser.add_argument("--auto-refill", action="append", default=[], metavar="DRAW_ID", help="Automatically refill this linked pile during draw/draw-many")
    parser.add_argument("--initial-hand-source", action="append", default=[], metavar="DRAW_ID", help="Starting hand source; repeat once per player to enable pile-based initial dealing")
    parser.add_argument("--initial-personal-pile", nargs=4, action="append", default=[],
                        metavar=("PLAYER", "PILE", "COUNT", "SOURCE"),
                        help="Fill a personal pile after initial hands; player/pile numbers start at 1. Repeat as needed.")
    parser.add_argument("--initial-table-cards", nargs=2, metavar=("COUNT", "SOURCE"),
                        help="Place initial cards from a shared source after hands/personal piles; default face up at automatic positions")
    parser.add_argument("--initial-table-source", action="append", default=[], metavar="DRAW_ID",
                        help="Source of each initial table card, in order; repeat once per card to enable custom sources.")
    parser.add_argument("--initial-table-slot", nargs=3, action="append", default=[], metavar=("ROW", "COLUMN", "up|down"),
                        help="Custom initial table slot in draw order; repeat per card. Rows and columns start at 1.")
    parser.add_argument("--initial-discard-pile", nargs=3, action="append", default=[],
                        metavar=("PILE", "COUNT", "SOURCE"),
                        help="Fill a shared discard pile at game start; pile numbers start at 1. Repeat as needed.")
    parser.add_argument("--initial-hand-count", action="append", type=int, default=[], metavar="COUNT",
                        help="Individual starting hand size; repeat once per player to enable individual counts")
    parser.add_argument("--starting-player", default="first", metavar="first|random|PLAYER",
                        help="Starting player for new games: first (default), random, or a player number")
    parser.add_argument("--rotate-starting-player-on-restart", action="store_true",
                        help="Restart with the next seat after the previous starter, overriding random selection")
    parser.add_argument("--starting-player-extra-cards", type=int, default=0, metavar="COUNT",
                        help="Additional initial hand cards for the resolved starting player")
    parser.add_argument("--keep-top-discard", action="append", default=[], metavar="DRAW_ID",
                        help="Leave the top card in this draw pile's linked discard during recycling")
    parser.add_argument("--custom-score-changes", action="store_true", help="Enable score DELTA and scoring for new games")
    parser.add_argument("--allow-score-reduction", action="store_true", help="Allow negative score changes for new games")
    parser.add_argument("--reorder-hand", action="store_true", help="Allow move-hand CARD POSITION within the current hand")
    parser.add_argument("--search-draw-pile", action="store_true", help="Enable private search-deck and take-search actions")
    parser.add_argument("--peek-draw-pile", action="store_true", help="Enable private peek COUNT at the selected draw source")
    parser.add_argument("--reorder-draw-peek", action="store_true", help="Enable private peeking and reorder-peek for top draw cards")
    parser.add_argument("--bottom-draw-peek", action="store_true", help="Enable private peeking and bottom-peek in original order")
    parser.add_argument("--split-pot", action="store_true", help="Enable chip accounts and custom multi-player pot splits")
    parser.add_argument("--partial-pot-withdrawal", action="store_true", help="Enable chip accounts and pay-pot PLAYER AMOUNT")
    args = parser.parse_args(argv)
    try:
        if args.load:
            game = load_session(Game, args.load)
        else:
            individual_limits = []
            if args.player_hand_limit:
                if not 1 <= args.players <= 20:
                    raise ValueError("Choose between 1 and 20 players.")
                individual_limits = [None] * args.players
                seen_limits = set()
                for player, maximum in args.player_hand_limit:
                    owner = CLIClient.positive(player) - 1
                    if owner >= args.players or owner in seen_limits:
                        raise ValueError("Each hand-limit override needs a different existing player.")
                    seen_limits.add(owner)
                    individual_limits[owner] = int(maximum)
            individual_draw_limits = []
            if args.player_draw_limit:
                if not 1 <= args.players <= 20:
                    raise ValueError("Choose between 1 and 20 players.")
                individual_draw_limits = [None] * args.players
                seen_draw_limits = set()
                for player, maximum in args.player_draw_limit:
                    owner = CLIClient.positive(player) - 1
                    if owner >= args.players or owner in seen_draw_limits:
                        raise ValueError("Each draw-limit override needs a different existing player.")
                    seen_draw_limits.add(owner)
                    individual_draw_limits[owner] = int(maximum)
            individual_draw_minimums = []
            if args.player_draw_minimum:
                if not 1 <= args.players <= 20:
                    raise ValueError("Choose between 1 and 20 players.")
                individual_draw_minimums = [None] * args.players
                seen_draw_minimums = set()
                for player, minimum in args.player_draw_minimum:
                    owner = CLIClient.positive(player) - 1
                    if owner >= args.players or owner in seen_draw_minimums:
                        raise ValueError("Each draw-minimum override needs a different existing player.")
                    seen_draw_minimums.add(owner)
                    individual_draw_minimums[owner] = int(minimum)
            individual_play_limits = []
            if args.player_play_limit:
                if not 1 <= args.players <= 20:
                    raise ValueError("Choose between 1 and 20 players.")
                individual_play_limits = [None] * args.players
                seen_play_limits = set()
                for player, maximum in args.player_play_limit:
                    owner = CLIClient.positive(player) - 1
                    if owner >= args.players or owner in seen_play_limits:
                        raise ValueError("Each play-limit override needs a different existing player.")
                    seen_play_limits.add(owner)
                    individual_play_limits[owner] = int(maximum)
            links = {}
            for pile_id, kind, index in args.recycle_from:
                if kind not in {"shared", "personal"} or pile_id in links:
                    raise ValueError("Each draw ID needs one shared or personal discard association.")
                links[pile_id] = {"personal": kind == "personal", "pile_index": CLIClient.positive(index) - 1}
            for pile_id in args.auto_refill:
                if pile_id not in links:
                    raise ValueError("--auto-refill requires a --recycle-from association.")
                links[pile_id]["automatic"] = True
            for pile_id in args.keep_top_discard:
                if pile_id not in links:
                    raise ValueError("--keep-top-discard requires a --recycle-from association.")
                links[pile_id]["keep_top"] = True
            starting_mode = args.starting_player if args.starting_player in {"first", "random"} else "chosen"
            starting_index = CLIClient.positive(args.starting_player) - 1 if starting_mode == "chosen" else 0
            from .core.initialtable import parse_initial_table_layout
            initial_layout = parse_initial_table_layout("\n".join(" ".join(slot) for slot in args.initial_table_slot))
            initial_discards = [{"pile": CLIClient.positive(pile) - 1, "count": int(count), "source": source}
                                for pile, count, source in args.initial_discard_pile]
            zone_settings = [[] for _ in range(args.players)]
            for owner_text, pile_text, config in args.personal_zone:
                owner, pile = CLIClient.positive(owner_text) - 1, CLIClient.positive(pile_text) - 1
                if owner >= args.players or pile >= 20:
                    raise ValueError("Choose an existing player and a personal zone from 1 to 20.")
                group = zone_settings[owner]
                group.extend({} for _ in range(len(group), pile + 1))
                group[pile] = json.loads(config)
            initial_personal = [{"owner": CLIClient.positive(owner) - 1,
                                 "pile": CLIClient.positive(pile) - 1,
                                 "count": int(count), "source": source}
                                for owner, pile, count, source in args.initial_personal_pile]
            piles = [{"id": pile_id, "name": name,
                      "owner": None if owner == "shared" else CLIClient.positive(owner) - 1,
                      "count": int(count)} for pile_id, name, owner, count in args.draw_pile]
            for pile_id, name, owner, path in args.independent_draw_pile:
                definition = Deck(path).definition
                piles.append({"id": pile_id, "name": name,
                              "owner": None if owner == "shared" else CLIClient.positive(owner) - 1,
                              "count": len(definition.expanded_cards()), "mode": "independent",
                              "definition": definition.to_data()})
            game = create_game({
                "num_players": args.players,
                "starting_player_mode": starting_mode,
                "starting_player_index": starting_index,
                "rotate_starting_player_on_restart": args.rotate_starting_player_on_restart,
                "starting_player_extra_cards": args.starting_player_extra_cards,
                "deal_starting_hands_from_piles": bool(args.initial_hand_source),
                "initial_hand_sources": args.initial_hand_source,
                "enable_individual_initial_hands": bool(args.initial_hand_count),
                "initial_hand_counts": args.initial_hand_count,
                "enable_linked_recycling": args.linked_recycling or bool(links),
                "draw_pile_recycling": links,
                "allow_recycle_discard_to_deck": args.linked_recycling or bool(links),
                "shared_discard_pile_count": args.shared_discards,
                "enable_initial_discard_piles": bool(initial_discards),
                "initial_discard_piles": initial_discards,
                "personal_discard_pile_count": args.personal_discards,
                "enable_draw_pile_setup": bool(piles),
                "draw_pile_setup": piles,
                "cards_per_player": args.hand,
                # CLI-relative paths keep their existing working-directory meaning.
                "deck_path": str(Path(args.deck).absolute()),
                "enable_undo": True,
                "allow_choose_next_player": args.choose_next_player,
                "waive_draw_minimum_when_empty": args.waive_draw_minimum_when_empty,
                "enable_turn_draw_minimum": args.turn_draw_minimum is not None or bool(args.player_draw_minimum),
                "enable_individual_draw_minimums": bool(args.player_draw_minimum),
                "individual_draw_minimums": individual_draw_minimums,
                "turn_draw_minimum": args.turn_draw_minimum if args.turn_draw_minimum is not None else 1,
                "require_draw_minimum_before_play": args.draw_minimum_before_play,
                "block_draw_after_play": args.no_draw_after_play,
                "enable_turn_play_limit": args.turn_play_limit is not None or bool(args.player_play_limit),
                "enable_individual_play_limits": bool(args.player_play_limit),
                "individual_play_limits": individual_play_limits,
                "turn_play_limit": args.turn_play_limit if args.turn_play_limit is not None else 1,
                "enable_turn_draw_limit": args.turn_draw_limit is not None or bool(args.player_draw_limit),
                "enable_individual_draw_limits": bool(args.player_draw_limit),
                "individual_draw_limits": individual_draw_limits,
                "turn_draw_limit": args.turn_draw_limit if args.turn_draw_limit is not None else 1,
                "enable_end_turn_hand_limit": args.end_turn_hand_limit is not None or bool(args.player_hand_limit),
                "enable_individual_hand_limits": bool(args.player_hand_limit),
                "individual_hand_limits": individual_limits,
                "end_turn_hand_limit": args.end_turn_hand_limit if args.end_turn_hand_limit is not None else 7,
                "allow_reverse_turn_order": args.reverse_turn_order,
                "allow_skip_next_player": args.skip_next_player,
                "allow_play_multiple_cards": args.play_multiple_cards,
                "allow_discard_multiple_cards": args.discard_multiple_cards,
                "allow_discard_multiple_table_cards": args.discard_multiple_table_cards,
                "allow_move_table_card_to_discard": args.discard_multiple_table_cards,
                "allow_take_multiple_cards": args.take_multiple_cards,
                "allow_take_from_table": args.take_multiple_cards,
                "allow_transfer_personal_piles": args.transfer_personal_piles,
                "allow_transfer_personal_cards": args.transfer_personal_cards,
                "enable_personal_piles": bool(args.personal_zone) or args.return_personal_cards or args.deal_draw_to_personal_pile or args.discard_personal_cards or args.take_personal_cards or bool(initial_personal) or args.transfer_personal_cards or args.transfer_personal_piles or args.take_whole_personal_pile or args.discard_whole_personal_pile,
                "enable_initial_personal_piles": bool(initial_personal),
                "initial_personal_piles": initial_personal,
                "enable_initial_table_cards": args.initial_table_cards is not None or bool(initial_layout) or bool(args.initial_table_source),
                "initial_table_card_count": int(args.initial_table_cards[0]) if args.initial_table_cards else (len(initial_layout) or len(args.initial_table_source)),
                "initial_table_source": args.initial_table_cards[1] if args.initial_table_cards else "main",
                "enable_initial_table_sources": bool(args.initial_table_source),
                "initial_table_sources": args.initial_table_source,
                "enable_initial_table_layout": bool(initial_layout),
                "initial_table_layout": initial_layout,
                "allow_discard_whole_personal_pile": args.discard_whole_personal_pile,
                "allow_discard_personal_cards": args.discard_personal_cards,
                "allow_take_whole_personal_pile": args.take_whole_personal_pile,
                "allow_take_personal_cards": args.take_personal_cards,
                "personal_pile_count": max([2 if args.transfer_personal_piles or args.transfer_personal_cards else 1]
                                           + [entry["pile"] + 1 for entry in initial_personal]
                                           + [len(group) for group in zone_settings]),
                "personal_pile_settings": zone_settings,
                "enable_special_actions": args.secret_archive or args.insert_private_draw or args.disguised_swap or args.blind_swap or args.peek_hidden_slot or args.return_personal_cards or args.return_table_cards or args.draw_random_cards or args.draw_from_bottom or args.transfer_draw_cards or args.deal_draw_to_personal_pile or args.discard_draw_cards or args.place_draw_face_down or args.reveal_multiple_cards or args.reveal_to_table or args.individual_deal_counts or args.choose_deal_recipients or args.individual_deal_targets or args.deal_to_hand_size or args.draw_to_hand_size or args.new_deal or args.shuffle_draw_deck or args.draw_multiple_cards or args.deal_cards or args.shared_offer or args.insert_draw_deck or args.search_draw_pile or args.peek_draw_pile or args.reorder_draw_peek or args.bottom_draw_peek,
                "allow_insert_draw_deck": args.insert_draw_deck,
                "allow_shared_offer": args.shared_offer,
                "allow_search_draw_pile": args.search_draw_pile,
                "allow_peek_draw_pile": args.peek_draw_pile or args.reorder_draw_peek or args.bottom_draw_peek,
                "allow_reorder_draw_peek": args.reorder_draw_peek,
                "allow_bottom_draw_peek": args.bottom_draw_peek,
                "allow_deal_cards": args.deal_cards or args.choose_deal_recipients or args.individual_deal_counts,
                "allow_choose_deal_recipients": args.choose_deal_recipients or args.individual_deal_counts,
                "allow_individual_deal_counts": args.individual_deal_counts,
                "allow_new_deal": args.new_deal,
                "allow_draw_multiple_cards": args.draw_multiple_cards,
                "allow_draw_to_hand_size": args.draw_to_hand_size,
                "allow_reveal_to_table": args.reveal_to_table or args.reveal_multiple_cards,
                "allow_reveal_multiple_cards": args.reveal_multiple_cards,
                "allow_place_draw_face_down": args.place_draw_face_down,
                "allow_discard_draw_cards": args.discard_draw_cards,
                "allow_deal_draw_to_personal_pile": args.deal_draw_to_personal_pile,
                "allow_transfer_draw_cards": args.transfer_draw_cards,
                "allow_draw_from_bottom": args.draw_from_bottom,
                "allow_draw_random_cards": args.draw_random_cards,
                "allow_return_table_cards": args.return_table_cards,
                "allow_peek_hidden_slot": args.peek_hidden_slot,
                "allow_blind_swap": args.blind_swap,
                "allow_disguised_swap": args.disguised_swap,
                "allow_insert_private_draw": args.insert_private_draw,
                "allow_secret_archive": args.secret_archive,
                "secret_role_setup": json.loads(args.secret_role_setup),
                "allow_return_personal_cards": args.return_personal_cards,
                "allow_deal_to_hand_size": args.deal_to_hand_size or args.individual_deal_targets,
                "allow_individual_deal_targets": args.individual_deal_targets,
                "allow_shuffle_draw_deck": args.shuffle_draw_deck,
                "enable_interactions": args.give_multiple_cards or args.card_exchange,
                "interaction_options": {"give_cards": args.give_multiple_cards, "request_card_exchange": args.card_exchange},
                "enable_score_counter": args.confirmations or args.custom_score_changes or args.allow_score_reduction,
                "allow_custom_score_changes": args.custom_score_changes,
                "allow_hand_reordering": args.reorder_hand,
                "allow_reduce_score": args.allow_score_reduction,
                "enable_chip_accounts": args.confirmations or args.partial_pot_withdrawal or args.split_pot,
                "allow_split_pot": args.split_pot,
                "allow_partial_pot_withdrawal": args.partial_pot_withdrawal,
                "require_point_confirmation": args.confirmations,
                "require_pot_withdrawal_confirmation": args.confirmations,
            })
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))
    try:
        return run_cli(game, sys.stdin, sys.stdout, structured=args.json, confirm_next_turn=args.confirm_next_turn, confirm_skip=args.confirm_skip)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
