import streamlit as st
import random, json, os
import pandas as pd
from typing import List, Tuple
from poker_engine import Card, parse_card, evaluate_5, evaluate_best, hand_label, new_deck, monte_carlo_equity, RFI_RANGES, normalize_hand_label, HAND_LABELS, classify_flop, rank_order_key

st.set_page_config(page_title="Poker Trainer Pro", page_icon="🃏", layout="wide")

# Store spaced-repetition file next to this script
SPACED_PATH = os.path.join(os.path.dirname(__file__), "poker_spaced.json")

def load_spaced():
    if os.path.exists(SPACED_PATH):
        try:
            with open(SPACED_PATH, "r") as f:
                return json.load(f)
        except:
            pass
    return {}

def save_spaced(d):
    os.makedirs(os.path.dirname(SPACED_PATH), exist_ok=True)
    with open(SPACED_PATH, "w") as f:
        json.dump(d, f)

st.title("🃏 Poker Trainer — Pro Mode")
st.caption("A complete skill stack for Texas Hold’em: fundamentals → intuition → range discipline → board reading.")

# ===== TABS =====
tab0, tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs([
    "Overview",
    "Hand Rank Drill",
    "Equity Guess",
    "Quick Evaluator",
    "Preflop Range (Spaced)",
    "Range Matrix",
    "3‑Bet Quiz",
    "Board Texture Lab",
])

# ---- Overview ----
with tab0:
    st.subheader("Your Learning Path to Proficient Play")
    st.markdown("""
**1) Hand Rank Drill** — Train instant recognition of 5‑card categories and tie‑breakers.  
**2) Quick Evaluator** — Practice converting 5–7 cards into a best‑5 hand; learn showdowns.  
**3) Equity Guess** — Build intuition for all streets; compare your guess to Monte Carlo.  
**4) Preflop Range (Spaced)** — Lock in open‑raising discipline by position with spaced repetition.  
**5) Range Matrix** — Visualize entire preflop charts as a 13×13 grid (customizable).  
**6) 3‑Bet Quiz** — Learn value vs light 3‑betting by position (vs open).  
**7) Board Texture Lab** — Classify flops (dry/dynamic/paired/monotone) and get c‑bet heuristics.

**Recommended order per session (25–35 min):**
1. Warm‑up: Hand Rank Drill (3–5 min)  
2. Accuracy: Quick Evaluator (3 min)  
3. Intuition: Equity Guess (10 min)  
4. Discipline: Preflop RFI Spaced (5–10 min)  
5. Strategy: 3‑Bet Quiz (5 min)  
6. Reading boards: Texture Lab (5 min)

> Tip: Do short daily reps. Consistency beats marathons.
""")
    with st.expander("What each module teaches and how it maps to real hands"):
        st.markdown("""
- **Hand Rank Drill** → Fast, correct showdown thinking; prevents misreads under pressure.  
- **Quick Evaluator** → Habit of always seeing the **best five** (a critical live skill).  
- **Equity Guess** → Table decisions are equity trades; this builds your “price sense.”  
- **Preflop Range (Spaced)** → Most leaks start preflop. Spaced repetition cements correct opens.  
- **Range Matrix** → A full‑board view keeps you from cherry‑picking hands; it forces structure.  
- **3‑Bet Quiz** → Position vs position dynamics; understanding value vs bluff 3‑bets.  
- **Board Texture Lab** → Adapts your c‑bet sizes/frequencies to flop types (dry vs dynamic).  
        """)

