"""
HOCKEY INDEX V11.7 — PACK A : 5-YR BAYESIAN ENGINE + LOCAL NHL LOGOS + MC TIMELINE
- Fenêtre glissante 5 ans [Y..Y-4] + Archives locales data/history/*.csv.gz
- Synchronisation locale des 32 logos SVG officiels NHL -> assets/logos/{AB}.svg (zéro CORS)
- Archivage quotidien des cotes Playoffs & Coupe -> data/history/mc_timeline.json
- Contrats CC0 + overrides locaux (data/contracts_override.json) + règle ELC ($0.95M si âge <= 21)
- Market Values indexées automatiquement sur le plafond NHL ($104M en 2026-27 -> $113.5M en 2027-28)
"""

import io
import json
import math
import os
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import requests

_NOW_UTC = datetime.now(timezone.utc)
SEASON_YEAR = _NOW_UTC.year if _NOW_UTC.month >= 9 else (_NOW_UTC.year - 1)
SEASON_ID = f"{SEASON_YEAR}{SEASON_YEAR + 1}"
ROLLING_YEARS = [SEASON_YEAR - lag for lag in range(5)]

GAMES_IN_SEASON = 84 if SEASON_YEAR >= 2026 else 82
CAP_CEILING = 113.5 if SEASON_YEAR >= 2027 else (104.0 if SEASON_YEAR >= 2026 else 95.5)
MV_CAP_MULT = CAP_CEILING / 104.0

N_SIMS = 10000
HISTORY_DIR = os.path.join("data", "history")
LOGOS_DIR = os.path.join("assets", "logos")

W_PLAY = np.array([0.48, 0.25, 0.14, 0.08, 0.05], dtype=float)
W_FIN_PEN = np.array([0.38, 0.26, 0.17, 0.11, 0.08], dtype=float)
W_GOALIE = np.array([0.34, 0.26, 0.18, 0.13, 0.09], dtype=float)

SKATER_KEEP_COLS = [
    "playerId", "name", "team", "position", "situation", "games_played", "icetime",
    "OnIce_F_xGoals", "OnIce_A_xGoals", "OffIce_F_xGoals", "OffIce_A_xGoals",
    "I_F_xGoals", "I_F_goals", "I_F_points", "I_F_primaryAssists", "I_F_secondaryAssists",
    "penalties", "penaltiesDrawn", "faceoffsWon", "faceoffsLost",
    "OnIce_F_highDangerxGoals", "OnIce_A_highDangerxGoals",
]
GOALIE_KEEP_COLS = [
    "playerId", "name", "team", "situation", "games_played", "icetime",
    "flurryAdjustedxGoals", "xGoals", "goals", "ongoal",
    "highDangerxGoals", "highDangerGoals",
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36",
    "Accept": "application/json,text/csv,*/*",
}

MP_TEAM_NORM = {"L.A": "LAK", "N.J": "NJD", "S.J": "SJS", "T.B": "TBL", "ARI": "UTA"}
POS_NORM = {"L": "LW", "R": "RW", "C": "C", "D": "D", "G": "G"}

LOTTERY_WEIGHTS = np.array([
    18.5, 13.5, 11.5, 9.5, 8.5, 7.5, 6.5, 6.0,
    5.0, 3.5, 3.0, 2.5, 2.0, 1.5, 0.5, 0.5
], dtype=float)
LOTTERY_WEIGHTS /= LOTTERY_WEIGHTS.sum()

SESSION = requests.Session()
SESSION.headers.update(HEADERS)


def norm_team(t: str) -> str:
    s = str(t or "").upper().strip()
    return MP_TEAM_NORM.get(s, s)


def norm_name_key(s: str) -> str:
    return "".join(ch for ch in str(s or "").lower() if ch.isalpha() or ch == " ").strip()


def fetch_json(url: str):
    try:
        r = SESSION.get(url, timeout=25)
        if r.status_code == 200:
            return r.json()
    except Exception as e:
        print(f"[WARN] JSON fetch failed ({url}): {e}")
    return None

def sync_team_logos(stand_json: dict):
    """Télécharge les 32 logos SVG officiels NHL (light + dark) en local pour un export PNG sans CORS."""
    os.makedirs(LOGOS_DIR, exist_ok=True)
    downloaded = 0
    for s in stand_json.get("standings", []) or []:
        ab = (s.get("teamAbbrev") or {}).get("default", "").upper().strip()
        if not ab:
            continue
        variants = [
            (f"{ab}.svg", [s.get("teamLogo"), f"https://assets.nhle.com/logos/nhl/svg/{ab}_light.svg"]),
            (f"{ab}_dark.svg", [f"https://assets.nhle.com/logos/nhl/svg/{ab}_dark.svg", s.get("teamLogo")]),
        ]
        for fname, urls in variants:
            dest = os.path.join(LOGOS_DIR, fname)
            if os.path.exists(dest) and os.path.getsize(dest) > 200:
                continue
            for u in urls:
                if not u:
                    continue
                try:
                    r = SESSION.get(u, timeout=15)
                    if r.status_code == 200 and "<svg" in r.text[:400].lower():
                        with open(dest, "w", encoding="utf-8") as f:
                            f.write(r.text)
                        downloaded += 1
                        break
                except Exception:
                    continue
    if downloaded:
        print(f"[LOGOS] Downloaded {downloaded} official NHL SVG logos (light/dark) into {LOGOS_DIR}/")

def update_mc_timeline(out_teams: list):
    """Archive une photo quotidienne des projections Playoffs & Coupe dans data/history/mc_timeline.json."""
    os.makedirs(HISTORY_DIR, exist_ok=True)
    path = os.path.join(HISTORY_DIR, "mc_timeline.json")
    today_str = _NOW_UTC.strftime("%Y-%m-%d")
    doc = {"season": SEASON_ID, "dates": [], "series": {}}
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if loaded.get("season") == SEASON_ID:
                doc = loaded
        except Exception:
            pass

    dates = doc.get("dates") or []
    series = doc.get("series") or {}
    if today_str in dates:
        idx = dates.index(today_str)
    else:
        dates.append(today_str)
        idx = len(dates) - 1

    for t in out_teams:
        ab = t["t"]
        arr = series.get(ab) or []
        while len(arr) < idx:
            arr.append(None)
        point = [round(t["projPts"], 1), round(t["poPct"], 1), round(t["cupPct"], 1)]
        if idx < len(arr):
            arr[idx] = point
        else:
            arr.append(point)
        series[ab] = arr

    doc["dates"] = dates
    doc["series"] = series
    doc["updated_utc"] = _NOW_UTC.strftime("%Y-%m-%dT%H:%M:%SZ")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    print(f"[TIMELINE] Saved {today_str} snapshot ({len(dates)} days tracked)")


