"""
HOCKEY INDEX V11 — PHASE 2 : PLAY-BY-PLAY, SPATIAL xG, TRUE 5v5 RAPM,
POST-GAME IMPACT FACTORY & 32-TEAM SPATIAL HEATMAPS
- Cache incrémental des matchs joués : data/history/pbp_shots_{Y}.csv.gz & pbp_stints_{Y}.csv.gz
- Modèle xG maison (distance, angle, type, rebond, rush, Royal Road) + Brier/AUC out-of-sample
- Vrai RAPM 5v5 (Sparse Ridge CV) : xGF/60, xGA/60, CF/60, CA/60 isolés (10 joueurs + score + zone)
- Post-Game Cards automatiques de la dernière nuit NHL (Deserve-to-Win 10k, Game Flow, Shot Map, Game Score)
- Heatmaps 2D lissées 32 équipes (Offense For & Defense Against vs moyenne LNH)
"""

import concurrent.futures
import json
import math
import os
import time
from collections import defaultdict
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import requests
from scipy import sparse
from scipy.ndimage import gaussian_filter
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.model_selection import KFold, cross_val_predict
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import Ridge

_NOW_UTC = datetime.now(timezone.utc)
SEASON_YEAR = _NOW_UTC.year if _NOW_UTC.month >= 9 else (_NOW_UTC.year - 1)
SEASON_ID = f"{SEASON_YEAR}{SEASON_YEAR + 1}"

HISTORY_DIR = os.path.join("data", "history")
SHOTS_CACHE = os.path.join(HISTORY_DIR, f"pbp_shots_{SEASON_YEAR}.csv.gz")
STINTS_CACHE = os.path.join(HISTORY_DIR, f"pbp_stints_{SEASON_YEAR}.csv.gz")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36",
    "Accept": "application/json,*/*",
}

SHOT_TYPES = ["wrist", "slap", "snap", "tip-in", "backhand", "deflected", "wrap-around"]


def get_json(url: str, retries: int = 3, timeout: int = 20):
    for attempt in range(retries):
        try:
            r = requests.get(url, headers=HEADERS, timeout=timeout)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(0.7 * (attempt + 1))
                continue
            return None
        except Exception:
            time.sleep(0.5 * (attempt + 1))
    return None


def parse_mmss(s: str) -> int:
    try:
        parts = str(s or "00:00").split(":")
        return int(parts[0]) * 60 + int(parts[1])
    except Exception:
        return 0


def parse_situation(sit_code: str):
    """Décode situationCode NHL ('1551' -> awayG, awaySk, homeSk, homeG)."""
    s = str(sit_code or "1551").strip()
    if len(s) != 4 or not s.isdigit():
        return 1, 5, 5, 1
    return int(s[0]), int(s[1]), int(s[2]), int(s[3])


# ============================================================================
# 1. DÉCOUVERTE DES MATCHS TERMINÉS DE LA SAISON (32 ÉQUIPES)
# ============================================================================

def discover_completed_games():
    stand = get_json("https://api-web.nhle.com/v1/standings/now")
    if not stand or "standings" not in stand:
        raise RuntimeError("Impossible de charger standings/now")

    team_abbrevs = sorted({
        (s.get("teamAbbrev") or {}).get("default", "")
        for s in stand["standings"]
        if (s.get("teamAbbrev") or {}).get("default")
    })

    def fetch_team_sched(ab):
        return get_json(f"https://api-web.nhle.com/v1/club-schedule-season/{ab}/{SEASON_ID}")

    games_map = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for sched in ex.map(fetch_team_sched, team_abbrevs):
            if not sched or "games" not in sched:
                continue
            for g in sched["games"]:
                if g.get("gameType") != 2:
                    continue
                if g.get("gameState") not in ("FINAL", "OFF"):
                    continue
                gid = int(g["id"])
                if gid not in games_map:
                    games_map[gid] = {
                        "gid": gid,
                        "date": str(g.get("gameDate") or ""),
                        "home": (g.get("homeTeam") or {}).get("abbrev", ""),
                        "away": (g.get("awayTeam") or {}).get("abbrev", ""),
                    }

    completed = sorted(games_map.values(), key=lambda x: (x["date"], x["gid"]))
    print(f"[PBP] Completed regular-season games found: {len(completed)}")
    return completed


# ============================================================================
# 2. PARSEUR PLAY-BY-PLAY + SHIFT CHARTS -> TIRS & STINTS 5v5
# ============================================================================

def infer_attack_directions(plays, home_id: int):
    """
    Détermine le sens d'attaque (+1 vers +89, -1 vers -89) par (period, team_id).
    Utilise homeTeamDefendingSide en priorité, puis la médiane des xCoord de tir.
    """
    dirs = {}
    xs_by_pt = defaultdict(list)

    for p in plays:
        per = int((p.get("periodDescriptor") or {}).get("number") or 0)
        if per <= 0:
            continue
        side = str(p.get("homeTeamDefendingSide") or "").lower()
        if side in ("left", "right") and (per, "home_side") not in dirs:
            dirs[(per, "home_side")] = 1 if side == "left" else -1

        tk = p.get("typeDescKey", "")
        det = p.get("details") or {}
        if tk in ("shot-on-goal", "missed-shot", "goal", "blocked-shot"):
            tid = det.get("eventOwnerTeamId")
            xc = det.get("xCoord")
            if tid is not None and xc is not None:
                xs_by_pt[(per, int(tid))].append(float(xc))

    def get_dir(per: int, team_id: int) -> int:
        if (per, "home_side") in dirs:
            h_dir = dirs[(per, "home_side")]
            return h_dir if team_id == home_id else -h_dir
        vals = xs_by_pt.get((per, team_id))
        if vals:
            return 1 if float(np.median(vals)) >= 0 else -1
        return 1 if team_id == home_id else -1

    return get_dir


