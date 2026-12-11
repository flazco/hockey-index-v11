"""
HOCKEY INDEX V11.7 — LIVE GAME-NIGHT ENGINE (ENRICHED)
- Interroge api-web.nhle.com/v1/score/now en < 1 seconde
- Si aucun match n'est LIVE/CRIT et que tous les FINAL du soir sont déjà à jour -> sortie propre (0 commit)
- Sinon calcule en temps réel Shot Map, xG Flow, Deserve-to-Win, Boxscore, Gardiens & Rosters complets
  + enrichit TOI patineurs, PP X/Y, Hits/Blocks/Giveaways/Takeaways et issue exacte des tirs (SAVE/POST/BAR/WIDE)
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
LIVE_ENRICH_V = 2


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


def _norm_name(s: str) -> str:
    return " ".join(str(s or "").strip().lower().split())


def _short_key(name: str):
    parts = [p for p in str(name or "").replace(".", " ").strip().lower().split() if p]
    if len(parts) < 2:
        return None
    return (parts[0][0], parts[-1])


def _parse_int(val, default=0) -> int:
    try:
        return int(float(val))
    except Exception:
        return default


def _build_pbp_shot_outcomes(pbp: dict):
    """Extrait l'issue exacte (SAVE, POST, BAR, WIDE, MISS) de chaque tir non-but du PBP."""
    pid_to_full = {}
    for spot in (pbp or {}).get("rosterSpots") or []:
        pid = spot.get("playerId")
        fn = ((spot.get("firstName") or {}).get("default") or "").strip()
        ln = ((spot.get("lastName") or {}).get("default") or "").strip()
        if pid is not None and (fn or ln):
            pid_to_full[int(pid)] = f"{fn} {ln}".strip()

    outcomes = []
    for pl in (pbp or {}).get("plays") or []:
        tkey = pl.get("typeDescKey")
        if tkey not in ("shot-on-goal", "missed-shot"):
            continue
        per = int((pl.get("periodDescriptor") or {}).get("number") or 1)
        t_str = str(pl.get("timeInPeriod") or "00:00")
        try:
            mm, ss = t_str.split(":")
            m_val = (per - 1) * 20.0 + int(mm) + int(ss) / 60.0
        except Exception:
            m_val = 0.0

        det = pl.get("details") or {}
        pid = det.get("shootingPlayerId")
        pname = pid_to_full.get(int(pid), "") if pid is not None else ""
        reason = str(det.get("reason") or "").lower()

        if tkey == "shot-on-goal":
            out = "SAVE"
        else:
            if "crossbar" in reason:
                out = "BAR"
            elif "post" in reason:
                out = "POST"
            elif any(k in reason for k in ("wide", "over", "high", "short")):
                out = "WIDE"
            else:
                out = "MISS"

        outcomes.append({
            "m": m_val,
            "name": _norm_name(pname),
            "short": _short_key(pname),
            "out": out,
        })
    return pid_to_full, outcomes