def fetch_moneypuck_season(kind: str, yr: int) -> pd.DataFrame:
    os.makedirs(HISTORY_DIR, exist_ok=True)
    cache_path = os.path.join(HISTORY_DIR, f"{kind}_{yr}.csv.gz")
    keep_cols = SKATER_KEEP_COLS if kind == "skaters" else GOALIE_KEEP_COLS

    if yr < SEASON_YEAR and os.path.exists(cache_path):
        try:
            df = pd.read_csv(cache_path, compression="gzip", low_memory=False)
            if not df.empty:
                return df
        except Exception as e:
            print(f"[WARN] Corrupt cache {cache_path}: {e}")

    url = f"https://moneypuck.com/moneypuck/playerData/seasonSummary/{yr}/regular/{kind}.csv"
    try:
        r = SESSION.get(url, timeout=35)
        if r.status_code == 200 and len(r.text) > 200:
            df = pd.read_csv(io.StringIO(r.text), low_memory=False)
            cols = [c for c in keep_cols if c in df.columns]
            df = df[cols].copy()
            if yr < SEASON_YEAR:
                df.to_csv(cache_path, index=False, compression="gzip")
            return df
    except Exception as e:
        print(f"[WARN] CSV fetch failed ({url}): {e}")
    return pd.DataFrame()


def safe_col(df: pd.DataFrame, col: str, default: float = 0.0) -> pd.Series:
    if col in df.columns:
        return pd.to_numeric(df[col], errors="coerce").fillna(default)
    return pd.Series(default, index=df.index, dtype=float)


def to_percentile(series: pd.Series, lo: float = 1.0, hi: float = 99.0) -> pd.Series:
    if len(series) == 0:
        return series
    ranks = series.rank(pct=True, method="average")
    return (lo + ranks * (hi - lo)).round(0)


# ============================================================================
# 1. BIO RÉELLE NHL (ÂGES + L/R) & CONTRATS CC0 + OVERRIDES LOCAUX
# ============================================================================

def load_nhl_roster_bios(team_codes):
    bios = {}
    today = _NOW_UTC.date()
    for ab in sorted(set(team_codes)):
        data = fetch_json(f"https://api-web.nhle.com/v1/roster/{ab}/current")
        if not isinstance(data, dict):
            continue
        for grp in ("forwards", "defensemen", "goalies"):
            for pl in data.get(grp, []) or []:
                pid = pl.get("id")
                if not pid:
                    continue
                age = None
                bd_str = pl.get("birthDate")
                if bd_str:
                    try:
                        bd = datetime.strptime(bd_str[:10], "%Y-%m-%d").date()
                        age = today.year - bd.year - ((today.month, today.day) < (bd.month, bd.day))
                    except Exception:
                        pass
                bios[int(pid)] = {
                    "age": age,
                    "sh": str(pl.get("shootsCatches") or "").upper()[:1],
                }
    return bios


def load_contracts_map():
    url = "https://github.com/ehlersio/nhl-contracts/releases/download/contracts/contracts.json"
    data = fetch_json(url)
    by_id, by_name = {}, {}
    if isinstance(data, list):
        for row in data:
            if str(row.get("bought_out", "")).lower() == "true":
                continue
            if str(row.get("contract_type", "")).upper() == "PTO":
                continue
            raw_cap = row.get("cap_hit_usd") or row.get("aav_usd") or row.get("cap_hit") or 0
            try:
                cap = float(str(raw_cap).replace("$", "").replace(",", "").strip())
                if cap > 1000:
                    cap /= 1_000_000.0
            except Exception:
                continue
            if cap <= 0:
                continue

            s_raw = str(row.get("start_season") or "")
            e_raw = str(row.get("end_season") or "")
            s_yr = int(s_raw[:4]) if len(s_raw) >= 4 and s_raw[:4].isdigit() else 0
            e_yr = int(e_raw[-4:]) if len(e_raw) >= 4 and e_raw[-4:].isdigit() else 0
            if not e_yr and len(e_raw) >= 7 and e_raw[5:7].isdigit():
                e_yr = 2000 + int(e_raw[5:7])
            if s_yr and e_yr and not (s_yr <= SEASON_YEAR < e_yr):
                continue

            exp_st = str(row.get("expiry_status") or "").upper()
            st = "RFA" if "RFA" in exp_st else ("UFA" if "UFA" in exp_st else "")
            rec = {
                "cap": round(cap, 2),
                "exp": f"{st} {str(e_yr)[-2:]}".strip() if e_yr else st,
                "yrs": max(1, (e_yr - SEASON_YEAR)) if e_yr else 1,
            }
            pid = str(row.get("player_id") or "").strip()
            nm = norm_name_key(row.get("player_name") or row.get("name") or "")
            if pid.isdigit():
                by_id[int(pid)] = rec
            if nm:
                by_name[nm] = rec

    # Overrides manuels optionnels (ex. signatures récentes absentes du flux CC0)
    ov_path = os.path.join("data", "contracts_override.json")
    if os.path.exists(ov_path):
        try:
            with open(ov_path, "r", encoding="utf-8") as f:
                ov = json.load(f)
            for k, v in (ov or {}).items():
                if not isinstance(v, dict):
                    continue
                rec = {"cap": float(v.get("cap", 0.0)), "exp": str(v.get("exp", "")), "yrs": int(v.get("yrs", 1))}
                if str(k).isdigit():
                    by_id[int(k)] = rec
                else:
                    by_name[norm_name_key(k)] = rec
        except Exception as e:
            print(f"[WARN] Failed reading {ov_path}: {e}")

    return by_id, by_name


# ============================================================================
# 2. COURBES DE VIEILLISSEMENT & OUBLI ADAPTATIF
# ============================================================================

def aging_shift_war(age: int, pos_group: str) -> float:
    if pos_group == "G":
        if age <= 24: return 0.22
        if age <= 28: return 0.04
        if age <= 31: return -0.10
        if age <= 34: return -0.24
        return -0.38
    if pos_group == "D":
        if age <= 22: return 0.35
        if age <= 25: return 0.14
        if age <= 29: return 0.00
        if age <= 32: return -0.16
        return -0.35
    if age <= 22: return 0.40
    if age <= 24: return 0.16
    if age <= 28: return 0.00
    if age <= 31: return -0.18
    if age <= 34: return -0.36
    return -0.52


def adaptive_age_weight_factor(age: int, lag: int) -> float:
    if lag == 0: return 1.0
    if age <= 22: return [1.0, 0.60, 0.35, 0.18, 0.10][lag]
    if age <= 24: return [1.0, 0.80, 0.55, 0.35, 0.20][lag]
    if age >= 32: return [1.0, 0.85, 0.62, 0.42, 0.25][lag]
    return 1.0