# ---- Hand Rank Drill ----
with tab1:
    st.subheader("Hand Rank Drill")
    cols = st.columns(3)
    rounds = cols[0].number_input("Rounds", 1, 100, 10, step=1)
    if "hrd_score" not in st.session_state:
        st.session_state.hrd_score = 0
        st.session_state.hrd_round = 0
    if "hrd_current" not in st.session_state or st.button("Deal New Hand"):
        deck = new_deck()
        random.shuffle(deck)
        hand = deck[:5]
        st.session_state.hrd_current = [str(c) for c in hand]
        st.session_state.hrd_answer = evaluate_5(hand)

    st.write("**Hand:**", " ".join(st.session_state.hrd_current))
    cat_options = {
        "High Card":0, "One Pair":1, "Two Pair":2, "Three of a Kind":3, "Straight":4,
        "Flush":5, "Full House":6, "Four of a Kind":7, "Straight Flush":8
    }
    pick = st.radio("Pick the category:", list(cat_options.keys()), horizontal=True, index=0, key="hrd_radio")
    if st.button("Submit"):
        chosen = cat_options[pick]
        actual = st.session_state.hrd_answer[0]
        if chosen == actual:
            st.success(f"Correct! {hand_label(st.session_state.hrd_answer)}")
            st.session_state.hrd_score += 1
        else:
            st.error(f"Not quite. It was **{hand_label(st.session_state.hrd_answer)}**.")
        st.session_state.hrd_round += 1

    st.metric("Score", f"{st.session_state.hrd_score}/{max(1, st.session_state.hrd_round)}")

# ---- Equity Guess ----
with tab2:
    st.subheader("Equity Guess Trainer")
    c1, c2, c3 = st.columns(3)
    n_opp = c1.slider("Opponents", 1, 6, 2)
    street = c2.selectbox("Street", ["preflop","flop","turn","river"], index=0)
    trials = c3.slider("Simulations (Monte Carlo)", 200, 10000, 3000, step=200)

    if "eq_scenario" not in st.session_state or st.button("New Scenario"):
        deck = new_deck()
        random.shuffle(deck)
        hero = [deck.pop(), deck.pop()]
        board_len = {"preflop":0, "flop":3, "turn":4, "river":5}[street]
        board = [deck.pop() for _ in range(board_len)]
        st.session_state.eq_scenario = {
            "hero":[str(x) for x in hero],
            "board":[str(x) for x in board],
            "n_opp": n_opp
        }

    s = st.session_state.eq_scenario
    st.write("**Hero:**", " ".join(s["hero"]))
    if s["board"]:
        st.write("**Board:**", " ".join(s["board"]))
    else:
        st.write("**Board:** (preflop)")

    guess = st.slider("Your equity guess (%)", 0.0, 100.0, 50.0, step=0.1)
    if st.button("Run Simulation"):
        hero = [parse_card(c) for c in s["hero"]]
        board = [parse_card(c) for c in s["board"]]
        win, tie, lose = monte_carlo_equity(hero, board, n_opponents=n_opp, trials=trials)
        equity = 100*(win + tie)
        st.write(f"**Result:** Win {100*win:.1f}% | Split {100*tie:.1f}% | Lose {100*lose:.1f}%")
        diff = abs(equity - guess)
        st.write(f"**Your guess**: {guess:.1f}% | **Actual**: {equity:.1f}% | **Error**: {diff:.1f} pts")
        if diff <= 3:
            st.success("🔥 Excellent read!")
        elif diff <= 8:
            st.info("👍 Solid estimate.")
        else:
            st.warning("🤔 Keep practicing—try to visualize ranges more precisely.")

# ---- Quick Evaluator ----
with tab3:
    st.subheader("Quick Hand Evaluator")
    st.caption("Enter 5–7 cards like `Ah Kd Qc Jh Ts 9c 3d` (spaces or commas).")
    text = st.text_input("Cards (5–7):", value="Ah Kd Qc Jh Ts")
    if st.button("Evaluate"):
        parts = text.replace(","," ").split()
        try:
            cards = [parse_card(p) for p in parts]
            if len(cards) < 5 or len(cards) > 7:
                st.error("Please enter between 5 and 7 cards.")
            else:
                rank, best5 = evaluate_best(cards)
                best5_sorted = sorted(best5, reverse=True)
                st.write("**Best 5:**", " ".join(map(str, best5_sorted)))
                st.write("**Category:**", hand_label(rank))
                st.write("**Tiebreak:** primary", rank[1], "kickers", rank[2])
        except Exception as e:
            st.error(f"Error: {e}")

