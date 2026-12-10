"""
HOCKEY INDEX V11.6 — LIVE GAME-NIGHT ENGINE
- Interroge api-web.nhle.com/v1/score/now en < 1 seconde
- Si aucun match n'est LIVE/CRIT et que tous les FINAL du soir sont déjà à jour -> sortie propre (0 commit)
- Sinon calcule en temps réel Shot Map, xG Flow, Deserve-to-Win, Boxscore, Gardiens & Rosters complets
  via le modèle HGB xG entraîné (data/history/xg_model_*.pkl) -> data/v11_live.json
"""

import concurrent.futures
import json
import os
import pickle
import sys
from datetime import datetime, timezone

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v11_pbp_engine as eng

LIVE_OUT = os.path.join("data", "v11_live.json")


def load_xg_model():
    if os.path.exists(eng.XG_MODEL_PATH):
        try:
            with open(eng.XG_MODEL_PATH, "rb") as f:
                return pickle.load(f)
        except Exception as e:
            print(f"[LIVE-WARN] Failed to load pickled xG model: {e}")
    return None


def score_shots_live(df_shots: pd.DataFrame, model) -> pd.DataFrame:
    if df_shots.empty:
        return df_shots
    df = df_shots.copy()
    if model is not None:
        X = eng.build_xg_features(df)
        df["xg"] = np.clip(model.predict_proba(X)[:, 1], 0.002, 0.96).round(4)
    else:
        # Fallback spatial calibré si le modèle pickle n'a pas encore tourné
        dist = pd.to_numeric(df["dist"], errors="coerce").fillna(35.0).clip(1.0, 100.0)
        ang = np.radians(pd.to_numeric(df["angle"], errors="coerce").fillna(30.0).clip(0.0, 89.0))
        reb = pd.to_numeric(df["reb"], errors="coerce").fillna(0.0)
        rush = pd.to_numeric(df["rush"], errors="coerce").fillna(0.0)
        en = pd.to_numeric(df["is_en"], errors="coerce").fillna(0.0)
        logit = -0.85 - 0.068 * dist - 0.85 * np.sin(ang) + 0.95 * reb + 0.45 * rush + 2.4 * en
        df["xg"] = np.clip(1.0 / (1.0 + np.exp(-logit)), 0.005, 0.92).round(4)
    return df


def main():
    os.makedirs("data", exist_ok=True)
    score_now = eng.get_json("https://api-web.nhle.com/v1/score/now", retries=2, timeout=15)
    if not score_now or "games" not in score_now:
        print("[LIVE] Scoreboard unavailable.")
        return

    slate_date = str(score_now.get("currentDate") or "")
    all_games = [g for g in score_now.get("games", []) if g.get("gameType") in (2, 3)]

    active_games = [g for g in all_games if g.get("gameState") in ("LIVE", "CRIT", "FINAL", "OFF")]
    live_cnt = sum(1 for g in active_games if g.get("gameState") in ("LIVE", "CRIT"))

    # Vérifier si on peut sortir sans rien écrire (aucun match live et tous les matchs terminés déjà publiés)
    prev_doc = {}
    if os.path.exists(LIVE_OUT):
        try:
            with open(LIVE_OUT, "r", encoding="utf-8") as f:
                prev_doc = json.load(f)
        except Exception:
            prev_doc = {}

    prev_final_ids = {
        int(c["gid"]) for c in prev_doc.get("games", [])
        if c.get("state") in ("FINAL", "OFF")
    }
    cur_final_ids = {
        int(g["id"]) for g in active_games
        if g.get("gameState") in ("FINAL", "OFF")
    }
    prev_live_cnt = int(prev_doc.get("live_count") or 0)

    if live_cnt == 0 and prev_live_cnt == 0 and cur_final_ids.issubset(prev_final_ids) and prev_doc.get("date") == slate_date:
        print(f"[LIVE] No live games and all {len(cur_final_ids)} finals already synced for {slate_date}. Skipping.")
        return

    model = load_xg_model()

    def build_live_card(g):
        gid = int(g["id"])
        pbp = eng.get_json(f"https://api-web.nhle.com/v1/gamecenter/{gid}/play-by-play", retries=2, timeout=15)
        if not pbp:
            return None
        shots, stints = eng.parse_single_game(gid, pbp_override=pbp)
        df_sh = pd.DataFrame(shots) if shots else pd.DataFrame()
        df_st = pd.DataFrame(stints) if stints else pd.DataFrame()
        df_sh = score_shots_live(df_sh, model)
        st_xg = eng.attach_xg_to_stints(df_sh, df_st) if not df_st.empty else pd.DataFrame()
        oi_map = eng.compute_game_onice_map(st_xg) if not st_xg.empty else {}
        g_meta = {
            "gid": gid,
            "date": str(g.get("gameDate") or slate_date),
            "home": (g.get("homeTeam") or {}).get("abbrev", ""),
            "away": (g.get("awayTeam") or {}).get("abbrev", ""),
        }
        return eng.build_single_postgame_card_v3(g_meta, df_sh, oi_map.get(gid, {}), st_xg, pbp_override=pbp)

    cards = []
    if active_games:
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
            for c in ex.map(build_live_card, active_games):
                if c:
                    cards.append(c)
    # Mettre les matchs LIVE en premier, puis FINAL
    cards.sort(key=lambda c: (0 if c.get("state") in ("LIVE", "CRIT") else 1, c["gid"]))

    upcoming = [
        {
            "gid": int(g["id"]),
            "away": (g.get("awayTeam") or {}).get("abbrev", ""),
            "home": (g.get("homeTeam") or {}).get("abbrev", ""),
            "startUTC": str(g.get("startTimeUTC") or ""),
        }
        for g in all_games if g.get("gameState") in ("FUT", "PRE")
    ]

    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out = {
        "schema_v": eng.POSTGAME_SCHEMA_V,
        "updated_utc": now_utc,
        "date": slate_date,
        "live_count": live_cnt,
        "active_count": len(cards),
        "upcoming": upcoming,
        "games": cards,
    }
    with open(LIVE_OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))

    print(f"[LIVE] Updated {LIVE_OUT} | date={slate_date} | live={live_cnt} | total_active={len(cards)} | upcoming={len(upcoming)}")


if __name__ == "__main__":
    main()
