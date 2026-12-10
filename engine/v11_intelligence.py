"""
HOCKEY INDEX V11 — PHASE 2B : INTELLIGENCE LAYER
1. Fusionne le vrai RAPM 5v5 (v11_rapm.json) dans v11_players.json (WAR V11.4 + OVR recalibré)
2. Collecte les métriques officielles NHL EDGE (32 équipes + Top 120 patineurs) -> data/v11_edge.json
3. Génère le Radar Éditorial 32 Équipes (Top 6 angles X prêts chaque matin) -> data/v11_storylines.json
4. Tient le Registre Public de Calibration pré-match (Brier Score & Précision) -> data/v11_calibration.json
"""

import concurrent.futures
import json
import os
import time
from datetime import datetime, timezone

import numpy as np
import requests

_NOW_UTC = datetime.now(timezone.utc)
SEASON_YEAR = _NOW_UTC.year if _NOW_UTC.month >= 9 else (_NOW_UTC.year - 1)
SEASON_ID = f"{SEASON_YEAR}{SEASON_YEAR + 1}"
GAMES_IN_SEASON = 84 if SEASON_YEAR >= 2026 else 82

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36",
    "Accept": "application/json,*/*",
}

TEAM_ID_FALLBACK = {
    "NJD": 1, "NYI": 2, "NYR": 3, "PHI": 4, "PIT": 5, "BOS": 6, "BUF": 7, "MTL": 8,
    "OTT": 9, "TOR": 10, "CAR": 12, "FLA": 13, "TBL": 14, "WSH": 15, "CHI": 16, "DET": 17,
    "NSH": 18, "STL": 19, "CGY": 20, "COL": 21, "EDM": 22, "VAN": 23, "ANA": 24, "DAL": 25,
    "LAK": 26, "SJS": 28, "CBJ": 29, "MIN": 30, "WPG": 52, "VGK": 54, "SEA": 55, "UTA": 68,
}


def load_json(path, default=None):
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save_json(path, obj, compact=False):
    with open(path, "w", encoding="utf-8") as f:
        if compact:
            json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
        else:
            json.dump(obj, f, ensure_ascii=False, indent=2)


def get_json(url, retries=2, timeout=18):
    for i in range(retries):
        try:
            r = requests.get(url, headers=HEADERS, timeout=timeout)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(0.5 * (i + 1))
        except Exception:
            time.sleep(0.3 * (i + 1))
    return None


# ============================================================================
# 1. EXTRACTEUR RÉSILIENT NHL EDGE (32 ÉQUIPES + TOP 120 JOUEURS)
# ============================================================================

def pick_num(obj, keys):
    if not isinstance(obj, dict):
        return None
    for k in keys:
        v = obj.get(k)
        if isinstance(v, (int, float)):
            return float(v)
        if isinstance(v, dict):
            for sub_k in ("imperial", "default", "value", "pctg"):
                if isinstance(v.get(sub_k), (int, float)):
                    return float(v[sub_k])
    return None