# ---- Preflop Range (Spaced) ----
with tab4:
    st.subheader("Preflop Open Raise Quiz (RFI)")
    st.caption("Pick a position. You'll be shown random hands; answer whether it's an **open raise**.")
    pos = st.selectbox("Position", ["UTG","MP","CO","BTN","SB","BB"], index=2)

    st.markdown("**Chart preview (rough baseline):**")
    st.write(sorted(list(RFI_RANGES[pos]))[:50], "...")
    spaced = load_spaced()

    def sample_hand():
        deck = new_deck()
        random.shuffle(deck)
        c1, c2 = deck[0], deck[1]
        return c1, c2

    if "rfi_current" not in st.session_state or st.button("New Hand"):
        c1, c2 = sample_hand()
        st.session_state.rfi_current = [str(c1), str(c2)]

    st.write("**Hand:**", " ".join(st.session_state.rfi_current))
    is_open = st.radio("Open raise here?", ["Yes","No"], horizontal=True)

    if st.button("Check"):
        c1, c2 = [parse_card(x) for x in st.session_state.rfi_current]
        norm = normalize_hand_label(c1, c2)
        truth = norm in RFI_RANGES[pos]
        qkey = f"{pos}:{norm}"
        box = spaced.get(qkey, 1)

        if (is_open == "Yes") == truth:
            st.success(f"✅ Correct. {norm} is {'in' if truth else 'not in'} the {pos} RFI range.")
            spaced[qkey] = min(5, box+1)
        else:
            st.error(f"❌ Not quite. {norm} is {'in' if truth else 'not in'} the {pos} RFI range.")
            spaced[qkey] = 1

        save_spaced(spaced)

    st.markdown("**Your spaced repetition progress (by box):**")
    box_counts = {i:0 for i in range(1,6)}
    for _, b in spaced.items():
        if b in box_counts: box_counts[b] += 1
    st.write(box_counts)
    st.caption("Tip: Items move up a box on correct answers and reset to Box 1 on mistakes.")

# ---- Range Matrix ----
with tab5:
    st.subheader("Range Matrix (13×13)")
    st.caption("Visualize RFI charts as a matrix. Suited = lower triangle, Offsuit = upper, Pairs on diagonal.")
    pos = st.selectbox("Position for matrix", ["UTG","MP","CO","BTN","SB","BB"], index=2, key="mxpos")
    hands = RFI_RANGES[pos]
    ranks = list("AKQJT98765432")
    # Build grid labels
    data = []
    for r1 in ranks:
        row = []
        for r2 in ranks:
            if r1 == r2:
                label = r1+r2
            else:
                # top-right is offsuit (r1 as row high, r2 as col low)
                suited = "o" if ranks.index(r1) < ranks.index(r2) else "s"
                hi, lo = (r1, r2) if ranks.index(r1) < ranks.index(r2) else (r2, r1)
                label = hi+lo+suited
            row.append(1 if label in hands else 0)
        data.append(row)
    df = pd.DataFrame(data, index=ranks, columns=ranks)
    st.dataframe(df.style.background_gradient(axis=None, cmap="Greens"), height=500, use_container_width=True)
    st.caption("Cells with 1 = in range, 0 = out of range. (You can edit the source list to customize.)")

# ---- 3-Bet Quiz ----
# Minimal, illustrative ranges (BTN vs CO open, SB vs BTN open, BB vs CO/BTN). Tweak as desired.
THREEBET_RANGES = {
    ("BTN","CO"): {
        # Value
        "3B": set(["AA","KK","QQ","JJ","TT","AKs","AQs","AKo","KQs","AJs","KJs","QJs"]),
    },
    ("SB","BTN"): {
        "3B": set(["AA","KK","QQ","JJ","TT","99","AKs","AQs","AJs","ATs","KQs","KJs","QJs","AKo","AQo"]),
    },
    ("BB","CO"): {
        "3B": set(["AA","KK","QQ","JJ","TT","AKs","AQs","AJs","KQs","AKo","AQo"]),
    },
    ("BB","BTN"): {
        "3B": set(["AA","KK","QQ","JJ","TT","99","AKs","AQs","AJs","ATs","KQs","KJs","QJs","AKo","AQo","KQo"]),
    },
}

