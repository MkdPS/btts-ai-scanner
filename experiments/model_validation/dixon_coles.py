"""Research-only Dixon–Coles low-score correction and fixed temporal weighting.

The underlying attack/defence intensities are the existing regularized
venue-specific Poisson model, not the original joint DC maximum-likelihood
team-rating estimation. Fit only the low-score dependence parameter on past
predictions; compare on exactly the earlier BTTS pilot's eligible population.
"""
import argparse
import json
from collections import Counter
from datetime import date
from itertools import groupby
from math import exp, isfinite, log
from pathlib import Path

from app.engine import btts_probability
from app.historical_stats import build_team_history, btts_inputs
from experiments.model_validation.chronological import (
    TRAIN_END, TEST_END, THRESHOLD, calibrated, clean_archive,
    fit_calibration, market_venue_rate, metrics,
)
from experiments.model_validation.pilot import LEAGUES as PILOT_LEAGUES, smooth

HALF_LIFE_DAYS = 90
PRIOR_MATCHES = 5
RHO_GRID = tuple(i/1000 for i in range(-250,251))
EPS = 1e-6


def time_weight(old_day, target_day):
    age = (date.fromisoformat(target_day)-date.fromisoformat(old_day)).days
    if age <= 0:
        raise ValueError("A feature must precede the target by at least one calendar day")
    return 2**(-age/HALF_LIFE_DAYS)


def regularized_lambdas(inputs, home, away, league_home, league_away):
    if min(league_home,league_away)<=0:
        return None
    hn,an=home["home"]["matches"],away["away"]["matches"]
    return (smooth(inputs["attack_home"],hn,league_home)*smooth(inputs["defence_away"],an,league_home)/league_home,
            smooth(inputs["attack_away"],an,league_away)*smooth(inputs["defence_home"],hn,league_away)/league_away)


def recency_lambdas(match, prior, league_home, league_away):
    """Decay only venue observations, same league priors and five pseudo matches."""
    hv=[r for r in prior if r["home_team_id"]==match["home_team_id"]]
    av=[r for r in prior if r["away_team_id"]==match["away_team_id"]]
    if min(len(hv),len(av))<5 or min(league_home,league_away)<=0:
        return None
    def means(rows, pl):
        weights=[time_weight(r["date"],match["date"]) for r in rows]
        denominator=sum(weights)+PRIOR_MATCHES
        return tuple((sum(w*r[key] for w,r in zip(weights,rows))+PRIOR_MATCHES*prior_mean)/denominator
                     for key,prior_mean in (("score_home",pl[0]),("score_away",pl[1])))
    home_scored,home_conceded=means(hv,(league_home,league_away))
    away_conceded,away_scored=means(av,(league_home,league_away))
    return (home_scored*away_conceded/league_home,away_scored*home_conceded/league_away)


def effective_rho(lh, la, rho):
    """Keep all four correction factors positive even for unusual intensities.

    Clipping depends only on the two available predicted rates, never on result.
    It is reported separately so this variant is not misrepresented as the
    unconstrained standard Dixon–Coles model.
    """
    if any(not isfinite(x) or x<=0 for x in (lh,la)) or not isfinite(rho):
        raise ValueError("Low-score correction requires positive finite rates")
    bound_lower=max((EPS-1)/lh,(EPS-1)/la)
    bound_upper=min(1-EPS,(1-EPS)/(lh*la))
    return max(bound_lower,min(bound_upper,rho))


def tau(h,a,lh,la,rho):
    rho=effective_rho(lh,la,rho)
    if (h,a)==(0,0): return 1-lh*la*rho
    if (h,a)==(0,1): return 1+lh*rho
    if (h,a)==(1,0): return 1+la*rho
    if (h,a)==(1,1): return 1-rho
    return 1.


def btts_probability_dc(lh,la,rho=0.):
    """The only adjusted BTTS cell is 1–1; all other BTTS cells unchanged."""
    r=effective_rho(lh,la,rho)
    p=(1-exp(-lh))*(1-exp(-la))-r*lh*la*exp(-lh-la)
    if not -1e-12<=p<=1+1e-12:
        raise ValueError("Invalid corrected probability")
    return round(100*min(1,max(0,p)),2)


def fit_rho(train, lambda_key):
    """Fixed grid likelihood on the training cohort only, no test-set tuning."""
    if len(train)<100:
        return None
    low=[r for r in train if r["score_home"]<=1 and r["score_away"]<=1]
    if len(low)<30:
        return None
    # Terms outside the four low-score cells have tau=1; the independent
    # Poisson log-likelihood does not vary with rho for given intensities.
    def likelihood(rho):
        return sum(log(tau(r["score_home"],r["score_away"],*r[lambda_key],rho)) for r in low)
    return max(RHO_GRID,key=lambda r:(likelihood(r),-abs(r)))