def parse_edge_payload(raw):
    """Extrait vitesse max, bursts >20 mph, puissance de tir, temps en zone OZ% et percentiles."""
    if not isinstance(raw, dict):
        return None

    sk_spd = raw.get("skatingSpeed") or raw.get("skatingSpeedDetails") or {}
    sh_spd = raw.get("topShotSpeed") or raw.get("shotSpeed") or raw.get("shotSpeedDetails") or {}
    zt = raw.get("zoneTimeDetails") or raw.get("zoneTime") or {}

    max_mph = pick_num(sk_spd, ["speedMax", "maxSkatingSpeed", "topSpeed"])
    max_mph_pct = pick_num(sk_spd.get("speedMax") if isinstance(sk_spd.get("speedMax"), dict) else sk_spd, ["percentile", "speedMaxPercentile"])

    bursts20 = pick_num(sk_spd, ["burstsOver20", "speedBurstsOver20", "over20"])
    bursts20_pct = pick_num(sk_spd.get("burstsOver20") if isinstance(sk_spd.get("burstsOver20"), dict) else sk_spd, ["percentile", "burstsOver20Percentile"])

    shot_mph = pick_num(sh_spd, ["topShotSpeed", "maxShotSpeed", "imperial", "default"])
    shot_mph_pct = pick_num(sh_spd, ["percentile", "topShotSpeedPercentile"])

    oz_pct = pick_num(zt, ["offensiveZonePctg", "ozPctg", "offensiveZone"])
    oz_pct_rk = pick_num(zt, ["offensiveZonePercentile", "ozPercentile"])
    if oz_pct is not None and oz_pct <= 1.0:
        oz_pct *= 100.0

    # Normaliser les percentiles sur [0..100]
    def norm_pct(x):
        if x is None:
            return None
        return round(x * 100.0, 1) if x <= 1.0 else round(x, 1)

    parsed = {
        "maxMph": round(max_mph, 2) if max_mph else None,
        "maxMphPct": norm_pct(max_mph_pct),
        "bursts20": int(round(bursts20)) if bursts20 is not None else None,
        "bursts20Pct": norm_pct(bursts20_pct),
        "shotMph": round(shot_mph, 1) if shot_mph else None,
        "shotMphPct": norm_pct(shot_mph_pct),
        "ozPct": round(oz_pct, 1) if oz_pct else None,
        "ozPctRank": norm_pct(oz_pct_rk),
    }
    if all(v is None for v in parsed.values()):
        return None
    return parsed


def fetch_nhl_edge(players_list):
    teams_edge = {}
    sample_team_keys = []

    def fetch_tm(item):
        ab, tid = item
        urls = [
            f"https://api-web.nhle.com/v1/edge/team-detail/{tid}/{SEASON_ID}/2",
            f"https://api-web.nhle.com/v1/edge/team-detail/{tid}/now",
        ]
        if ab == "UTA":
            urls.append(f"https://api-web.nhle.com/v1/edge/team-detail/59/{SEASON_ID}/2")
        for u in urls:
            raw = get_json(u, retries=2)
            if isinstance(raw, dict) and raw:
                return ab, raw
        return ab, None

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for ab, raw in ex.map(fetch_tm, TEAM_ID_FALLBACK.items()):
            if raw:
                if not sample_team_keys:
                    sample_team_keys = sorted(list(raw.keys()))[:12]
                parsed = parse_edge_payload(raw)
                if parsed:
                    teams_edge[ab] = parsed

    # Top 120 patineurs par WAR pour garder le run quotidien ultra-rapide (< 12s)
    top_skaters = [p for p in players_list if p.get("g") == 0][:120]
    skaters_edge = {}

    def fetch_sk(p):
        pid = int(p["id"])
        raw = get_json(f"https://api-web.nhle.com/v1/edge/skater-detail/{pid}/{SEASON_ID}/2", retries=1)
        if not raw:
            raw = get_json(f"https://api-web.nhle.com/v1/edge/skater-detail/{pid}/now", retries=1)
        return pid, parse_edge_payload(raw) if raw else None

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
        for pid, parsed in ex.map(fetch_sk, top_skaters):
            if parsed:
                skaters_edge[str(pid)] = parsed

    print(f"[EDGE] Loaded {len(teams_edge)}/32 teams & {len(skaters_edge)}/120 top skaters")
    return teams_edge, skaters_edge, sample_team_keys


# ============================================================================
# 2. FUSION DU VRAI RAPM 5v5 + NHL EDGE DANS v11_players.json
# ============================================================================

