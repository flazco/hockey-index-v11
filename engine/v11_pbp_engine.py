"""
HOCKEY INDEX V11.6 — PBP, HGB xG (SAVED MODEL), TEAM-ADJUSTED 5v5 RAPM,
FULL-ROSTER POST-GAME ARCHIVE V3 (BOXSCORE, GOALIE BATTLE, TOP 5v5 UNITS) & HEATMAPS
"""

import concurrent.futures
import html
import re
import json
import math
import os
import pickle
import time
from collections import defaultdict
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import requests
from scipy import sparse
from scipy.ndimage import gaussian_filter
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import Ridge
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.model_selection import KFold, cross_val_predict

_NOW_UTC = datetime.now(timezone.utc)
SEASON_YEAR = _NOW_UTC.year if _NOW_UTC.month >= 9 else (_NOW_UTC.year - 1)
SEASON_ID = f"{SEASON_YEAR}{SEASON_YEAR + 1}"

HISTORY_DIR = os.path.join("data", "history")
POSTGAME_DIR = os.path.join("data", "postgame")
SHOTS_CACHE = os.path.join(HISTORY_DIR, f"pbp_shots_{SEASON_YEAR}.csv.gz")
STINTS_CACHE = os.path.join(HISTORY_DIR, f"pbp_stints_{SEASON_YEAR}.csv.gz")
XG_MODEL_PATH = os.path.join(HISTORY_DIR, f"xg_model_{SEASON_YEAR}.pkl")
POSTGAME_SCHEMA_V = 6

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
                time.sleep(0.6 * (attempt + 1))
                continue
            return None
        except Exception:
            time.sleep(0.4 * (attempt + 1))
    return None


def parse_mmss(s: str) -> int:
    try:
        parts = str(s or "00:00").split(":")
        return int(parts[0]) * 60 + int(parts[1])
    except Exception:
        return 0


def parse_situation(sit_code: str):
    s = str(sit_code or "1551").strip()
    if len(s) != 4 or not s.isdigit():
        return 1, 5, 5, 1
    return int(s[0]), int(s[1]), int(s[2]), int(s[3])


# ============================================================================
# 1. DÉCOUVERTE DES MATCHS TERMINÉS DE LA SAISON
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
                if g.get("gameType") != 2 or g.get("gameState") not in ("FINAL", "OFF"):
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
# 2. PARSEUR PLAY-BY-PLAY + SHIFT CHARTS (UTILISÉ AUSSI EN LIVE)
# ============================================================================

def infer_attack_directions(plays, home_id: int):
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

def _parse_html_shift_report(url: str, team_id: int, is_home: int, goalie_ids: set, jersey_map: dict, lname_map: dict, shifts_by_per: dict) -> int:
    """Parse un rapport officiel NHL TOI (TH02xxxx.HTM ou TV02xxxx.HTM) en repli du JSON shiftcharts."""
    try:
        r = requests.get(url, headers=HEADERS, timeout=15)
        if r.status_code != 200 or not r.text:
            return 0
    except Exception:
        return 0

    blocks = re.split(r'(?=<td[^>]*class="[^"]*playerHeading[^"]*"[^>]*>)', r.text, flags=re.I)
    added = 0
    for blk in blocks[1:]:
        m_hdr = re.search(r'<td[^>]*class="[^"]*playerHeading[^"]*"[^>]*>(.*?)</td>', blk, flags=re.I | re.S)
        if not m_hdr:
            continue
        hdr_txt = html.unescape(re.sub(r"<[^>]+>", " ", m_hdr.group(1))).strip()
        m_pl = re.match(r"^\s*(\d+)\s+([^,]+)", hdr_txt)
        if not m_pl:
            continue
        sweater = int(m_pl.group(1))
        lname = m_pl.group(2).strip().upper()
        pid = jersey_map.get((team_id, sweater)) or lname_map.get((team_id, lname))
        if not pid or pid in goalie_ids:
            continue

        for m_tr in re.finditer(r'<tr[^>]*class="[^"]*(?:evenColor|oddColor)[^"]*"[^>]*>(.*?)</tr>', blk, flags=re.I | re.S):
            tds = [
                html.unescape(re.sub(r"<[^>]+>", " ", td)).replace("\xa0", " ").strip()
                for td in re.findall(r"<td[^>]*>(.*?)</td>", m_tr.group(1), flags=re.I | re.S)
            ]
            if len(tds) < 5 or not tds[0].isdigit():
                continue
            per_s = tds[1].strip().upper()
            if per_s not in ("1", "2", "3"):
                continue
            per = int(per_s)
            st_s = parse_mmss(tds[2].split("/")[0].strip())
            en_s = parse_mmss(tds[3].split("/")[0].strip())
            if en_s <= st_s:
                continue
            base = (per - 1) * 1200
            shifts_by_per[per].append((base + st_s, base + en_s, pid, is_home))
            added += 1
    return added