def parse_single_game(gid: int):
    """Télécharge PBP + Shift Charts d'un match et extrait (shots_list, stints_list, roster_map)."""
    pbp = get_json(f"https://api-web.nhle.com/v1/gamecenter/{gid}/play-by-play")
    if not pbp or "plays" not in pbp:
        return [], [], {}

    home_id = int((pbp.get("homeTeam") or {}).get("id") or 0)
    away_id = int((pbp.get("awayTeam") or {}).get("id") or 0)
    home_ab = str((pbp.get("homeTeam") or {}).get("abbrev") or "")
    away_ab = str((pbp.get("awayTeam") or {}).get("abbrev") or "")
    gdate = str(pbp.get("gameDate") or "")
    plays = pbp.get("plays") or []

    roster_map = {}
    goalie_ids = set()
    for sp in pbp.get("rosterSpots") or []:
        pid = int(sp.get("playerId") or 0)
        if not pid:
            continue
        fn = (sp.get("firstName") or {}).get("default", "")
        ln = (sp.get("lastName") or {}).get("default", "")
        pos = str(sp.get("positionCode") or "F").upper()
        tid = int(sp.get("teamId") or 0)
        roster_map[pid] = {"n": f"{fn} {ln}".strip(), "pos": pos, "tid": tid}
        if pos == "G":
            goalie_ids.add(pid)

    get_dir = infer_attack_directions(plays, home_id)

    # --- A. Extraction de tous les tirs + contexte Pre-Shot Movement ---
    shots = []
    faceoffs = []
    goals_times = []  # (abs_sec, is_home_goal)
    corsi_events = []  # (period, abs_sec, is_home) pour CF/CA RAPM
    prev_ev = None

    for p in plays:
        per_desc = p.get("periodDescriptor") or {}
        per = int(per_desc.get("number") or 0)
        per_type = str(per_desc.get("periodType") or "REG")
        if per <= 0 or per_type == "SO":
            continue

        t_per = parse_mmss(p.get("timeInPeriod"))
        abs_sec = (per - 1) * 1200 + t_per
        tk = str(p.get("typeDescKey") or "")
        det = p.get("details") or {}
        tid = int(det.get("eventOwnerTeamId") or 0)
        is_home = 1 if tid == home_id else 0
        ag, ask, hsk, hg = parse_situation(p.get("situationCode"))
        is_5v5 = 1 if (ag == 1 and hg == 1 and ask == 5 and hsk == 5 and per <= 3) else 0

        if tk == "faceoff" and per <= 3:
            z_raw = str(det.get("zoneCode") or "N").upper()
            # Zone du point de vue de l'équipe à domicile
            if is_home:
                h_zone = z_raw
            else:
                h_zone = "D" if z_raw == "O" else ("O" if z_raw == "D" else "N")
            faceoffs.append((per, abs_sec, h_zone))

        if tk == "goal" and per <= 3:
            goals_times.append((abs_sec, is_home))

        if tk in ("shot-on-goal", "missed-shot", "goal", "blocked-shot") and is_5v5:
            # Sur blocked-shot, eventOwnerTeamId est parfois le bloqueur ; vérifier le shooter si présent
            if tk == "blocked-shot" and det.get("shootingPlayerId"):
                sh_pid = int(det["shootingPlayerId"])
                sh_tid = (roster_map.get(sh_pid) or {}).get("tid", tid)
                corsi_events.append((per, abs_sec, 1 if sh_tid == home_id else 0))
            else:
                corsi_events.append((per, abs_sec, is_home))

        if tk in ("shot-on-goal", "missed-shot", "goal"):
            xc, yc = det.get("xCoord"), det.get("yCoord")
            if xc is not None and yc is not None:
                atk_dir = get_dir(per, tid)
                x_norm = float(xc) * atk_dir
                y_norm = float(yc) * atk_dir
                dx = 89.0 - x_norm
                dy = y_norm
                dist = round(math.hypot(dx, dy), 2)
                is_behind = 1 if x_norm > 89.0 else 0
                angle_deg = round(math.degrees(math.atan2(abs(dy), max(0.5, dx))), 1) if not is_behind else 90.0

                # États de force du point de vue du tireur
                att_sk, def_sk = (hsk, ask) if is_home else (ask, hsk)
                def_g = ag if is_home else hg
                is_en = 1 if def_g == 0 else 0
                is_pp = 1 if (not is_en and att_sk > def_sk) else 0
                is_pk = 1 if (not is_en and att_sk < def_sk) else 0

                # Contexte Pre-Shot Movement (Rebond, Rush, Royal Road)
                is_rebound, is_rush, is_royal = 0, 0, 0
                if prev_ev and prev_ev["per"] == per:
                    dt_prev = abs_sec - prev_ev["sec"]
                    if 0 <= dt_prev <= 3 and prev_ev["tk"] in ("shot-on-goal", "missed-shot", "blocked-shot") and prev_ev["tid"] == tid:
                        is_rebound = 1
                    if 0 <= dt_prev <= 4 and prev_ev["x"] is not None:
                        px_norm = prev_ev["x"] * atk_dir
                        py_norm = prev_ev["y"] * atk_dir
                        if px_norm < 25.0 and prev_ev["tk"] in ("takeaway", "giveaway", "hit", "blocked-shot", "missed-shot", "shot-on-goal"):
                            is_rush = 1
                        if dt_prev <= 3 and (py_norm * y_norm < -12.0) and abs(py_norm - y_norm) >= 12.0 and x_norm >= 52.0:
                            is_royal = 1

                shooter_id = int(det.get("scoringPlayerId") or det.get("shootingPlayerId") or 0)
                goalie_id = int(det.get("goalieInNetId") or 0)
                stype = str(det.get("shotType") or "wrist").lower().strip()
                if stype not in SHOT_TYPES:
                    stype = "wrist"

                shots.append({
                    "gid": gid, "date": gdate, "per": per, "sec": abs_sec,
                    "tid": tid, "tm": home_ab if is_home else away_ab,
                    "opp": away_ab if is_home else home_ab,
                    "is_home": is_home, "is_5v5": is_5v5, "is_pp": is_pp, "is_pk": is_pk, "is_en": is_en,
                    "is_goal": 1 if tk == "goal" else 0,
                    "is_sog": 1 if tk in ("shot-on-goal", "goal") else 0,
                    "x": round(x_norm, 1), "y": round(y_norm, 1),
                    "dist": dist, "angle": angle_deg, "behind": is_behind,
                    "stype": stype, "reb": is_rebound, "rush": is_rush, "royal": is_royal,
                    "shooter": shooter_id, "goalie": goalie_id,
                })

        prev_ev = {
            "per": per, "sec": abs_sec, "tk": tk, "tid": tid,
            "x": float(det["xCoord"]) if det.get("xCoord") is not None else None,
            "y": float(det["yCoord"]) if det.get("yCoord") is not None else None,
        }

    # --- B. Extraction des Stints 5v5 exacts via Shift Charts NHL ---
    stints = []
    sc_json = get_json(f"https://api.nhle.com/stats/rest/en/shiftcharts?cayenneExp=gameId={gid}")
    sc_rows = (sc_json or {}).get("data") or []
    if sc_rows and home_id and away_id:
        shifts_by_per = defaultdict(list)
        for sh in sc_rows:
            if sh.get("typeCode") != 517:
                continue
            per = int(sh.get("period") or 0)
            if per < 1 or per > 3:
                continue
            pid = int(sh.get("playerId") or 0)
            tid = int(sh.get("teamId") or 0)
            if not pid or pid in goalie_ids or tid not in (home_id, away_id):
                continue
            st_s = parse_mmss(sh.get("startTime"))
            en_s = parse_mmss(sh.get("endTime"))
            if en_s <= st_s:
                continue
            base = (per - 1) * 1200
            shifts_by_per[per].append((base + st_s, base + en_s, pid, 1 if tid == home_id else 0))

        # Index rapide des mises en jeu & buts pour le contexte de chaque stint
        fo_by_per = defaultdict(list)
        for per, sec, hz in faceoffs:
            fo_by_per[per].append((sec, hz))

        corsi_by_per = defaultdict(list)
        for per, sec, ih in corsi_events:
            corsi_by_per[per].append((sec, ih))

        for per in (1, 2, 3):
            sh_list = shifts_by_per.get(per)
            if not sh_list:
                continue
            starts = defaultdict(list)
            ends = defaultdict(list)
            pts = set()
            for s0, s1, pid, ih in sh_list:
                starts[s0].append((pid, ih))
                ends[s1].append((pid, ih))
                pts.add(s0)
                pts.add(s1)
            for gsec, _ in goals_times:
                if (per - 1) * 1200 <= gsec <= per * 1200:
                    pts.add(gsec)

            times = sorted(pts)
            h_on, a_on = set(), set()
            fo_list = fo_by_per[per]
            c_list = corsi_by_per[per]

            for i in range(len(times) - 1):
                t0, t1 = times[i], times[i + 1]
                for pid, ih in ends.get(t0, ()):
                    (h_on if ih else a_on).discard(pid)
                for pid, ih in starts.get(t0, ()):
                    (h_on if ih else a_on).add(pid)

                dt = t1 - t0
                if dt < 2 or len(h_on) != 5 or len(a_on) != 5:
                    continue

                # Score diff (Home - Away) juste avant t0, borné à [-2, +2]
                sdiff = 0
                for gsec, hg_flag in goals_times:
                    if gsec < t0:
                        sdiff += 1 if hg_flag else -1
                sdiff = max(-2, min(2, sdiff))

                # Zone de mise en jeu si faceoff à ±1s de t0
                z_start = 0  # 0=NZ/Fly, 1=Home OZ, -1=Home DZ
                for fsec, hz in fo_list:
                    if abs(fsec - t0) <= 1:
                        z_start = 1 if hz == "O" else (-1 if hz == "D" else 0)
                        break

                h_cf = sum(1 for csec, ih in c_list if t0 <= csec < t1 and ih == 1)
                a_cf = sum(1 for csec, ih in c_list if t0 <= csec < t1 and ih == 0)
                hs = sorted(h_on)
                as_ = sorted(a_on)

                stints.append({
                    "gid": gid, "per": per, "t0": t0, "t1": t1, "dt": dt,
                    "sdiff": sdiff, "zs": z_start, "h_cf": h_cf, "a_cf": a_cf,
                    "h1": hs[0], "h2": hs[1], "h3": hs[2], "h4": hs[3], "h5": hs[4],
                    "a1": as_[0], "a2": as_[1], "a3": as_[2], "a4": as_[3], "a5": as_[4],
                })

    return shots, stints, roster_map


