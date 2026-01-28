from __future__ import annotations
import random
import itertools
from collections import Counter
from typing import List, Tuple, Optional

# -----------------------------
# Card and Deck utilities
# -----------------------------

RANKS = "23456789TJQKA"
SUITS = "cdhs"  # clubs, diamonds, hearts, spades
RANK_TO_VAL = {r: i+2 for i, r in enumerate(RANKS)}
VAL_TO_RANK = {v: r for r, v in RANK_TO_VAL.items()}

class Card:
    __slots__ = ("rank", "suit", "val")
    def __init__(self, rank: str, suit: str):
        if rank not in RANKS or suit not in SUITS:
            raise ValueError(f"Bad card: {rank}{suit}")
        self.rank = rank
        self.suit = suit
        self.val = RANK_TO_VAL[rank]
    def __repr__(self):
        return f"{self.rank}{self.suit}"
    def __lt__(self, other: "Card"):
        return self.val < other.val

def parse_card(s: str) -> Card:
    s = s.strip()
    if len(s) != 2:
        raise ValueError("Card must be two chars like 'Ah', 'Td', '9c'")
    return Card(s[0].upper(), s[1].lower())

def new_deck(exclude: List[Card] = None) -> List[Card]:
    exclude = exclude or []
    ex = {repr(c) for c in exclude}
    return [Card(r, s) for r in RANKS for s in SUITS if f"{r}{s}" not in ex]

# -----------------------------
# Hand evaluation
# -----------------------------

HandRank = Tuple[int, List[int], List[int]]
# (category, primary ranks list, kickers) - higher tuple compares greater

HAND_LABELS = {
    8: "Straight Flush",
    7: "Four of a Kind",
    6: "Full House",
    5: "Flush",
    4: "Straight",
    3: "Three of a Kind",
    2: "Two Pair",
    1: "One Pair",
    0: "High Card",
}

def _find_straight(vals: List[int]) -> Optional[int]:
    """Return high card of the best straight found in sorted unique vals (descending). Ace-low handled."""
    uniq = sorted(set(vals), reverse=True)
    # Handle A as 14 and 1 for wheel
    if 14 in uniq:
        uniq.append(1)
    run = 1
    best_high = None
    for i in range(len(uniq)-1):
        if uniq[i] - 1 == uniq[i+1]:
            run += 1
            if run >= 5:
                best_high = uniq[i-3]  # high card of the 5-length run
        elif uniq[i] != uniq[i+1]:
            run = 1
    return best_high

def evaluate_5(cards: List[Card]) -> HandRank:
    """Evaluate exactly 5 cards."""
    vals = sorted([c.val for c in cards], reverse=True)
    suits = [c.suit for c in cards]
    cnt = Counter(vals)
    is_flush = len(set(suits)) == 1
    straight_high = _find_straight(vals)

    if is_flush and straight_high:
        return (8, [straight_high], [])
    if 4 in cnt.values():
        four = max([v for v, n in cnt.items() if n == 4])
        kicker = max([v for v, n in cnt.items() if n == 1])
        return (7, [four], [kicker])
    if sorted(cnt.values(), reverse=True) == [3,2]:
        three = max([v for v, n in cnt.items() if n == 3])
        pair = max([v for v, n in cnt.items() if n == 2])
        return (6, [three, pair], [])
    if is_flush:
        return (5, vals, [])
    if straight_high:
        return (4, [straight_high], [])
    if 3 in cnt.values():
        three = max([v for v, n in cnt.items() if n == 3])
        kickers = sorted([v for v, n in cnt.items() if n == 1], reverse=True)[:2]
        return (3, [three], kickers)
    if list(cnt.values()).count(2) >= 2:
        pairs = sorted([v for v, n in cnt.items() if n == 2], reverse=True)[:2]
        kicker = max([v for v, n in cnt.items() if n == 1])
        return (2, pairs, [kicker])
    if 2 in cnt.values():
        pair = max([v for v, n in cnt.items() if n == 2])
        kickers = sorted([v for v, n in cnt.items() if n == 1], reverse=True)[:3]
        return (1, [pair], kickers)
    return (0, vals, [])

