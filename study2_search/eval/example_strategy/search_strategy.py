"""A plumbing check for --search <folder> and run_search(strategy="mine"), not an entry: it replays the patch's own
list of still looks (which every strategy is given in info), so it should behave exactly like --search patch."""


def next_look(history, info):
    plan = info["patch"]
    return plan[len(history)] if len(history) < len(plan) else None