def parse_single_game(gid: int, pbp_override=None):
    pbp = pbp_override if pbp_override is not None else get_json(f"https://api-web.nhle.com/v1/gamecenter/{gid}/play-by-play")
    if not pbp or "plays" not in pbp:
        return [], []

    home_id = int((pbp.get("homeTeam") or {}).get("id") or 0)
    away_id = int((pbp.get("awayTeam") or {}).get("id") or 0)
    home_ab = str((pbp.get("homeTeam") or {}).get("abbrev") or "")
    away_ab = str((pbp.get("awayTeam") or {}).get("abbrev") or "")
    gdate = str(pbp.get("gameDate") or "")
    plays = pbp.get("plays") or []

    roster_map = {}
    goalie_ids = set()
    jersey_map = {}
    lname_map = {}
    for sp in pbp.get("rosterSpots") or []:
        pid = int(sp.get("playerId") or 0)
        if not pid:
            continue
        pos = str(sp.get("positionCode") or "F").upper()
        tid = int(sp.get("teamId") or 0)
        roster_map[pid] = {"pos": pos, "tid": tid}
        if pos == "G":
            goalie_ids.add(pid)
        if sp.get("sweaterNumber") is not None:
            try:
                jersey_map[(tid, int(sp["sweaterNumber"]))] = pid
            except Exception:
                pass
        ln = ((sp.get("lastName") or {}).get("default") or "").strip().upper()
        if ln:
            lname_map[(tid, ln)] = pid

    get_dir = infer_attack_directions(plays, home_id)
    shots, faceoffs, goals_times, corsi_events = [], [], [], []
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
            h_zone = z_raw if is_home else ("D" if z_raw == "O" else ("O" if z_raw == "D" else "N"))
            faceoffs.append((per, abs_sec, h_zone))

        if tk == "goal" and per <= 3:
            goals_times.append((abs_sec, is_home))

        if tk in ("shot-on-goal", "missed-shot", "goal", "blocked-shot") and is_5v5:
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
                dx, dy = 89.0 - x_norm, y_norm
                dist = round(math.hypot(dx, dy), 2)
                is_behind = 1 if x_norm > 89.0 else 0
                angle_deg = round(math.degrees(math.atan2(abs(dy), max(0.5, dx))), 1) if not is_behind else 90.0

                att_sk, def_sk = (hsk, ask) if is_home else (ask, hsk)
                def_g = ag if is_home else hg
                is_en = 1 if def_g == 0 else 0
                is_pp = 1 if (not is_en and att_sk > def_sk) else 0
                is_pk = 1 if (not is_en and att_sk < def_sk) else 0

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

    stints = []
    shifts_by_per = defaultdict(list)
    sc_json = get_json(f"https://api.nhle.com/stats/rest/en/shiftcharts?cayenneExp=gameId={gid}", retries=3, timeout=15)
    sc_rows = (sc_json or {}).get("data") or []
    if sc_rows and home_id and away_id:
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
            st_s, en_s = parse_mmss(sh.get("startTime")), parse_mmss(sh.get("endTime"))
            if en_s <= st_s:
                continue
            base = (per - 1) * 1200
            shifts_by_per[per].append((base + st_s, base + en_s, pid, 1 if tid == home_id else 0))

    # Repli automatique sur les rapports HTML officiels NHL (TH / TV) si le JSON shiftcharts est vide
    if not shifts_by_per and home_id and away_id:
        g_str = str(gid)
        if len(g_str) == 10:
            yr = int(g_str[:4])
            s_str = f"{yr}{yr + 1}"
            g_code = g_str[4:]
            _parse_html_shift_report(
                f"https://www.nhl.com/scores/htmlreports/{s_str}/TH{g_code}.HTM",
                home_id, 1, goalie_ids, jersey_map, lname_map, shifts_by_per,
            )
            _parse_html_shift_report(
                f"https://www.nhl.com/scores/htmlreports/{s_str}/TV{g_code}.HTM",
                away_id, 0, goalie_ids, jersey_map, lname_map, shifts_by_per,
            )

    if shifts_by_per and home_id and away_id:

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
            starts, ends, pts = defaultdict(list), defaultdict(list), set()
            for s0, s1, pid, ih in sh_list:
                starts[s0].append((pid, ih))
                ends[s1].append((pid, ih))
                pts.add(s0); pts.add(s1)
            for gsec, _ in goals_times:
                if (per - 1) * 1200 <= gsec <= per * 1200:
                    pts.add(gsec)

            times = sorted(pts)
            h_on, a_on = set(), set()
            fo_list, c_list = fo_by_per[per], corsi_by_per[per]

            for i in range(len(times) - 1):
                t0, t1 = times[i], times[i + 1]
                for pid, ih in ends.get(t0, ()):
                    (h_on if ih else a_on).discard(pid)
                for pid, ih in starts.get(t0, ()):
                    (h_on if ih else a_on).add(pid)
                dt = t1 - t0
                if dt < 2 or len(h_on) != 5 or len(a_on) != 5:
                    continue

                sdiff = max(-2, min(2, sum(1 if hg_flag else -1 for gsec, hg_flag in goals_times if gsec < t0)))
                z_start = 0
                for fsec, hz in fo_list:
                    if abs(fsec - t0) <= 1:
                        z_start = 1 if hz == "O" else (-1 if hz == "D" else 0)
                        break

                h_cf = sum(1 for csec, ih in c_list if t0 <= csec < t1 and ih == 1)
                a_cf = sum(1 for csec, ih in c_list if t0 <= csec < t1 and ih == 0)
                hs, as_ = sorted(h_on), sorted(a_on)

                stints.append({
                    "gid": gid, "per": per, "t0": t0, "t1": t1, "dt": dt,
                    "sdiff": sdiff, "zs": z_start, "h_cf": h_cf, "a_cf": a_cf,
                    "h1": hs[0], "h2": hs[1], "h3": hs[2], "h4": hs[3], "h5": hs[4],
                    "a1": as_[0], "a2": as_[1], "a3": as_[2], "a4": as_[3], "a5": as_[4],
                })

    return shots, stints


def update_pbp_caches(completed_games):
    os.makedirs(HISTORY_DIR, exist_ok=True)
    df_shots = pd.read_csv(SHOTS_CACHE, compression="gzip", low_memory=False) if os.path.exists(SHOTS_CACHE) else pd.DataFrame()
    df_stints = pd.read_csv(STINTS_CACHE, compression="gzip", low_memory=False) if os.path.exists(STINTS_CACHE) else pd.DataFrame()

    cached_shot_gids = set(df_shots["gid"].astype(int).unique()) if not df_shots.empty else set()
    cached_stint_gids = set(df_stints["gid"].astype(int).unique()) if not df_stints.empty else set()

    missing_both = [g["gid"] for g in completed_games if g["gid"] not in cached_shot_gids]
    missing_stints_only = [g["gid"] for g in completed_games if g["gid"] in cached_shot_gids and g["gid"] not in cached_stint_gids]
    to_fetch = missing_both + missing_stints_only
    missing_both_set = set(missing_both)

    print(
        f"[PBP] Cached shots: {len(cached_shot_gids)} | Cached stints: {len(cached_stint_gids)} "
        f"| New games: {len(missing_both)} | Stints backfill: {len(missing_stints_only)}"
    )

    if to_fetch:
        new_shots, new_stints = [], []

        def fetch_pair(gid):
            sh, st = parse_single_game(gid)
            return gid, sh, st

        stints_recovered = 0
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
            for gid, sh, st in ex.map(fetch_pair, to_fetch):
                if gid in missing_both_set:
                    new_shots.extend(sh)
                if st:
                    stints_recovered += 1
                    new_stints.extend(st)
        print(f"[PBP] Stints recovered in this run: {stints_recovered}/{len(to_fetch)} games ({len(new_stints):,} stints)")

        if new_shots:
            df_new_sh = pd.DataFrame(new_shots)
            df_shots = pd.concat([df_shots, df_new_sh], ignore_index=True) if not df_shots.empty else df_new_sh
            df_shots.to_csv(SHOTS_CACHE, index=False, compression="gzip")
        if new_stints:
            df_new_st = pd.DataFrame(new_stints)
            df_stints = pd.concat([df_stints, df_new_st], ignore_index=True) if not df_stints.empty else df_new_st
            df_stints.to_csv(STINTS_CACHE, index=False, compression="gzip")

    return df_shots, df_stints


# ============================================================================
# 3. MODÈLE xG SPATIAL (HistGradientBoosting + EXPORT POUR LIVE ENGINE)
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
        max_iter=240, max_depth=5, learning_rate=0.045,
        min_samples_leaf=45, l2_regularization=2.5, random_state=42,
    )
    cv = KFold(n_splits=5, shuffle=True, random_state=42)
    oof_probs = cross_val_predict(model, X, y, cv=cv, method="predict_proba")[:, 1]
    brier = round(float(brier_score_loss(y, oof_probs)), 5)
    auc = round(float(roc_auc_score(y, oof_probs)), 4)

    model.fit(X, y)
    os.makedirs(HISTORY_DIR, exist_ok=True)
    with open(XG_MODEL_PATH, "wb") as f:
        pickle.dump(model, f)

    df_shots = df_shots.copy()
    df_shots["xg"] = np.clip(model.predict_proba(X)[:, 1], 0.002, 0.96).round(4)
    print(f"[xG-HGB] Calibrated on {len(df_shots):,} shots ({int(y.sum())} goals) | OOF Brier={brier} | OOF AUC={auc}")
    return df_shots, {"model": "HistGradientBoosting", "shots": int(len(df_shots)), "goals": int(y.sum()), "brier": brier, "auc": auc}


# ============================================================================
# 4. STINTS xG + TRUE 5v5 RAPM
# ============================================================================

