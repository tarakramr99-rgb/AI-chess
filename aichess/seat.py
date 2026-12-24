"""A model sits in your seat. It sees what your screen shows and has the same buttons."""
import json
import threading

S, B = {"type": "string"}, {"type": "boolean"}


def _schema(**p):
    return {"type": "object", "properties": p, "required": list(p)}


ANSWER = _schema(action={"type": "string", "enum": ["answer", "confused"]}, text=S)
APPROVE = _schema(approve=B, note=S)
RATE = _schema(rating={"type": "string", "enum": ["clear", "unclear", "not_wanted"]}, comment=S,
               next_piece={"type": "string", "enum": ["", "pawn", "knight", "bishop", "rook", "queen", "king"]}, want_hint=B)
RECAP = _schema(recap=S)

SYSTEM = (
    "You are the deciding player in AI-chess. White (an AI) solves a coding problem by moving pieces, one at a time; you hold "
    "no pieces but steer: you answer the pawn's questions, judge moves, and allow or refuse commands and the final run. The "
    "goal is checkmate (the program passes every check) in few moves that you truly understand. Play as yourself. Afterwards "
    "you must explain how the finished program works, and you are scored on that and on how well you steered, not on "
    "agreeing. Keep every text short. ")
TURN = {
    "awaiting_answer": ("A pawn asks you a question. Answer it, or use confused if you do not understand it.", ANSWER),
    "awaiting_approval": ("White wants to run this. Allow it, or refuse with a note saying what should change.", APPROVE),
    "awaiting_rating": (
        "Judge the last move. clear = understood; unclear = explain it again; not_wanted = this is not what you want, say why. "
        "Leave comment empty if you have nothing useful to add. next_piece may name the piece White must move next (king = do "
        "the final run); leave it empty to let White choose. want_hint shows the engine's best moves but costs score.", RATE),
}


def _view(g, hint):
    v = g.view()
    m = v["moves"][-1]
    t = g.brief() + "\nSCREEN: score %s, mate in %s, White may next move: %s" % (v["eval"], v["mate_in"], ", ".join(v["legal"]))
    t += "\nLAST MOVE IN FULL: " + json.dumps({k: m[k] for k in ("piece", "why", "explanation", "expected", "args", "output")})
    graded = next((x["advice"] for x in reversed(v["moves"]) if x.get("advice")), None)
    if graded:
        t += "\nENGINE'S LATEST GRADE: %s: %s" % (graded["quality"], graded["comment"])
        if hint:
            t += "\nHINT: " + json.dumps(graded["best_moves"])
    return t


def turn(g, refusals):
    """Make one decision. Returns the number of times the king was refused."""
    st = g.s["status"]
    say, schema = TURN[st]
    r = g.ask("judge", SYSTEM + say, _view(g, False), schema)
    if st == "awaiting_rating" and r["want_hint"]:
        g.hint()
        r = g.ask("judge", SYSTEM + say + " You have taken the hint.", _view(g, True), schema)
    if g.s["stopped"]:
        return refusals
    if st == "awaiting_answer":
        # one second explanation, then it must answer
        if r["action"] == "confused" and not g.s["moves"][-1]["reexplained"]:
            g.confused(r["text"])
        else:
            g.answer(r["text"].strip() or "You choose.")
    elif st == "awaiting_approval":
        king = g.s["moves"][-1]["piece"] == "king"
        ok = r["approve"] or king and (refusals >= 2 or g.legal() == ["king"])  # no endless refusing
        g.approve(ok, r["note"])
        refusals += king and not ok
    else:
        g.rate(r["rating"], r["comment"], r["next_piece"])
    return refusals


def run(g):
    """Play until the game ends, fails or is stopped. `g` must be a sync game."""
    refusals = 0
    try:
        if g.s["status"] in ("thinking", "error"):
            g.go()
        while not g.s["stopped"] and g.s["status"] in TURN:
            refusals = turn(g, refusals)
        if g.s["status"] in ("checkmate", "stalemate") and not g.s["stopped"]:
            g.join()
            r = g.ask("judge", SYSTEM + "The game is over. In your own words, how does the finished program work? 2-5 sentences.",
                      g.brief(), RECAP)
            g.recap(r["recap"])
            g.join()
    except Exception as e:
        with g.lock:
            if g.s["result"]:
                g.s["result"]["review_error"] = str(e)
            else:
                g.s.update(status="error", error=str(e))
            g.save()


def start(g):
    t = threading.Thread(target=run, args=(g,), daemon=True)
    t.start()
    return t