def update_pbp_caches(completed_games):
    os.makedirs(HISTORY_DIR, exist_ok=True)
    df_shots = pd.read_csv(SHOTS_CACHE, compression="gzip", low_memory=False) if os.path.exists(SHOTS_CACHE) else pd.DataFrame()
    df_stints = pd.read_csv(STINTS_CACHE, compression="gzip", low_memory=False) if os.path.exists(STINTS_CACHE) else pd.DataFrame()

    cached_gids = set(df_shots["gid"].astype(int).unique()) if not df_shots.empty else set()
    missing = [g["gid"] for g in completed_games if g["gid"] not in cached_gids]
    print(f"[PBP] Cached games: {len(cached_gids)} | New games to fetch: {len(missing)}")

    roster_global = {}
    if missing:
        new_shots, new_stints = [], []
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
            for sh, st, rmap in ex.map(parse_single_game, missing):
                new_shots.extend(sh)
                new_stints.extend(st)
                roster_global.update(rmap)

        if new_shots:
            df_new_sh = pd.DataFrame(new_shots)
            df_shots = pd.concat([df_shots, df_new_sh], ignore_index=True) if not df_shots.empty else df_new_sh
            df_shots.to_csv(SHOTS_CACHE, index=False, compression="gzip")
            print(f"[PBP] Shots cache saved: {len(df_shots)} total shots")

        if new_stints:
            df_new_st = pd.DataFrame(new_stints)
            df_stints = pd.concat([df_stints, df_new_st], ignore_index=True) if not df_stints.empty else df_new_st
            df_stints.to_csv(STINTS_CACHE, index=False, compression="gzip")
            print(f"[PBP] Stints cache saved: {len(df_stints)} total 5v5 stints")

    return df_shots, df_stints, roster_global