def attach_xg_to_stints(df_shots: pd.DataFrame, df_stints: pd.DataFrame) -> pd.DataFrame:
    if df_stints.empty:
        return df_stints
    st = df_stints.copy().reset_index(drop=True)
    h_xg = np.zeros(len(st), dtype=np.float64)
    a_xg = np.zeros(len(st), dtype=np.float64)

    if not df_shots.empty:
        sh5 = df_shots[df_shots["is_5v5"] == 1]
        sh_groups = sh5.groupby(["gid", "per"])
        st_groups = st.groupby(["gid", "per"])

        for key, st_sub in st_groups:
            if key not in sh_groups.groups:
                continue
            sh_sub = sh_groups.get_group(key)
            t0s, t1s = st_sub["t0"].values, st_sub["t1"].values
            orig_idx = st_sub.index.values
            ord_pos = np.argsort(t0s)
            t0_s, t1_s, idx_s = t0s[ord_pos], t1s[ord_pos], orig_idx[ord_pos]

            secs, xgs, ihs = sh_sub["sec"].values, sh_sub["xg"].values, sh_sub["is_home"].values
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
    return st


def compute_true_rapm(df_shots: pd.DataFrame, st: pd.DataFrame):
    if st.empty:
        return {}, {"stints": 0, "players": 0, "alpha_xg": 0}

    h_cols = ["h1", "h2", "h3", "h4", "h5"]
    a_cols = ["a1", "a2", "a3", "a4", "a5"]
    all_pids = sorted(int(x) for x in pd.unique(st[h_cols + a_cols].values.ravel()) if int(x) > 0)
    pid_to_col = {pid: i for i, pid in enumerate(all_pids)}
    n_p, n_st = len(all_pids), len(st)

    toi_sec = defaultdict(float)
    dt_vals = st["dt"].values.astype(np.float64)
    for col in h_cols + a_cols:
        vals = st[col].values
        for idx_r in range(n_st):
            toi_sec[int(vals[idx_r])] += dt_vals[idx_r]

    gid_teams = {}
    for _, r in df_shots[df_shots["is_home"] == 1].drop_duplicates("gid").iterrows():
        gid_teams[int(r["gid"])] = (str(r["tm"]), str(r["opp"]))
    all_tms = sorted({t for pair in gid_teams.values() for t in pair if t})
    tm_to_col = {tm: i for i, tm in enumerate(all_tms)}
    n_tm = len(all_tms)

    n_ctx = 7
    base_tm = 2 * n_p
    base_ctx = 2 * n_p + 2 * n_tm
    n_cols, n_rows = base_ctx + n_ctx, 2 * n_st

    rows_idx, cols_idx, vals_arr = [], [], []
    y_xg = np.zeros(n_rows, dtype=np.float64)
    y_cf = np.zeros(n_rows, dtype=np.float64)
    weights = np.zeros(n_rows, dtype=np.float64)

    h_mat, a_mat = st[h_cols].values, st[a_cols].values
    h_xg_vals, a_xg_vals = st["h_xg"].values, st["a_xg"].values
    gid_vals, sdiff_vals, zs_vals = st["gid"].values, st["sdiff"].values, st["zs"].values
    h_cf_vals, a_cf_vals = st["h_cf"].values, st["a_cf"].values
    score_col_map = {-2: 1, -1: 2, 1: 3, 2: 4}

    for i in range(n_st):
        wt_hr = dt_vals[i] / 3600.0
        r_h, r_a = 2 * i, 2 * i + 1
        weights[r_h] = wt_hr; weights[r_a] = wt_hr
        y_xg[r_h] = h_xg_vals[i] / wt_hr; y_xg[r_a] = a_xg_vals[i] / wt_hr
        y_cf[r_h] = h_cf_vals[i] / wt_hr; y_cf[r_a] = a_cf_vals[i] / wt_hr

        htm, atm = gid_teams.get(int(gid_vals[i]), ("", ""))
        ht_c, at_c = tm_to_col.get(htm, -1), tm_to_col.get(atm, -1)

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
            best_loss, best_alpha = avg_loss, alpha

    m_xg = Ridge(alpha=best_alpha, solver="lsqr", fit_intercept=True, max_iter=450)
    m_xg.fit(X_sp, y_xg, sample_weight=weights)
    m_cf = Ridge(alpha=best_alpha * 1.25, solver="lsqr", fit_intercept=True, max_iter=450)
    m_cf.fit(X_sp, y_cf, sample_weight=weights)

    off_xg, def_xg = m_xg.coef_[:n_p], -m_xg.coef_[n_p:2 * n_p]
    off_cf, def_cf = m_cf.coef_[:n_p], -m_cf.coef_[n_p:2 * n_p]

    rapm_rows = []
    for i, pid in enumerate(all_pids):
        ox, dx = float(off_xg[i]), float(def_xg[i])
        rapm_rows.append({
            "id": pid, "toi5": round(toi_sec[pid] / 60.0, 1),
            "xgf60": round(ox, 3), "xga60": round(dx, 3), "netXg60": round(ox + dx, 3),
            "cf60": round(float(off_cf[i]), 2), "ca60": round(float(def_cf[i]), 2),
        })

    df_r = pd.DataFrame(rapm_rows)
    df_r["offPct"] = (1.0 + df_r["xgf60"].rank(pct=True) * 98.0).round().astype(int)
    df_r["defPct"] = (1.0 + df_r["xga60"].rank(pct=True) * 98.0).round().astype(int)
    df_r["netPct"] = (1.0 + df_r["netXg60"].rank(pct=True) * 98.0).round().astype(int)

    rapm_map = {int(r["id"]): r for r in df_r.to_dict(orient="records")}
    print(f"[RAPM] Solved 5v5 Sparse Ridge (alpha={best_alpha}) over {n_st:,} stints for {n_p} skaters")
    return rapm_map, {"stints": int(n_st), "players": int(n_p), "alpha_xg": float(best_alpha)}


# ============================================================================
# 5. HEATMAPS SPATIALES 32 ÉQUIPES
# ============================================================================

def build_team_heatmaps(df_shots: pd.DataFrame):
    sh5 = df_shots[(df_shots["is_5v5"] == 1) & (df_shots["x"] >= 25.0) & (df_shots["x"] <= 89.0)].copy()
    if sh5.empty:
        return {}

    x_edges = np.linspace(25.0, 89.0, 9)
    y_edges = np.linspace(-42.0, 42.0, 8)

    def hist_smooth(sub_df, n_games):
        H, _, _ = np.histogram2d(sub_df["x"].values, sub_df["y"].values, bins=[x_edges, y_edges], weights=sub_df["xg"].values)
        return gaussian_filter(H / max(1, n_games), sigma=0.85)

    games_per_team = sh5.groupby("tm")["gid"].nunique().to_dict()
    total_team_games = sum(games_per_team.values()) or 1
    lg_grid = hist_smooth(sh5, total_team_games)
    lg_safe = np.maximum(lg_grid, 0.004)

    def zone_pct(sub_df, n_g):
        if sub_df.empty:
            return {"lowSlot": 0.0, "highSlot": 0.0, "flanks": 0.0, "point": 0.0}
        x, y, xg = sub_df["x"].values, np.abs(sub_df["y"].values), sub_df["xg"].values
        return {
            "lowSlot": round(float(xg[(x >= 69) & (y <= 14)].sum() / max(1, n_g)), 3),
            "highSlot": round(float(xg[(x >= 52) & (x < 69) & (y <= 16)].sum() / max(1, n_g)), 3),
            "flanks": round(float(xg[(x >= 52) & (y > 16)].sum() / max(1, n_g)), 3),
            "point": round(float(xg[(x < 52)].sum() / max(1, n_g)), 3),
        }

    lg_zones = zone_pct(sh5, total_team_games)
    rel_zones = lambda z: {k: round(((z[k] - lg_zones[k]) / max(0.01, lg_zones[k])) * 100.0, 1) for k in lg_zones}

    out = {}
    for tm in sorted(games_per_team.keys()):
        ng = games_per_team[tm]
        off_sub, def_sub = sh5[sh5["tm"] == tm], sh5[sh5["opp"] == tm]
        off_rel = np.clip(((hist_smooth(off_sub, ng) - lg_grid) / lg_safe) * 100.0, -65.0, 65.0).round(0).astype(int)
        def_rel = np.clip(((hist_smooth(def_sub, ng) - lg_grid) / lg_safe) * 100.0, -65.0, 65.0).round(0).astype(int)
        out[tm] = {
            "gp": int(ng),
            "offGrid": off_rel.tolist(), "defGrid": def_rel.tolist(),
            "offZones": rel_zones(zone_pct(off_sub, ng)),
            "defZones": rel_zones(zone_pct(def_sub, ng)),
        }
    return out