# ============================================================================
# 3. MODÈLE BAYÉSIEN 5 ANS + VRAI WAR/84 (REMPLACEMENT + AJUSTEMENT QoT)
# ============================================================================

def build_players_v11(contracts_id, contracts_name):
    sk_frames, gk_frames = [], []

    for lag, yr in enumerate(ROLLING_YEARS):
        df_sk = fetch_moneypuck_season("skaters", yr)
        if not df_sk.empty:
            df_sk["season_yr"] = yr
            df_sk["lag"] = lag
            sk_frames.append(df_sk)

        df_gk = fetch_moneypuck_season("goalies", yr)
        if not df_gk.empty:
            df_gk["season_yr"] = yr
            df_gk["lag"] = lag
            gk_frames.append(df_gk)

    if not sk_frames:
        raise RuntimeError("Impossible de charger MoneyPuck skaters.csv")

    sk_all = pd.concat(sk_frames, ignore_index=True)
    gk_all = pd.concat(gk_frames, ignore_index=True) if gk_frames else pd.DataFrame()

    cur_sk = sk_all[(sk_all["season_yr"] == SEASON_YEAR) & (sk_all["situation"] == "all")].copy()
    cur_sk = cur_sk[safe_col(cur_sk, "games_played") >= 1]
    active_sk_ids = set(pd.to_numeric(cur_sk["playerId"], errors="coerce").dropna().astype(int))

    team_codes = [norm_team(t) for t in cur_sk["team"].dropna().unique()]
    bios = load_nhl_roster_bios(team_codes)
    seasons_seen = sk_all.groupby("playerId")["season_yr"].nunique().to_dict()

    def get_age(pid: int) -> int:
        b = bios.get(pid)
        if b and b.get("age"):
            return int(b["age"])
        n_s = int(seasons_seen.get(pid, 1))
        return 21 if n_s == 1 else (23 if n_s == 2 else 27)

    sk_active = sk_all[sk_all["playerId"].isin(active_sk_ids)].copy()
    sk_active["pid_int"] = pd.to_numeric(sk_active["playerId"], errors="coerce").fillna(0).astype(int)
    sk_active["tm_norm"] = sk_active["team"].map(norm_team)
    sk_active["age_now"] = sk_active["pid_int"].map(get_age)
    sk_active["age_mult"] = [
        adaptive_age_weight_factor(int(a), int(l))
        for a, l in zip(sk_active["age_now"], sk_active["lag"])
    ]
    sk_active["w_play"] = sk_active["lag"].map(lambda l: W_PLAY[int(l)]) * sk_active["age_mult"]
    sk_active["w_fin"] = sk_active["lag"].map(lambda l: W_FIN_PEN[int(l)]) * sk_active["age_mult"]

    s5_env = sk_active[sk_active["situation"] == "5on5"].copy()
    s5_env["tm_ice"] = safe_col(s5_env, "icetime") * s5_env["w_play"]
    s5_env["tm_xgf"] = safe_col(s5_env, "OnIce_F_xGoals") * s5_env["w_play"]
    s5_env["tm_xga"] = safe_col(s5_env, "OnIce_A_xGoals") * s5_env["w_play"]
    tm_grp = s5_env.groupby("tm_norm", as_index=True).agg({"tm_ice": "sum", "tm_xgf": "sum", "tm_xga": "sum"})
    tm_xgf60_map = ((tm_grp["tm_xgf"] * 3600.0) / tm_grp["tm_ice"].clip(lower=1.0)).to_dict()
    tm_xga60_map = ((tm_grp["tm_xga"] * 3600.0) / tm_grp["tm_ice"].clip(lower=1.0)).to_dict()

    def agg_situation(sit: str):
        sub = sk_active[sk_active["situation"] == sit].copy()
        if sub.empty:
            return pd.DataFrame()
        wp, wf = sub["w_play"], sub["w_fin"]
        sub["wp_ice"] = safe_col(sub, "icetime") * wp
        sub["wp_gp"] = safe_col(sub, "games_played") * wp
        sub["wp_xgf"] = safe_col(sub, "OnIce_F_xGoals") * wp
        sub["wp_xga"] = safe_col(sub, "OnIce_A_xGoals") * wp
        sub["wp_off_xgf"] = safe_col(sub, "OffIce_F_xGoals") * wp
        sub["wp_off_xga"] = safe_col(sub, "OffIce_A_xGoals") * wp
        sub["wp_a1"] = safe_col(sub, "I_F_primaryAssists") * wp
        sub["wp_g"] = safe_col(sub, "I_F_goals") * wp
        sub["wp_ixg"] = safe_col(sub, "I_F_xGoals") * wp
        sub["wp_fow"] = safe_col(sub, "faceoffsWon") * wp
        sub["wp_fol"] = safe_col(sub, "faceoffsLost") * wp
        sub["wf_ice"] = safe_col(sub, "icetime") * wf
        sub["wf_ixg"] = safe_col(sub, "I_F_xGoals") * wf
        sub["wf_g"] = safe_col(sub, "I_F_goals") * wf
        sub["wf_pen_t"] = safe_col(sub, "penalties") * wf
        sub["wf_pen_d"] = safe_col(sub, "penaltiesDrawn") * wf
        sub["tot_gp_5y"] = safe_col(sub, "games_played")

        return sub.groupby("pid_int", as_index=False).agg({
            "wp_ice": "sum", "wp_gp": "sum",
            "wp_xgf": "sum", "wp_xga": "sum",
            "wp_off_xgf": "sum", "wp_off_xga": "sum",
            "wp_a1": "sum", "wp_g": "sum", "wp_ixg": "sum",
            "wp_fow": "sum", "wp_fol": "sum",
            "wf_ice": "sum", "wf_ixg": "sum", "wf_g": "sum",
            "wf_pen_t": "sum", "wf_pen_d": "sum",
            "tot_gp_5y": "sum",
        }).set_index("pid_int")

    g5 = agg_situation("5on5")
    gpp = agg_situation("5on4")
    gpk = agg_situation("4on5")
    gall = agg_situation("all")

    def rate60(num, ice_sec, prior_sec, prior_rate):
        return ((num * 3600.0) + (prior_rate * prior_sec)) / (ice_sec + prior_sec)

    lg_5v5_xgf60 = (g5["wp_xgf"].sum() * 3600.0) / max(1.0, g5["wp_ice"].sum()) if not g5.empty else 2.55
    lg_5v5_xga60 = (g5["wp_xga"].sum() * 3600.0) / max(1.0, g5["wp_ice"].sum()) if not g5.empty else 2.55
    lg_pp_xgf60 = (gpp["wp_xgf"].sum() * 3600.0) / max(1.0, gpp["wp_ice"].sum()) if not gpp.empty else 7.20
    lg_pk_xga60 = (gpk["wp_xga"].sum() * 3600.0) / max(1.0, gpk["wp_ice"].sum()) if not gpk.empty else 7.20

    GOALS_PER_WIN = 6.0
    skater_rows = []

    for _, row in cur_sk.iterrows():
        pid = int(row["playerId"])
        pos = POS_NORM.get(str(row.get("position", "C")).upper(), "C")
        is_d = (pos == "D")
        tm = norm_team(row.get("team", "NHL"))
        age = get_age(pid)
        sh = (bios.get(pid) or {}).get("sh", "")

        gp_cur = int(float(row.get("games_played", 0) or 0))
        ice_cur = float(row.get("icetime", 0) or 0)
        pts_cur = int(float(row.get("I_F_points", 0) or 0))
        g_cur = int(float(row.get("I_F_goals", 0) or 0))
        a_cur = max(0, pts_cur - g_cur)
        toi_gp = round((ice_cur / 60.0) / max(1, gp_cur), 1)

        r5 = g5.loc[pid] if pid in g5.index else None
        rpp = gpp.loc[pid] if pid in gpp.index else None
        rpk = gpk.loc[pid] if pid in gpk.index else None
        rall = gall.loc[pid] if pid in gall.index else None

        tm_off_halo = (tm_xgf60_map.get(tm, lg_5v5_xgf60) - lg_5v5_xgf60) * (0.42 if is_d else 0.30)
        tm_def_halo = (lg_5v5_xga60 - tm_xga60_map.get(tm, lg_5v5_xga60)) * 0.32

        ice5 = float(r5["wp_ice"]) if r5 is not None else 0.0
        ice5_f = float(r5["wf_ice"]) if r5 is not None else 0.0
        xgf60 = rate60(float(r5["wp_xgf"]), ice5, 18000.0, lg_5v5_xgf60) if r5 is not None else lg_5v5_xgf60
        adj_xgf_diff = (xgf60 - lg_5v5_xgf60) - tm_off_halo

        ixg60 = rate60(float(r5["wp_ixg"]), ice5, 18000.0, 0.72 if not is_d else 0.25) if r5 is not None else (0.72 if not is_d else 0.25)
        fin_diff = ((float(r5["wf_g"]) - float(r5["wf_ixg"])) * 3600.0) / (ice5_f + 42000.0) if r5 is not None else 0.0
        prim_avg = 1.05 if not is_d else 0.42
        prim_60 = rate60(float(r5["wp_g"]) + float(r5["wp_a1"]), ice5, 22000.0, prim_avg) if r5 is not None else prim_avg

        off_rel = 0.0
        if r5 is not None and (r5["wp_off_xgf"] + r5["wp_off_xga"]) > 0:
            on_pct = float(r5["wp_xgf"]) / max(0.01, float(r5["wp_xgf"] + r5["wp_xga"]))
            off_pct = float(r5["wp_off_xgf"]) / max(0.01, float(r5["wp_off_xgf"] + r5["wp_off_xga"]))
            off_rel = (on_pct - off_pct) * (ice5 / (ice5 + 24000.0))

        proj_5v5_hrs = min(25.5, max(5.5, (ice_cur / max(1, gp_cur)) * 0.78 * GAMES_IN_SEASON / 3600.0))
        evo_rate = (
            adj_xgf_diff * 0.20 + (ixg60 - (0.72 if not is_d else 0.25)) * 0.35
            + fin_diff * 0.62 + (prim_60 - prim_avg) * 0.26 + off_rel * 1.90 + (0.16 if not is_d else 0.14)
        )
        evo_war = (evo_rate * proj_5v5_hrs) / GOALS_PER_WIN

        xga60 = rate60(float(r5["wp_xga"]), ice5, 20000.0, lg_5v5_xga60) if r5 is not None else lg_5v5_xga60
        evd_rate = ((lg_5v5_xga60 - xga60) - tm_def_halo) * (0.34 if is_d else 0.26) + off_rel * 1.15 + (0.14 if not is_d else 0.16)
        evd_war = (evd_rate * proj_5v5_hrs) / GOALS_PER_WIN

        ice_pp = float(rpp["wp_ice"]) if rpp is not None else 0.0
        pp_xgf60 = rate60(float(rpp["wp_xgf"]), ice_pp, 5400.0, lg_pp_xgf60) if rpp is not None else lg_pp_xgf60
        pp_prim60 = rate60(float(rpp["wp_g"]) + float(rpp["wp_a1"]), ice_pp, 5400.0, 2.8) if rpp is not None else 2.8
        w_gp_all = max(1.0, float(rall["wp_gp"]) if rall is not None else 1.0)
        proj_pp_hrs = min(5.5, (ice_pp / w_gp_all) * GAMES_IN_SEASON / 3600.0)
        ppo_war = (((pp_xgf60 - lg_pp_xgf60) * 0.28 + (pp_prim60 - 2.8) * 0.22 + 0.18) * proj_pp_hrs) / GOALS_PER_WIN

        ice_pk = float(rpk["wp_ice"]) if rpk is not None else 0.0
        pk_xga60 = rate60(float(rpk["wp_xga"]), ice_pk, 5400.0, lg_pk_xga60) if rpk is not None else lg_pk_xga60
        proj_pk_hrs = min(4.5, (ice_pk / w_gp_all) * GAMES_IN_SEASON / 3600.0)
        pkd_war = (((lg_pk_xga60 - pk_xga60) * 0.34 + 0.12) * proj_pk_hrs) / GOALS_PER_WIN

        ice_all_f = float(rall["wf_ice"]) if rall is not None else 0.0
        net_pen60 = ((float(rall["wf_pen_d"]) - float(rall["wf_pen_t"])) * 3600.0) / (ice_all_f + 36000.0) if rall is not None else 0.0
        pen_war = (net_pen60 * 0.17 * (proj_5v5_hrs + proj_pp_hrs + proj_pk_hrs)) / GOALS_PER_WIN

        fow = float(rall["wp_fow"]) if rall is not None else 0.0
        fol = float(rall["wp_fol"]) if rall is not None else 0.0
        fo_war = 0.0
        if (fow + fol) >= 40:
            fo_war = (((fow + 150.0) / (fow + fol + 300.0) - 0.50) * ((fow + fol) / w_gp_all) * GAMES_IN_SEASON * 0.015) / GOALS_PER_WIN

        age_adj = aging_shift_war(age, "D" if is_d else "F") * (1.0 - min(0.75, gp_cur / GAMES_IN_SEASON))
        evo_war += age_adj * 0.65
        evd_war += age_adj * 0.35

        total_war = evo_war + evd_war + ppo_war + pkd_war + pen_war + fo_war
        gp_5y = float(rall["tot_gp_5y"]) if rall is not None else float(gp_cur)
        ci_ovr = round(max(0.8, min(9.0, 0.8 + 6.8 / math.sqrt(max(1.0, gp_5y / 14.0)))), 1)

        c_info = contracts_id.get(pid) or contracts_name.get(norm_name_key(row.get("name", ""))) or {}
        cap_val = float(c_info.get("cap", 0.0) or 0.0)
        exp_val = str(c_info.get("exp", "") or "")
        if cap_val == 0.0 and age <= 21:
            cap_val, exp_val = 0.95, "ELC"

        mv = round(max(0.85, 0.90 + max(0.0, total_war) * 2.65 * MV_CAP_MULT), 1)

        skater_rows.append({
            "id": pid, "n": str(row.get("name", "")).strip(), "t": tm, "pos": pos, "g": 0,
            "age": age, "sh": sh, "gp": gp_cur, "gp5y": int(gp_5y),
            "pts": pts_cur, "goals": g_cur, "assists": a_cur, "toi": toi_gp,
            "war": round(total_war, 2),
            "w7": {
                "evo": round(evo_war, 2), "evd": round(evd_war, 2), "ppo": round(ppo_war, 2),
                "pkd": round(pkd_war, 2), "pen": round(pen_war, 2), "fo": round(fo_war, 2), "gsax": 0.0,
            },
            "raw_off": evo_war + ppo_war, "raw_def": evd_war + pkd_war,
            "ci": ci_ovr, "mv": mv, "cap": cap_val, "exp": exp_val,
        })

    df_out_sk = pd.DataFrame(skater_rows)
    df_out_sk["ovr"] = 50; df_out_sk["off"] = 50; df_out_sk["def"] = 50
    for mask in [df_out_sk["pos"] != "D", df_out_sk["pos"] == "D"]:
        df_out_sk.loc[mask, "ovr"] = to_percentile(df_out_sk.loc[mask, "war"]).astype(int)
        df_out_sk.loc[mask, "off"] = to_percentile(df_out_sk.loc[mask, "raw_off"]).astype(int)
        df_out_sk.loc[mask, "def"] = to_percentile(df_out_sk.loc[mask, "raw_def"]).astype(int)

    goalie_rows = []
    if not gk_all.empty:
        cur_gk = gk_all[(gk_all["season_yr"] == SEASON_YEAR) & (gk_all["situation"] == "all")].copy()
        cur_gk = cur_gk[safe_col(cur_gk, "games_played") >= 1]
        active_gk_ids = set(pd.to_numeric(cur_gk["playerId"], errors="coerce").dropna().astype(int))
        gk_seasons_seen = gk_all.groupby("playerId")["season_yr"].nunique().to_dict()

        def get_g_age(pid: int) -> int:
            b = bios.get(pid)
            return int(b["age"]) if (b and b.get("age")) else (23 if int(gk_seasons_seen.get(pid, 1)) == 1 else 28)

        gk_sub = gk_all[(gk_all["situation"] == "all") & (gk_all["playerId"].isin(active_gk_ids))].copy()
        gk_sub["pid_int"] = pd.to_numeric(gk_sub["playerId"], errors="coerce").fillna(0).astype(int)
        gk_sub["age_now"] = gk_sub["pid_int"].map(get_g_age)
        gk_sub["wg"] = [W_GOALIE[int(l)] * adaptive_age_weight_factor(int(a), int(l)) for a, l in zip(gk_sub["age_now"], gk_sub["lag"])]

        xg_col = "flurryAdjustedxGoals" if "flurryAdjustedxGoals" in gk_sub.columns else "xGoals"
        gk_sub["w_gp"] = safe_col(gk_sub, "games_played") * gk_sub["wg"]
        gk_sub["w_xg"] = safe_col(gk_sub, xg_col) * gk_sub["wg"]
        gk_sub["w_ga"] = safe_col(gk_sub, "goals") * gk_sub["wg"]
        gk_sub["w_sog"] = safe_col(gk_sub, "ongoal") * gk_sub["wg"]
        gk_sub["w_hd_xg"] = safe_col(gk_sub, "highDangerxGoals") * gk_sub["wg"]
        gk_sub["w_hd_ga"] = safe_col(gk_sub, "highDangerGoals") * gk_sub["wg"]
        gk_sub["tot_gp_5y"] = safe_col(gk_sub, "games_played")
        gg = gk_sub.groupby("pid_int", as_index=False).sum(numeric_only=True).set_index("pid_int")

        for _, row in cur_gk.iterrows():
            pid = int(row["playerId"])
            tm = norm_team(row.get("team", "NHL"))
            age = get_g_age(pid)
            sh = (bios.get(pid) or {}).get("sh", "")
            gp_cur = int(float(row.get("games_played", 0) or 0))
            rg = gg.loc[pid] if pid in gg.index else None

            w_sog = float(rg["w_sog"]) if rg is not None else 0.0
            w_gp = float(rg["w_gp"]) if rg is not None else float(gp_cur)
            gp_5y = float(rg["tot_gp_5y"]) if rg is not None else float(gp_cur)

            gsax_raw = (float(rg["w_xg"]) - float(rg["w_ga"])) if rg is not None else 0.0
            proj_shots = min(1750.0, max(700.0, (w_sog / max(1.0, w_gp)) * 50.0))
            gsax_84 = (gsax_raw / (w_sog + 1400.0)) * proj_shots
            age_adj = aging_shift_war(age, "G") * (1.0 - min(0.70, gp_cur / 55.0))
            g_war = ((gsax_84 + 0.0062 * proj_shots) / GOALS_PER_WIN) + age_adj
            hd_diff = (float(rg["w_hd_xg"]) - float(rg["w_hd_ga"])) / (w_sog * 0.25 + 350.0) if rg is not None else 0.0
            sv_pct = 1.0 - (float(rg["w_ga"]) / max(1.0, w_sog)) if rg is not None else 0.900
            ci_ovr = round(max(1.2, min(9.5, 1.2 + 7.2 / math.sqrt(max(1.0, gp_5y / 12.0)))), 1)

            c_info = contracts_id.get(pid) or contracts_name.get(norm_name_key(row.get("name", ""))) or {}
            cap_val = float(c_info.get("cap", 0.0) or 0.0)
            exp_val = str(c_info.get("exp", "") or "")
            if cap_val == 0.0 and age <= 21:
                cap_val, exp_val = 0.95, "ELC"
            mv = round(max(0.85, 0.90 + max(0.0, g_war) * 2.45 * MV_CAP_MULT), 1)

            goalie_rows.append({
                "id": pid, "n": str(row.get("name", "")).strip(), "t": tm, "pos": "G", "g": 1,
                "age": age, "sh": sh, "gp": gp_cur, "gp5y": int(gp_5y),
                "svPct": round(sv_pct, 3), "gsax84": round(gsax_84, 1), "war": round(g_war, 2),
                "w7": {"evo": 0.0, "evd": 0.0, "ppo": 0.0, "pkd": 0.0, "pen": 0.0, "fo": 0.0, "gsax": round(g_war, 2)},
                "raw_hd": hd_diff, "ci": ci_ovr, "mv": mv, "cap": cap_val, "exp": exp_val,
            })

    df_out_gk = pd.DataFrame(goalie_rows)
    if not df_out_gk.empty:
        df_out_gk["ovr"] = to_percentile(df_out_gk["war"]).astype(int)
        df_out_gk["off"] = to_percentile(df_out_gk["gsax84"]).astype(int)
        df_out_gk["def"] = to_percentile(df_out_gk["raw_hd"]).astype(int)

    sk_clean = df_out_sk.drop(columns=["raw_off", "raw_def"]).to_dict(orient="records")
    gk_clean = df_out_gk.drop(columns=["raw_hd"]).to_dict(orient="records") if not df_out_gk.empty else []
    players_all = sk_clean + gk_clean
    for p in players_all:
        p["ovr"], p["off"], p["def"] = int(p["ovr"]), int(p["off"]), int(p["def"])
    players_all.sort(key=lambda x: x["war"], reverse=True)
    return players_all