# ============================================================================
# 3. MODÈLE xG SPATIAL MAISON (PRE-SHOT MOVEMENT + CALIBRATION OUT-OF-SAMPLE)
# ============================================================================

def build_xg_features(df: pd.DataFrame) -> pd.DataFrame:
    dist = pd.to_numeric(df["dist"], errors="coerce").fillna(35.0).clip(1.0, 120.0)
    ang = pd.to_numeric(df["angle"], errors="coerce").fillna(30.0).clip(0.0, 90.0)
    ang_rad = np.radians(ang)

    X = pd.DataFrame({
        "dist": dist,
        "log_dist": np.log1p(dist),
        "angle": ang,
        "cos_ang": np.cos(ang_rad),
        "dist_x_ang": dist * ang_rad,
        "behind": pd.to_numeric(df["behind"], errors="coerce").fillna(0.0),
        "reb": pd.to_numeric(df["reb"], errors="coerce").fillna(0.0),
        "rush": pd.to_numeric(df["rush"], errors="coerce").fillna(0.0),
        "royal": pd.to_numeric(df["royal"], errors="coerce").fillna(0.0),
        "is_pp": pd.to_numeric(df["is_pp"], errors="coerce").fillna(0.0),
        "is_pk": pd.to_numeric(df["is_pk"], errors="coerce").fillna(0.0),
        "is_en": pd.to_numeric(df["is_en"], errors="coerce").fillna(0.0),
    }, index=df.index)

    stype_s = df["stype"].fillna("wrist").astype(str)
    for st in SHOT_TYPES:
        X[f"st_{st}"] = (stype_s == st).astype(float)
    return X

def train_and_score_xg(df_shots: pd.DataFrame):
    X = build_xg_features(df_shots)
    y = pd.to_numeric(df_shots["is_goal"], errors="coerce").fillna(0).astype(int).values

    model = HistGradientBoostingClassifier(
        max_iter=240,
        max_depth=5,
        learning_rate=0.045,
        min_samples_leaf=45,
        l2_regularization=2.5,
        random_state=42,
    )

    cv = KFold(n_splits=5, shuffle=True, random_state=42)
    oof_probs = cross_val_predict(model, X, y, cv=cv, method="predict_proba")[:, 1]
    brier = round(float(brier_score_loss(y, oof_probs)), 5)
    auc = round(float(roc_auc_score(y, oof_probs)), 4)

    model.fit(X, y)
    df_shots = df_shots.copy()
    df_shots["xg"] = np.clip(model.predict_proba(X)[:, 1], 0.002, 0.96).round(4)

    print(f"[xG-HGB] Calibrated on {len(df_shots):,} shots ({int(y.sum())} goals) | OOF Brier={brier} | OOF AUC={auc}")
    return df_shots, model, {"model": "HistGradientBoosting", "shots": int(len(df_shots)), "goals": int(y.sum()), "brier": brier, "auc": auc}



# ============================================================================
# 4. VRAI RAPM 5v5 (SPARSE RIDGE CV SUR TOUS LES STINTS DE LA SAISON)
# ============================================================================