def enrich_card_with_nhl_details(card: dict, pbp: dict, boxscore: dict, right_rail: dict) -> dict:
    """Enrichit une carte Live/Post-Game avec TOI patineurs, Hits/Blocks/PP et issues de tirs."""
    if not card:
        return card

    pid_to_full, pbp_outcomes = _build_pbp_shot_outcomes(pbp)

    # 1. Enrichir TOI / Hits / Blocks individuels depuis /boxscore
    pstats = (boxscore or {}).get("playerByGameStats") or {}
    team_totals = {
        "away": {"hits": 0, "blk": 0},
        "home": {"hits": 0, "blk": 0},
    }

    for api_side, card_side, roster_key in (
        ("awayTeam", "away", "awayRoster"),
        ("homeTeam", "home", "homeRoster"),
    ):
        side_obj = pstats.get(api_side) or {}
        by_pid, by_full, by_short = {}, {}, {}

        for grp in ("forwards", "defense", "goalies"):
            for pl in side_obj.get(grp) or []:
                pid = pl.get("playerId")
                toi = str(pl.get("toi") or "").strip()
                hits = _parse_int(pl.get("hits"), 0)
                blk = _parse_int(pl.get("blockedShots"), 0)
                sog = _parse_int(pl.get("sog"), 0)
                if grp != "goalies":
                    team_totals[card_side]["hits"] += hits
                    team_totals[card_side]["blk"] += blk

                rec = {"toi": toi, "hits": hits, "blk": blk, "sog": sog}
                if pid is not None:
                    by_pid[int(pid)] = rec
                    full = pid_to_full.get(int(pid), "")
                    if full:
                        by_full[_norm_name(full)] = rec
                        sk = _short_key(full)
                        if sk:
                            by_short[sk] = rec

                raw_nm = ((pl.get("name") or {}).get("default") or "").strip()
                if raw_nm:
                    by_full.setdefault(_norm_name(raw_nm), rec)
                    sk = _short_key(raw_nm)
                    if sk:
                        by_short.setdefault(sk, rec)

        for p in card.get(roster_key) or []:
            rec = None
            pid_val = p.get("pid") or p.get("id")
            if pid_val is not None:
                try:
                    rec = by_pid.get(int(pid_val))
                except Exception:
                    rec = None
            if rec is None:
                rec = by_full.get(_norm_name(p.get("n", "")))
            if rec is None:
                sk = _short_key(p.get("n", ""))
                if sk:
                    rec = by_short.get(sk)

            if rec:
                if rec["toi"] and (not p.get("toiTot") or p.get("toiTot") in ("—", "00:00")):
                    p["toiTot"] = rec["toi"]
                if p.get("pos") != "G":
                    p["hits"] = rec["hits"]
                    p["blk"] = rec["blk"]

    # 2. Enrichir box.away / box.home avec PP X/Y, Hits, Blocks, Giveaways, Takeaways
    box_dict = card.setdefault("box", {})
    ba = box_dict.setdefault("away", {})
    bh = box_dict.setdefault("home", {})

    tgs = (right_rail or {}).get("teamGameStats") or []
    tgs_map = {str(item.get("category") or ""): item for item in tgs if isinstance(item, dict)}

    if "powerPlay" in tgs_map:
        ba["ppStr"] = str(tgs_map["powerPlay"].get("awayValue") or "")
        bh["ppStr"] = str(tgs_map["powerPlay"].get("homeValue") or "")

    for cat, field in (
        ("hits", "hits"),
        ("blockedShots", "blk"),
        ("giveaways", "gv"),
        ("takeaways", "tk"),
        ("pim", "pim"),
    ):
        if cat in tgs_map:
            ba[field] = _parse_int(tgs_map[cat].get("awayValue"), 0)
            bh[field] = _parse_int(tgs_map[cat].get("homeValue"), 0)

    # Repli garanti depuis le cumul boxscore si right-rail n'a pas renvoyé hits/blk
    if "hits" not in ba and (team_totals["away"]["hits"] or team_totals["home"]["hits"]):
        ba["hits"] = team_totals["away"]["hits"]
        bh["hits"] = team_totals["home"]["hits"]
    if "blk" not in ba and (team_totals["away"]["blk"] or team_totals["home"]["blk"]):
        ba["blk"] = team_totals["away"]["blk"]
        bh["blk"] = team_totals["home"]["blk"]

    # 3. Enrichir chaque tir non-but avec son issue exacte (SAVE / POST / BAR / WIDE)
    if pbp_outcomes:
        used = set()
        for s in card.get("shots") or []:
            if s.get("g") == 1 or s.get("out"):
                continue
            sm = float(s.get("m") or 0.0)
            sn = _norm_name(s.get("p", ""))
            ssk = _short_key(s.get("p", ""))
            best_idx, best_dt = None, 0.22
            for idx, oc in enumerate(pbp_outcomes):
                if idx in used:
                    continue
                dt = abs(oc["m"] - sm)
                if dt > best_dt:
                    continue
                name_ok = (sn and oc["name"] == sn) or (ssk and oc["short"] == ssk)
                if name_ok:
                    best_idx, best_dt = idx, dt
            if best_idx is not None:
                s["out"] = pbp_outcomes[best_idx]["out"]
                used.add(best_idx)

    return card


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

    if (
        live_cnt == 0
        and prev_live_cnt == 0
        and cur_final_ids.issubset(prev_final_ids)
        and prev_doc.get("date") == slate_date
        and prev_doc.get("live_enrich_v") == LIVE_ENRICH_V
    ):
        print(f"[LIVE] No live games and all {len(cur_final_ids)} finals already synced for {slate_date}. Skipping.")
        return

    model = load_xg_model()
    stint_counts = []

    def build_live_card(g):
        gid = int(g["id"])
        pbp = eng.get_json(f"https://api-web.nhle.com/v1/gamecenter/{gid}/play-by-play", retries=2, timeout=15)
        if not pbp:
            return None
        boxscore = eng.get_json(f"https://api-web.nhle.com/v1/gamecenter/{gid}/boxscore", retries=2, timeout=12)
        right_rail = eng.get_json(f"https://api-web.nhle.com/v1/gamecenter/{gid}/right-rail", retries=1, timeout=10)

        shots, stints = eng.parse_single_game(gid, pbp_override=pbp)
        stint_counts.append(len(stints) if stints else 0)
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
        card = eng.build_single_postgame_card_v3(g_meta, df_sh, oi_map.get(gid, {}), st_xg, pbp_override=pbp)
        return enrich_card_with_nhl_details(card, pbp, boxscore, right_rail)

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
        "live_enrich_v": LIVE_ENRICH_V,
        "updated_utc": now_utc,
        "date": slate_date,
        "live_count": live_cnt,
        "active_count": len(cards),
        "upcoming": upcoming,
        "games": cards,
    }
    with open(LIVE_OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))

    st_sum = sum(stint_counts)
    print(
        f"[LIVE] Updated {LIVE_OUT} | date={slate_date} | live={live_cnt} "
        f"| total_active={len(cards)} | upcoming={len(upcoming)} | stints_total={st_sum}"
    )


if __name__ == "__main__":
    main()
