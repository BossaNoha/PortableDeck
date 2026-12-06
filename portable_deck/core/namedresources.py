"""Named resource balances and bounded transfers for the current match."""


def define_resource(game, name, stock, player_limit, stock_limit=None):
    name = name.strip()
    if not name or name in game.named_resources:
        raise ValueError("Provide a new resource name.")
    if min(stock, player_limit) < 0 or (stock_limit is not None and stock_limit < stock):
        raise ValueError("Use non-negative amounts and stock within its limit.")
    game.named_resources[name] = {
        "balances": [stock] + [0] * len(game.players),
        "player_limit": player_limit,
        "stock_limit": stock_limit,
    }
    return f"Defined {name} with {stock} in stock."


def account_number(game, account):
    if account == "stock":
        return 0
    number = int(account)
    if number - 1 not in game.active_player_indices():
        raise ValueError("Use stock or an active player number.")
    return number


def account_name(game, number):
    return game.players[number - 1].name if number else "stock"


def resource(game, name):
    if name not in game.named_resources:
        raise ValueError(f"No resource named {name}.")
    return game.named_resources[name]


def validate_balance(entry, number, value):
    limit = entry["player_limit"] if number else entry["stock_limit"]
    if value < 0 or (limit is not None and value > limit):
        raise ValueError("The change would put an account outside its balance limits.")


def change_resource(game, name, account, delta):
    entry = resource(game, name)
    number = account_number(game, account)
    balance = entry["balances"][number] + delta
    validate_balance(entry, number, balance)
    entry["balances"][number] = balance
    return f"Adjusted {name} in {account_name(game, number)} by {delta:+d} to {balance}."


def transfer_resource(game, name, source, target, amount):
    entry = resource(game, name)
    origin, destination = account_number(game, source), account_number(game, target)
    if origin == destination or amount < 1:
        raise ValueError("Transfer a positive amount between different accounts.")
    balances = entry["balances"]
    remaining, received = balances[origin] - amount, balances[destination] + amount
    validate_balance(entry, origin, remaining)
    validate_balance(entry, destination, received)
    balances[origin], balances[destination] = remaining, received
    return f"Moved {amount} {name} from {account_name(game, origin)} to {account_name(game, destination)}."


def list_resources(game):
    lines = []
    for name, entry in game.named_resources.items():
        accounts = []
        for number, balance in enumerate(entry["balances"]):
            limit = entry["player_limit"] if number else entry["stock_limit"]
            maximum = "" if limit is None else f"/{limit}"
            accounts.append(f"{account_name(game, number)}={balance}{maximum}")
        lines.append(f"{name}: " + ", ".join(accounts))
    return "\n".join(lines) or "No named resources."