def compute_true_rapm(df_shots: pd.DataFrame, df_stints: pd.DataFrame):
    if df_stints.empty:
        return {}, {"stints": 0, "players": 0, "alpha_xg": 0}

    # Attacher h_xg et a_xg exacts à chaque stint en O(N log N)
    st = df_stints.copy().reset_index(drop=True)
    h_xg = np.zeros(len(st), dtype=np.float64)
    a_xg = np.zeros(len(st), dtype=np.float64)

    sh5 = df_shots[df_shots["is_5v5"] == 1]
    sh_groups = sh5.groupby(["gid", "per"])
    st_groups = st.groupby(["gid", "per"])

    for key, st_sub in st_groups:
        if key not in sh_groups.groups:
            continue
        sh_sub = sh_groups.get_group(key)
        t0s = st_sub["t0"].values
        t1s = st_sub["t1"].values
        orig_idx = st_sub.index.values
        ord_pos = np.argsort(t0s)
        t0_s = t0s[ord_pos]
        t1_s = t1s[ord_pos]
        idx_s = orig_idx[ord_pos]

        secs = sh_sub["sec"].values
        xgs = sh_sub["xg"].values
        ihs = sh_sub["is_home"].values

        pos = np.searchsorted(t0_s, secs, side="right") - 1
        valid = (pos >= 0) & (secs < t1_s[np.clip(pos, 0, len(t1_s) - 1)])
        for k in np.where(valid)[0]:
            s_idx = idx_s[pos[k]]
            if ihs[k] == 1:
                h_xg[s_idx] += xgs[k]
            else:
                a_xg[s_idx] += xgs[k]

    st["h_xg"] = h_xg
    st["a_xg"] = a_xg

    # Inventaire des patineurs et TOI 5v5 cumulé
    h_cols = ["h1", "h2", "h3", "h4", "h5"]
    a_cols = ["a1", "a2", "a3", "a4", "a5"]
    all_pids = pd.unique(st[h_cols + a_cols].values.ravel())
    all_pids = sorted(int(x) for x in all_pids if int(x) > 0)
    pid_to_col = {pid: i for i, pid in enumerate(all_pids)}
    n_p = len(all_pids)
    n_st = len(st)

    # Temps 5v5 exact (en minutes) par joueur
    toi_sec = defaultdict(float)
    dt_vals = st["dt"].values.astype(np.float64)
    for col in h_cols + a_cols:
        vals = st[col].values
        for idx_r in range(n_st):
            toi_sec[int(vals[idx_r])] += dt_vals[idx_r]

    # Mapper chaque gid -> (home_tm, away_tm) depuis df_shots (aucun re-téléchargement nécessaire)
    gid_teams = {}
    h_sh = df_shots[df_shots["is_home"] == 1].drop_duplicates("gid")
    for _, r in h_sh.iterrows():
        gid_teams[int(r["gid"])] = (str(r["tm"]), str(r["opp"]))
    all_tms = sorted({t for pair in gid_teams.values() for t in pair if t})
    tm_to_col = {tm: i for i, tm in enumerate(all_tms)}
    n_tm = len(all_tms)

    # Colonnes : [0..n_p-1 = Off], [n_p..2*n_p-1 = Def], [2*n_p..+2*n_tm-1 = Team Off/Def System], [ctx = 7]
    n_ctx = 7
    base_tm = 2 * n_p
    base_ctx = 2 * n_p + 2 * n_tm
    n_cols = base_ctx + n_ctx
    n_rows = 2 * n_st

    rows_idx, cols_idx, vals_arr = [], [], []
    y_xg = np.zeros(n_rows, dtype=np.float64)
    y_cf = np.zeros(n_rows, dtype=np.float64)
    weights = np.zeros(n_rows, dtype=np.float64)

    h_mat = st[h_cols].values
    a_mat = st[a_cols].values
    gid_vals = st["gid"].values
    sdiff_vals = st["sdiff"].values
    zs_vals = st["zs"].values
    h_cf_vals = st["h_cf"].values
    a_cf_vals = st["a_cf"].values
    score_col_map = {-2: 1, -1: 2, 1: 3, 2: 4}

    for i in range(n_st):
        wt_hr = dt_vals[i] / 3600.0
        r_h = 2 * i
        r_a = 2 * i + 1

        weights[r_h] = wt_hr
        weights[r_a] = wt_hr
        y_xg[r_h] = h_xg[i] / wt_hr
        y_xg[r_a] = a_xg[i] / wt_hr
        y_cf[r_h] = h_cf_vals[i] / wt_hr
        y_cf[r_a] = a_cf_vals[i] / wt_hr

        htm, atm = gid_teams.get(int(gid_vals[i]), ("", ""))
        ht_c = tm_to_col.get(htm, -1)
        at_c = tm_to_col.get(atm, -1)

        # Home Off vs Away Def
        for p in h_mat[i]:
            rows_idx.append(r_h); cols_idx.append(pid_to_col[int(p)]); vals_arr.append(1.0)
        for p in a_mat[i]:
            rows_idx.append(r_h); cols_idx.append(n_p + pid_to_col[int(p)]); vals_arr.append(1.0)
        if ht_c >= 0:
            rows_idx.append(r_h); cols_idx.append(base_tm + ht_c); vals_arr.append(1.6)
        if at_c >= 0:
            rows_idx.append(r_h); cols_idx.append(base_tm + n_tm + at_c); vals_arr.append(1.6)
        rows_idx.append(r_h); cols_idx.append(base_ctx); vals_arr.append(1.0)
        sc_h = int(sdiff_vals[i])
        if sc_h in score_col_map:
            rows_idx.append(r_h); cols_idx.append(base_ctx + score_col_map[sc_h]); vals_arr.append(1.0)
        if zs_vals[i] == 1:
            rows_idx.append(r_h); cols_idx.append(base_ctx + 5); vals_arr.append(1.0)
        elif zs_vals[i] == -1:
            rows_idx.append(r_h); cols_idx.append(base_ctx + 6); vals_arr.append(1.0)

        # Away Off vs Home Def
        for p in a_mat[i]:
            rows_idx.append(r_a); cols_idx.append(pid_to_col[int(p)]); vals_arr.append(1.0)
        for p in h_mat[i]:
            rows_idx.append(r_a); cols_idx.append(n_p + pid_to_col[int(p)]); vals_arr.append(1.0)
        if at_c >= 0:
            rows_idx.append(r_a); cols_idx.append(base_tm + at_c); vals_arr.append(1.6)
        if ht_c >= 0:
            rows_idx.append(r_a); cols_idx.append(base_tm + n_tm + ht_c); vals_arr.append(1.6)
        sc_a = -sc_h
        if sc_a in score_col_map:
            rows_idx.append(r_a); cols_idx.append(base_ctx + score_col_map[sc_a]); vals_arr.append(1.0)
        if zs_vals[i] == -1:
            rows_idx.append(r_a); cols_idx.append(base_ctx + 5); vals_arr.append(1.0)
        elif zs_vals[i] == 1:
            rows_idx.append(r_a); cols_idx.append(base_ctx + 6); vals_arr.append(1.0)

    X_sp = sparse.csr_matrix((vals_arr, (rows_idx, cols_idx)), shape=(n_rows, n_cols))

    best_alpha, best_loss = 18.0, float("inf")
    kf = KFold(n_splits=3, shuffle=True, random_state=42)
    for alpha in (8.0, 15.0, 28.0, 50.0):
        fold_losses = []
        for tr, va in kf.split(X_sp):
            m = Ridge(alpha=alpha, solver="lsqr", fit_intercept=True, max_iter=350)
            m.fit(X_sp[tr], y_xg[tr], sample_weight=weights[tr])
            pred = m.predict(X_sp[va])
            fold_losses.append(float(np.average((y_xg[va] - pred) ** 2, weights=weights[va])))
        avg_loss = float(np.mean(fold_losses))
        if avg_loss < best_loss:
            best_loss = avg_loss
            best_alpha = alpha

    m_xg = Ridge(alpha=best_alpha, solver="lsqr", fit_intercept=True, max_iter=450)
    m_xg.fit(X_sp, y_xg, sample_weight=weights)
    m_cf = Ridge(alpha=best_alpha * 1.25, solver="lsqr", fit_intercept=True, max_iter=450)
    m_cf.fit(X_sp, y_cf, sample_weight=weights)

    off_xg = m_xg.coef_[:n_p]
    def_xg = -m_xg.coef_[n_p:2 * n_p]  # Positif = meilleure suppression défensive
    off_cf = m_cf.coef_[:n_p]
    def_cf = -m_cf.coef_[n_p:2 * n_p]

    # Centrer à 0 et convertir en percentiles sur les joueurs >= 60 min 5v5
    rapm_rows = []
    for i, pid in enumerate(all_pids):
        mins = round(toi_sec[pid] / 60.0, 1)
        ox = float(off_xg[i])
        dx = float(def_xg[i])
        rapm_rows.append({
            "id": pid,
            "toi5": mins,
            "xgf60": round(ox, 3),
            "xga60": round(dx, 3),
            "netXg60": round(ox + dx, 3),
            "cf60": round(float(off_cf[i]), 2),
            "ca60": round(float(def_cf[i]), 2),
        })

    df_r = pd.DataFrame(rapm_rows)
    df_r["offPct"] = (1.0 + df_r["xgf60"].rank(pct=True) * 98.0).round().astype(int)
    df_r["defPct"] = (1.0 + df_r["xga60"].rank(pct=True) * 98.0).round().astype(int)
    df_r["netPct"] = (1.0 + df_r["netXg60"].rank(pct=True) * 98.0).round().astype(int)

    rapm_map = {int(r["id"]): r for r in df_r.to_dict(orient="records")}
    print(f"[RAPM] Solved 5v5 Sparse Ridge (alpha={best_alpha}) over {n_st:,} stints for {n_p} skaters")
    return rapm_map, {"stints": int(n_st), "players": int(n_p), "alpha_xg": float(best_alpha)}


