#fetching data from the fantasy premier league official API

import requests
import pandas as pd
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


BASE_URL = "https://fantasy.premierleague.com/api"
REQUEST_TIMEOUT = (15, 30)
session = requests.Session()
retry = Retry(
    total=2,
    connect=2,
    read=2,
    status=2,
    backoff_factor=0.5,
    status_forcelist=(429, 500, 502, 503, 504),
    allowed_methods=("GET",),
)
session.mount("https://", HTTPAdapter(max_retries=retry))


def get_json(url):
    """Fetch JSON with finite connect/read timeouts and useful HTTP errors."""
    response = session.get(url, timeout=REQUEST_TIMEOUT)
    response.raise_for_status()
    return response.json()


req = get_json(f"{BASE_URL}/bootstrap-static/")
players_info = pd.DataFrame(req["elements"])[["id", "web_name", "team"]]
team_info = pd.DataFrame(req["teams"])[["id", "name"]]
player_by_id = players_info.set_index("id").to_dict("index")

# Train only on completed gameweeks.

completed_gameweeks = [event["id"] for event in req["events"] if event["finished"]]
all_fixtures = get_json(f"{BASE_URL}/fixtures/")
fixtures_by_gameweek = {}
for fixture in all_fixtures:
    event_id = fixture.get("event")
    if event_id in completed_gameweeks:
        fixtures_by_gameweek.setdefault(event_id, []).append(fixture)


def fixtures_by_team(fixtures, gw):
    """Keeping all fixtures for a team so blank and double GWs are identifiable."""
    result = {}
    for fixture in fixtures:
        result.setdefault((fixture["team_h"], gw), []).append(
            {
                "opponent": fixture["team_a"],
                "difficulty": fixture["team_h_difficulty"],
                "homeAway": 1,
            }
        )
        result.setdefault((fixture["team_a"], gw), []).append(
            {
                "opponent": fixture["team_h"],
                "difficulty": fixture["team_a_difficulty"],
                "homeAway": 0,
            }
        )
    return result


rows = []
for gw in completed_gameweeks:
    print(f"Fetching completed gameweek {gw}...")
    live = get_json(f"{BASE_URL}/event/{gw}/live/")
    fixture_map = fixtures_by_team(fixtures_by_gameweek.get(gw, []), gw)

    for player in live["elements"]:
        player_info = player_by_id.get(player["id"])
        if player_info is None:
            continue

        team_id = player_info["team"]
        team_fixtures = fixture_map.get((team_id, gw), [])

        
        if len(team_fixtures) != 1:
            continue

        fixture = team_fixtures[0]
        stats = player["stats"]
        rows.append(
            {
                "player_id": player["id"],
                "player_name": player_info["web_name"],
                "team_id": team_id,
                "gw": gw,
                "goal": stats.get("goals_scored", 0),
                "XG": stats.get("expected_goals", 0),
                "XA": stats.get("expected_assists", 0),
                "assists": stats.get("assists", 0),
                "CS": stats.get("clean_sheets", 0),
                "save": stats.get("saves", 0),
                "Gc": stats.get("goals_conceded", 0),
                "Defcon": stats.get("defensive_contribution", 0),
                "total_points": stats.get("total_points", 0),
                "opponent_id": fixture["opponent"],
                "difficulty": fixture["difficulty"],
                "homeAway": fixture["homeAway"],
            }
        )

df = pd.DataFrame(rows)
if not df.empty:
    df = df.sort_values(["player_id", "gw"]).reset_index(drop=True)