with tab6:
    st.subheader("3‑Bet Quiz (vs Open)")
    st.caption("Pick villain open position and your seat. Decide whether to **3‑bet** or **not**.")
    c1, c2 = st.columns(2)
    vs_pos = c1.selectbox("Villain opened from", ["CO","BTN","MP"], index=0)
    hero_pos = c2.selectbox("Hero position", ["BTN","SB","BB"], index=0)

    key = (hero_pos, vs_pos)
    if key not in THREEBET_RANGES:
        st.info("Sample ranges included for: BTN vs CO, SB vs BTN, BB vs CO, BB vs BTN. (Ask to add more!)")

    def pick_hand():
        d = new_deck()
        random.shuffle(d)
        return str(d[0]), str(d[1])

    if "tb_current" not in st.session_state or st.button("New Spot"):
        st.session_state.tb_current = list(pick_hand())

    st.write("**Your hand:**", " ".join(st.session_state.tb_current))
    choice = st.radio("Action vs open", ["3‑bet", "Not 3‑bet"], horizontal=True)

    if st.button("Check Decision"):
        c1h, c2h = [parse_card(x) for x in st.session_state.tb_current]
        norm = normalize_hand_label(c1h, c2h)
        in_range = key in THREEBET_RANGES and norm in THREEBET_RANGES[key]["3B"]
        if (choice == "3‑bet") == in_range:
            st.success(f"✅ Correct. {norm} **{ 'is' if in_range else 'is not' }** in the {hero_pos} vs {vs_pos} 3‑bet range.")
        else:
            st.error(f"❌ Not quite. {norm} **{ 'is' if in_range else 'is not' }** in that 3‑bet range.")
        # Simple coaching
        if key in THREEBET_RANGES:
            example = sorted(list(THREEBET_RANGES[key]["3B"]))[:20]
            st.caption(f"Sample 3‑bet hands here: {example} ...")

# ---- Board Texture Lab ----
with tab7:
    st.subheader("Board Texture Lab")
    st.caption("Enter a flop or generate one; get texture classification and c‑bet heuristics.")
    c1, c2 = st.columns(2)
    flop_input = c1.text_input("Flop (3 cards, e.g., Kd 8c 2h)", value="Kd 8c 2h")
    if c2.button("Random Flop"):
        d = new_deck()
        random.shuffle(d)
        flop = [str(d[0]), str(d[1]), str(d[2])]
        st.session_state.rand_flop = " ".join(flop)
    if "rand_flop" in st.session_state:
        st.info(f"Random flop: {st.session_state.rand_flop}")

    if st.button("Analyze Flop"):
        try:
            parts = flop_input.replace(","," ").split()
            if len(parts) != 3:
                st.error("Please enter exactly 3 cards.")
            else:
                flop = [parse_card(p) for p in parts]
                info = classify_flop(flop)
                st.write("**Texture:**", info["bucket"])
                st.write("**Board class:**", info["board_class"])
                st.write({
                    "paired": info["paired"],
                    "monotone": info["monotone"],
                    "two_tone": info["two_tone"],
                    "rainbow": info["rainbow"],
                    "max_gap": info["max_gap"],
                    "has_ace": info["has_ace"],
                    "high_rank": info["high_rank"],
                    "low_rank": info["low_rank"],
                })
                # Heuristic tips
                tips = []
                if info["bucket"] == "Dry":
                    tips += [
                        "Small c‑bet size often works (25–33%).",
                        "Overcards have good equity; ranges remain wide.",
                        "Avoid bloating with marginal hands; realize equity."
                    ]
                else:
                    tips += [
                        "Dynamic board: prefer larger sizing with strong value and good draws.",
                        "Be cautious with air; many turn cards change equities.",
                        "Consider protecting checks with medium strength hands."
                    ]
                if info["paired"]:
                    tips.append("Paired boards reduce combinations; consider polarized strategies.")
                if info["monotone"]:
                    tips.append("Monotone flops: nut advantage matters; watch blocker effects.")
                st.markdown("**Heuristics:**")
                for t in tips:
                    st.write("•", t)
        except Exception as e:
            st.error(f"Error: {e}")

st.divider()
st.markdown("Built for growth: add custom ranges, more positions, and import hand histories anytime.")