# ============================================================================
# 6. CARTE POST-GAME / LIVE V3 (ROSTERS COMPLETS, BOXSCORE, GARDIENS, TRIOS 5v5)
# ============================================================================

def compute_game_onice_map(st: pd.DataFrame):
    oi = defaultdict(lambda: defaultdict(lambda: [0.0, 0.0, 0.0]))
    if st.empty:
        return oi
    gids, dts = st["gid"].values, st["dt"].values
    hxgs, axgs = st["h_xg"].values, st["a_xg"].values
    h_mat = st[["h1", "h2", "h3", "h4", "h5"]].values
    a_mat = st[["a1", "a2", "a3", "a4", "a5"]].values

    for i in range(len(st)):
        g_d = oi[int(gids[i])]
        dt, hx, ax = float(dts[i]), float(hxgs[i]), float(axgs[i])
        for p in h_mat[i]:
            rec = g_d[int(p)]
            rec[0] += dt; rec[1] += hx; rec[2] += ax
        for p in a_mat[i]:
            rec = g_d[int(p)]
            rec[0] += dt; rec[1] += ax; rec[2] += hx
    return oi


def extract_top_5v5_units(st_game: pd.DataFrame, roster: dict):
    """Identifie le meilleur trio (3F) et la meilleure paire défensive (2D) à 5v5 pour chaque équipe."""
    empty_res = {"away": {"line": None, "pair": None}, "home": {"line": None, "pair": None}}
    if st_game is None or st_game.empty:
        return empty_res

    def last_name(pid):
        nm = (roster.get(int(pid)) or {}).get("n", "")
        parts = nm.split()
        return parts[-1] if parts else str(pid)

    def pick_best(acc_dict, min_sec):
        if not acc_dict:
            return None
        cands = [(k, v) for k, v in acc_dict.items() if v[0] >= min_sec]
        if not cands:
            cands = sorted(acc_dict.items(), key=lambda kv: -kv[1][0])[:3]
        best_k, best_v = max(cands, key=lambda kv: (kv[1][1] - kv[1][2]) + kv[1][0] / 3600.0 * 0.15)
        return {
            "names": " – ".join(last_name(p) for p in best_k),
            "toi": round(best_v[0] / 60.0, 1),
            "xgf": round(best_v[1], 2),
            "xga": round(best_v[2], 2),
        }

    h_lines, h_pairs = defaultdict(lambda: [0.0, 0.0, 0.0]), defaultdict(lambda: [0.0, 0.0, 0.0])
    a_lines, a_pairs = defaultdict(lambda: [0.0, 0.0, 0.0]), defaultdict(lambda: [0.0, 0.0, 0.0])

    h_mat = st_game[["h1", "h2", "h3", "h4", "h5"]].values
    a_mat = st_game[["a1", "a2", "a3", "a4", "a5"]].values
    dts, hxgs, axgs = st_game["dt"].values, st_game["h_xg"].values, st_game["a_xg"].values

    for i in range(len(st_game)):
        dt, hx, ax = float(dts[i]), float(hxgs[i]), float(axgs[i])
        for pids, lines_d, pairs_d, xgf, xga in (
            (h_mat[i], h_lines, h_pairs, hx, ax),
            (a_mat[i], a_lines, a_pairs, ax, hx),
        ):
            fwds = tuple(sorted(int(p) for p in pids if (roster.get(int(p)) or {}).get("pos") != "D"))
            defs = tuple(sorted(int(p) for p in pids if (roster.get(int(p)) or {}).get("pos") == "D"))
            if len(fwds) == 3:
                rec = lines_d[fwds]; rec[0] += dt; rec[1] += xgf; rec[2] += xga
            if len(defs) == 2:
                rec = pairs_d[defs]; rec[0] += dt; rec[1] += xgf; rec[2] += xga

    return {
        "away": {"line": pick_best(a_lines, 240.0), "pair": pick_best(a_pairs, 300.0)},
        "home": {"line": pick_best(h_lines, 240.0), "pair": pick_best(h_pairs, 300.0)},
    }


def _dtw_sim(h_xgs, a_xgs, seed):
    rng = np.random.default_rng(seed)
    n_sim = 10000
    h_sim = (rng.random((n_sim, len(h_xgs))) < h_xgs[None, :]).sum(axis=1) if len(h_xgs) else np.zeros(n_sim)
    a_sim = (rng.random((n_sim, len(a_xgs))) < a_xgs[None, :]).sum(axis=1) if len(a_xgs) else np.zeros(n_sim)
    return float(np.mean(h_sim > a_sim) + 0.5 * np.mean(h_sim == a_sim)) * 100.0


def fetch_boxscore_player_map(gid: int):
    """Récupère le vrai TOI total, Hits et Blocks depuis l'endpoint officiel boxscore."""
    bx = get_json(f"https://api-web.nhle.com/v1/gamecenter/{gid}/boxscore", retries=2, timeout=15)
    out = {}
    pbg = (bx or {}).get("playerByGameStats") or {}
    for side in ("awayTeam", "homeTeam"):
        s_obj = pbg.get(side) or {}
        for grp in ("forwards", "defense", "goalies"):
            for pl in s_obj.get(grp) or []:
                pid = int(pl.get("playerId") or 0)
                if not pid:
                    continue
                toi_str = str(pl.get("toi") or "00:00")
                out[pid] = {
                    "toiStr": toi_str,
                    "toiSec": parse_mmss(toi_str),
                    "hits": int(pl.get("hits") or 0),
                    "blk": int(pl.get("blockedShots") or 0),
                }
    return out


def fetch_right_rail_stats(gid: int):
    """Récupère PP X/Y, Hits, Blocks, Giveaways, Takeaways et PIM d'équipe."""
    rr = get_json(f"https://api-web.nhle.com/v1/gamecenter/{gid}/right-rail", retries=1, timeout=10)
    out = {"away": {}, "home": {}}
    for item in (rr or {}).get("teamGameStats") or []:
        if not isinstance(item, dict):
            continue
        cat = str(item.get("category") or "")
        av, hv = item.get("awayValue"), item.get("homeValue")
        if cat == "powerPlay":
            out["away"]["ppStr"] = str(av or "")
            out["home"]["ppStr"] = str(hv or "")
        elif cat in ("hits", "blockedShots", "giveaways", "takeaways", "pim"):
            key = {"hits": "hits", "blockedShots": "blk", "giveaways": "gv", "takeaways": "tk", "pim": "pim"}[cat]
            try:
                out["away"][key] = int(float(av or 0))
                out["home"][key] = int(float(hv or 0))
            except Exception:
                pass
    return out
    

