from flask import Flask, request, render_template_string
from poker_engine import parse_card, evaluate_best, hand_label

app = Flask(__name__)

TPL = """
<!doctype html>
<title>Poker Trainer (Flask)</title>
<h2>Quick Hand Evaluator</h2>
<p>Enter 5–7 cards (e.g., Ah Kd Qc Jh Ts 9c 3d)</p>
<form method="post">
  <input name="cards" size="50" value="{{cards}}">
  <button type="submit">Evaluate</button>
</form>
{% if result %}
  <h3>Result</h3>
  <p><b>Best 5:</b> {{result.best5}}</p>
  <p><b>Category:</b> {{result.label}}</p>
  <p><b>Tiebreak:</b> primary {{result.primary}} kickers {{result.kickers}}</p>
{% endif %}
"""

@app.route("/", methods=["GET","POST"])
def index():
    cards = request.form.get("cards","Ah Kd Qc Jh Ts")
    result = None
    if request.method == "POST":
        try:
            parts = cards.replace(","," ").split()
            objs = [parse_card(p) for p in parts]
            rank, best5 = evaluate_best(objs)
            result = {
                "best5": " ".join(map(str, sorted(best5, reverse=True))),
                "label": hand_label(rank),
                "primary": rank[1],
                "kickers": rank[2]
            }
        except Exception as e:
            result = {"best5":"", "label": f"Error: {e}", "primary":[], "kickers":[]}
    return render_template_string(TPL, cards=cards, result=result)

if __name__ == "__main__":
    app.run(debug=True)
