"""Free/public football data-source registry for the dashboard.

Only PitchAPI is currently wired into the live prediction pipeline. OpenFootball
and StatsBomb Open Data are tracked as free research/validation datasets; they
must not be treated as live fixture feeds or mixed into predictions until
competition and team identifiers have been reconciled.
"""
from .config import settings


def get_data_sources() -> dict:
    pitchapi_connected = bool(settings.pitchapi_api_key)
    return {
        "policy": {
            "paid_sources_allowed": False,
            "xg_used": False,
            "note": "Aucune source payante n'est appelée. Une source publique non raccordée ne contribue pas aux sélections."
        },
        "sources": [
            {
                "id": "pitchapi",
                "name": "PitchAPI",
                "category": "football_api",
                "access": "free_plan_existing_account",
                "role": "fixtures_live_events_and_match_history",
                "pipeline_status": "active" if pitchapi_connected else "not_configured",
                "contributes_to_predictions": pitchapi_connected,
                "limitations": [
                    "Couverture et quotas dépendants du plan et des compétitions",
                    "Les sélections First Half et Late Goal restent bloquées si l'historique d'événements est incomplet"
                ]
            },
            {
                "id": "openfootball",
                "name": "OpenFootball",
                "category": "open_dataset",
                "access": "public_open_data",
                "role": "historical_results_cross_check",
                "pipeline_status": "catalogued_not_connected",
                "contributes_to_predictions": False,
                "url": "https://github.com/openfootball",
                "limitations": [
                    "Pas de flux live",
                    "Couverture variable selon les compétitions",
                    "Raccordement des équipes et saisons requis avant tout usage prédictif"
                ]
            },
            {
                "id": "statsbomb_open_data",
                "name": "StatsBomb Open Data",
                "category": "open_event_dataset",
                "access": "public_open_data",
                "role": "event_level_research_and_model_validation",
                "pipeline_status": "catalogued_not_connected",
                "contributes_to_predictions": False,
                "url": "https://github.com/statsbomb/open-data",
                "limitations": [
                    "Échantillon limité à certaines compétitions et saisons",
                    "Pas de couverture mondiale ni de flux live",
                    "Format et identifiants distincts de PitchAPI"
                ]
            }
        ]
    }