# ============================================================================
# 5. HEATMAPS SPATIALES 32 ÉQUIPES (OFFENSE FOR & DEFENSE AGAINST vs LNH)
# ============================================================================

def build_team_heatmaps(df_shots: pd.DataFrame):
    sh5 = df_shots[(df_shots["is_5v5"] == 1) & (df_shots["x"] >= 25.0) & (df_shots["x"] <= 89.0)].copy()
    if sh5.empty:
        return {}

    x_edges = np.linspace(25.0, 89.0, 9)   # 8 tranches de 8 pieds
    y_edges = np.linspace(-42.0, 42.0, 8)  # 7 tranches de 12 pieds

    def hist_smooth(sub_df, n_games):
        H, _, _ = np.histogram2d(sub_df["x"].values, sub_df["y"].values, bins=[x_edges, y_edges], weights=sub_df["xg"].values)
        H_rate = H / max(1, n_games)
        return gaussian_filter(H_rate, sigma=0.85)

    games_per_team = sh5.groupby("tm")["gid"].nunique().to_dict()
    total_team_games = sum(games_per_team.values()) or 1
    lg_grid = hist_smooth(sh5, total_team_games)
    lg_safe = np.maximum(lg_grid, 0.004)

    def zone_pct(sub_df, n_g):
        if sub_df.empty:
            return {"lowSlot": 0.0, "highSlot": 0.0, "flanks": 0.0, "point": 0.0}
        x, y, xg = sub_df["x"].values, np.abs(sub_df["y"].values), sub_df["xg"].values
        low_s = xg[(x >= 69) & (y <= 14)].sum() / max(1, n_g)
        high_s = xg[(x >= 52) & (x < 69) & (y <= 16)].sum() / max(1, n_g)
        flanks = xg[(x >= 52) & (y > 16)].sum() / max(1, n_g)
        point = xg[(x < 52)].sum() / max(1, n_g)
        return {
            "lowSlot": round(float(low_s), 3),
            "highSlot": round(float(high_s), 3),
            "flanks": round(float(flanks), 3),
            "point": round(float(point), 3),
        }

    lg_zones = zone_pct(sh5, total_team_games)

    def rel_zones(z):
        return {
            k: round(((z[k] - lg_zones[k]) / max(0.01, lg_zones[k])) * 100.0, 1)
            for k in lg_zones
        }

    out = {}
    for tm in sorted(games_per_team.keys()):
        ng = games_per_team[tm]
        off_sub = sh5[sh5["tm"] == tm]
        def_sub = sh5[sh5["opp"] == tm]

        off_grid = hist_smooth(off_sub, ng)
        def_grid = hist_smooth(def_sub, ng)
        # Relatif vs moyenne LNH en % (borné à [-65%, +65%])
        off_rel = np.clip(((off_grid - lg_grid) / lg_safe) * 100.0, -65.0, 65.0).round(0).astype(int)
        def_rel = np.clip(((def_grid - lg_grid) / lg_safe) * 100.0, -65.0, 65.0).round(0).astype(int)

        out[tm] = {
            "gp": int(ng),
            "offGrid": off_rel.tolist(),  # 8 x 7
            "defGrid": def_rel.tolist(),  # 8 x 7
            "offZones": rel_zones(zone_pct(off_sub, ng)),
            "defZones": rel_zones(zone_pct(def_sub, ng)),
        }

    print(f"[HEATMAPS] Generated 2D spatial threat grids for {len(out)} teams")
    return out


# ============================================================================
# 6. USINE POST-GAME AUTOMATIQUE (DERNIÈRE NUIT NHL)
# ============================================================================

