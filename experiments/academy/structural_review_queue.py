"""Generate review candidates, not certified classifications."""
import json
from collections import Counter
from experiments.academy.automated_structural_screen import screen, ROOT

def queue(root=ROOT):
    report = screen(root)
    register = json.loads((root / "docs/structural-consolidated-register-2026-12-22.json").read_text())
    decisions = {(c["country"], c["division"], c["club"]): c for c in register["clubs"]}
    output = []
    for league in report["leagues"]:
        for club in league["clubs"]:
            key = league["country"], league["division"], club["club"]
            history = club["observations"]
            stages = Counter(x["stage"] for x in history)
            # Never combine regular and playoff ranks or infer TOP4 from rank.
            stage = max(stages, key=lambda s: (stages[s], s)) if stages else None
            rows = sorted((x for x in history if x["stage"] == stage), key=lambda x:x["season"])[-5:]
            recurrence = sum(x["rank"] <= 4 for x in rows)
            decision = decisions.get(key)
            output.append({"country":key[0],"division":key[1],"club":key[2],
                           "stage":stage,"seasons":len(rows),"top_four_observations":recurrence,
                           "review_priority": "approved_decision" if decision and decision["status"]=="user_approved" else "sporting_screen" if len(rows)==5 and recurrence>=4 else "standard",
                           "recorded_top":decision["top"] if decision else None,
                           "certified":False,"activation":False})
    return {"schema":"structural-review-queue-v1","production_activation":False,"clubs":output}

if __name__ == "__main__":
    print(json.dumps(queue(), ensure_ascii=False, indent=2))