def compute_onice_5v5_goals(pbp, st_game: pd.DataFrame, home_id: int):
    """Attribue chaque but 5v5 aux 10 patineurs présents sur la glace au moment du but."""
    gf_ga = defaultdict(lambda: [0, 0])
    if st_game is None or st_game.empty:
        return gf_ga

    st_by_per = {}
    for per, grp in st_game.groupby("per"):
        st_by_per[int(per)] = (
            grp["t0"].values, grp["t1"].values,
            grp[["h1", "h2", "h3", "h4", "h5"]].values,
            grp[["a1", "a2", "a3", "a4", "a5"]].values,
        )

    for p in pbp.get("plays") or []:
        if p.get("typeDescKey") != "goal":
            continue
        per_d = p.get("periodDescriptor") or {}
        per = int(per_d.get("number") or 0)
        if per < 1 or per > 3 or per not in st_by_per:
            continue
        ag, ask, hsk, hg = parse_situation(p.get("situationCode"))
        if not (ag == 1 and hg == 1 and ask == 5 and hsk == 5):
            continue
        sec = (per - 1) * 1200 + parse_mmss(p.get("timeInPeriod"))
        tid = int((p.get("details") or {}).get("eventOwnerTeamId") or 0)
        is_h = (tid == home_id)
        t0s, t1s, h_mat, a_mat = st_by_per[per]
        # Un shift s'arrête souvent exactement à la seconde du but -> on teste (sec - 0.5)
        probe = sec - 0.5
        hits = np.where((t0s <= probe) & (probe < t1s))[0]
        if not len(hits):
            hits = np.where((t0s <= sec) & (sec <= t1s))[0]
        if len(hits):
            idx = int(hits[0])
            scorers = h_mat[idx] if is_h else a_mat[idx]
            defenders = a_mat[idx] if is_h else h_mat[idx]
            for pid in scorers:
                gf_ga[int(pid)][0] += 1
            for pid in defenders:
                gf_ga[int(pid)][1] += 1
    return gf_ga