# ============================================================================
# 4. MONTE CARLO 10 000 SAISONS + LEVERAGE + ARCHIVE TIMELINE
# ============================================================================

def sim_best_of_7(t1_idx, t2_idx, sim_strength, row_idx, rng):
    diff = sim_strength[row_idx, t1_idx] - sim_strength[row_idx, t2_idx]
    p_game = 1.0 / (1.0 + np.exp(-(0.05 + 0.24 * diff)))
    q = 1.0 - p_game
    p_series = (p_game ** 4) * (1.0 + 4.0 * q + 10.0 * (q ** 2) + 20.0 * (q ** 3))
    return np.where(rng.random(len(t1_idx)) < p_series, t1_idx, t2_idx)


def run_monte_carlo_season(players_all):
    stand_json = fetch_json("https://api-web.nhle.com/v1/standings/now")
    if not stand_json or "standings" not in stand_json:
        raise RuntimeError("Impossible de lire api-web.nhle.com/v1/standings/now")
    sync_team_logos(stand_json)

    tm_war, by_tm = {}, {}
    for p in players_all:
        by_tm.setdefault(p["t"], []).append(p)
    for t, plist in by_tm.items():
        sk_top = sorted([x for x in plist if x["g"] == 0], key=lambda x: x["war"], reverse=True)[:18]
        gk_top = sorted([x for x in plist if x["g"] == 1], key=lambda x: x["gp"], reverse=True)[:2]
        tm_war[t] = sum(x["war"] for x in sk_top) + sum(x["war"] for x in gk_top) * 0.85

    tm_xgp = {}
    try:
        r_tm = SESSION.get(f"https://moneypuck.com/moneypuck/playerData/seasonSummary/{SEASON_YEAR}/regular/teams.csv", timeout=25)
        if r_tm.status_code == 200:
            df_tm = pd.read_csv(io.StringIO(r_tm.text), low_memory=False)
            for _, r in df_tm[df_tm["situation"] == "5on5"].iterrows():
                ab = norm_team(r.get("team", ""))
                xgp = float(r.get("xGoalsPercentage", 0.50) or 0.50)
                tm_xgp[ab] = xgp * 100.0 if xgp <= 1.0 else xgp
    except Exception:
        pass

    teams, idx_map = [], {}
    for s in stand_json["standings"]:
        ab = (s.get("teamAbbrev") or {}).get("default", "")
        if not ab:
            continue
        idx_map[ab] = len(teams)
        gp = int(s.get("gamesPlayed", 0) or 0)
        gf, ga = int(s.get("goalFor", 0) or 0), int(s.get("goalAgainst", 0) or 0)
        teams.append({
            "t": ab, "name": (s.get("teamName") or {}).get("default", ab),
            "conf": str(s.get("conferenceAbbrev") or "").upper(),
            "div": str(s.get("divisionAbbrev") or "").upper(),
            "gp": gp, "pts": int(s.get("points", 0) or 0), "rw": int(s.get("regulationWins", 0) or 0),
            "w": int(s.get("wins", 0) or 0), "l": int(s.get("losses", 0) or 0), "otl": int(s.get("otLosses", 0) or 0),
            "gd": gf - ga, "war": round(tm_war.get(ab, 0.0), 1), "xgfPct": round(tm_xgp.get(ab, 50.0), 1),
            "l10": f"{int(s.get('l10Wins', 0) or 0)}-{int(s.get('l10Losses', 0) or 0)}-{int(s.get('l10OtLosses', 0) or 0)}",
        })

    n_teams = len(teams)
    def zscore_soft(a):
        sd = np.std(a)
        z = (a - np.mean(a)) / sd if sd > 1e-6 else np.zeros_like(a)
        return 2.4 * np.tanh(z / 2.4)

    strength = (
        0.50 * zscore_soft(np.array([x["war"] for x in teams], dtype=float))
        + 0.32 * zscore_soft(np.array([x["xgfPct"] for x in teams], dtype=float))
        + 0.18 * zscore_soft(np.array([x["gd"] / max(1, x["gp"]) for x in teams], dtype=float))
    )

    rem_games_by_id, team_dates = {}, {t["t"]: set() for t in teams}
    for t in teams:
        ab = t["t"]
        sched = fetch_json(f"https://api-web.nhle.com/v1/club-schedule-season/{ab}/{SEASON_ID}")
        if not sched or "games" not in sched:
            continue
        for g in sched["games"]:
            if g.get("gameType") != 2:
                continue
            gdate = str(g.get("gameDate") or "")
            if gdate:
                team_dates[ab].add(gdate)
            if g.get("gameState") not in ("FUT", "PRE"):
                continue
            gid = g.get("id")
            h_ab = (g.get("homeTeam") or {}).get("abbrev", "")
            a_ab = (g.get("awayTeam") or {}).get("abbrev", "")
            if gid and h_ab in idx_map and a_ab in idx_map:
                rem_games_by_id[gid] = (
                    idx_map[h_ab], idx_map[a_ab], gdate, h_ab, a_ab, str(g.get("startTimeUTC") or "")
                )

    def is_b2b(ab, gdate):
        try:
            d_prev = datetime.strptime(gdate, "%Y-%m-%d").toordinal() - 1
            return 1.0 if datetime.fromordinal(d_prev).strftime("%Y-%m-%d") in team_dates[ab] else 0.0
        except Exception:
            return 0.0

    today_et = (_NOW_UTC - timedelta(hours=5)).strftime("%Y-%m-%d")
    future_dates = sorted({v[2] for v in rem_games_by_id.values() if v[2] >= today_et})
    slate_date = future_dates[0] if future_dates else today_et

    rem_games, opp_strength_sum, opp_games_cnt = [], np.zeros(n_teams), np.zeros(n_teams)
    for gid, (hi, ai, gdate, hab, aab, start_utc) in rem_games_by_id.items():
        hb, ab2 = is_b2b(hab, gdate), is_b2b(aab, gdate)
        rem_games.append((gid, hi, ai, hb, ab2, gdate, hab, aab, start_utc))
        opp_strength_sum[hi] += strength[ai]; opp_games_cnt[hi] += 1
        opp_strength_sum[ai] += strength[hi]; opp_games_cnt[ai] += 1

    rng = np.random.default_rng(42)
    sim_strength = strength[None, :] + rng.normal(0.0, 0.30, (N_SIMS, n_teams))
    pts_mat = np.tile(np.array([x["pts"] for x in teams], dtype=np.float32), (N_SIMS, 1))
    rw_mat = np.tile(np.array([x["rw"] for x in teams], dtype=np.float32), (N_SIMS, 1))
    slate_outcomes = []

    for gid, hi, ai, hb, ab2, gdate, hab, aab, start_utc in rem_games:
        p_home = 1.0 / (1.0 + np.exp(-(0.18 + 0.25 * (sim_strength[:, hi] - sim_strength[:, ai]) - 0.12 * hb + 0.12 * ab2)))
        p_ot = 0.23 - 0.04 * np.abs(p_home - 0.5)
        h_win = rng.random(N_SIMS) < p_home
        is_ot = rng.random(N_SIMS) < p_ot
        pts_mat[:, hi] += np.where(h_win, 2.0, np.where(is_ot, 1.0, 0.0))
        pts_mat[:, ai] += np.where(~h_win, 2.0, np.where(is_ot, 1.0, 0.0))
        rw_mat[:, hi] += (h_win & (~is_ot)).astype(np.float32)
        rw_mat[:, ai] += ((~h_win) & (~is_ot)).astype(np.float32)
        if gdate == slate_date:
            slate_outcomes.append({
                "gid": gid, "date": gdate, "startUTC": start_utc,
                "hi": hi, "ai": ai, "h": hab, "a": aab,
                "hB2b": bool(hb), "aB2b": bool(ab2),
                "pHome": round(float(np.mean(p_home) * 100.0), 1),
                "otPct": round(float(np.mean(p_ot) * 100.0), 1),
                "hWinVec": h_win,
            })

    tb_mat = pts_mat + rw_mat * 0.01 + rng.uniform(0.0, 0.001, (N_SIMS, n_teams))
    made_po = np.zeros((N_SIMS, n_teams), dtype=bool)
    won_div = np.zeros((N_SIMS, n_teams), dtype=bool)
    made_r2 = np.zeros((N_SIMS, n_teams), dtype=bool)
    made_cf = np.zeros((N_SIMS, n_teams), dtype=bool)
    made_scf = np.zeros((N_SIMS, n_teams), dtype=bool)
    won_cup = np.zeros((N_SIMS, n_teams), dtype=bool)
    lottery_1st = np.zeros(n_teams, dtype=float)
    row_idx = np.arange(N_SIMS)

    def sim_conference(div1_code, div2_code):
        d1_ids = np.array([i for i, x in enumerate(teams) if x["div"] == div1_code])
        d2_ids = np.array([i for i, x in enumerate(teams) if x["div"] == div2_code])
        d1_ord = d1_ids[np.argsort(-tb_mat[:, d1_ids], axis=1)]
        d2_ord = d2_ids[np.argsort(-tb_mat[:, d2_ids], axis=1)]
        rem_conf = np.concatenate([d1_ord[:, 3:], d2_ord[:, 3:]], axis=1)
        wc_ord = rem_conf[row_idx[:, None], np.argsort(-tb_mat[row_idx[:, None], rem_conf], axis=1)]
        wc1, wc2 = wc_ord[:, 0], wc_ord[:, 1]
        d1_1, d1_2, d1_3, d2_1, d2_2, d2_3 = d1_ord[:, 0], d1_ord[:, 1], d1_ord[:, 2], d2_ord[:, 0], d2_ord[:, 1], d2_ord[:, 2]
        for arr in (d1_1, d1_2, d1_3, d2_1, d2_2, d2_3, wc1, wc2):
            made_po[row_idx, arr] = True
        won_div[row_idx, d1_1] = True; won_div[row_idx, d2_1] = True
        d1_better = tb_mat[row_idx, d1_1] >= tb_mat[row_idx, d2_1]
        r1_a = sim_best_of_7(d1_1, np.where(d1_better, wc2, wc1), sim_strength, row_idx, rng)
        r1_b = sim_best_of_7(d1_2, d1_3, sim_strength, row_idx, rng)
        r1_c = sim_best_of_7(d2_1, np.where(d1_better, wc1, wc2), sim_strength, row_idx, rng)
        r1_d = sim_best_of_7(d2_2, d2_3, sim_strength, row_idx, rng)
        for arr in (r1_a, r1_b, r1_c, r1_d):
            made_r2[row_idx, arr] = True
        r2_1, r2_2 = sim_best_of_7(r1_a, r1_b, sim_strength, row_idx, rng), sim_best_of_7(r1_c, r1_d, sim_strength, row_idx, rng)
        made_cf[row_idx, r2_1] = True; made_cf[row_idx, r2_2] = True
        conf_champ = sim_best_of_7(r2_1, r2_2, sim_strength, row_idx, rng)
        made_scf[row_idx, conf_champ] = True
        return conf_champ

    cup_winner = sim_best_of_7(sim_conference("A", "M"), sim_conference("C", "P"), sim_strength, row_idx, rng)
    won_cup[row_idx, cup_winner] = True

    leverage_games = []
    for g in slate_outcomes:
        hw, hi, ai = g["hWinVec"], g["hi"], g["ai"]
        h_po_now = float(np.mean(made_po[:, hi]) * 100.0)
        a_po_now = float(np.mean(made_po[:, ai]) * 100.0)
        h_po_w = float(np.mean(made_po[hw, hi]) * 100.0) if hw.any() else h_po_now
        h_po_l = float(np.mean(made_po[~hw, hi]) * 100.0) if (~hw).any() else h_po_now
        a_po_w = float(np.mean(made_po[~hw, ai]) * 100.0) if (~hw).any() else a_po_now
        a_po_l = float(np.mean(made_po[hw, ai]) * 100.0) if hw.any() else a_po_now
        h_swing = h_po_w - h_po_l
        a_swing = a_po_w - a_po_l

        h_cup_now = float(np.mean(won_cup[:, hi]) * 100.0)
        a_cup_now = float(np.mean(won_cup[:, ai]) * 100.0)
        a_t, h_t = teams[ai], teams[hi]
        a_win_p = round(100.0 - g["pHome"], 1)
        h_win_p = g["pHome"]

        tag = ""
        if a_t["div"] == h_t["div"] and (15.0 <= a_po_now <= 85.0) and (15.0 <= h_po_now <= 85.0):
            tag = "4-PT GAME"
        elif a_cup_now >= 5.0 and h_cup_now >= 5.0:
            tag = "CUP PREVIEW"
        elif (a_win_p < 47.5 and a_t["xgfPct"] >= h_t["xgfPct"] + 2.0) or (h_win_p < 47.5 and h_t["xgfPct"] >= a_t["xgfPct"] + 2.0):
            tag = "UPSET WATCH"
        elif a_po_now <= 20.0 and h_po_now <= 20.0:
            tag = "LOTTERY BOWL"
        elif abs(h_win_p - a_win_p) >= 22.0:
            tag = "MISMATCH"

        leverage_games.append({
            "gid": g["gid"], "date": g["date"], "startUTC": g["startUTC"],
            "away": g["a"], "home": g["h"], "otPct": g["otPct"], "tag": tag,
            "aWinPct": a_win_p, "hWinPct": h_win_p,
            "aB2b": g["aB2b"], "hB2b": g["hB2b"],
            "aRec": f"{a_t['w']}-{a_t['l']}-{a_t['otl']}", "hRec": f"{h_t['w']}-{h_t['l']}-{h_t['otl']}",
            "aL10": a_t.get("l10", ""), "hL10": h_t.get("l10", ""),
            "aXgf": a_t["xgfPct"], "hXgf": h_t["xgfPct"],
            "aPoNow": round(a_po_now, 1), "aPoWin": round(a_po_w, 1), "aPoLoss": round(a_po_l, 1),
            "hPoNow": round(h_po_now, 1), "hPoWin": round(h_po_w, 1), "hPoLoss": round(h_po_l, 1),
            "aPoSwing": round(float(a_swing), 1), "hPoSwing": round(float(h_swing), 1),
            "totalLeverage": round(float(abs(a_swing) + abs(h_swing)), 1),
        })
    leverage_games.sort(key=lambda x: -x["totalLeverage"])

    draft_ord = np.argsort(np.where(made_po, 9999.0, tb_mat), axis=1)[:, :16]
    for slot in range(16):
        lottery_1st += np.bincount(draft_ord[:, slot], minlength=n_teams) * LOTTERY_WEIGHTS[slot]
    lottery_1st = (lottery_1st / N_SIMS) * 100.0

    sos_raw = np.divide(opp_strength_sum, np.maximum(1, opp_games_cnt))
    sos_ranks = np.zeros(n_teams, dtype=int)
    for rk, ti in enumerate(np.argsort(-sos_raw), start=1):
        sos_ranks[ti] = rk

    out_teams = []
    for i, t in enumerate(teams):
        out_teams.append({
            "t": t["t"], "name": t["name"], "conf": t["conf"], "div": t["div"],
            "gp": t["gp"], "pts": t["pts"], "rec": f"{t['w']}-{t['l']}-{t['otl']}",
            "l10": t.get("l10", ""),
            "war": t["war"], "xgfPct": t["xgfPct"], "strength": round(float(strength[i]), 2),
            "projPts": round(float(np.mean(pts_mat[:, i])), 1),
            "ptsP10": int(np.percentile(pts_mat[:, i], 10)), "ptsP90": int(np.percentile(pts_mat[:, i], 90)),
            "poPct": round(float(np.mean(made_po[:, i]) * 100.0), 1),
            "divPct": round(float(np.mean(won_div[:, i]) * 100.0), 1),
            "r2Pct": round(float(np.mean(made_r2[:, i]) * 100.0), 1),
            "cfPct": round(float(np.mean(made_cf[:, i]) * 100.0), 1),
            "scfPct": round(float(np.mean(made_scf[:, i]) * 100.0), 1),
            "cupPct": round(float(np.mean(won_cup[:, i]) * 100.0), 1),
            "lotto1Pct": round(float(lottery_1st[i]), 1),
            "remGp": int(opp_games_cnt[i]), "sosRank": int(sos_ranks[i]),
        })

    out_teams.sort(key=lambda x: (-x["projPts"], -x["cupPct"]))
    update_mc_timeline(out_teams)
    return out_teams, len(rem_games), slate_date, leverage_games