def build_last_night_postgame(completed_games, df_shots: pd.DataFrame):
    if not completed_games:
        return "", []
    last_date = max(g["date"] for g in completed_games)
    night_games = [g for g in completed_games if g["date"] == last_date]
    print(f"[POSTGAME] Building Impact Cards for {len(night_games)} games on {last_date}...")

    rng = np.random.default_rng(101)
    cards = []

    for g in night_games:
        gid = g["gid"]
        pbp = get_json(f"https://api-web.nhle.com/v1/gamecenter/{gid}/play-by-play")
        if not pbp:
            continue

        h_meta = pbp.get("homeTeam") or {}
        a_meta = pbp.get("awayTeam") or {}
        h_id = int(h_meta.get("id") or 0)
        a_id = int(a_meta.get("id") or 0)
        h_ab = str(h_meta.get("abbrev") or g["home"])
        a_ab = str(a_meta.get("abbrev") or g["away"])
        h_sc = int(h_meta.get("score") or 0)
        a_sc = int(a_meta.get("score") or 0)

        roster = {}
        for sp in pbp.get("rosterSpots") or []:
            pid = int(sp.get("playerId") or 0)
            if not pid:
                continue
            fn = (sp.get("firstName") or {}).get("default", "")
            ln = (sp.get("lastName") or {}).get("default", "")
            tid = int(sp.get("teamId") or 0)
            roster[pid] = {
                "id": pid, "n": f"{fn} {ln}".strip(),
                "t": h_ab if tid == h_id else a_ab,
                "pos": str(sp.get("positionCode") or "F").upper(),
            }

        g_shots = df_shots[df_shots["gid"] == gid].sort_values(["per", "sec"]).copy()
        h_xgs = g_shots[g_shots["is_home"] == 1]["xg"].values
        a_xgs = g_shots[g_shots["is_home"] == 0]["xg"].values

        # 1. Deserve-to-Win O'Meter (10 000 simulations de tirs Bernoulli)
        n_sim = 10000
        h_sim = (rng.random((n_sim, len(h_xgs))) < h_xgs[None, :]).sum(axis=1) if len(h_xgs) else np.zeros(n_sim)
        a_sim = (rng.random((n_sim, len(a_xgs))) < a_xgs[None, :]).sum(axis=1) if len(a_xgs) else np.zeros(n_sim)
        h_win_dtw = float(np.mean(h_sim > a_sim) + 0.5 * np.mean(h_sim == a_sim)) * 100.0

        # 2. Courbe de momentum xG (minute 0 -> 60+) & Shot Map
        flow = [{"m": 0.0, "h": 0.0, "a": 0.0}]
        shot_pts = []
        cum_h, cum_a = 0.0, 0.0
        for _, s in g_shots.iterrows():
            minute = round(float(s["sec"]) / 60.0, 1)
            if int(s["is_home"]) == 1:
                cum_h += float(s["xg"])
            else:
                cum_a += float(s["xg"])
            flow.append({"m": minute, "h": round(cum_h, 2), "a": round(cum_a, 2), "g": int(s["is_goal"])})
            sh_info = roster.get(int(s["shooter"])) or {}
            shot_pts.append({
                "x": float(s["x"]) if int(s["is_home"]) == 1 else -float(s["x"]),
                "y": float(s["y"]) if int(s["is_home"]) == 1 else -float(s["y"]),
                "xg": round(float(s["xg"]), 3),
                "g": int(s["is_goal"]),
                "h": int(s["is_home"]),
                "p": sh_info.get("n", ""),
                "m": minute,
            })

        # 3. Game Score Impact Card (Offense vs Defense par joueur)
        gs_map = {
            pid: {
                "id": pid, "n": info["n"], "t": info["t"], "pos": info["pos"],
                "g": 0, "a1": 0, "a2": 0, "sog": 0, "blk": 0, "pd": 0, "pt": 0,
                "fow": 0, "fol": 0, "ixg": 0.0, "ga": 0, "sv": 0, "xga": 0.0,
            }
            for pid, info in roster.items()
        }

        for _, s in g_shots.iterrows():
            sh_id = int(s["shooter"])
            gk_id = int(s["goalie"])
            if sh_id in gs_map:
                gs_map[sh_id]["ixg"] += float(s["xg"])
                if int(s["is_sog"]):
                    gs_map[sh_id]["sog"] += 1
            if gk_id in gs_map and int(s["is_sog"]):
                gs_map[gk_id]["xga"] += float(s["xg"])
                if int(s["is_goal"]):
                    gs_map[gk_id]["ga"] += 1
                else:
                    gs_map[gk_id]["sv"] += 1

        for p in pbp.get("plays") or []:
            if (p.get("periodDescriptor") or {}).get("periodType") == "SO":
                continue
            tk = p.get("typeDescKey", "")
            det = p.get("details") or {}
            if tk == "goal":
                sc_id = int(det.get("scoringPlayerId") or 0)
                a1_id = int(det.get("assist1PlayerId") or 0)
                a2_id = int(det.get("assist2PlayerId") or 0)
                if sc_id in gs_map: gs_map[sc_id]["g"] += 1
                if a1_id in gs_map: gs_map[a1_id]["a1"] += 1
                if a2_id in gs_map: gs_map[a2_id]["a2"] += 1
            elif tk == "blocked-shot":
                bl_id = int(det.get("blockingPlayerId") or 0)
                if bl_id in gs_map: gs_map[bl_id]["blk"] += 1
            elif tk == "penalty":
                cm_id = int(det.get("committedByPlayerId") or 0)
                dr_id = int(det.get("drawnByPlayerId") or 0)
                if cm_id in gs_map: gs_map[cm_id]["pt"] += 1
                if dr_id in gs_map: gs_map[dr_id]["pd"] += 1
            elif tk == "faceoff":
                w_id = int(det.get("winningPlayerId") or 0)
                l_id = int(det.get("losingPlayerId") or 0)
                if w_id in gs_map: gs_map[w_id]["fow"] += 1
                if l_id in gs_map: gs_map[l_id]["fol"] += 1

        impact = []
        for pid, st_p in gs_map.items():
            if st_p["pos"] == "G":
                if (st_p["sv"] + st_p["ga"]) == 0:
                    continue
                gsax = st_p["xga"] - st_p["ga"]
                gs_val = round(gsax * 0.90 + st_p["sv"] * 0.03, 2)
                impact.append({
                    "id": pid, "n": st_p["n"], "t": st_p["t"], "pos": "G",
                    "line": f"{st_p['sv']}/{st_p['sv'] + st_p['ga']} SV · GSAx {gsax:+.2f}",
                    "gs": gs_val, "gsOff": 0.0, "gsDef": gs_val,
                })
            else:
                gs_off = (
                    st_p["g"] * 0.75 + st_p["a1"] * 0.70 + st_p["a2"] * 0.55
                    + st_p["ixg"] * 0.65 + st_p["sog"] * 0.075 + st_p["pd"] * 0.15
                )
                gs_def = (
                    st_p["blk"] * 0.12 - st_p["pt"] * 0.20
                    + (st_p["fow"] - st_p["fol"]) * 0.015
                )
                gs_tot = round(gs_off + gs_def, 2)
                pts = st_p["g"] + st_p["a1"] + st_p["a2"]
                impact.append({
                    "id": pid, "n": st_p["n"], "t": st_p["t"], "pos": st_p["pos"],
                    "line": f"{st_p['g']}-{st_p['a1'] + st_p['a2']}—{pts} · {st_p['ixg']:.2f} ixG",
                    "gs": gs_tot, "gsOff": round(gs_off, 2), "gsDef": round(gs_def, 2),
                })

        impact.sort(key=lambda x: -x["gs"])
        cards.append({
            "gid": gid,
            "date": last_date,
            "away": a_ab, "home": h_ab,
            "aScore": a_sc, "hScore": h_sc,
            "aXg": round(float(cum_a), 2), "hXg": round(float(cum_h), 2),
            "dtwHome": round(h_win_dtw, 1), "dtwAway": round(100.0 - h_win_dtw, 1),
            "flow": flow,
            "shots": shot_pts,
            "topImpact": impact[:24],
            "star1": impact[0] if impact else None,
        })

    return last_date, cards