def fuse_rapm_and_edge(players_doc, rapm_doc, skaters_edge):
    players = players_doc.get("players", [])
    rapm_map = (rapm_doc or {}).get("players", {})
    fused_cnt = 0

    for p in players:
        pid_str = str(p["id"])
        if pid_str in skaters_edge:
            p["edge"] = skaters_edge[pid_str]

        if p.get("g") == 0 and pid_str in rapm_map:
            r = rapm_map[pid_str]
            toi5 = float(r.get("toi5", 0.0) or 0.0)
            p["rapm"] = {
                "toi5": toi5,
                "off": r.get("xgf60", 0.0),
                "def": r.get("xga60", 0.0),
                "net": r.get("netXg60", 0.0),
                "offPct": r.get("offPct", 50),
                "defPct": r.get("defPct", 50),
                "netPct": r.get("netPct", 50),
            }

            # Fusion Bayésienne douce (poids RAPM proportionnel au TOI 5v5 réel, plafonné à 38%)
            if toi5 >= 60.0:
                w_rapm = min(0.38, toi5 / 650.0)
                proj_5v5_hrs = min(25.0, max(6.0, float(p.get("toi", 15.0)) * 0.78 * GAMES_IN_SEASON / 60.0))
                # Convertir le RAPM net (au-dessus de la moyenne) en échelle WAR au-dessus du remplacement
                rapm_evo_war = ((float(r["xgf60"]) * 2.1 + 0.16) * proj_5v5_hrs) / 6.0
                rapm_evd_war = ((float(r["xga60"]) * 2.1 + 0.15) * proj_5v5_hrs) / 6.0

                w7 = p.get("w7") or {}
                new_evo = (1.0 - w_rapm) * float(w7.get("evo", 0.0)) + w_rapm * rapm_evo_war
                new_evd = (1.0 - w_rapm) * float(w7.get("evd", 0.0)) + w_rapm * rapm_evd_war
                w7["evo"] = round(new_evo, 2)
                w7["evd"] = round(new_evd, 2)
                p["w7"] = w7

                total_war = new_evo + new_evd + float(w7.get("ppo", 0)) + float(w7.get("pkd", 0)) + float(w7.get("pen", 0)) + float(w7.get("fo", 0))
                p["war"] = round(total_war, 2)
                p["mv"] = round(max(0.85, 0.90 + max(0.0, total_war) * 1.90), 1)
                fused_cnt += 1

    # Recalculer les percentiles OVR par poste après fusion RAPM
    for grp_fn in (lambda x: x["g"] == 0 and x["pos"] != "D", lambda x: x["g"] == 0 and x["pos"] == "D"):
        sub = [p for p in players if grp_fn(p)]
        if not sub:
            continue
        wars = np.array([p["war"] for p in sub], dtype=float)
        offs = np.array([p["w7"]["evo"] + p["w7"]["ppo"] for p in sub], dtype=float)
        defs = np.array([p["w7"]["evd"] + p["w7"]["pkd"] for p in sub], dtype=float)

        def pct_arr(a):
            order = a.argsort()
            ranks = np.empty_like(order, dtype=float)
            ranks[order] = np.arange(len(a)) / max(1, len(a) - 1)
            return np.round(1.0 + ranks * 98.0).astype(int)

        o_p, of_p, df_p = pct_arr(wars), pct_arr(offs), pct_arr(defs)
        for i, p in enumerate(sub):
            p["ovr"] = int(o_p[i])
            p["off"] = int(of_p[i])
            p["def"] = int(df_p[i])

    players.sort(key=lambda x: x["war"], reverse=True)
    players_doc["players"] = players
    players_doc["rapm_fused"] = fused_cnt
    print(f"[FUSION] Blended true 5v5 RAPM into {fused_cnt} skaters")
    return players_doc


# ============================================================================
# 3. REGISTRE PUBLIC DE CALIBRATION (BRIER SCORE & PRÉCISION CUMULÉE)
# ============================================================================

