import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.multioutput import MultiOutputRegressor

from requestAPI import df, team_info

if df.empty:
    raise RuntimeError("The API returned no completed single-fixture gameweek data.")


# Feature engineering for stage 1
data = df.copy()
data = data.sort_values(["player_id", "gw"]).reset_index(drop=True)

form_cols = ["goal", "XG", "XA", "assists", "CS", "save", "Gc", "Defcon"]
feature_cols = [
    "XG_last5",
    "XA_last5",
    "goal_last5",
    "assists_last5",
    "Defcon_last5",
    "save_last5",
    "CS_last5",
    "opponent_id",
    "homeAway",
    "difficulty",
]
target_cols = ["target_xG", "target_xA", "target_Xdefcon", "target_Xsave", "target_Xcs"]

# API stats can arrive as strings; converting them before rolling averages.
numeric_cols = form_cols + ["opponent_id", "homeAway", "difficulty"]
data[numeric_cols] = data[numeric_cols].apply(pd.to_numeric, errors="coerce")

for col in form_cols:
    data[f"{col}_last5"] = data.groupby("player_id")[col].transform(
        lambda values: values.rolling(window=5, min_periods=1).mean()
    )

# Shift each player_id's data upward - next match stats become the target
data["target_xG"] = data.groupby("player_id")["XG"].shift(-1)
data["target_xA"] = data.groupby("player_id")["XA"].shift(-1)
data["target_Xdefcon"] = data.groupby("player_id")["Defcon"].shift(-1)
data["target_Xsave"] = data.groupby("player_id")["save"].shift(-1)
data["target_Xcs"] = data.groupby("player_id")["CS"].shift(-1)


# Final cleaned dataset (drop rows without targets)
training_data = data.dropna(subset=feature_cols + target_cols).reset_index(drop=True)
if len(training_data) < 7:
    raise RuntimeError(
        f"Only {len(training_data)} usable training rows were returned; "
        "the model needs more completed gameweek data."
    )


# ---------------------------------dataset ready------------------------------------------

# training
X = training_data[feature_cols]
y = training_data[target_cols]


Rfmodel = MultiOutputRegressor(
    RandomForestRegressor(n_estimators=100, random_state=42, n_jobs=-1)
)
Rfmodel.fit(X, y)


def predict_next_match(
    model, player_data, player_id, opponent_id, home_away, difficulty
):
    player_rows = player_data[player_data["player_id"] == player_id]
    if player_rows.empty:
        raise ValueError(
            "No completed single-fixture history was found for that player."
        )

    latest = player_rows.iloc[-1]
    prediction_features = pd.DataFrame(
        [
            {
                "XG_last5": latest["XG_last5"],
                "XA_last5": latest["XA_last5"],
                "goal_last5": latest["goal_last5"],
                "assists_last5": latest["assists_last5"],
                "Defcon_last5": latest["Defcon_last5"],
                "save_last5": latest["save_last5"],
                "CS_last5": latest["CS_last5"],
                "opponent_id": opponent_id,
                "homeAway": home_away,
                "difficulty": difficulty,
            }
        ],
        columns=feature_cols,
    )
    prediction = model.predict(prediction_features)
    return pd.DataFrame(prediction, columns=target_cols)


def unique_id_for_name(frame, name_column, value_column, name):
    matches = frame.loc[
        frame[name_column].astype(str).str.casefold() == name.casefold(), value_column
    ].drop_duplicates()
    if len(matches) == 0:
        raise ValueError(f"No match found for '{name}'. Use the exact displayed name.")
    if len(matches) > 1:
        raise ValueError(f"'{name}' is ambiguous. Use a more specific player name.")
    return int(matches.iloc[0])


def main():
    print("THIS MODEL ONLY USES THIS SEASON's COMPLETED GAMEWEEKS")
    player_name = input("Enter the player name according to FPL display name: ").strip()
    opponent_name = input("Enter the opponent team name: ").strip()
    home_away_text = input("Home or away (H/A): ").strip().casefold()
    difficulty_text = input("Fixture difficulty (1-5): ").strip()

    if home_away_text not in {"h", "a"}:
        raise ValueError("Home/away must be H or A.")
    try:
        difficulty = int(difficulty_text)
    except ValueError as exc:
        raise ValueError("Difficulty must be an integer from 1 to 5.") from exc
    if difficulty not in range(1, 6):
        raise ValueError("Difficulty must be an integer from 1 to 5.")

    player_id = unique_id_for_name(data, "player_name", "player_id", player_name)
    opponent_id = unique_id_for_name(team_info, "name", "id", opponent_name)
    home_away = 1 if home_away_text == "h" else 0

    result = predict_next_match(
        Rfmodel, data, player_id, opponent_id, home_away, difficulty
    )
    print("\nPredicted stats:")
    print(result.to_string(index=False))


if __name__ == "__main__":
    main()