def evaluate_best(cards: List[Card]) -> Tuple[HandRank, List[Card]]:
    """Evaluate best 5-card hand from 5-7 cards and return rank + best 5 combo."""
    best = None
    best_combo = []
    for combo in itertools.combinations(cards, 5):
        rank = evaluate_5(list(combo))
        if (best is None) or (rank > best):
            best = rank
            best_combo = list(combo)
    assert best is not None
    return best, best_combo

def hand_label(rank: HandRank) -> str:
    label = HAND_LABELS[rank[0]]
    if rank[0] in (4, 8):  # Straight or Straight Flush
        r = rank[1][0]
        name = "A" if r == 14 else VAL_TO_RANK[r]
        if r == 5:  # wheel straight
            name = "5"
        return f"{label} (high {name})"
    return label

# -----------------------------
# Monte Carlo Equity
# -----------------------------

def monte_carlo_equity(hero: List[Card],
                       board: List[Card],
                       n_opponents: int = 1,
                       trials: int = 2000,
                       rng: random.Random = random) -> Tuple[float, float, float]:
    """
    Approximate hero equity (win/tie/loss) vs random opponents by Monte Carlo.
    Returns (win_pct, tie_pct, lose_pct).
    """
    used = hero + board
    wins = ties = losses = 0
    for _ in range(trials):
        deck = new_deck(exclude=used)
        rng.shuffle(deck)

        # Draw opponent hands
        opp_hands = []
        idx = 0
        for _o in range(n_opponents):
            opp_hands.append([deck[idx], deck[idx+1]])
            idx += 2

        # Complete board to 5
        need = 5 - len(board)
        sim_board = board + deck[idx:idx+need]

        # Evaluate hero
        hero_rank, _ = evaluate_best(hero + sim_board)

        # Evaluate opponents
        opp_ranks = []
        for ohand in opp_hands:
            r, _ = evaluate_best(ohand + sim_board)
            opp_ranks.append(r)

        # Compare
        better = sum(r > hero_rank for r in opp_ranks)
        equal = sum(r == hero_rank for r in opp_ranks)
        if better == 0 and equal == 0:
            wins += 1
        elif better == 0 and equal > 0:
            ties += 1
        else:
            losses += 1
    total = wins + ties + losses
    return wins/total, ties/total, losses/total

# -----------------------------
# Simple CLI Trainer
# -----------------------------

def input_choice(prompt: str, choices: List[str]) -> str:
    while True:
        ans = input(prompt).strip().lower()
        if ans in choices:
            return ans
        print(f"Please enter one of: {', '.join(choices)}")

def deal_five() -> List[Card]:
    deck = new_deck()
    random.shuffle(deck)
    return deck[:5]

def hand_rank_drill(rounds: int = 10):
    print("\\n=== Hand Rank Drill ===")
    print("Identify the 5-card hand category. Options:")
    opts = ["high", "pair", "2pair", "trips", "straight", "flush", "full", "quads", "sf"]
    label_map = {
        "high": 0, "pair": 1, "2pair": 2, "trips": 3,
        "straight": 4, "flush": 5, "full": 6, "quads": 7, "sf": 8
    }
    correct = 0
    for r in range(1, rounds+1):
        hand = deal_five()
        rank = evaluate_5(hand)
        print(f"\\nRound {r}/{rounds}")
        print(f"Hand: {' '.join(map(str, hand))}")
        ans = input_choice("Your answer (high/pair/2pair/trips/straight/flush/full/quads/sf): ", opts)
        if label_map[ans] == rank[0]:
            print("✅ Correct!", hand_label(rank))
            correct += 1
        else:
            print(f"❌ Not quite. It was {hand_label(rank)}.")
    print(f"\\nScore: {correct}/{rounds} correct ({(100*correct/rounds):.1f}%).")

def prompt_cards_list(prompt: str, expected: int) -> List[Card]:
    while True:
        raw = input(prompt).strip()
        parts = raw.replace(",", " ").split()
        if len(parts) != expected:
            print(f"Please enter exactly {expected} cards like: Ah Kd or 7c 7d 2h 9s Tc")
            continue
        try:
            cards = [parse_card(p) for p in parts]
        except Exception as e:
            print(f"Error: {e}")
            continue
        if len(set(map(repr, cards))) != len(cards):
            print("Duplicate cards entered. Try again.")
            continue
        return cards