def update_calibration_ledger(leverage_doc, postgame_doc):
    path = "data/v11_calibration.json"
    cal = load_json(path, {
        "season": SEASON_ID,
        "graded_games": 0,
        "correct": 0,
        "accuracy_pct": None,
        "brier_score": None,
        "log_loss": None,
        "pending": {},
        "history": [],
    })

    # 1. Évaluer les matchs terminés présents dans v11_postgame.json
    finished_by_gid = {}
    for g in (postgame_doc or {}).get("games", []):
        finished_by_gid[str(g["gid"])] = {
            "date": g["date"],
            "away": g["away"], "home": g["home"],
            "aScore": g["aScore"], "hScore": g["hScore"],
            "home_won": 1 if g["hScore"] > g["aScore"] else 0,
        }

    graded_gids = {str(h["gid"]) for h in cal.get("history", [])}
    new_graded = 0
    for gid_str in list(cal.get("pending", {}).keys()):
        if gid_str in finished_by_gid and gid_str not in graded_gids:
            pred = cal["pending"].pop(gid_str)
            res = finished_by_gid[gid_str]
            p_h = max(0.01, min(0.99, float(pred["pHome"]) / 100.0))
            y = res["home_won"]
            cal["history"].append({
                "gid": int(gid_str),
                "date": res["date"],
                "match": f"{res['away']} {res['aScore']} @ {res['home']} {res['hScore']}",
                "pHome": pred["pHome"],
                "y": y,
                "brier": round((p_h - y) ** 2, 4),
                "ok": (p_h >= 0.5 and y == 1) or (p_h < 0.5 and y == 0),
            })
            new_graded += 1

    # 2. Enregistrer les prédictions pré-match du jour avant mise au jeu
    added_pending = 0
    for g in (leverage_doc or {}).get("games", []):
        gid_str = str(g["gid"])
        if gid_str not in graded_gids and gid_str not in cal["pending"]:
            cal["pending"][gid_str] = {
                "date": g["date"],
                "away": g["away"], "home": g["home"],
                "pHome": g["hWinPct"],
                "logged_utc": _NOW_UTC.strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
            added_pending += 1

    # 3. Recalculer les métriques globales cumulées
    hist = cal.get("history", [])
    if hist:
        probs = np.array([max(0.01, min(0.99, h["pHome"] / 100.0)) for h in hist], dtype=float)
        ys = np.array([h["y"] for h in hist], dtype=float)
        cal["graded_games"] = len(hist)
        cal["correct"] = int(sum(1 for h in hist if h["ok"]))
        cal["accuracy_pct"] = round(cal["correct"] / len(hist) * 100.0, 1)
        cal["brier_score"] = round(float(np.mean((probs - ys) ** 2)), 4)
        cal["log_loss"] = round(float(-np.mean(ys * np.log(probs) + (1 - ys) * np.log(1 - probs))), 4)

    cal["updated_utc"] = _NOW_UTC.strftime("%Y-%m-%dT%H:%M:%SZ")
    save_json(path, cal)
    print(f"[CALIBRATION] Graded +{new_graded} (total {cal['graded_games']}) | Logged +{added_pending} pending games")
    return cal


# ============================================================================
# 4. LEAGUE STORYLINE DETECTOR 32T (TOP 6 ANGLES X DU MATIN)
# ============================================================================

def build_storylines(players_list, teams_mc, leverage_doc, postgame_doc):
    stories = []

    # 1. Goalie Theft / Deserve-to-Win Upset de la nuit
    pg_games = (postgame_doc or {}).get("games", [])
    if pg_games:
        upset = max(
            pg_games,
            key=lambda g: abs((100.0 if g["hScore"] > g["aScore"] else 0.0) - float(g.get("dtwHome", 50.0))),
        )
        winner = upset["home"] if upset["hScore"] > upset["aScore"] else upset["away"]
        dtw_w = upset["dtwHome"] if upset["hScore"] > upset["aScore"] else upset["dtwAway"]
        star = upset.get("star1") or {}
        stories.append({
            "cat": "POST-GAME THEFT" if dtw_w < 42.0 else "POST-GAME MVP",
            "title": f"{upset['away']} {upset['aScore']} @ {upset['home']} {upset['hScore']} — {winner} won with {dtw_w:.1f}% Deserve-to-Win",
            "metric": f"xG {upset['aXg']}-{upset['hXg']} · MVP: {star.get('n', '—')} ({star.get('gs', 0)} GS)",
            "xDraft": f"Last night's biggest analytical swing: {upset['away']} {upset['aScore']} @ {upset['home']} {upset['hScore']}. Expected goals favored the other side ({upset['aXg']}-{upset['hXg']}, {dtw_w:.1f}% Deserve-to-Win for {winner}). Game Score #1: {star.get('n', '')} ({star.get('gs', 0)}). #NHL @HockeyIndex",
        })

    # 2. Match à plus gros Playoff Leverage de la soirée
    lev_games = (leverage_doc or {}).get("games", [])
    if lev_games:
        top_g = lev_games[0]
        stories.append({
            "cat": "PLAYOFF LEVERAGE",
            "title": f"Tonight's biggest 4-point game: {top_g['away']} @ {top_g['home']} ({top_g['totalLeverage']}% total swing)",
            "metric": f"Win Prob: {top_g['away']} {top_g['aWinPct']}% vs {top_g['home']} {top_g['hWinPct']}%",
            "xDraft": f"Biggest Playoff Leverage game tonight ({top_g['date']}): {top_g['away']} @ {top_g['home']}. A {top_g['totalLeverage']}% combined playoff-odds swing on the line ({top_g['home']} {top_g['hWinPct']}% favorite in 10,000 V11 sims). #NHL @HockeyIndex",
        })

    # 3. Top RAPM 5v5 isolé (hors système d'équipe)
    rapm_cands = [p for p in players_list if p.get("g") == 0 and (p.get("rapm") or {}).get("toi5", 0) >= 180]
    if rapm_cands:
        best_r = max(rapm_cands, key=lambda p: p["rapm"]["net"])
        r = best_r["rapm"]
        stories.append({
            "cat": "5v5 RAPM LEADER",
            "title": f"{best_r['n']} ({best_r['t']}) leads the NHL in isolated 5v5 impact",
            "metric": f"RAPM Net {r['net']:+.3f} xG/60 (Off {r['offPct']}th · Def {r['defPct']}th)",
            "xDraft": f"Controlling for all 10 skaters on the ice, score state, zone starts & team system, {best_r['n']} ({best_r['t']}) tops V11 5v5 RAPM at {r['net']:+.3f} net xG/60 ({r['offPct']}th Off / {r['defPct']}th Def). #NHL @HockeyIndex",
        })

    # 4. Meilleur Bargain Contractuel (hors ELC -> Cap >= $1.5M)
    bargains = [p for p in players_list if p.get("cap", 0) >= 1.5 and p.get("gp", 0) >= 15]
    if bargains:
        best_b = max(bargains, key=lambda p: p["mv"] - p["cap"])
        surplus = round(best_b["mv"] - best_b["cap"], 1)
        stories.append({
            "cat": "CAPOLOGY BARGAIN",
            "title": f"{best_b['n']} ({best_b['t']}) is delivering +${surplus}M in surplus value",
            "metric": f"Cap ${best_b['cap']}M vs V11 Market Value ${best_b['mv']}M (WAR +{best_b['war']})",
            "xDraft": f"Non-ELC Contract Bargain of the Day: {best_b['n']} ({best_b['t']}) carries a ${best_b['cap']}M cap hit while playing at a ${best_b['mv']}M V11 Market Value (+${surplus}M surplus, +{best_b['war']} WAR/84). #NHL @HockeyIndex",
        })

    # 5. Gemme défensive 5v5 (Shutdown King)
    if rapm_cands:
        best_d = max(rapm_cands, key=lambda p: p["rapm"]["def"])
        r = best_d["rapm"]
        stories.append({
            "cat": "SHUTDOWN RADAR",
            "title": f"{best_d['n']} ({best_d['t']}) is locking down 5v5 opponents",
            "metric": f"RAPM Def {r['def']:+.3f} xGA/60 ({r['defPct']}th pct) in {r['toi5']} min",
            "xDraft": f"5v5 Shutdown Radar: {best_d['n']} ({best_d['t']}) leads the NHL in isolated 5v5 chance suppression ({r['def']:+.3f} xGA/60, {r['defPct']}th percentile across {r['toi5']} 5v5 mins). #NHL @HockeyIndex",
        })

    # 6. Favori Coupe Stanley & Calendrier le plus dur restant (SOS #1)
    if teams_mc:
        cup_fav = max(teams_mc, key=lambda t: t["cupPct"])
        hardest = min(teams_mc, key=lambda t: t["sosRank"])
        stories.append({
            "cat": "CUP & SCHEDULE",
            "title": f"{cup_fav['t']} leads Cup odds ({cup_fav['cupPct']}%) · {hardest['t']} faces the #1 toughest remaining SOS",
            "metric": f"{cup_fav['t']} {cup_fav['projPts']} proj pts | {hardest['t']} {hardest['poPct']}% playoffs ({hardest['remGp']} GP left)",
            "xDraft": f"V11 10,000-Sim Update: {cup_fav['t']} tops Stanley Cup odds at {cup_fav['cupPct']}% ({cup_fav['projPts']} proj pts), while {hardest['t']} faces the NHL's #1 toughest remaining schedule ({hardest['poPct']}% playoff odds). #NHL @HockeyIndex",
        })

    return stories


def main():
    players_doc = load_json("data/v11_players.json", {})
    rapm_doc = load_json("data/v11_rapm.json", {})
    teams_doc = load_json("data/v11_teams_mc.json", {})
    leverage_doc = load_json("data/v11_leverage.json", {})
    postgame_doc = load_json("data/v11_postgame.json", {})
    meta_doc = load_json("data/v11_meta.json", {})

    players_list = players_doc.get("players", [])
    teams_edge, skaters_edge, sample_keys = fetch_nhl_edge(players_list)
    players_doc = fuse_rapm_and_edge(players_doc, rapm_doc, skaters_edge)
    save_json("data/v11_players.json", players_doc, compact=True)

    now_utc = _NOW_UTC.strftime("%Y-%m-%dT%H:%M:%SZ")
    save_json("data/v11_edge.json", {
        "updated_utc": now_utc,
        "season": SEASON_ID,
        "teams_count": len(teams_edge),
        "skaters_count": len(skaters_edge),
        "sample_team_keys": sample_keys,
        "teams": teams_edge,
        "skaters": skaters_edge,
    }, compact=True)

    cal = update_calibration_ledger(leverage_doc, postgame_doc)
    stories = build_storylines(players_doc.get("players", []), teams_doc.get("teams", []), leverage_doc, postgame_doc)
    save_json("data/v11_storylines.json", {"updated_utc": now_utc, "count": len(stories), "stories": stories})

    # Mettre à jour v11_meta.json avec le Top 5 WAR fusionné RAPM + statut EDGE & Storylines
    top5 = [
        {
            "n": p["n"], "t": p["t"], "pos": p["pos"], "age": p["age"],
            "war": p["war"], "mv": p["mv"], "ovr": p["ovr"], "ci": p["ci"],
            "rapmNet": (p.get("rapm") or {}).get("net"),
        }
        for p in players_doc.get("players", [])[:5]
    ]
    meta_doc["version"] = "V11.4-BAYESIAN-RAPM-EDGE"
    meta_doc["top5_war"] = top5
    meta_doc["edge_teams"] = len(teams_edge)
    meta_doc["edge_skaters"] = len(skaters_edge)
    meta_doc["storylines_count"] = len(stories)
    meta_doc["calibration"] = {
        "graded": cal.get("graded_games", 0),
        "pending": len(cal.get("pending", {})),
        "brier": cal.get("brier_score"),
        "accuracy_pct": cal.get("accuracy_pct"),
    }
    save_json("data/v11_meta.json", meta_doc)
    print(f"[DONE] Phase 2B Intelligence complete! Top WAR V11.4: {[x['n'] for x in top5[:3]]}")


if __name__ == "__main__":
    main()
