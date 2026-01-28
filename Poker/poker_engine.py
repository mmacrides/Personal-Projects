from __future__ import annotations
import random
import itertools
from collections import Counter
from typing import List, Tuple, Optional, Dict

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

HandRank = Tuple[int, List[int], List[int]]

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
    uniq = sorted(set(vals), reverse=True)
    if 14 in uniq:
        uniq.append(1)
    run = 1
    best_high = None
    for i in range(len(uniq)-1):
        if uniq[i] - 1 == uniq[i+1]:
            run += 1
            if run >= 5:
                best_high = uniq[i-3]
        elif uniq[i] != uniq[i+1]:
            run = 1
    return best_high

def evaluate_5(cards: List[Card]) -> HandRank:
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
    if rank[0] in (4, 8):
        r = rank[1][0]
        name = "A" if r == 14 else VAL_TO_RANK[r]
        if r == 5:
            name = "5"
        return f"{label} (high {name})"
    return label

def monte_carlo_equity(hero: List[Card],
                       board: List[Card],
                       n_opponents: int = 1,
                       trials: int = 2000,
                       rng: random.Random = random) -> Tuple[float, float, float]:
    used = hero + board
    wins = ties = losses = 0
    for _ in range(trials):
        deck = new_deck(exclude=used)
        rng.shuffle(deck)

        opp_hands = []
        idx = 0
        for _o in range(n_opponents):
            opp_hands.append([deck[idx], deck[idx+1]])
            idx += 2

        need = 5 - len(board)
        sim_board = board + deck[idx:idx+need]

        hero_rank, _ = evaluate_best(hero + sim_board)

        opp_ranks = []
        for ohand in opp_hands:
            r, _ = evaluate_best(ohand + sim_board)
            opp_ranks.append(r)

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

# --- Preflop ranges (simple RFI guide) ---
# Represented as set of strings like "AKs", "AJo", "77", "KQo"
# Very rough baseline; adjust as you like.
def _pair(r): return r*2
OFF = "o"; SUITED = "s"

ALL_RANKS = "AKQJT98765432"

def combos_for_rank2(a, b, suitedness=None):
    if a == b:
        return {a+b}
    if suitedness == SUITED:
        return {a+b+"s"}
    if suitedness == OFF:
        return {a+b+"o"}
    return {a+b+"s", a+b+"o"}

# Simple CO/BTN style charts; expand as desired.
RFI_RANGES = {
    "UTG": set([
        *_pair("A"), *_pair("K"), *_pair("Q"), *_pair("J"), *_pair("T"), "99","88",
        "AKs","AQs","AJs","ATs","KQs","KJs","QJs","JTs",
        "AKo","AQo"
    ]),
    "MP": set([
        *_pair("A"), *_pair("K"), *_pair("Q"), *_pair("J"), *_pair("T"), "99","88","77",
        "AKs","AQs","AJs","ATs","A9s","KQs","KJs","QJs","JTs","T9s",
        "AKo","AQo","AJo","KQo"
    ]),
    "CO": set([
        *_pair("A"), *_pair("K"), *_pair("Q"), *_pair("J"), "TT","99","88","77","66","55",
        "AKs","AQs","AJs","ATs","A9s","A8s","KQs","KJs","KTs","QJs","QTs","JTs","T9s","98s","87s",
        "AKo","AQo","AJo","ATo","KQo","KJo","QJo"
    ]),
    "BTN": set([
        *_pair("A"), *_pair("K"), *_pair("Q"), "JJ","TT","99","88","77","66","55","44","33","22",
        "AKs","AQs","AJs","ATs","A9s","A8s","A7s","A6s","A5s","A4s","A3s","A2s",
        "KQs","KJs","KTs","K9s","QJs","QTs","Q9s","JTs","J9s","T9s","98s","87s","76s","65s","54s",
        "AKo","AQo","AJo","ATo","A9o","KQo","KJo","QJo","JTo","T9o","98o"
    ]),
    "SB": set([
        *_pair("A"), *_pair("K"), *_pair("Q"), "JJ","TT","99","88","77","66","55","44","33","22",
        "AKs","AQs","AJs","ATs","A9s","A8s","A7s","A6s","A5s","A4s","A3s","A2s",
        "KQs","KJs","KTs","K9s","QJs","QTs","Q9s","JTs","J9s","T9s","98s","87s","76s","65s","54s",
        "AKo","AQo","AJo","ATo","A9o","KQo","KJo","QJo","JTo","T9o","98o"
    ]),
    "BB": set([  # BB vs fold-to-you (rare), use SB chart roughly
        "AA","KK","QQ","JJ","TT","99","88","77","66","55","44","33","22",
        "AKs","AQs","AJs","ATs","A9s","A8s","A7s","A6s","A5s","A4s","A3s","A2s",
        "KQs","KJs","KTs","K9s","QJs","QTs","Q9s","JTs","J9s","T9s","98s","87s","76s","65s","54s",
        "AKo","AQo","AJo","ATo","A9o","KQo","KJo","QJo","JTo","T9o","98o"
    ])
}

def normalize_hand_label(c1: Card, c2: Card) -> str:
    a, b = c1.rank, c2.rank
    # sort by RANKS order (A high)
    order = {r:i for i,r in enumerate("AKQJT98765432")}
    if order[a] > order[b]:
        a, b = b, a
    if a == b:
        return a + b
    suited = "s" if c1.suit == c2.suit else "o"
    return a + b + suited

# --- Extra helpers for UI modules ---

ORDER_HIGH = {r:i for i,r in enumerate("AKQJT98765432")}

def rank_order_key(r: str) -> int:
    return ORDER_HIGH[r]

def classify_flop(cards: List[Card]) -> dict:
    """Classify flop texture for general c-bet heuristics."""
    assert len(cards) == 3
    ranks = sorted([c.val for c in cards], reverse=True)  # numeric 14..2
    suits = [c.suit for c in cards]
    unique_suits = len(set(suits))
    paired = (ranks[0]==ranks[1]) or (ranks[1]==ranks[2]) or (ranks[0]==ranks[2])
    monotone = unique_suits == 1
    two_tone = unique_suits == 2
    rainbow = unique_suits == 3
    # Connectivity / straightiness
    uniq_vals = sorted(set(ranks), reverse=True)
    # Ace-low consideration not needed for connectivity metric
    gaps = [uniq_vals[i]-uniq_vals[i+1] for i in range(len(uniq_vals)-1)]
    max_gap = max(gaps) if gaps else 0
    high = max(ranks)
    low = min(ranks)
    has_ace = 14 in ranks
    summary = {
        "paired": paired,
        "monotone": monotone,
        "two_tone": two_tone,
        "rainbow": rainbow,
        "max_gap": max_gap,
        "high_rank": high,
        "low_rank": low,
        "has_ace": has_ace
    }
    # Heuristic bucket
    # Dry boards: rainbow, unpaired, big gap, A-high dry, K83r, A72r, Q52r
    dry = (rainbow and (not paired) and max_gap >= 3)
    # Dynamic boards: two-tone or monotone or connected
    connected = (max_gap <= 1)  # e.g., T98, 765
    dynamic = two_tone or monotone or connected or paired
    # High vs low boards
    high_board = high >= 13  # A/K/Q present
    low_board = high <= 11   # max is J or below
    texture = "Dry" if dry else "Dynamic" if dynamic else "Neutral"
    summary["bucket"] = texture
    summary["board_class"] = "High" if high_board else "Low" if low_board else "Mid"
    return summary