def main():
    os.makedirs("data", exist_ok=True)
    completed = discover_completed_games()
    df_shots, df_stints, _ = update_pbp_caches(completed)
    if df_shots.empty:
        raise RuntimeError("Aucun tir Play-by-Play collecté.")

    df_shots, _, xg_meta = train_and_score_xg(df_shots)
    rapm_map, rapm_meta = compute_true_rapm(df_shots, df_stints)
    heatmaps = build_team_heatmaps(df_shots)
    last_date, postgame_cards = build_last_night_postgame(completed, df_shots)

    # Enrichir les noms dans le top RAPM via v11_players.json s'il existe déjà
    name_map = {}
    if os.path.exists("data/v11_players.json"):
        try:
            with open("data/v11_players.json", "r", encoding="utf-8") as f:
                for p in json.load(f).get("players", []):
                    name_map[int(p["id"])] = {"n": p["n"], "t": p["t"], "pos": p["pos"]}
        except Exception:
            pass

    top_rapm = sorted(
        [r for r in rapm_map.values() if r["toi5"] >= 180.0],
        key=lambda x: -x["netXg60"],
    )[:10]
    for r in top_rapm:
        info = name_map.get(r["id"]) or {}
        r["n"] = info.get("n", str(r["id"]))
        r["t"] = info.get("t", "")
        r["pos"] = info.get("pos", "")

    now_utc = _NOW_UTC.strftime("%Y-%m-%dT%H:%M:%SZ")
    pbp_meta = {
        "version": "V11.3-PBP-RAPM-SPATIAL",
        "season": SEASON_ID,
        "updated_utc": now_utc,
        "games_indexed": int(df_shots["gid"].nunique()),
        "xg_model": xg_meta,
        "rapm_5v5": rapm_meta,
        "last_night_date": last_date,
        "last_night_games": len(postgame_cards),
        "top5_rapm_5v5": top_rapm[:5],
        "last_night_highlights": [
            {
                "match": f"{c['away']} {c['aScore']} @ {c['home']} {c['hScore']}",
                "xG": f"{c['aXg']}-{c['hXg']}",
                "dtwHome": c["dtwHome"],
                "mvp": c["star1"]["n"] if c["star1"] else "",
                "mvpGs": c["star1"]["gs"] if c["star1"] else 0,
            }
            for c in postgame_cards[:5]
        ],
    }

    with open("data/v11_pbp_meta.json", "w", encoding="utf-8") as f:
        json.dump(pbp_meta, f, ensure_ascii=False, indent=2)
    with open("data/v11_rapm.json", "w", encoding="utf-8") as f:
        json.dump({"updated_utc": now_utc, "meta": rapm_meta, "players": rapm_map}, f, ensure_ascii=False, separators=(",", ":"))
    with open("data/v11_heatmaps.json", "w", encoding="utf-8") as f:
        json.dump({"updated_utc": now_utc, "teams": heatmaps}, f, ensure_ascii=False, separators=(",", ":"))
    with open("data/v11_postgame.json", "w", encoding="utf-8") as f:
        json.dump({"updated_utc": now_utc, "date": last_date, "games": postgame_cards}, f, ensure_ascii=False, separators=(",", ":"))

    print(f"[DONE] Phase 2 PBP/RAPM/Post-Game complete! Top RAPM: {top_rapm[:3]}")


if __name__ == "__main__":
    main()