def build_single_postgame_card_v3(g_meta, g_shots: pd.DataFrame, oi_game: dict, st_game: pd.DataFrame = None, pbp_override=None):
    gid = int(g_meta["gid"])
    pbp = pbp_override if pbp_override is not None else get_json(f"https://api-web.nhle.com/v1/gamecenter/{gid}/play-by-play")
    if not pbp:
        return None

    bx_map = fetch_boxscore_player_map(gid)
    rr_stats = fetch_right_rail_stats(gid)
    shot_out_lookup = {}
    for pl in pbp.get("plays") or []:
        tk_o = pl.get("typeDescKey", "")
        if tk_o not in ("shot-on-goal", "missed-shot"):
            continue
        pd_o = pl.get("periodDescriptor") or {}
        if str(pd_o.get("periodType") or "REG") == "SO":
            continue
        per_o = int(pd_o.get("number") or 1)
        sec_o = (per_o - 1) * 1200 + parse_mmss(pl.get("timeInPeriod"))
        det_o = pl.get("details") or {}
        sh_o = int(det_o.get("shootingPlayerId") or 0)
        reason_o = str(det_o.get("reason") or "").lower()
        if tk_o == "shot-on-goal":
            lbl_o = "SAVE"
        elif "crossbar" in reason_o:
            lbl_o = "BAR"
        elif "post" in reason_o:
            lbl_o = "POST"
        elif any(k in reason_o for k in ("wide", "over", "high", "short")):
            lbl_o = "WIDE"
        else:
            lbl_o = "MISS"
        shot_out_lookup[(per_o, sec_o, sh_o)] = lbl_o
        shot_out_lookup[(per_o, sec_o)] = lbl_o
    h_meta = pbp.get("homeTeam") or {}
    a_meta = pbp.get("awayTeam") or {}
    h_id, a_id = int(h_meta.get("id") or 0), int(a_meta.get("id") or 0)
    h_ab = str(h_meta.get("abbrev") or g_meta.get("home") or "")
    a_ab = str(a_meta.get("abbrev") or g_meta.get("away") or "")
    h_sc, a_sc = int(h_meta.get("score") or 0), int(a_meta.get("score") or 0)

    g_state = str(pbp.get("gameState") or "FINAL").upper()
    clk = pbp.get("clock") or {}
    per_d = pbp.get("periodDescriptor") or {}
    per_num = int(per_d.get("number") or 3)
    per_type = str(per_d.get("periodType") or "REG")
    if g_state in ("FINAL", "OFF"):
        status_lbl = "FINAL/SO" if per_type == "SO" else ("FINAL/OT" if per_type == "OT" else "FINAL")
    elif clk.get("inIntermission"):
        status_lbl = f"INT {per_num}"
    else:
        p_txt = "OT" if per_type == "OT" else f"P{per_num}"
        status_lbl = f"{p_txt} · {clk.get('timeRemaining') or 'LIVE'}"

    roster = {}
    for sp in pbp.get("rosterSpots") or []:
        pid = int(sp.get("playerId") or 0)
        if not pid:
            continue
        fn = (sp.get("firstName") or {}).get("default", "").strip()
        ln = (sp.get("lastName") or {}).get("default", "").strip()
        tid = int(sp.get("teamId") or 0)
        tm_ab = h_ab if tid == h_id else a_ab
        hs = str(sp.get("headshot") or f"https://assets.nhle.com/mugs/nhl/{SEASON_ID}/{tm_ab}/{pid}.png")
        roster[pid] = {
            "id": pid, "n": f"{fn} {ln}".strip(),
            "sn": f"{fn[:1]}. {ln}".strip() if fn else ln,
            "t": tm_ab, "hs": hs,
            "pos": str(sp.get("positionCode") or "F").upper(),
        }

    oi_goals = compute_onice_5v5_goals(pbp, st_game, h_id)
    shifts_ready = bool(oi_game)

    g_sh = g_shots.sort_values(["per", "sec"]) if (g_shots is not None and not g_shots.empty) else pd.DataFrame()
    h_xgs = g_sh[g_sh["is_home"] == 1]["xg"].values if not g_sh.empty else np.array([])
    a_xgs = g_sh[g_sh["is_home"] == 0]["xg"].values if not g_sh.empty else np.array([])
    h_xgs5 = g_sh[(g_sh["is_home"] == 1) & (g_sh["is_5v5"] == 1)]["xg"].values if not g_sh.empty else np.array([])
    a_xgs5 = g_sh[(g_sh["is_home"] == 0) & (g_sh["is_5v5"] == 1)]["xg"].values if not g_sh.empty else np.array([])

    h_dtw = _dtw_sim(h_xgs, a_xgs, gid % 100000)
    h_dtw5 = _dtw_sim(h_xgs5, a_xgs5, (gid + 77) % 100000)

    flow = [{"m": 0.0, "h": 0.0, "a": 0.0, "h5": 0.0, "a5": 0.0}]
    shot_pts = []
    goal_xg_lookup = {}
    cum_h, cum_a, cum_h5, cum_a5 = 0.0, 0.0, 0.0, 0.0
    box = {
        "home": {"xgAll": 0.0, "xg5v5": 0.0, "xgPp": 0.0, "sog": 0, "hd": 0, "foW": 0, "pXg": [0.0, 0.0, 0.0], "pG": [0, 0, 0], "pSog": [0, 0, 0], "pHd": [0, 0, 0]},
        "away": {"xgAll": 0.0, "xg5v5": 0.0, "xgPp": 0.0, "sog": 0, "hd": 0, "foW": 0, "pXg": [0.0, 0.0, 0.0], "pG": [0, 0, 0], "pSog": [0, 0, 0], "pHd": [0, 0, 0]},
    }

    gs_map = {
        pid: {
            "id": pid, "n": info["n"], "t": info["t"], "pos": info["pos"],
            "g": 0, "a1": 0, "a2": 0, "sog": 0, "blk": 0, "pd": 0, "pt": 0,
            "fow": 0, "fol": 0, "ixg": 0.0, "ga": 0, "sv": 0, "xga": 0.0,
            "hdSog": 0, "hdSv": 0, "touched": False,
        }
        for pid, info in roster.items()
    }

    if not g_sh.empty:
        for _, s in g_sh.iterrows():
            minute = round(float(s["sec"]) / 60.0, 1)
            is_h, is_5, is_pp, is_pk, is_en = int(s["is_home"]), int(s["is_5v5"]), int(s["is_pp"]), int(s["is_pk"]), int(s["is_en"])
            is_g, is_sog, xg_v = int(s["is_goal"]), int(s["is_sog"]), float(s["xg"])
            per_v = int(s["per"])
            per_i = min(2, max(0, per_v - 1))
            sit = "EN" if is_en else ("PP" if is_pp else ("SH" if is_pk else ("5v5" if is_5 else "EV")))

            side = "home" if is_h == 1 else "away"
            box[side]["xgAll"] += xg_v
            if is_5: box[side]["xg5v5"] += xg_v
            if is_pp: box[side]["xgPp"] += xg_v
            if is_sog:
                box[side]["sog"] += 1
                box[side]["pSog"][per_i] += 1
            if xg_v >= 0.12:
                box[side]["hd"] += 1
                box[side]["pHd"][per_i] += 1
            box[side]["pXg"][per_i] += xg_v

            if is_h == 1:
                cum_h += xg_v
                if is_5: cum_h5 += xg_v
            else:
                cum_a += xg_v
                if is_5: cum_a5 += xg_v

            pt = {"m": minute, "h": round(cum_h, 2), "a": round(cum_a, 2), "h5": round(cum_h5, 2), "a5": round(cum_a5, 2)}
            if is_g:
                pt["g"] = 1; pt["gh"] = is_h; pt["sit"] = sit
                goal_xg_lookup[(per_v, int(s["sec"]), int(s["shooter"]))] = round(xg_v, 2)
                goal_xg_lookup[(per_v, int(s["sec"]))] = round(xg_v, 2)
            flow.append(pt)

            sh_id, gk_id = int(s["shooter"]), int(s["goalie"])
            sh_info = roster.get(sh_id) or {}
            shot_pts.append({
                "x": float(s["x"]) if is_h == 1 else -float(s["x"]),
                "y": float(s["y"]) if is_h == 1 else -float(s["y"]),
                "xg": round(xg_v, 3), "g": is_g, "h": is_h, "is5": is_5, "sit": sit,
                "st": str(s.get("stype") or "wrist"), "reb": int(s.get("reb") or 0), "rush": int(s.get("rush") or 0),
                "p": sh_info.get("n", ""), "m": minute,
                "out": "" if is_g else shot_out_lookup.get((per_v, int(s["sec"]), sh_id), shot_out_lookup.get((per_v, int(s["sec"])), "SAVE" if is_sog else "MISS")),
            })

            if sh_id in gs_map:
                gs_map[sh_id]["ixg"] += xg_v; gs_map[sh_id]["touched"] = True
                if is_sog: gs_map[sh_id]["sog"] += 1
            if gk_id in gs_map and is_sog:
                gs_map[gk_id]["xga"] += xg_v; gs_map[gk_id]["touched"] = True
                if xg_v >= 0.12: gs_map[gk_id]["hdSog"] += 1
                if is_g: gs_map[gk_id]["ga"] += 1
                else:
                    gs_map[gk_id]["sv"] += 1
                    if xg_v >= 0.12: gs_map[gk_id]["hdSv"] += 1

    scoring = []
    run_a, run_h = 0, 0
    for p in pbp.get("plays") or []:
        p_desc = p.get("periodDescriptor") or {}
        if str(p_desc.get("periodType") or "REG") == "SO":
            continue
        tk, det = p.get("typeDescKey", ""), p.get("details") or {}
        if tk == "goal":
            per_v = int(p_desc.get("number") or 1)
            per_i = min(2, max(0, per_v - 1))
            t_str = str(p.get("timeInPeriod") or "00:00")
            abs_sec = (per_v - 1) * 1200 + parse_mmss(t_str)
            tid = int(det.get("eventOwnerTeamId") or 0)
            is_h = 1 if tid == h_id else 0
            tm_ab = h_ab if is_h else a_ab
            box["home" if is_h else "away"]["pG"][per_i] += 1

            if is_h:
                run_h += 1
            else:
                run_a += 1
            cur_a = int(det.get("awayScore") if det.get("awayScore") is not None else run_a)
            cur_h = int(det.get("homeScore") if det.get("homeScore") is not None else run_h)

            ag, ask, hsk, hg = parse_situation(p.get("situationCode"))
            att_sk, def_sk = (hsk, ask) if is_h else (ask, hsk)
            def_g = ag if is_h else hg
            g_sit = "EN" if def_g == 0 else ("PPG" if att_sk > def_sk else ("SHG" if att_sk < def_sk else "EV"))

            sc_id = int(det.get("scoringPlayerId") or 0)
            a1_id = int(det.get("assist1PlayerId") or 0)
            a2_id = int(det.get("assist2PlayerId") or 0)
            sc_inf = roster.get(sc_id) or {}
            a1_inf = roster.get(a1_id) or {}
            a2_inf = roster.get(a2_id) or {}

            assists = []
            if a1_id:
                t1 = det.get("assist1PlayerTotal")
                assists.append(f"{a1_inf.get('sn', '')} ({t1})" if t1 is not None else a1_inf.get("sn", ""))
            if a2_id:
                t2 = det.get("assist2PlayerTotal")
                assists.append(f"{a2_inf.get('sn', '')} ({t2})" if t2 is not None else a2_inf.get("sn", ""))

            g_xg = goal_xg_lookup.get((per_v, abs_sec, sc_id), goal_xg_lookup.get((per_v, abs_sec), 0.0))
            st_raw = str(det.get("shotType") or "wrist").replace("-", " ").title()
            scoring.append({
                "per": per_v, "pType": str(p_desc.get("periodType") or "REG"),
                "t": t_str, "m": round(abs_sec / 60.0, 1),
                "tm": tm_ab, "h": is_h, "sit": g_sit,
                "pid": sc_id, "n": sc_inf.get("n", ""), "hs": sc_inf.get("hs", ""),
                "gNum": int(det.get("scoringPlayerTotal") or 0),
                "assists": ", ".join(x for x in assists if x) or "Unassisted",
                "st": st_raw, "xg": round(float(g_xg), 2),
                "aSc": cur_a, "hSc": cur_h,
            })

            for key_id, col in (("scoringPlayerId", "g"), ("assist1PlayerId", "a1"), ("assist2PlayerId", "a2")):
                pid = int(det.get(key_id) or 0)
                if pid in gs_map: gs_map[pid][col] += 1; gs_map[pid]["touched"] = True
        elif tk == "blocked-shot":
            pid = int(det.get("blockingPlayerId") or 0)
            if pid in gs_map: gs_map[pid]["blk"] += 1; gs_map[pid]["touched"] = True
        elif tk == "penalty":
            c_id, d_id = int(det.get("committedByPlayerId") or 0), int(det.get("drawnByPlayerId") or 0)
            if c_id in gs_map: gs_map[c_id]["pt"] += 1; gs_map[c_id]["touched"] = True
            if d_id in gs_map: gs_map[d_id]["pd"] += 1; gs_map[d_id]["touched"] = True
        elif tk == "faceoff":
            w_id, l_id = int(det.get("winningPlayerId") or 0), int(det.get("losingPlayerId") or 0)
            if w_id in gs_map:
                gs_map[w_id]["fow"] += 1; gs_map[w_id]["touched"] = True
                box["home" if gs_map[w_id]["t"] == h_ab else "away"]["foW"] += 1
            if l_id in gs_map: gs_map[l_id]["fol"] += 1; gs_map[l_id]["touched"] = True

    fo_total = box["home"]["foW"] + box["away"]["foW"]
    for side in ("home", "away"):
        box[side]["xgAll"] = round(box[side]["xgAll"], 2)
        box[side]["xg5v5"] = round(box[side]["xg5v5"], 2)
        box[side]["xgPp"] = round(box[side]["xgPp"], 2)
        box[side]["pXg"] = [round(v, 2) for v in box[side]["pXg"]]
        box[side]["foPct"] = round((box[side]["foW"] / fo_total) * 100.0, 1) if fo_total > 0 else 50.0

    all_impact, goalies_out = [], {"away": [], "home": []}
    for pid, st_p in gs_map.items():
        bx_p = bx_map.get(pid) or {}
        toi_tot_sec = int(bx_p.get("toiSec") or 0)
        toi_tot_str = str(bx_p.get("toiStr") or "")
        hits_p = int(bx_p.get("hits") or 0)
        blk_p = max(st_p["blk"], int(bx_p.get("blk") or 0))

        if st_p["pos"] == "G":
            sog_g = st_p["sv"] + st_p["ga"]
            if sog_g == 0:
                continue
            gsax = st_p["xga"] - st_p["ga"]
            gs_val = round(gsax * 0.90 + st_p["sv"] * 0.03, 2)
            sv_pct = round(st_p["sv"] / sog_g, 3)
            hd_pct = round((st_p["hdSv"] / st_p["hdSog"]) * 100.0, 1) if st_p["hdSog"] > 0 else None
            rec = {
                "id": pid, "n": st_p["n"], "t": st_p["t"], "pos": "G",
                "toiTot": toi_tot_str or "60:00", "toi5": 0.0,
                "g": 0, "a": 0, "pts": 0, "sog": 0, "ixg": 0.0, "oiXgf": 0.0, "oiXga": 0.0, "oiGf": 0, "oiGa": 0,
                "sv": st_p["sv"], "sogA": sog_g, "ga": st_p["ga"], "svPct": sv_pct,
                "xga": round(st_p["xga"], 2), "gsax": round(gsax, 2),
                "hdSv": st_p["hdSv"], "hdSog": st_p["hdSog"], "hdSvPct": hd_pct,
                "line": f"{st_p['sv']}/{sog_g} SV ({sv_pct:.3f}) · GSAx {gsax:+.2f}",
                "gs": gs_val, "gsOff": 0.0, "gsDef": gs_val,
            }
            all_impact.append(rec)
            goalies_out["home" if st_p["t"] == h_ab else "away"].append(rec)
        else:
            oi_sec, oi_xgf, oi_xga = oi_game.get(pid, (0.0, 0.0, 0.0))
            oi_gf, oi_ga = oi_goals.get(pid, (0, 0))
            if toi_tot_sec == 0 and oi_sec == 0 and not st_p["touched"]:
                if shifts_ready or bx_map:
                    continue
            avg_xg = oi_sec * (2.40 / 3600.0)
            oi_off = (oi_xgf - avg_xg) * 0.65 + oi_gf * 0.15 if oi_sec >= 60 else 0.0
            oi_def = (avg_xg - oi_xga) * 0.75 - oi_ga * 0.15 if oi_sec >= 60 else 0.0

            gs_off = (
                st_p["g"] * 0.75 + st_p["a1"] * 0.70 + st_p["a2"] * 0.55
                + st_p["ixg"] * 0.65 + st_p["sog"] * 0.075 + st_p["pd"] * 0.15 + oi_off
            )
            gs_def = (
                blk_p * 0.12 + min(hits_p, 8) * 0.02 - st_p["pt"] * 0.20
                + (st_p["fow"] - st_p["fol"]) * 0.015 + oi_def
            )
            gs_tot = round(gs_off + gs_def, 2)
            a_tot = st_p["a1"] + st_p["a2"]
            pts = st_p["g"] + a_tot
            if not toi_tot_str and oi_sec > 0:
                toi_tot_str = f"{int(oi_sec // 60)}:{int(oi_sec % 60):02d}"
            all_impact.append({
                "id": pid, "n": st_p["n"], "t": st_p["t"], "pos": st_p["pos"],
                "toiTot": toi_tot_str or "—", "toi5": round(oi_sec / 60.0, 1),
                "g": st_p["g"], "a": a_tot, "pts": pts, "sog": st_p["sog"], "hits": hits_p, "blk": blk_p,
                "ixg": round(st_p["ixg"], 2),
                "oiXgf": round(oi_xgf, 2), "oiXga": round(oi_xga, 2),
                "oiGf": int(oi_gf), "oiGa": int(oi_ga),
                "line": f"{st_p['g']}-{a_tot}—{pts} · {st_p['ixg']:.2f} ixG" + (f" · 5v5 {oi_xgf:.1f}/{oi_xga:.1f}" if oi_sec >= 60 else ""),
                "gs": gs_tot, "gsOff": round(gs_off, 2), "gsDef": round(gs_def, 2),
            })

    all_impact.sort(key=lambda x: -x["gs"])
    away_roster = [p for p in all_impact if p["t"] == a_ab]
    home_roster = [p for p in all_impact if p["t"] == h_ab]
    for side in ("away", "home"):
        goalies_out[side].sort(key=lambda x: -x["sogA"])

    for side, r_list in (("away", away_roster), ("home", home_roster)):
        for k, v in (rr_stats.get(side) or {}).items():
            box[side][k] = v
        if "hits" not in box[side]:
            box[side]["hits"] = sum(int(p.get("hits") or 0) for p in r_list if p.get("pos") != "G")
        if "blk" not in box[side]:
            box[side]["blk"] = sum(int(p.get("blk") or 0) for p in r_list if p.get("pos") != "G")

    return {
        "gid": gid, "date": str(g_meta.get("date") or pbp.get("gameDate") or ""),
        "state": g_state, "status": status_lbl, "shiftsReady": shifts_ready,
        "away": a_ab, "home": h_ab, "aScore": a_sc, "hScore": h_sc,
        "aXg": round(float(cum_a), 2), "hXg": round(float(cum_h), 2),
        "aXg5": round(float(cum_a5), 2), "hXg5": round(float(cum_h5), 2),
        "dtwHome": round(h_dtw, 1), "dtwAway": round(100.0 - h_dtw, 1),
        "dtwHome5": round(h_dtw5, 1), "dtwAway5": round(100.0 - h_dtw5, 1),
        "box": box, "goalies": goalies_out, "scoring": scoring,
        "topUnits": extract_top_5v5_units(st_game, roster),
        "top3": all_impact[:3], "star1": all_impact[0] if all_impact else None,
        "awayRoster": away_roster, "homeRoster": home_roster,
        "flow": flow, "shots": shot_pts,
    }