def main():
    os.makedirs("data", exist_ok=True)
    contracts_id, contracts_name = load_contracts_map()
    players_all = build_players_v11(contracts_id, contracts_name)
    teams_mc, rem_games_cnt, slate_date, leverage_games = run_monte_carlo_season(players_all)

    now_utc = _NOW_UTC.strftime("%Y-%m-%dT%H:%M:%SZ")
    meta = {
        "version": "V11.7-PRO-PACK-A",
        "season": SEASON_ID, "rolling_window": ROLLING_YEARS, "updated_utc": now_utc,
        "players_count": len(players_all), "teams_count": len(teams_mc),
        "simulations": N_SIMS, "remaining_games": rem_games_cnt, "slate_date": slate_date,
        "top_leverage_game": leverage_games[0] if leverage_games else None,
        "top3_cup": [{"t": x["t"], "cupPct": x["cupPct"], "projPts": x["projPts"]} for x in sorted(teams_mc, key=lambda k: -k["cupPct"])[:3]],
        "top5_war": [{"n": x["n"], "t": x["t"], "pos": x["pos"], "age": x["age"], "war": x["war"], "mv": x["mv"], "ovr": x["ovr"], "ci": x["ci"]} for x in players_all[:5]],
    }

    with open("data/v11_meta.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    with open("data/v11_players.json", "w", encoding="utf-8") as f:
        json.dump({"updated_utc": now_utc, "window": ROLLING_YEARS, "players": players_all}, f, ensure_ascii=False, separators=(",", ":"))
    with open("data/v11_teams_mc.json", "w", encoding="utf-8") as f:
        json.dump({"updated_utc": now_utc, "sims": N_SIMS, "teams": teams_mc}, f, ensure_ascii=False, indent=2)
    with open("data/v11_leverage.json", "w", encoding="utf-8") as f:
        json.dump({"updated_utc": now_utc, "slate_date": slate_date, "games": leverage_games}, f, ensure_ascii=False, indent=2)

    print("[DONE] V11.7 pipeline complete!")


if __name__ == "__main__":
    main()