def equity_guess_trainer():
    print("\\n=== Equity Guess Trainer (Texas Hold'em) ===")
    print("You will see a random hand and optional board, with N random opponents.")
    print("Guess your equity (win% + split%), then see the actual Monte Carlo estimate.\\n")

    # Config
    while True:
        try:
            n_opp = int(input("Number of opponents (1-6)? ").strip())
            if 1 <= n_opp <= 6:
                break
        except:
            pass
        print("Please enter an integer 1-6.")
    while True:
        street = input_choice("Street? (preflop/flop/turn/river): ", ["preflop","flop","turn","river"])
        break
    while True:
        try:
            trials = int(input("Simulations (e.g., 1500-5000; higher = slower): ").strip())
            if 200 <= trials <= 20000:
                break
        except:
            pass
        print("Please enter an integer between 200 and 20000.")

    # Generate random scenario
    deck = new_deck()
    random.shuffle(deck)
    hero = [deck.pop(), deck.pop()]
    board_len = {"preflop": 0, "flop": 3, "turn": 4, "river": 5}[street]
    board = [deck.pop() for _ in range(board_len)]

    print(f"\\nHero: {hero[0]} {hero[1]}")
    if board:
        print(f"Board: {' '.join(map(str, board))}")
    else:
        print("Board: (preflop)")

    # User guess
    while True:
        try:
            guess = float(input("Your equity guess in % (e.g., 35.5): ").strip())
            if 0.0 <= guess <= 100.0:
                break
        except:
            pass
        print("Enter a number from 0 to 100.")

    win, tie, lose = monte_carlo_equity(hero, board, n_opponents=n_opp, trials=trials)
    equity = 100*(win + tie)  # split counts toward equity
    print(f"\\nActual (approx): Win {100*win:.1f}% | Split {100*tie:.1f}% | Lose {100*lose:.1f}%")
    diff = abs(equity - guess)
    print(f"Your guess: {guess:.1f}% | Actual equity: {equity:.1f}% | Error: {diff:.1f} pts")
    if diff <= 3:
        print("🔥 Excellent read!")
    elif diff <= 8:
        print("👍 Solid estimate.")
    else:
        print("🤔 Keep practicing—try to visualize ranges more precisely.")

def quick_hand_evaluator():
    print("\\n=== Quick Hand Evaluator ===")
    print("Enter any 5-7 cards to evaluate the best 5-card hand and its label.")
    print("Examples of card codes: Ah = Ace of hearts, Td = Ten of diamonds, 9c = Nine of clubs")
    while True:
        raw = input("How many cards will you enter? (5-7, or 'q' to quit): ").strip().lower()
        if raw == "q":
            return
        try:
            n = int(raw)
            if 5 <= n <= 7:
                break
        except:
            pass
        print("Please enter an integer 5, 6, or 7.")
    cards = prompt_cards_list(f"Enter {n} space-separated cards: ", n)
    rank, best5 = evaluate_best(cards)
    print(f"\\nBest 5: {' '.join(map(str, sorted(best5, reverse=True)))}")
    print(f"Category: {hand_label(rank)}")
    print(f"Tiebreak: primary {list(map(VAL_TO_RANK.get, rank[1]))}, kickers {list(map(VAL_TO_RANK.get, rank[2]))}")

def main():
    print("===================================")
    print("        Poker Trainer (CLI)        ")
    print("===================================")
    print("Game: Texas Hold'em focus (with 5-card hand drill)")
    print("Menu:")
    print(" 1) Hand Rank Drill")
    print(" 2) Equity Guess Trainer")
    print(" 3) Quick Hand Evaluator")
    print(" 4) Quit")
    while True:
        choice = input_choice("\\nChoose (1/2/3/4): ", ["1","2","3","4"])
        if choice == "1":
            try:
                rounds = int(input("How many rounds? (default 10): ").strip() or "10")
            except:
                rounds = 10
            hand_rank_drill(rounds=rounds)
        elif choice == "2":
            equity_guess_trainer()
        elif choice == "3":
            quick_hand_evaluator()
        else:
            print("Good luck at the tables!")
            break

if __name__ == "__main__":
    main()