def build_season_postgame_archive(completed_games, df_shots: pd.DataFrame, st: pd.DataFrame):
    os.makedirs(POSTGAME_DIR, exist_ok=True)
    if not completed_games:
        return "", [], []

    games_by_date = defaultdict(list)
    for g in completed_games:
        if g["date"]:
            games_by_date[g["date"]].append(g)

    dates_sorted = sorted(games_by_date.keys())
    shots_by_gid = {int(gid): grp for gid, grp in df_shots.groupby("gid")}
    stints_by_gid = {int(gid): grp for gid, grp in st.groupby("gid")} if not st.empty else {}
    oi_map = compute_game_onice_map(st)

    dates_to_build, cached_days = [], {}
    for d in dates_sorted:
        day_path = os.path.join(POSTGAME_DIR, f"{d}.json")
        expected_gids = {int(g["gid"]) for g in games_by_date[d]}
        if os.path.exists(day_path):
            try:
                with open(day_path, "r", encoding="utf-8") as f:
                    doc = json.load(f)
                got_gids = {int(c["gid"]) for c in doc.get("games", [])}
                needs_5v5 = any((not c.get("shiftsReady")) and (int(c["gid"]) in stints_by_gid) for c in doc.get("games", []))
                if doc.get("schema_v") == POSTGAME_SCHEMA_V and expected_gids.issubset(got_gids) and not needs_5v5:
                    cached_days[d] = doc["games"]
                    continue
            except Exception:
                pass
        dates_to_build.append(d)

    missing_games = [g for d in dates_to_build for g in games_by_date[d]]
    print(f"[POSTGAME-V3] Archived dates: {len(cached_days)} | Dates to build: {len(dates_to_build)} ({len(missing_games)} games)")

    if missing_games:
        built_by_date = defaultdict(list)

        def worker(g):
            gid = int(g["gid"])
            g_sh = shots_by_gid.get(gid)
            if g_sh is None or g_sh.empty:
                return None
            return build_single_postgame_card_v3(g, g_sh, oi_map.get(gid, {}), stints_by_gid.get(gid))

        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
            for card in ex.map(worker, missing_games):
                if card:
                    built_by_date[card["date"]].append(card)

        for d in dates_to_build:
            cards = sorted(built_by_date.get(d, []), key=lambda x: x["gid"])
            if cards:
                day_path = os.path.join(POSTGAME_DIR, f"{d}.json")
                with open(day_path, "w", encoding="utf-8") as f:
                    json.dump({"schema_v": POSTGAME_SCHEMA_V, "date": d, "games": cards}, f, ensure_ascii=False, separators=(",", ":"))
                cached_days[d] = cards

    index_games = []
    for d in reversed(dates_sorted):
        for c in cached_days.get(d, []):
            h_won = 1 if c["hScore"] > c["aScore"] else 0
            winner_dtw = c["dtwHome"] if h_won else c["dtwAway"]
            star = c.get("star1") or {}
            index_games.append({
                "gid": c["gid"], "date": c["date"],
                "away": c["away"], "home": c["home"],
                "aScore": c["aScore"], "hScore": c["hScore"],
                "aXg": c["aXg"], "hXg": c["hXg"],
                "dtwHome": c["dtwHome"], "dtwAway": c["dtwAway"],
                "theftScore": round(50.0 - winner_dtw, 1),
                "mvp": star.get("n", ""), "mvpT": star.get("t", ""), "mvpGs": star.get("gs", 0),
            })

    last_date = dates_sorted[-1]
    return last_date, cached_days.get(last_date, []), index_games


