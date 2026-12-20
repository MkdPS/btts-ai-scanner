"""Read-only statistical readiness of comparable strict prospective cohorts.

Intervals are descriptive binomial Wilson intervals; they assume independent
observations. Repeated clubs, fixtures or leagues can inflate precision. These
sample-size milestones are reporting guidance, never selection thresholds.
"""
from math import sqrt


def unknown(reason):
    return dict(status='unavailable',resolved=None,won=None,lost=None,pending=None,
                rate_pct=None,wilson_95=None,reason=reason)


def cohort(source_status, stats):
    if source_status!='ok' or not isinstance(stats,dict):
        return unknown('Source absente ou ancienne; ne pas assimiler à zéro.')
    keys=('selected','won','lost','pending','total')
    if any(type(stats.get(k)) is not int or stats[k]<0 for k in keys):
        return unknown('Comptages non vérifiables.')
    n,w,l,p,t=(stats[k] for k in keys)
    if w+l!=n or n+p!=t:
        return unknown('Comptages incompatibles.')
    rate=interval=None
    if n:
        z=1.96;f=w/n;d=1+z*z/n;c=(f+z*z/(2*n))/d;h=z*sqrt(f*(1-f)/n+z*z/(4*n*n))/d
        rate=round(100*f,2);interval=[round(100*max(0,c-h),2),round(100*min(1,c+h),2)]
    status='no_outcomes' if not n else 'insufficient' if n<100 else 'preliminary' if n<300 else 'review_required'
    return dict(status=status,resolved=n,won=w,lost=l,pending=p,rate_pct=rate,wilson_95=interval,
                remaining_to_preliminary=max(0,100-n),remaining_to_review=max(0,300-n))


def build(d1_ldem, d2, d1_top=None):
    d1=(d1_ldem.get('report') or {}).get('strict')
    d2methods=(d2.get('report') or {}).get('methods') or {}
    result={'ldem_d1':cohort(d1_ldem.get('status'),d1),
            'team_goal_d1':cohort((d1_top or {}).get('status'),((d1_top or {}).get('report') or {}).get('strict')),
            'ldem_d2':cohort(d2.get('status'),(d2methods.get('ldem') or {}).get('strict')),
            'team_goal_d2':cohort(d2.get('status'),(d2methods.get('team_goal') or {}).get('strict'))}
    return dict(schema='academy-validation-readiness-v1',cohorts=result,
                preliminary_sample=100,review_sample=300,profitability_validated=False,
                notes=['Uniquement les résultats de dossiers strictement admis avant coup d’envoi; ni proxy, ni dossier incomplet, ni résultat A-1 reclassé.',
                       '100 résultats: premier bilan indicatif; 300: revue de solidité, pas validation automatique. Intervalle Wilson 95 % indicatif sous hypothèse d’indépendance.',
                       'Une comparaison valide exige des cohortes distinctes, la couverture temporelle et par championnat, le contrôle des répétitions de clubs et des cotes réelles horodatées pour évaluer la rentabilité.'])