def collect(archive, end=TEST_END):
    groups, exclusions=clean_archive(archive,end)
    rows=[]
    included=0
    for (league,season),games in sorted(groups.items()):
        team_days=Counter((r["date"],t) for r in games for t in (r["home_team_id"],r["away_team_id"]))
        if max(team_days.values())>1:
            exclusions["ambiguous_team_date_rows"]+=len(games); continue
        included+=len(games)
        flag={r["id"]:r["score_home"]>0 and r["score_away"]>0 for r in games}
        prior=[]
        for day,batch in groupby(sorted(games,key=lambda r:(r["date"],r["id"])),key=lambda r:r["date"]):
            batch=list(batch)
            if len(prior)>=30:
                hist=build_team_history(prior,{})
                teams=hist["teams"]
                league_home=sum(r["score_home"] for r in prior)/len(prior)
                league_away=sum(r["score_away"] for r in prior)/len(prior)
                base=sum(flag[r["id"]] for r in prior)/len(prior)
                for r in batch:
                    h,a=teams.get(r["home_team_id"]),teams.get(r["away_team_id"])
                    if not h or not a: continue
                    inp=btts_inputs(h,a,hist["league_average_goals_per_team_match"])
                    if not inp: continue
                    direct=market_venue_rate(r,prior,flag,base)
                    plain=regularized_lambdas(inp,h,a,league_home,league_away)
                    recent=recency_lambdas(r,prior,league_home,league_away)
                    if direct is None or plain is None or recent is None: continue
                    rows.append({"id":r["id"],"date":day,"league":league,"outcome":flag[r["id"]],
                                 "score_home":r["score_home"],"score_away":r["score_away"],
                                 "lambda_regular":plain,"lambda_recent":recent,
                                 "current":btts_probability(**inp),"league_rate":100*base,
                                 "venue_market_rate":direct,"smoothed_poisson":btts_probability_dc(*plain),
                                 "recent_poisson":btts_probability_dc(*recent)})
            prior.extend(batch)
    return rows,{"archive_rows":len(archive),"eligible_domestic_rows":included,"excluded":dict(exclusions)}


def evaluate(rows, train_end=TRAIN_END):
    train=[r for r in rows if r["date"]<=train_end]
    test=[dict(r) for r in rows if r["date"]>train_end]
    rho_regular=fit_rho(train,"lambda_regular")
    rho_recent=fit_rho(train,"lambda_recent")
    params=fit_calibration([(r["current"],r["outcome"]) for r in train])
    if None in (rho_regular,rho_recent,params):
        raise ValueError("Insufficient independent training rows")
    clipped={"dc_regular":0,"dc_recent":0}
    for r in test:
        for key,lambdas,rho in (("dc_regular",r["lambda_regular"],rho_regular),
                                ("dc_recent",r["lambda_recent"],rho_recent)):
            clipped[key]+=int(effective_rho(*lambdas,rho)!=rho)
            r[key]=btts_probability_dc(*lambdas,rho)
        r["calibrated_current"]=calibrated(r["current"],params)
    models=("current","league_rate","venue_market_rate","smoothed_poisson",
            "calibrated_current","recent_poisson","dc_regular","dc_recent")
    scopes={"all":test,"december":[r for r in test if r["date"]>="2026-12-01"],
            "outside_original_pilot":[r for r in test if r["league"] not in PILOT_LEAGUES]}
    return {"training_n":len(train),"test_leagues":len({r["league"] for r in test}),
            "rho_regular":rho_regular,"rho_recent":rho_recent,
            "test_clipped_rho_counts":clipped,"calibration_params":params,
            "scopes":{scope:{m:metrics(rs,m,True) for m in models} for scope,rs in scopes.items()}}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("archive",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    archive=json.loads(args.archive.read_text())
    rows,quality=collect(list(archive.values()) if isinstance(archive,dict) else archive)
    report={"protocol":"dixon-coles-correction-v1","train_end":TRAIN_END,"test_end":TEST_END,
            "threshold":THRESHOLD,"half_life_days":HALF_LIFE_DAYS,"prior_matches":PRIOR_MATCHES,
            "rho_grid":[-.25,.25,.001],"quality":quality,"btts":evaluate(rows),
            "notes":["Historical replay overlaps previous study, not a prospective trial.",
                     "Low-score correction applied to regularized venue Poisson, not full original team-strength model.",
                     "Only past calendar days within same league-season, fixed recency setting, training-only rho fits.",
                     "Identical eligible test match population across all comparators, no odds or xG.",
                     "No automatic production change or profitability claim."]}
    args.out.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({k:{x:m[x] for x in ("evaluated","selected","won","lost","hit_rate","brier","log_loss")}
                       for k,m in report["btts"]["scopes"]["all"].items()},indent=2))
    print("Quality:",quality,"Fitted rho:",report["btts"]["rho_regular"],report["btts"]["rho_recent"],
          "Clipped:",report["btts"]["test_clipped_rho_counts"])

if __name__=="__main__":
    main()