def main():
    os.makedirs("data", exist_ok=True)
    completed = discover_completed_games()
    df_shots, df_stints = update_pbp_caches(completed)
    if df_shots.empty:
        raise RuntimeError("Aucun tir Play-by-Play collecté.")

    df_shots, xg_meta = train_and_score_xg(df_shots)
    st_with_xg = attach_xg_to_stints(df_shots, df_stints)
    rapm_map, rapm_meta = compute_true_rapm(df_shots, st_with_xg)
    heatmaps = build_team_heatmaps(df_shots)
    last_date, postgame_cards, pg_index = build_season_postgame_archive(completed, df_shots, st_with_xg)

    name_map = {}
    if os.path.exists("data/v11_players.json"):
        try:
            with open("data/v11_players.json", "r", encoding="utf-8") as f:
                for p in json.load(f).get("players", []):
                    name_map[int(p["id"])] = {"n": p["n"], "t": p["t"], "pos": p["pos"]}
        except Exception:
            pass

    top_rapm = sorted([r for r in rapm_map.values() if r["toi5"] >= 180.0], key=lambda x: -x["netXg60"])[:10]
    for r in top_rapm:
        info = name_map.get(r["id"]) or {}
        r["n"], r["t"], r["pos"] = info.get("n", str(r["id"])), info.get("t", ""), info.get("pos", "")

    now_utc = _NOW_UTC.strftime("%Y-%m-%dT%H:%M:%SZ")
    pbp_meta = {
        "version": "V11.6-FULL-ROSTER-LIVE",
        "season": SEASON_ID,
        "updated_utc": now_utc,
        "games_indexed": int(df_shots["gid"].nunique()),
        "postgame_archive_count": len(pg_index),
        "xg_model": xg_meta,
        "rapm_5v5": rapm_meta,
        "last_night_date": last_date,
        "last_night_games": len(postgame_cards),
        "top5_rapm_5v5": top_rapm[:5],
    }

    with open("data/v11_pbp_meta.json", "w", encoding="utf-8") as f:
        json.dump(pbp_meta, f, ensure_ascii=False, indent=2)
    with open("data/v11_rapm.json", "w", encoding="utf-8") as f:
        json.dump({"updated_utc": now_utc, "meta": rapm_meta, "players": rapm_map}, f, ensure_ascii=False, separators=(",", ":"))
    with open("data/v11_heatmaps.json", "w", encoding="utf-8") as f:
        json.dump({"updated_utc": now_utc, "teams": heatmaps}, f, ensure_ascii=False, separators=(",", ":"))
    with open("data/v11_postgame.json", "w", encoding="utf-8") as f:
        json.dump({"updated_utc": now_utc, "date": last_date, "games": postgame_cards}, f, ensure_ascii=False, separators=(",", ":"))
    with open(os.path.join(POSTGAME_DIR, "index.json"), "w", encoding="utf-8") as f:
        json.dump({"updated_utc": now_utc, "count": len(pg_index), "games": pg_index}, f, ensure_ascii=False, separators=(",", ":"))

    print(f"[DONE] V11.6 PBP/Archive V3 complete! {len(pg_index)} full-roster games archived.")


if __name__ == "__main__":
    main()
