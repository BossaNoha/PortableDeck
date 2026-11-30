"""Chip-account and shared-pot operations for the Game model."""
from .chipvalidation import chip_action_error, pot_amount_error, pot_split_error
from .confirmationvalidation import validate_confirmation

class ChipBankActions:
    def pot_confirmation_notification(self):
        from .chipnotifications import pot_confirmation_notification
        return pot_confirmation_notification(self)

    def buy_chips(self, player_index, amount):
        """Add chips to one player's account."""
        if chip_action_error(self, "buy_chips", player_index=player_index, amount=amount):
            return None
        self.chip_balances[self.chip_account_index(player_index)] += amount
        self.record_event({
            "player": self.players[player_index].name,
            "action": "buy_chips",
            "balance": self.chip_balance(player_index),
            "amount": amount,
        })
        return self.chip_balances[self.chip_account_index(player_index)]

    def play_chips(self, amount):
        """Put chips from the current player's account into the shared pot."""
        error = chip_action_error(self, "play_chips", amount=amount)
        if error:
            return False, str(error)
        player = self.players[self.current_player_index]
        self.chip_balances[self.chip_account_index(self.current_player_index)] -= amount
        self.chip_pot += amount
        self.record_event({"player": player.name, "action": "play_chips", "amount": amount, "pot": self.chip_pot})
        return True, f"{player.name} put {amount} chips into the pot. Pot: {self.chip_pot}."

    def request_pot_withdrawal(self, recipient_index):
        """Request transferring the full pot to a chosen player's account."""
        error = chip_action_error(self, "take_pot", player_index=recipient_index)
        if error:
            return False, str(error)

        return self._request_pot_amount(recipient_index)

    def request_partial_pot_withdrawal(self, recipient_index, amount):
        error = chip_action_error(self, "take_partial_pot", player_index=recipient_index, amount=amount)
        if error:
            return False, str(error)
        return self._request_pot_amount(recipient_index, amount)

    def request_pot_split(self, payouts):
        error = chip_action_error(self, "split_pot", payouts=payouts)
        if error:
            raise error
        payouts = [list(payout) for payout in payouts]
        requester = self.current_player_index
        if self.require_pot_withdrawal_confirmation and any(i != requester for i in self.active_player_indices()):
            self.pending_pot_withdrawal = {"requester": requester, "payouts": payouts, "confirmed_by": []}
            self._record_pot_split("pot_split_requested", requester, payouts)
            return True, "Pot split requested. Other players must approve the distribution."
        return True, self._complete_pot_split(requester, payouts)

    def _record_pot_split(self, action, requester, payouts):
        self.record_event({"player": self.players[requester].name, "action": action,
                           "payouts": [{"recipient": self.players[i].name, "amount": n} for i, n in payouts],
                           "amount": sum(n for _, n in payouts)})

    def _complete_pot_split(self, requester, payouts):
        error = pot_split_error(self, payouts)
        if error:
            raise error
        for player, amount in payouts:
            self.chip_balances[self.chip_account_index(player)] += amount
        self.chip_pot -= sum(amount for _, amount in payouts)
        self.pending_pot_withdrawal = None
        self._record_pot_split("pot_split_paid", requester, payouts)
        return "The requested amounts were paid from the pot."

    def _request_pot_amount(self, recipient_index, amount=None):
        requester = self.current_player_index
        recipient = self.players[recipient_index].name
        payout = self.chip_pot if amount is None else amount
        if self.require_pot_withdrawal_confirmation:
            other_players = [index for index in self.active_player_indices() if index != requester]
            if other_players:
                self.pending_pot_withdrawal = {
                    "requester": requester,
                    "recipient": recipient_index,
                    "confirmed_by": [],
                }
                if amount is not None:
                    self.pending_pot_withdrawal["amount"] = amount
                self.record_event({
                    "player": self.players[requester].name,
                    "action": "pot_withdrawal_requested",
                    "recipient": recipient,
                    "amount": payout,
                    **({"partial": True} if amount is not None else {}),
                })
                what = "the pot" if amount is None else f"{payout} chips from the pot"
                return True, f"{self.players[requester].name} requested {what} for {recipient}. Other players must approve."
        return True, self._complete_pot_withdrawal(requester, recipient_index, amount)

    def current_player_must_confirm_pot_withdrawal(self):
        request = self.pending_pot_withdrawal
        if request is None or self.current_player_index == request["requester"]:
            return False
        return self.current_player_index not in request["confirmed_by"]

    def confirm_pot_withdrawal(self, approved):
        if not self.current_player_must_confirm_pot_withdrawal():
            return False, "There is no pot withdrawal awaiting your confirmation."
        validate_confirmation(approved)
        request = self.pending_pot_withdrawal
        voter = self.current_player_index
        voter_name = self.players[voter].name
        if not approved:
            self.record_event({"player": voter_name, "action": "pot_withdrawal_denied"})
            self.pending_pot_withdrawal = None
            return True, f"{voter_name} rejected the pot withdrawal. The pot remains unchanged."

        if "payouts" in request:
            error = pot_split_error(self, request["payouts"])
            if error:
                raise error
        if "amount" in request:
            error = pot_amount_error(self, request["amount"])
            if error:
                raise error
        request["confirmed_by"].append(voter)
        self.record_event({"player": voter_name, "action": "pot_withdrawal_approved"})
        other_players = [index for index in self.active_player_indices() if index != request["requester"]]
        if all(index in request["confirmed_by"] for index in other_players):
            if "payouts" in request:
                return True, self._complete_pot_split(request["requester"], request["payouts"])
            return True, self._complete_pot_withdrawal(request["requester"], request["recipient"], request.get("amount"))
        return True, f"{voter_name} approved. The remaining players will be asked on their turns."

    def _complete_pot_withdrawal(self, requester_index, recipient_index, amount=None):
        if amount is None:
            amount = self.chip_pot
        else:
            error = pot_amount_error(self, amount)
            if error:
                raise error
        self.chip_balances[self.chip_account_index(recipient_index)] += amount
        self.chip_pot -= amount
        self.pending_pot_withdrawal = None
        recipient_name = self.players[recipient_index].name
        self.record_event({
            "player": self.players[requester_index].name,
            "action": "pot_withdrawn",
            "recipient": recipient_name,
            "amount": amount,
        })
        return f"{amount} chips were moved from the pot to {recipient_name}'s account."

