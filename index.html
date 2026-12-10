<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>HOCKEY INDEX V11.5 — BROADCAST ANALYTICS STUDIO (4:3)</title>
  <link href="https://fonts.googleapis.com/css2?family=Lexend:wght@500;600;700;800;900&display=swap" rel="stylesheet" />
  <script src="https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js"></script>
  <style>
    :root {
      --chrome-bg: #070A10; --chrome-panel: #0D121C; --chrome-bd: #212B3D;
      --dark-bg: #0B0F17; --dark-foot: #080C12;
      --mint: #00FF9D; --sky: #38BDF8; --gold-lt: #F5D061;
      --body-bg: #EDF2F7; --panel-bg: #FFFFFF; --sub-bg: #F8FAFC;
      --bd: #D5DFEC; --bd-soft: #E5ECF5;
      --ink: #0F172A; --ink-2: #334155; --mut: #64748B;
      --good: #059669; --good-dk: #047857; --blue: #0284C7; --amber: #B45309; --bad: #DC2626;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      background: var(--chrome-bg); color: #F4F7FB; font-family: 'Lexend', Arial, sans-serif;
      display: flex; flex-direction: column; align-items: center; padding: 12px 14px 36px; gap: 12px;
      font-variant-numeric: tabular-nums;
    }

    /* STUDIO TOOLBAR */
    .topbar {
      width: 1280px; max-width: 100%; background: var(--chrome-panel); border: 1px solid var(--chrome-bd);
      border-radius: 12px; padding: 10px 14px; display: flex; flex-direction: column; gap: 8px;
    }
    .tb-row { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
    .tb-row.r2 { padding-top: 8px; border-top: 1px solid #1B2333; }
    .brand { display: flex; align-items: center; gap: 9px; font-size: 13px; font-weight: 900; letter-spacing: 0.4px; }
    .brand span { color: var(--mint); }
    .fmt-pill { font-size: 9px; font-weight: 900; color: #94A3B8; background: #141B29; border: 1px solid #263147; padding: 3px 8px; border-radius: 6px; }
    .nav { display: flex; gap: 4px; background: #141B29; border: 1px solid #263147; border-radius: 8px; padding: 3px; flex-wrap: wrap; }
    .nav-btn {
      background: transparent; color: #94A3B8; border: none; border-radius: 6px;
      padding: 6px 10px; font-family: 'Lexend', sans-serif; font-size: 10px; font-weight: 800; cursor: pointer;
    }
    .nav-btn.act { background: var(--mint); color: #070B10; }
    .grp { display: flex; align-items: center; gap: 7px; flex-wrap: wrap; }
    .sel, .inp {
      background: #141B29; color: #F4F7FB; border: 1px solid #2A354D; border-radius: 7px;
      padding: 6px 10px; font-family: 'Lexend', sans-serif; font-size: 10.5px; font-weight: 700; outline: none;
    }
    .btn {
      background: #161E2E; color: #E2E8F0; border: 1px solid #2A354D; border-radius: 7px;
      padding: 6px 11px; font-family: 'Lexend', sans-serif; font-size: 10px; font-weight: 800; cursor: pointer;
    }
    .btn:hover { border-color: var(--mint); color: var(--mint); }
    .btn.pri { background: var(--mint); color: #070B10; border-color: var(--mint); }
    .btn.blue { background: rgba(56,189,248,0.16); color: #38BDF8; border-color: rgba(56,189,248,0.45); }
    .btn-lt {
      background: #FFFFFF; color: var(--ink); border: 1px solid #CBD5E1; border-radius: 6px;
      padding: 3px 8px; font-family: 'Lexend', sans-serif; font-size: 8.5px; font-weight: 800; cursor: pointer;
    }
    .btn-lt:hover { border-color: var(--good); color: var(--good-dk); }
    .st { font-size: 10px; font-weight: 800; color: var(--mint); }

    /* LOCKED 4:3 BROADCAST STAGE (1280 x 960 -> EXPORT 2560 x 1920) */
    #stage-wrap { width: 100%; display: flex; justify-content: center; overflow-x: auto; padding-bottom: 6px; }
    #stage {
      width: 1280px; height: 960px; flex-shrink: 0;
      display: flex; flex-direction: column; overflow: hidden;
      background: var(--body-bg); color: var(--ink);
      border: 1px solid #232D3F; box-shadow: 0 28px 70px rgba(0,0,0,0.85);
    }

    /* FIXED DARK BROADCAST HEADER (94px) */
    .hdr {
      height: 94px; flex-shrink: 0; padding: 14px 26px;
      background: linear-gradient(115deg, #081714 0%, #0D121D 52%, #0B1522 100%);
      border-bottom: 3px solid var(--mint); color: #F8FAFC;
      display: flex; justify-content: space-between; align-items: center; gap: 20px;
    }
    .hdr-left { min-width: 0; flex: 1; }
    .kicker { display: flex; gap: 7px; margin-bottom: 5px; }
    .pill {
      background: #06090E; color: var(--mint); border: 1px solid rgba(0,255,157,0.52);
      font-size: 8.5px; font-weight: 900; padding: 2px 8px; border-radius: 4px; letter-spacing: 0.5px; white-space: nowrap;
    }
    .pill.gold { color: var(--gold-lt); border-color: rgba(245,208,97,0.55); }
    .pill.blue { color: var(--sky); border-color: rgba(56,189,248,0.55); }
    .h-title { font-size: 24px; font-weight: 900; letter-spacing: -0.4px; line-height: 1.08; color: #FFFFFF; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .h-title.sm { font-size: 20.5px; }
    .h-sub { font-size: 10.5px; font-weight: 600; color: #94A3B8; margin-top: 3px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .h-kpi { text-align: right; flex-shrink: 0; }
    .h-kpi-v { font-size: 26px; font-weight: 900; color: var(--mint); line-height: 1; white-space: nowrap; }
    .h-kpi-l { font-size: 9px; font-weight: 800; color: #94A3B8; margin-top: 4px; white-space: nowrap; letter-spacing: 0.4px; }

    /* FIXED LIGHT EDITORIAL BODY (824px) */
    .body {
      flex: 1; min-height: 0; overflow: hidden;
      padding: 16px 22px; background: var(--body-bg);
      display: flex; flex-direction: column; gap: 14px;
    }
    .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; flex: 1; min-height: 0; }
    .grid-3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 13px; flex: 1; min-height: 0; }
    .grid-pg { display: grid; grid-template-columns: 1.15fr 1fr; gap: 16px; flex: 1; min-height: 0; }
    .grid-2x3 { display: grid; grid-template-columns: 1fr 1fr; grid-template-rows: repeat(3, 1fr); gap: 14px; flex: 1; min-height: 0; }

    .panel {
      background: var(--panel-bg); border: 1px solid var(--bd); border-radius: 10px;
      padding: 13px 16px; display: flex; flex-direction: column; gap: 10px;
      box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05); min-height: 0;
    }
    .panel.fill { flex: 1; height: 100%; }
    .ph {
      display: flex; justify-content: space-between; align-items: center; flex-shrink: 0;
      font-size: 9.2px; font-weight: 900; letter-spacing: 0.7px; color: var(--mut);
      padding-bottom: 7px; border-bottom: 1.5px solid var(--bd-soft);
    }
    .ph-l { display: flex; align-items: center; gap: 7px; color: var(--ink); }
    .dot { width: 7px; height: 7px; border-radius: 50%; background: var(--good); display: inline-block; }

    /* TABLES */
    .tbl-wrap { flex: 1; min-height: 0; display: flex; flex-direction: column; }
    table { width: 100%; height: 100%; border-collapse: collapse; font-size: 11px; color: var(--ink); }
    table.spacious { font-size: 12px; }
    th {
      text-align: left; font-size: 8.8px; font-weight: 900; color: var(--mut);
      padding: 7px 7px; border-bottom: 1.5px solid #CBD5E1; letter-spacing: 0.5px; background: #F8FAFC;
      height: 30px;
    }
    td { padding: 4px 7px; border-bottom: 1px solid #E9EEF5; font-weight: 700; vertical-align: middle; }
    tbody tr:nth-child(even) td { background: #FAFBFD; }
    tr:last-child td { border-bottom: none; }
    .num { text-align: right; }
    .ctr { text-align: center; }

    .tm-badge {
      display: inline-block; padding: 2px 6px; border-radius: 4px; font-size: 9px;
      font-weight: 900; letter-spacing: 0.3px; min-width: 35px; text-align: center;
    }
    .b2b-tag {
      display: inline-block; padding: 1px 5px; border-radius: 4px; font-size: 8px;
      font-weight: 900; background: #FEF3C7; color: #B45309; border: 1px solid #F59E0B;
    }
    .surp-pill {
      display: inline-block; padding: 2px 6px; border-radius: 4px; font-size: 9px; font-weight: 900;
    }
    .bar-tr { width: 100%; height: 7px; background: #E2E8F0; border-radius: 99px; overflow: hidden; }
    .bar-fl { height: 100%; border-radius: 99px; }

    /* LEVERAGE CARDS */
    .lev-card {
      background: var(--panel-bg); border: 1px solid var(--bd); border-radius: 10px; padding: 14px 16px;
      display: flex; flex-direction: column; justify-content: space-between; gap: 8px;
      box-shadow: 0 1px 2px rgba(15,23,42,0.04);
    }
    .lev-card.top { border: 2px solid #D97706; background: linear-gradient(125deg, #FFFBEB 0%, #FFFFFF 55%); }
    .lev-top { display: flex; justify-content: space-between; align-items: center; }
    .lev-match { display: flex; align-items: center; gap: 6px; font-size: 13.5px; font-weight: 900; color: var(--ink); }
    .lev-swing { font-size: 11.5px; font-weight: 900; color: var(--amber); }
    .prob-split { display: flex; height: 10px; border-radius: 99px; overflow: hidden; background: #E2E8F0; }

    /* POSTGAME IMPACT BARS */
    .gs-list { flex: 1; display: flex; flex-direction: column; justify-content: space-between; min-height: 0; }
    .gs-row { display: grid; grid-template-columns: 205px 1fr 48px; align-items: center; gap: 9px; padding: 2px 0; border-bottom: 1px solid #EDF2F7; }
    .gs-row:last-child { border-bottom: none; }
    .gs-row.sep { border-top: 1.5px dashed #CBD5E1; padding-top: 5px; margin-top: 2px; }
    .gs-nm { font-size: 10.2px; font-weight: 800; color: var(--ink); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .gs-ln { font-size: 7.8px; color: var(--mut); font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .gs-axis { position: relative; height: 13px; background: #EDF2F7; border-radius: 4px; overflow: hidden; border: 1px solid #E2E8F0; }
    .gs-zero { position: absolute; top: 0; bottom: 0; width: 1.5px; background: #475569; }
    .gs-bar { position: absolute; top: 2px; bottom: 2px; border-radius: 2px; }

    /* KPI BOXES */
    .kpi-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; flex-shrink: 0; }
    .kpi-box {
      background: var(--panel-bg); border: 1px solid var(--bd); border-radius: 9px;
      padding: 11px 12px; text-align: center; box-shadow: 0 1px 2px rgba(15,23,42,0.04);
    }
    .panel .kpi-box { background: var(--sub-bg); box-shadow: none; padding: 9px 8px; }
    .kpi-v { font-size: 18px; font-weight: 900; color: var(--ink); }
    .kpi-v.good { color: var(--good-dk); }
    .kpi-v.blue { color: var(--blue); }
    .kpi-l { font-size: 8.2px; font-weight: 800; color: var(--mut); margin-top: 2px; letter-spacing: 0.4px; }

    /* MORNING BRIEFING CARDS (2x3 LOCKED GRID) */
    .story-card {
      background: var(--panel-bg); border: 1px solid var(--bd); border-radius: 10px; padding: 15px 18px;
      display: flex; flex-direction: column; justify-content: space-between; gap: 7px;
      box-shadow: 0 1px 3px rgba(15,23,42,0.05);
    }
    .story-cat {
      display: inline-block; font-size: 8.5px; font-weight: 900; color: var(--good-dk);
      background: #ECFDF5; border: 1px solid #A7F3D0; padding: 2px 8px; border-radius: 4px; letter-spacing: 0.6px;
    }
    .story-t { font-size: 14px; font-weight: 900; color: var(--ink); line-height: 1.25; }
    .story-m { font-size: 10.5px; font-weight: 800; color: var(--amber); }
    .story-x {
      font-size: 10px; color: var(--ink-2); background: var(--sub-bg); border: 1px solid #DCE4F0;
      border-radius: 7px; padding: 9px 11px; line-height: 1.45;
    }

    /* FIXED DARK BROADCAST FOOTER (42px) */
    .foot {
      height: 42px; flex-shrink: 0; padding: 0 26px; background: var(--dark-foot); border-top: 2px solid #1E293B;
      display: flex; justify-content: space-between; align-items: center;
      font-size: 9.8px; font-weight: 700; color: #94A3B8;
    }
    .foot-l { display: flex; align-items: center; gap: 9px; color: #E2E8F0; }
  </style>
</head>
<body>
  <div class="topbar">
    <div class="tb-row">
      <div class="brand">
        <span id="top-logo"></span>
        HOCKEY INDEX <span>V11.5 STUDIO</span>
        <span class="fmt-pill">LOCKED 4:3 · 1280×960</span>
      </div>
      <div class="nav">
        <button class="nav-btn act" id="tab-po" onclick="setTab('po')">1. Playoffs &amp; Cup</button>
        <button class="nav-btn" id="tab-lev" onclick="setTab('lev')">2. Tonight's Leverage</button>
        <button class="nav-btn" id="tab-pg" onclick="setTab('pg')">3. Post-Game Archive</button>
        <button class="nav-btn" id="tab-hm" onclick="setTab('hm')">4. Spatial Heatmaps &amp; EDGE</button>
        <button class="nav-btn" id="tab-war" onclick="setTab('war')">5. WAR / RAPM Board</button>
        <button class="nav-btn" id="tab-brief" onclick="setTab('brief')">6. Morning X Briefing</button>
      </div>
      <div class="grp">
        <button class="btn pri" onclick="exportPng()">PNG HD (2560×1920)</button>
        <button class="btn" onclick="copyPng()">Copy PNG</button>
        <button class="btn blue" onclick="copyPostX()">Copy Post X</button>
      </div>
    </div>
    <div class="tb-row r2">
      <div class="grp" id="ctx-controls"></div>
      <div class="st" id="st">Loading V11.5 cloud data...</div>
    </div>
  </div>

  <div id="stage-wrap">
    <div id="stage">
      <div style="margin:auto;color:#475569;font-weight:800;">Loading Hockey Index V11.5 Studio...</div>
    </div>
  </div>

  <script>
    const TEAMS = {
      ANA:{bg:"#EA580C",fg:"#FFFFFF",alt:"#0F172A"}, BOS:{bg:"#FFB81C",fg:"#0B0E14",alt:"#111827"},
      BUF:{bg:"#003087",fg:"#FFFFFF",alt:"#D97706"}, CAR:{bg:"#CC0000",fg:"#FFFFFF",alt:"#1E293B"},
      CBJ:{bg:"#002654",fg:"#FFFFFF",alt:"#DC2626"}, CGY:{bg:"#D2001C",fg:"#FFFFFF",alt:"#D97706"},
      CHI:{bg:"#CF0A2C",fg:"#FFFFFF",alt:"#0F172A"}, COL:{bg:"#6F263D",fg:"#FFFFFF",alt:"#0284C7"},
      DAL:{bg:"#006847",fg:"#FFFFFF",alt:"#0F172A"}, DET:{bg:"#CE1126",fg:"#FFFFFF",alt:"#1E293B"},
      EDM:{bg:"#EA580C",fg:"#FFFFFF",alt:"#1D4ED8"}, FLA:{bg:"#C8102E",fg:"#FFFFFF",alt:"#0369A1"},
      LAK:{bg:"#334155",fg:"#FFFFFF",alt:"#7C3AED"}, MIN:{bg:"#154734",fg:"#FFFFFF",alt:"#B91C1C"},
      MTL:{bg:"#AF1E2D",fg:"#FFFFFF",alt:"#1D4ED8"}, NJD:{bg:"#CE1126",fg:"#FFFFFF",alt:"#111827"},
      NSH:{bg:"#EAB308",fg:"#0B0E14",alt:"#1D4ED8"}, NYI:{bg:"#00539B",fg:"#FFFFFF",alt:"#EA580C"},
      NYR:{bg:"#0038A8",fg:"#FFFFFF",alt:"#DC2626"}, OTT:{bg:"#DA1A32",fg:"#FFFFFF",alt:"#B45309"},
      PHI:{bg:"#F74902",fg:"#FFFFFF",alt:"#0F172A"}, PIT:{bg:"#EAB308",fg:"#0B0E14",alt:"#111827"},
      SEA:{bg:"#0F766E",fg:"#FFFFFF",alt:"#0284C7"}, SJS:{bg:"#006D75",fg:"#FFFFFF",alt:"#EA580C"},
      STL:{bg:"#002F87",fg:"#FFFFFF",alt:"#D97706"}, TBL:{bg:"#002868",fg:"#FFFFFF",alt:"#0284C7"},
      TOR:{bg:"#00205B",fg:"#FFFFFF",alt:"#0EA5E9"}, UTA:{bg:"#0284C7",fg:"#FFFFFF",alt:"#1E293B"},
      VAN:{bg:"#00205B",fg:"#FFFFFF",alt:"#059669"}, VGK:{bg:"#9A7B3E",fg:"#FFFFFF",alt:"#334155"},
      WPG:{bg:"#041E42",fg:"#FFFFFF",alt:"#0284C7"}, WSH:{bg:"#C8102E",fg:"#FFFFFF",alt:"#1D4ED8"}
    };

    const LINE_OVERRIDE = { BOS:"#C88A04", NSH:"#CA8A04", PIT:"#CA8A04", VGK:"#8C6D2E" };
    function baseChartCol(ab) { return LINE_OVERRIDE[ab] || (TEAMS[ab] && TEAMS[ab].bg) || "#0284C7"; }
    function hexToRgb(h) {
      const m = String(h || "#0284C7").replace("#", "");
      return [parseInt(m.slice(0,2),16)||0, parseInt(m.slice(2,4),16)||0, parseInt(m.slice(4,6),16)||0];
    }
    function colDist(c1, c2) {
      const [r1,g1,b1] = hexToRgb(c1), [r2,g2,b2] = hexToRgb(c2);
      return Math.hypot((r1 - r2) * 0.85, (g1 - g2), (b1 - b2) * 0.75);
    }
    // Anti-collision automatique (ex: DET rouge vs NJD rouge -> DET passe en ardoise #1E293B)
    function resolvePairColors(awayAb, homeAb) {
      const hc = baseChartCol(homeAb);
      let ac = baseChartCol(awayAb);
      if (colDist(ac, hc) < 115) {
        const alt = (TEAMS[awayAb] && TEAMS[awayAb].alt) || "#1E293B";
        ac = colDist(alt, hc) >= 95 ? alt : (colDist("#1E293B", hc) >= 95 ? "#1E293B" : "#0284C7");
      }
      return { ac, hc };
    }

    const DB = {};
    const PG_DATE_CACHE = {};
    let TAB = "po";
    let PO_FILTER = "ALL";
    let PG_MODE = "date"; // date | team | theft | mvp
    let PG_DATE = "";
    let PG_TEAM = "BOS";
    let PG_GID = 0;
    let PG_CURRENT_CARD = null;
    let HM_TEAM = "BOS";
    let WAR_POS = "ALL";
    let WAR_TEAM = "ALL";
    let WAR_SORT = "war";
    let WAR_QUERY = "";

    function esc(s) {
      return String(s == null ? "" : s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");
    }
    function setSt(t) { document.getElementById("st").textContent = t; }
    function tmBadge(ab) {
      const c = TEAMS[ab] || { bg: "#1E293B", fg: "#FFFFFF" };
      return `<span class="tm-badge" style="background:${c.bg};color:${c.fg};">${esc(ab)}</span>`;
    }
    function ovrStyle(v) {
      if (v >= 92) return "background:#059669;color:#FFFFFF;";
      if (v >= 80) return "background:#10B981;color:#FFFFFF;";
      if (v >= 65) return "background:#0284C7;color:#FFFFFF;";
      if (v >= 45) return "background:#475569;color:#FFFFFF;";
      return "background:#DC2626;color:#FFFFFF;";
    }
    function hiLogo(sz = 24) {
      return `<svg viewBox="0 0 200 200" width="${sz}" height="${sz}" style="display:block;flex-shrink:0;">
        <circle cx="100" cy="100" r="98" fill="#0D0F12"/>
        <circle cx="100" cy="100" r="90" fill="none" stroke="#F4F6F9" stroke-width="5.5" opacity="0.75"/>
        <polygon points="48,124 68,82 85,82 65,124" fill="#1E6B87"/>
        <polygon points="75,124 95,82 112,82 92,124" fill="#00FF9D"/>
        <polygon points="102,124 122,82 139,82 119,124" fill="#39FF14"/>
        <path d="M 164,44 L 174,56 L 146,114 Q 140,124 132,124 L 125,124 Z" fill="#F4F6F9"/>
        <circle cx="100" cy="154" r="14.5" fill="#F4F6F9"/>
      </svg>`;
    }
    document.getElementById("top-logo").innerHTML = hiLogo(24);

    function setTab(t) {
      TAB = t;
      ["po", "lev", "pg", "hm", "war", "brief"].forEach(k => document.getElementById("tab-" + k).classList.toggle("act", k === t));
      renderControls();
      render();
    }

    /* ================= POST-GAME FULL-SEASON ARCHIVE LOADER ================= */
    function getPgIndexGames() {
      if (DB.pgIndex && Array.isArray(DB.pgIndex.games) && DB.pgIndex.games.length) return DB.pgIndex.games;
      // Fallback si le run Python V11.5 n'a pas encore tourné
      return ((DB.postgame && DB.postgame.games) || []).map(c => ({
        gid: c.gid, date: c.date, away: c.away, home: c.home,
        aScore: c.aScore, hScore: c.hScore, aXg: c.aXg, hXg: c.hXg,
        dtwHome: c.dtwHome, dtwAway: c.dtwAway,
        theftScore: Number((50 - (c.hScore > c.aScore ? c.dtwHome : c.dtwAway)).toFixed(1)),
        mvp: (c.star1 || {}).n || "", mvpGs: (c.star1 || {}).gs || 0
      }));
    }

    function getFilteredPgList() {
      const all = getPgIndexGames();
      if (PG_MODE === "date") return all.filter(g => g.date === PG_DATE);
      if (PG_MODE === "team") return all.filter(g => g.home === PG_TEAM || g.away === PG_TEAM);
      if (PG_MODE === "theft") return all.slice().sort((a, b) => b.theftScore - a.theftScore).slice(0, 25);
      if (PG_MODE === "mvp") return all.slice().sort((a, b) => b.mvpGs - a.mvpGs).slice(0, 25);
      return all.slice(0, 20);
    }

    async function loadPostgameCard(gid, dateStr) {
      PG_GID = Number(gid);
      if (!dateStr) {
        const hit = getPgIndexGames().find(x => x.gid === PG_GID);
        dateStr = hit ? hit.date : "";
      }
      if (!dateStr) return;

      // 1. Check déjà en cache (ou dernier soir déjà chargé)
      if (!PG_DATE_CACHE[dateStr] && DB.postgame && DB.postgame.date === dateStr) {
        PG_DATE_CACHE[dateStr] = DB.postgame.games || [];
      }
      if (!PG_DATE_CACHE[dateStr]) {
        setSt(`Loading archive ${dateStr}...`);
        try {
          const r = await fetch(`data/postgame/${dateStr}.json?v=${Date.now()}`);
          if (r.ok) {
            const d = await r.json();
            PG_DATE_CACHE[dateStr] = d.games || [];
          }
        } catch (e) {}
      }
      const list = PG_DATE_CACHE[dateStr] || [];
      PG_CURRENT_CARD = list.find(c => Number(c.gid) === PG_GID) || list[0] || null;
      if (TAB === "pg") render();
      if (PG_CURRENT_CARD) setSt(`Post-Game ${PG_CURRENT_CARD.away} @ ${PG_CURRENT_CARD.home} (${dateStr}) ✓`);
    }

    function onPgFilterChange() {
      const list = getFilteredPgList();
      if (list.length) {
        PG_GID = list[0].gid;
        renderControls();
        loadPostgameCard(list[0].gid, list[0].date);
      } else {
        renderControls();
      }
    }

    function renderControls() {
      const box = document.getElementById("ctx-controls");
      if (TAB === "po") {
        box.innerHTML = `
          <span style="font-size:10px;color:#94A3B8;font-weight:800;">View:</span>
          <select class="sel" onchange="PO_FILTER=this.value;render();">
            <option value="ALL" ${PO_FILTER==="ALL"?"selected":""}>All 32 Teams (East &amp; West Side-by-Side)</option>
            <option value="E" ${PO_FILTER==="E"?"selected":""}>Eastern Conference — Full Bracket Odds (16)</option>
            <option value="W" ${PO_FILTER==="W"?"selected":""}>Western Conference — Full Bracket Odds (16)</option>
            <option value="CUP" ${PO_FILTER==="CUP"?"selected":""}>Top 12 Stanley Cup Contenders</option>
            <option value="LOTTO" ${PO_FILTER==="LOTTO"?"selected":""}>2027 Draft Lottery Watch (Bottom 12)</option>
          </select>`;
      } else if (TAB === "lev") {
        const cal = DB.calibration || {};
        const xgm = (DB.pbpMeta && DB.pbpMeta.xg_model) || {};
        box.innerHTML = `<span style="font-size:10px;color:#CBD5E1;font-weight:700;">Slate: <b>${esc((DB.leverage||{}).slate_date||"—")}</b> · HGB xG AUC: <b style="color:#00FF9D;">${xgm.auc||"—"}</b> · Brier: <b>${xgm.brier||"—"}</b> · Pending Picks: <b style="color:#38BDF8;">${Object.keys(cal.pending||{}).length}</b></span>`;
      } else if (TAB === "pg") {
        const all = getPgIndexGames();
        const dates = [...new Set(all.map(g => g.date))].sort().reverse();
        if (!PG_DATE && dates.length) PG_DATE = dates[0];
        const filtered = getFilteredPgList();
        const subCtrl = PG_MODE === "date"
          ? `<select class="sel" onchange="PG_DATE=this.value;onPgFilterChange();">${dates.map(d => `<option value="${d}" ${d===PG_DATE?"selected":""}>${d} (${all.filter(x=>x.date===d).length} GP)</option>`).join("")}</select>`
          : (PG_MODE === "team"
            ? `<select class="sel" onchange="PG_TEAM=this.value;onPgFilterChange();">${Object.keys(TEAMS).sort().map(t => `<option value="${t}" ${t===PG_TEAM?"selected":""}>${t}</option>`).join("")}</select>`
            : "");
        const gameOpts = filtered.map(g => {
          const extra = PG_MODE === "theft" ? ` · Theft +${g.theftScore}%` : (PG_MODE === "mvp" ? ` · ${g.mvp} (${g.mvpGs} GS)` : ` · xG ${g.aXg}-${g.hXg}`);
          const dTag = PG_MODE === "date" ? "" : `[${g.date.slice(5)}] `;
          return `<option value="${g.gid}|${g.date}" ${g.gid===PG_GID?"selected":""}>${dTag}${esc(g.away)} ${g.aScore} @ ${esc(g.home)} ${g.hScore}${esc(extra)}</option>`;
        }).join("");
        box.innerHTML = `
          <select class="sel" onchange="PG_MODE=this.value;onPgFilterChange();">
            <option value="date" ${PG_MODE==="date"?"selected":""}>Browse: By Date (${dates.length} nights)</option>
            <option value="team" ${PG_MODE==="team"?"selected":""}>Browse: By Team (All Season)</option>
            <option value="theft" ${PG_MODE==="theft"?"selected":""}>Season Top 25 Goalie Thefts</option>
            <option value="mvp" ${PG_MODE==="mvp"?"selected":""}>Season Top 25 Game Scores</option>
          </select>
          ${subCtrl}
          <select class="sel" style="max-width:410px;" onchange="const p=this.value.split('|');loadPostgameCard(p[0],p[1]);">${gameOpts || "<option>No games</option>"}</select>`;
      } else if (TAB === "hm") {
        const tms = Object.keys((DB.heatmaps && DB.heatmaps.teams) || {}).sort();
        box.innerHTML = `<span style="font-size:10px;color:#94A3B8;font-weight:800;">Franchise:</span><select class="sel" onchange="HM_TEAM=this.value;render();">${tms.map(t => `<option value="${t}" ${t===HM_TEAM?"selected":""}>${t}</option>`).join("")}</select>`;
      } else if (TAB === "war") {
        const tmOpts = `<option value="ALL" ${WAR_TEAM==="ALL"?"selected":""}>All 32 Teams</option>` + Object.keys(TEAMS).sort().map(t => `<option value="${t}" ${t===WAR_TEAM?"selected":""}>${t}</option>`).join("");
        box.innerHTML = `
          <input class="inp" style="width:190px;" placeholder="Search player..." value="${esc(WAR_QUERY)}" oninput="WAR_QUERY=this.value;render();" />
          <select class="sel" onchange="WAR_TEAM=this.value;render();">${tmOpts}</select>
          <select class="sel" onchange="WAR_POS=this.value;render();">
            <option value="ALL" ${WAR_POS==="ALL"?"selected":""}>All Positions</option>
            <option value="F" ${WAR_POS==="F"?"selected":""}>Forwards</option>
            <option value="D" ${WAR_POS==="D"?"selected":""}>Defensemen</option>
            <option value="G" ${WAR_POS==="G"?"selected":""}>Goalies</option>
          </select>
          <select class="sel" onchange="WAR_SORT=this.value;render();">
            <option value="war" ${WAR_SORT==="war"?"selected":""}>Sort: V11 WAR/84</option>
            <option value="rapm" ${WAR_SORT==="rapm"?"selected":""}>Sort: True 5v5 RAPM</option>
            <option value="evd" ${WAR_SORT==="evd"?"selected":""}>Sort: Defensive Impact (EVD)</option>
            <option value="surplus" ${WAR_SORT==="surplus"?"selected":""}>Sort: Cap Surplus ($M)</option>
          </select>`;
      } else if (TAB === "brief") {
        box.innerHTML = `<button class="btn blue" onclick="copyThreadX()">Copy Full 6-Tweet X Thread</button><span style="font-size:10px;color:#94A3B8;font-weight:700;">Auto-detected every morning at 06:30 CET across all 32 NHL teams</span>`;
      }
    }

    /* ================= 1. PLAYOFFS & CUP (LOCKED 1280x960) ================= */
    function renderPlayoffs() {
      const all = (DB.teamsMc && DB.teamsMc.teams) || [];
      const isLotto = (PO_FILTER === "LOTTO");
      const isSplit = (PO_FILTER === "ALL");
      const cupFav = all.slice().sort((a,b) => b.cupPct - a.cupPct)[0] || {};
      const lottoFav = all.slice().sort((a,b) => b.lotto1Pct - a.lotto1Pct)[0] || {};

      const compactTable = (rows) => `
        <div class="tbl-wrap"><table>
          <thead><tr>
            <th>#</th><th>TEAM</th><th class="num">REC</th><th class="num">PTS</th>
            <th class="num">PROJ (P10-90)</th><th class="num">PLAYOFFS</th>
            <th class="num">CUP %</th><th class="num">SOS</th>
          </tr></thead>
          <tbody>
            ${rows.map((t, i) => {
              const cutStyle = (i === 7) ? 'style="border-bottom:2px dashed #059669;"' : '';
              const poCol = t.poPct >= 75 ? "#059669" : (t.poPct >= 40 ? "#0284C7" : "#DC2626");
              return `<tr ${cutStyle}>
                <td style="color:#64748B;">${i + 1}</td>
                <td>${tmBadge(t.t)} <span style="font-size:9px;color:#64748B;margin-left:3px;">${esc(t.div)}</span></td>
                <td class="num" style="color:#334155;">${esc(t.rec)}</td>
                <td class="num">${t.pts}</td>
                <td class="num"><b>${t.projPts.toFixed(1)}</b> <span style="font-size:8.8px;color:#64748B;">(${t.ptsP10}-${t.ptsP90})</span></td>
                <td class="num" style="width:118px;">
                  <div style="display:flex;align-items:center;gap:6px;justify-content:flex-end;">
                    <div class="bar-tr" style="width:54px;"><div class="bar-fl" style="width:${t.poPct}%;background:${poCol};"></div></div>
                    <span style="color:${poCol};min-width:34px;font-weight:900;">${t.poPct.toFixed(0)}%</span>
                  </div>
                </td>
                <td class="num" style="color:${t.cupPct>=6?"#B45309":"#64748B"};font-weight:900;">${t.cupPct.toFixed(1)}%</td>
                <td class="num" style="color:${t.sosRank<=8?"#DC2626":(t.sosRank>=25?"#059669":"#64748B")};font-weight:800;">#${t.sosRank}</td>
              </tr>`;
            }).join("")}
          </tbody>
        </table></div>`;

      const richTable = (rows) => `
        <div class="tbl-wrap"><table class="spacious">
          <thead><tr>
            <th>#</th><th>FRANCHISE</th><th class="num">REC</th><th class="num">PTS</th>
            <th class="num">PROJ (P10-90)</th><th class="num">5v5 xGF%</th>
            <th class="num">${isLotto ? "#1 PICK ODDS" : "PLAYOFFS"}</th>
            <th class="num">${isLotto ? "PLAYOFFS" : "DIV %"}</th>
            <th class="num">${isLotto ? "REM GP" : "CONF FINAL"}</th>
            <th class="num">CUP %</th><th class="num">SOS</th>
          </tr></thead>
          <tbody>
            ${rows.map((t, i) => {
              const cutStyle = (!isLotto && PO_FILTER !== "CUP" && i === 7) ? 'style="border-bottom:2px dashed #059669;"' : '';
              const poCol = t.poPct >= 75 ? "#059669" : (t.poPct >= 40 ? "#0284C7" : "#DC2626");
              const barPct = isLotto ? Math.min(100, (t.lotto1Pct / 20) * 100) : t.poPct;
              const barCol = isLotto ? (t.lotto1Pct >= 10 ? "#DC2626" : "#D97706") : poCol;
              const barVal = isLotto ? `${t.lotto1Pct.toFixed(1)}%` : `${t.poPct.toFixed(0)}%`;
              return `<tr ${cutStyle}>
                <td style="color:#64748B;">${i + 1}</td>
                <td>${tmBadge(t.t)} <b style="margin-left:5px;">${esc(t.name)}</b></td>
                <td class="num" style="color:#334155;">${esc(t.rec)}</td>
                <td class="num">${t.pts}</td>
                <td class="num"><b>${t.projPts.toFixed(1)}</b> <span style="font-size:9.5px;color:#64748B;">(${t.ptsP10}-${t.ptsP90})</span></td>
                <td class="num" style="color:${t.xgfPct>=51?"#047857":(t.xgfPct<=48?"#DC2626":"#475569")};">${t.xgfPct.toFixed(1)}%</td>
                <td class="num" style="width:140px;">
                  <div style="display:flex;align-items:center;gap:7px;justify-content:flex-end;">
                    <div class="bar-tr" style="width:68px;"><div class="bar-fl" style="width:${barPct}%;background:${barCol};"></div></div>
                    <span style="color:${barCol};min-width:40px;font-weight:900;">${barVal}</span>
                  </div>
                </td>
                <td class="num" style="color:${isLotto?poCol:"#475569"};">${isLotto ? (t.poPct.toFixed(0)+"%") : (t.divPct.toFixed(0)+"%")}</td>
                <td class="num" style="color:#475569;">${isLotto ? t.remGp : (t.cfPct.toFixed(1)+"%")}</td>
                <td class="num" style="color:${t.cupPct>=6?"#B45309":"#64748B"};font-weight:900;">${t.cupPct.toFixed(1)}%</td>
                <td class="num" style="color:${t.sosRank<=8?"#DC2626":(t.sosRank>=25?"#059669":"#64748B")};font-weight:800;">#${t.sosRank}</td>
              </tr>`;
            }).join("")}
          </tbody>
        </table></div>`;

      let title = "NHL PLAYOFF ODDS & STANLEY CUP SIMULATOR";
      let sub = "10,000 Monte Carlo simulations of remaining schedule · Back-to-Backs, 5-Yr Bayesian WAR & 5v5 xGF%";
      let body = "";
      if (isSplit) {
        body = `<div class="grid-2">
          <div class="panel fill"><div class="ph"><span class="ph-l"><i class="dot"></i>EASTERN CONFERENCE</span><span>16 TEAMS · DASHED = PLAYOFF CUT</span></div>${compactTable(all.filter(x=>x.conf==="E"))}</div>
          <div class="panel fill"><div class="ph"><span class="ph-l"><i class="dot"></i>WESTERN CONFERENCE</span><span>16 TEAMS · DASHED = PLAYOFF CUT</span></div>${compactTable(all.filter(x=>x.conf==="W"))}</div>
        </div>`;
      } else {
        let rows = all.slice();
        let pTitle = "NHL MONTE CARLO PROJECTIONS";
        if (PO_FILTER === "E") { rows = rows.filter(x => x.conf === "E"); title = "EASTERN CONFERENCE — PLAYOFF & CUP SIMULATOR"; pTitle = "EASTERN CONFERENCE (16 TEAMS)"; }
        else if (PO_FILTER === "W") { rows = rows.filter(x => x.conf === "W"); title = "WESTERN CONFERENCE — PLAYOFF & CUP SIMULATOR"; pTitle = "WESTERN CONFERENCE (16 TEAMS)"; }
        else if (PO_FILTER === "CUP") { rows = rows.sort((a,b) => b.cupPct - a.cupPct).slice(0, 12); title = "TOP 12 STANLEY CUP CONTENDERS (10,000 SIMS)"; pTitle = "STANLEY CUP PROBABILITY LEADERBOARD"; }
        else if (isLotto) { rows = rows.sort((a,b) => b.lotto1Pct - a.lotto1Pct).slice(0, 12); title = "2027 NHL DRAFT LOTTERY WATCH (#1 OVERALL)"; pTitle = "LOTTERY ODDS LEADERBOARD (BOTTOM 12)"; sub = "Exact NHL Draft Lottery weights applied across 10,000 simulated season endings"; }
        body = `<div class="panel fill"><div class="ph"><span class="ph-l"><i class="dot"></i>${pTitle}</span><span>84-GAME PROJECTION · 10,000 SIMS</span></div>${richTable(rows)}</div>`;
      }

      return headerHtml(title, sub,
        ["V11.5 BAYESIAN 5-YR", "10,000 MONTE CARLO SIMS", "TRUE SCHEDULE + B2B"],
        isLotto ? `${lottoFav.t || "—"} ${lottoFav.lotto1Pct || 0}%` : `${cupFav.t || "—"} ${cupFav.cupPct || 0}%`,
        isLotto ? "#1 OVERALL LOTTERY FAVORITE" : "STANLEY CUP FAVORITE")
        + `<div class="body">${body}</div>`
        + footerHtml("Playoff & Stanley Cup Monte Carlo Engine");
    }

    /* ================= 2. TONIGHT'S LEVERAGE (LOCKED 1280x960) ================= */
    function renderLeverage() {
      const lev = DB.leverage || {};
      const games = (lev.games || []).slice(0, 12);
      const cal = DB.calibration || {};
      const xgm = (DB.pbpMeta && DB.pbpMeta.xg_model) || {};
      const top = games[0] || {};
      const cols = games.length <= 6 ? 2 : 3;

      const cards = games.map((g, i) => {
        const { ac, hc } = resolvePairColors(g.away, g.home);
        return `<div class="lev-card ${i === 0 ? "top" : ""}">
          <div class="lev-top">
            <div class="lev-match">
              ${tmBadge(g.away)} ${g.aB2b ? '<span class="b2b-tag">B2B</span>' : ""}
              <span style="color:#64748B;font-size:10.5px;">@</span>
              ${tmBadge(g.home)} ${g.hB2b ? '<span class="b2b-tag">B2B</span>' : ""}
            </div>
            <div class="lev-swing">${g.totalLeverage.toFixed(1)}% SWING</div>
          </div>
          <div class="prob-split">
            <div style="width:${g.aWinPct}%;background:${ac};"></div>
            <div style="width:${g.hWinPct}%;background:${hc};"></div>
          </div>
          <div style="display:flex;justify-content:space-between;font-size:10.5px;font-weight:800;color:#0F172A;">
            <span>${esc(g.away)} <b style="color:#047857;">${g.aWinPct.toFixed(1)}%</b> <span style="color:#64748B;font-size:9.5px;">(±${g.aPoSwing}%)</span></span>
            <span>${esc(g.home)} <b style="color:#047857;">${g.hWinPct.toFixed(1)}%</b> <span style="color:#64748B;font-size:9.5px;">(±${g.hPoSwing}%)</span></span>
          </div>
        </div>`;
      }).join("");

      return headerHtml("TONIGHT'S NHL SLATE & PLAYOFF LEVERAGE",
        "Pre-game win probabilities & exact playoff-odds swing from 10,000 V11 season simulations",
        ["V11.5 PRE-GAME MODEL", `SLATE: ${lev.slate_date || "LIVE"}`, `${games.length} GAMES TONIGHT`],
        top.away ? `${top.away} @ ${top.home}` : "—", top.totalLeverage ? `TOP LEVERAGE: ${top.totalLeverage}% SWING` : "NO GAMES")
        + `<div class="body">
            <div class="kpi-grid">
              <div class="kpi-box"><div class="kpi-v good">${xgm.auc || "—"}</div><div class="kpi-l">HGB xG MODEL OOF AUC</div></div>
              <div class="kpi-box"><div class="kpi-v good">${xgm.brier || "—"}</div><div class="kpi-l">xG BRIER SCORE (${(xgm.shots||0).toLocaleString()} SHOTS)</div></div>
              <div class="kpi-box"><div class="kpi-v good">${cal.accuracy_pct != null ? cal.accuracy_pct + "%" : Object.keys(cal.pending||{}).length + " LOGGED"}</div><div class="kpi-l">${cal.graded_games ? `PRE-GAME ACCURACY (${cal.graded_games} GP)` : "PRE-GAME PICKS PENDING"}</div></div>
              <div class="kpi-box"><div class="kpi-v blue">${(DB.pbpMeta && DB.pbpMeta.rapm_5v5 && DB.pbpMeta.rapm_5v5.stints || 0).toLocaleString()}</div><div class="kpi-l">5v5 RAPM STINTS INDEXED</div></div>
            </div>
            <div style="display:grid;grid-template-columns:repeat(${cols},1fr);grid-auto-rows:1fr;gap:14px;flex:1;min-height:0;">
              ${cards || '<div style="color:#64748B;">No scheduled games found.</div>'}
            </div>
          </div>`
        + footerHtml("Pre-Game Probabilities & Playoff Leverage");
    }

    /* ================= 3. POST-GAME IMPACT CARD (LOCKED 1280x960) ================= */
    function renderPostgame() {
      const g = PG_CURRENT_CARD;
      if (!g) return headerHtml("POST-GAME IMPACT ARCHIVE", "Select any game from the 2026-27 NHL season", ["V11.5 FULL ARCHIVE"], "—", "—") + `<div class="body"><div style="margin:auto;color:#64748B;font-weight:700;">Loading game data...</div></div>` + footerHtml("Post-Game Impact Factory");

      const { ac, hc } = resolvePairColors(g.away, g.home);

      // 1. Cumulative xG Game Flow avec marge droite 82px réservée aux labels (zéro collision)
      const flow = g.flow || [];
      const maxM = Math.max(60, ...flow.map(p => p.m));
      const maxXg = Math.max(2.5, g.hXg, g.aXg) * 1.15;
      const fx = m => 38 + (m / maxM) * 496;
      const fy = v => 182 - (v / maxXg) * 158;
      const polyH = flow.map(p => `${fx(p.m).toFixed(1)},${fy(p.h).toFixed(1)}`).join(" ");
      const polyA = flow.map(p => `${fx(p.m).toFixed(1)},${fy(p.a).toFixed(1)}`).join(" ");
      const goalDots = flow.map((p, idx) => {
        if (p.g !== 1) return "";
        const prev = flow[idx - 1] || { h: 0, a: 0 };
        const isHomeGoal = (p.gh != null) ? (p.gh === 1) : ((p.h - prev.h) >= (p.a - prev.a));
        const yVal = isHomeGoal ? p.h : p.a;
        return `<circle cx="${fx(p.m).toFixed(1)}" cy="${fy(yVal).toFixed(1)}" r="4.4" fill="#F59E0B" stroke="#0F172A" stroke-width="1.6"/>`;
      }).join("");

      let yLblH = Math.max(22, Math.min(176, fy(g.hXg) + 3));
      let yLblA = Math.max(22, Math.min(176, fy(g.aXg) + 3));
      if (Math.abs(yLblH - yLblA) < 16) {
        if (g.hXg >= g.aXg) { yLblH = Math.max(20, yLblH - 8); yLblA = Math.min(178, yLblA + 9); }
        else { yLblA = Math.max(20, yLblA - 8); yLblH = Math.min(178, yLblH + 9); }
      }

      const flowSvg = `<svg viewBox="0 0 620 206" style="width:100%;height:100%;background:#FFFFFF;border-radius:8px;border:1px solid #CBD5E1;display:block;">
        <line x1="38" y1="24" x2="534" y2="24" stroke="#F1F5F9" stroke-width="1"/>
        <line x1="38" y1="103" x2="534" y2="103" stroke="#E2E8F0" stroke-dasharray="3 3"/>
        <line x1="38" y1="182" x2="534" y2="182" stroke="#94A3B8" stroke-width="1.2"/>
        <line x1="${fx(20)}" y1="18" x2="${fx(20)}" y2="182" stroke="#CBD5E1" stroke-dasharray="4 3"/>
        <line x1="${fx(40)}" y1="18" x2="${fx(40)}" y2="182" stroke="#CBD5E1" stroke-dasharray="4 3"/>
        <text x="${fx(10)}" y="198" fill="#64748B" font-size="9.5" text-anchor="middle" font-weight="800">P1</text>
        <text x="${fx(30)}" y="198" fill="#64748B" font-size="9.5" text-anchor="middle" font-weight="800">P2</text>
        <text x="${fx(50)}" y="198" fill="#64748B" font-size="9.5" text-anchor="middle" font-weight="800">P3</text>
        <text x="30" y="28" fill="#64748B" font-size="9" text-anchor="end" font-weight="700">${maxXg.toFixed(1)}</text>
        <text x="30" y="106" fill="#64748B" font-size="9" text-anchor="end" font-weight="700">${(maxXg/2).toFixed(1)}</text>
        <text x="30" y="185" fill="#64748B" font-size="9" text-anchor="end" font-weight="700">0.0</text>
        <polyline fill="none" stroke="${ac}" stroke-width="3" points="${polyA}"/>
        <polyline fill="none" stroke="${hc}" stroke-width="3" points="${polyH}"/>
        ${goalDots}
        <text x="542" y="${yLblH.toFixed(1)}" fill="${hc}" font-size="11" font-weight="900">${esc(g.home)} ${g.hXg}</text>
        <text x="542" y="${yLblA.toFixed(1)}" fill="${ac}" font-size="11" font-weight="900">${esc(g.away)} ${g.aXg}</text>
      </svg>`;

      // 2. White-Ice Full-Rink Shot Map
      const sx = x => 310 + x * 2.90;
      const sy = y => 136 - y * 2.86;
      const shotDots = (g.shots || []).map(s => {
        const col = s.h === 1 ? hc : ac;
        const r = Math.max(3.0, Math.min(11, 2.4 + Math.sqrt(s.xg) * 10.8));
        return s.g === 1
          ? `<circle cx="${sx(s.x).toFixed(1)}" cy="${sy(s.y).toFixed(1)}" r="${(r+1.6).toFixed(1)}" fill="#F59E0B" stroke="#0F172A" stroke-width="1.9"/>`
          : `<circle cx="${sx(s.x).toFixed(1)}" cy="${sy(s.y).toFixed(1)}" r="${r.toFixed(1)}" fill="${col}" fill-opacity="0.52" stroke="${col}" stroke-width="1.2"/>`;
      }).join("");

      const rinkSvg = `
        <div style="display:flex;justify-content:space-between;font-size:9.2px;font-weight:900;padding:0 4px;flex-shrink:0;">
          <span style="color:${ac};">● ${esc(g.away)} ATTACKING ←</span>
          <span style="color:#64748B;">GOLD RING = GOAL · SIZE = xG</span>
          <span style="color:${hc};">→ ${esc(g.home)} ATTACKING ●</span>
        </div>
        <svg viewBox="0 0 620 272" style="width:100%;height:100%;background:#F8FAFC;border-radius:8px;border:1px solid #CBD5E1;display:block;">
          <rect x="14" y="10" width="592" height="252" rx="46" fill="#FFFFFF" stroke="#64748B" stroke-width="2.2"/>
          <line x1="310" y1="10" x2="310" y2="262" stroke="#DC2626" stroke-opacity="0.55" stroke-width="2.2"/>
          <line x1="${sx(-25)}" y1="10" x2="${sx(-25)}" y2="262" stroke="#2563EB" stroke-opacity="0.62" stroke-width="2.2"/>
          <line x1="${sx(25)}" y1="10" x2="${sx(25)}" y2="262" stroke="#2563EB" stroke-opacity="0.62" stroke-width="2.2"/>
          <line x1="${sx(-89)}" y1="22" x2="${sx(-89)}" y2="250" stroke="#DC2626" stroke-opacity="0.55" stroke-width="1.5"/>
          <line x1="${sx(89)}" y1="22" x2="${sx(89)}" y2="250" stroke="#DC2626" stroke-opacity="0.55" stroke-width="1.5"/>
          <path d="M ${sx(-89)},123 A 13,13 0 0 1 ${sx(-89)},149 Z" fill="#BAE6FD" stroke="#DC2626" stroke-width="1.3"/>
          <path d="M ${sx(89)},123 A 13,13 0 0 0 ${sx(89)},149 Z" fill="#BAE6FD" stroke="#DC2626" stroke-width="1.3"/>
          <circle cx="310" cy="136" r="30" fill="none" stroke="#2563EB" stroke-opacity="0.45" stroke-width="1.5"/>
          <circle cx="310" cy="136" r="3.2" fill="#2563EB"/>
          <circle cx="${sx(-69)}" cy="${sy(22)}" r="24" fill="none" stroke="#DC2626" stroke-opacity="0.38" stroke-width="1.3"/>
          <circle cx="${sx(-69)}" cy="${sy(-22)}" r="24" fill="none" stroke="#DC2626" stroke-opacity="0.38" stroke-width="1.3"/>
          <circle cx="${sx(69)}" cy="${sy(22)}" r="24" fill="none" stroke="#DC2626" stroke-opacity="0.38" stroke-width="1.3"/>
          <circle cx="${sx(69)}" cy="${sy(-22)}" r="24" fill="none" stroke="#DC2626" stroke-opacity="0.38" stroke-width="1.3"/>
          ${shotDots}
        </svg>`;

      // 3. Game Score Impact (Top 11 + Bottom 3 si négatifs, pour voir stars & dominés)
      const allImp = g.topImpact || [];
      const negs = allImp.filter(p => p.gs < -0.15).slice(-3);
      let shown = allImp.slice(0, negs.length ? 11 : 14);
      let sepIdx = -1;
      if (negs.length) {
        const ids = new Set(shown.map(x => x.id));
        const extra = negs.filter(x => !ids.has(x.id));
        if (extra.length) { sepIdx = shown.length; shown = shown.concat(extra); }
      }

      const maxPos = Math.max(2.2, ...shown.map(p => Math.max(p.gs, p.gsOff, 0)));
      const maxNeg = Math.max(0.8, ...shown.map(p => Math.max(-p.gs, -p.gsDef, 0)));
      const zero = Math.round(Math.max(18, Math.min(36, (maxNeg / (maxPos + maxNeg)) * 92)));
      const posScale = (95 - zero) / maxPos;
      const negScale = (zero - 3) / maxNeg;

      const gsRows = shown.map((p, idx) => {
        let bars = "";
        if (p.pos === "G") {
          const w = p.gs >= 0 ? Math.min(95 - zero, p.gs * posScale) : Math.min(zero - 3, -p.gs * negScale);
          const l = p.gs >= 0 ? zero : (zero - w);
          bars = `<div class="gs-bar" style="left:${l}%;width:${w}%;background:#D97706;"></div>`;
        } else {
          const wOffPos = p.gsOff > 0 ? Math.min(95 - zero, p.gsOff * posScale) : 0;
          const wOffNeg = p.gsOff < 0 ? Math.min(zero - 3, -p.gsOff * negScale) : 0;
          const wDefPos = p.gsDef > 0 ? Math.min(95 - zero - wOffPos, p.gsDef * posScale) : 0;
          const wDefNeg = p.gsDef < 0 ? Math.min(zero - 3 - wOffNeg, -p.gsDef * negScale) : 0;
          if (wOffPos > 0) bars += `<div class="gs-bar" style="left:${zero}%;width:${wOffPos}%;background:#059669;"></div>`;
          if (wDefPos > 0) bars += `<div class="gs-bar" style="left:${zero + wOffPos}%;width:${wDefPos}%;background:#0284C7;"></div>`;
          if (wOffNeg > 0) bars += `<div class="gs-bar" style="left:${zero - wOffNeg}%;width:${wOffNeg}%;background:#F97316;"></div>`;
          if (wDefNeg > 0) bars += `<div class="gs-bar" style="left:${zero - wOffNeg - wDefNeg}%;width:${wDefNeg}%;background:#DC2626;"></div>`;
        }
        const col = p.pos === "G" ? "#B45309" : (p.gs >= 0 ? "#047857" : "#DC2626");
        return `<div class="gs-row ${idx === sepIdx ? "sep" : ""}">
          <div><div class="gs-nm">${tmBadge(p.t)} ${esc(p.n)}</div><div class="gs-ln">${esc(p.line)}</div></div>
          <div class="gs-axis"><div class="gs-zero" style="left:${zero}%;"></div>${bars}</div>
          <div style="text-align:right;font-size:10.8px;font-weight:900;color:${col};">${p.gs >= 0 ? "+" : ""}${p.gs.toFixed(2)}</div>
        </div>`;
      }).join("");

      return headerHtml(`${g.away} ${g.aScore} — ${g.hScore} ${g.home} · POST-GAME IMPACT CARD`,
        `Expected Goals: ${g.away} ${g.aXg} vs ${g.home} ${g.hXg} · 10,000-Shot Deserve-to-Win O'Meter + 5v5 On-Ice Game Score`,
        ["V11.5 HGB xG MODEL", `GAME DATE: ${g.date}`, "ON-ICE GAME SCORE"],
        `${g.dtwHome.toFixed(1)}%`, `${g.home} DESERVE-TO-WIN`)
        + `<div class="body">
            <div class="panel" style="padding:10px 16px;flex-shrink:0;gap:6px;">
              <div style="display:flex;justify-content:space-between;align-items:center;font-size:11px;font-weight:900;color:#0F172A;">
                <span>${tmBadge(g.away)} <span style="color:${ac};">${g.dtwAway.toFixed(1)}% Deserve-to-Win</span> · ${g.aXg} xG</span>
                <span style="color:#B45309;">1ST STAR: ${esc((g.star1||{}).n||"—")} (${(g.star1||{}).gs||0} GS)</span>
                <span>${g.hXg} xG · <span style="color:${hc};">${g.dtwHome.toFixed(1)}% Deserve-to-Win</span> ${tmBadge(g.home)}</span>
              </div>
              <div class="prob-split" style="height:11px;">
                <div style="width:${g.dtwAway}%;background:${ac};"></div>
                <div style="width:${g.dtwHome}%;background:${hc};"></div>
              </div>
            </div>
            <div class="grid-pg">
              <div style="display:flex;flex-direction:column;gap:14px;min-height:0;">
                <div class="panel" style="flex:1.28;min-height:0;"><div class="ph"><span class="ph-l"><i class="dot"></i>SHOT MAP (WHITE ICE)</span><span>ALL SITUATIONS</span></div>${rinkSvg}</div>
                <div class="panel" style="flex:1;min-height:0;"><div class="ph"><span class="ph-l"><i class="dot"></i>CUMULATIVE xG GAME FLOW</span><span>MINUTE 0 → FINAL</span></div>${flowSvg}</div>
              </div>
              <div class="panel fill"><div class="ph"><span class="ph-l"><i class="dot"></i>GAME SCORE IMPACT (5v5 ON-ICE)</span><span>GREEN=OFF · BLUE/RED=DEF · GOLD=G</span></div><div class="gs-list">${gsRows}</div></div>
            </div>
          </div>`
        + footerHtml(`Post-Game Impact Archive · ${g.away} @ ${g.home} (${g.date})`);
    }

    /* ================= 4. SPATIAL HEATMAPS 32T & NHL EDGE (LOCKED 1280x960) ================= */
    function heatColorLight(val, isDef) {
      const intensity = Math.min(1, Math.abs(val) / 48);
      if (Math.abs(val) < 4) return "rgba(255,255,255,0)";
      if (val > 0) return `rgba(220,38,38,${(0.16 + intensity * 0.68).toFixed(2)})`;
      return isDef
        ? `rgba(5,150,105,${(0.15 + intensity * 0.64).toFixed(2)})`
        : `rgba(37,99,235,${(0.14 + intensity * 0.62).toFixed(2)})`;
    }

    function halfRinkHeatmapSvg(grid, isDef, title) {
      const cw = 320 / 7, ch = 232 / 8;
      let cells = "";
      for (let i = 0; i < 8; i++) {
        for (let j = 0; j < 7; j++) {
          const val = (grid[i] && grid[i][j]) || 0;
          cells += `<rect x="${(20 + j * cw).toFixed(1)}" y="${(276 - (i + 1) * ch).toFixed(1)}" width="${(cw+1).toFixed(1)}" height="${(ch+1).toFixed(1)}" fill="${heatColorLight(val, isDef)}"/>`;
        }
      }
      return `<svg viewBox="0 0 360 298" style="width:100%;height:100%;max-height:490px;background:#F8FAFC;border-radius:9px;border:1px solid #CBD5E1;display:block;">
        <defs>
          <clipPath id="clip-${isDef?"d":"o"}"><rect x="20" y="20" width="320" height="256" rx="46"/></clipPath>
          <filter id="blur-${isDef?"d":"o"}"><feGaussianBlur stdDeviation="12"/></filter>
        </defs>
        <rect x="20" y="20" width="320" height="256" rx="46" fill="#FFFFFF" stroke="#64748B" stroke-width="2.2"/>
        <g clip-path="url(#clip-${isDef?"d":"o"})" filter="url(#blur-${isDef?"d":"o"})">${cells}</g>
        <line x1="20" y1="276" x2="340" y2="276" stroke="#2563EB" stroke-width="2.8" stroke-opacity="0.85"/>
        <line x1="36" y1="44" x2="324" y2="44" stroke="#DC2626" stroke-width="1.8" stroke-opacity="0.78"/>
        <path d="M 156,44 A 24,20 0 0 0 204,44 Z" fill="#BAE6FD" fill-opacity="0.72" stroke="#DC2626" stroke-width="1.5"/>
        <circle cx="96" cy="116" r="38" fill="none" stroke="#DC2626" stroke-opacity="0.48" stroke-width="1.5"/>
        <circle cx="264" cy="116" r="38" fill="none" stroke="#DC2626" stroke-opacity="0.48" stroke-width="1.5"/>
        <circle cx="96" cy="116" r="3" fill="#DC2626" fill-opacity="0.7"/>
        <circle cx="264" cy="116" r="3" fill="#DC2626" fill-opacity="0.7"/>
        <rect x="132" y="44" width="96" height="72" fill="none" stroke="#0F172A" stroke-opacity="0.32" stroke-dasharray="4 3" stroke-width="1.2"/>
        <text x="180" y="14" fill="#0F172A" font-size="9.5" font-weight="900" text-anchor="middle">${esc(title)}</text>
        <text x="180" y="291" fill="#475569" font-size="8.2" font-weight="800" text-anchor="middle">${isDef ? "GREEN = SUPPRESSION · RED = DANGER ALLOWED vs NHL AVG" : "RED = ABOVE NHL AVG THREAT · BLUE = BELOW NHL AVG"}</text>
      </svg>`;
    }

    function renderHeatmaps() {
      const hm = ((DB.heatmaps && DB.heatmaps.teams) || {})[HM_TEAM];
      const ed = ((DB.edge && DB.edge.teams) || {})[HM_TEAM] || {};
      const tm = ((DB.teamsMc && DB.teamsMc.teams) || []).find(x => x.t === HM_TEAM) || { name: HM_TEAM, rec: "—", xgfPct: 50 };
      if (!hm) return headerHtml("SPATIAL HEATMAPS", "No heatmap data", ["V11.5"], "—", "—");

      const zLine = (z, isDef) => ["lowSlot", "highSlot", "flanks", "point"].map(k => {
        const v = z[k] || 0;
        const good = isDef ? (v <= 0) : (v >= 0);
        const col = good ? "#047857" : "#DC2626";
        const lbl = { lowSlot: "LOW SLOT", highSlot: "HIGH SLOT", flanks: "FLANKS", point: "POINT" }[k];
        return `<div class="kpi-box"><div class="kpi-v" style="color:${col};font-size:15px;">${v >= 0 ? "+" : ""}${v}%</div><div class="kpi-l">${lbl}</div></div>`;
      }).join("");

      return headerHtml(`${tm.name.toUpperCase()} — 5v5 SPATIAL THREAT & NHL EDGE`,
        `5v5 xG density vs NHL average (${hm.gp} GP indexed) + official NHL EDGE tracking metrics`,
        ["V11.5 SPATIAL xG", "5v5 ISOLATED THREAT", "NHL EDGE LIVE"],
        `${tm.xgfPct}%`, "5v5 xGF% · " + tm.rec)
        + `<div class="body">
            <div class="kpi-grid">
              <div class="kpi-box"><div class="kpi-v good">${ed.maxMph ? ed.maxMph + " mph" : "—"}</div><div class="kpi-l">MAX SKATING SPEED ${ed.maxMphPct ? "(" + ed.maxMphPct + "th)" : ""}</div></div>
              <div class="kpi-box"><div class="kpi-v good">${ed.bursts20 != null ? ed.bursts20 : "—"}</div><div class="kpi-l">BURSTS &gt;20 MPH ${ed.bursts20Pct ? "(" + ed.bursts20Pct + "th)" : ""}</div></div>
              <div class="kpi-box"><div class="kpi-v good">${ed.shotMph ? ed.shotMph + " mph" : "—"}</div><div class="kpi-l">TOP SHOT VELOCITY ${ed.shotMphPct ? "(" + ed.shotMphPct + "th)" : ""}</div></div>
              <div class="kpi-box"><div class="kpi-v blue">${ed.ozPct ? ed.ozPct + "%" : "—"}</div><div class="kpi-l">OFFENSIVE ZONE TIME ${ed.ozPctRank ? "(" + ed.ozPctRank + "th)" : ""}</div></div>
            </div>
            <div class="grid-2">
              <div class="panel fill">
                <div class="ph"><span class="ph-l"><i class="dot"></i>OFFENSIVE THREAT FOR (5v5)</span><span>VS NHL AVERAGE</span></div>
                <div style="flex:1;display:flex;align-items:center;min-height:0;">${halfRinkHeatmapSvg(hm.offGrid, false, `${HM_TEAM} OFFENSE FOR (xGF DENSITY)`)}</div>
                <div class="kpi-grid">${zLine(hm.offZones, false)}</div>
              </div>
              <div class="panel fill">
                <div class="ph"><span class="ph-l"><i class="dot"></i>DEFENSIVE SUPPRESSION AGAINST (5v5)</span><span>VS NHL AVERAGE</span></div>
                <div style="flex:1;display:flex;align-items:center;min-height:0;">${halfRinkHeatmapSvg(hm.defGrid, true, `${HM_TEAM} DEFENSE AGAINST (xGA DENSITY)`)}</div>
                <div class="kpi-grid">${zLine(hm.defZones, true)}</div>
              </div>
            </div>
          </div>`
        + footerHtml(`Spatial Threat Heatmaps & NHL EDGE · ${HM_TEAM}`);
    }

    /* ================= 5. WAR / RAPM LEADERBOARD (DEDICATED 1280x960) ================= */
    function renderWarBoard() {
      const q = WAR_QUERY.trim().toLowerCase();
      let list = ((DB.players && DB.players.players) || []).filter(p => {
        if (WAR_TEAM !== "ALL" && p.t !== WAR_TEAM) return false;
        if (WAR_POS === "F" && (p.g === 1 || p.pos === "D")) return false;
        if (WAR_POS === "D" && p.pos !== "D") return false;
        if (WAR_POS === "G" && p.g !== 1) return false;
        if (q && !p.n.toLowerCase().includes(q) && !p.t.toLowerCase().includes(q)) return false;
        return true;
      });
      if (WAR_SORT === "rapm") list = list.filter(p => p.rapm && p.rapm.toi5 >= 120).sort((a,b) => b.rapm.net - a.rapm.net);
      else if (WAR_SORT === "evd") list = list.filter(p => p.g === 0).sort((a,b) => b.w7.evd - a.w7.evd);
      else if (WAR_SORT === "surplus") list = list.filter(p => p.cap >= 1.5).sort((a,b) => (b.mv - b.cap) - (a.mv - a.cap));
      else list = list.sort((a,b) => b.war - a.war);

      const top16 = list.slice(0, 16);
      const maxWar = Math.max(3.5, ...top16.map(p => Math.abs(p.war)));

      const tbl = `<div class="tbl-wrap"><table class="spacious">
        <thead><tr>
          <th>#</th><th>PLAYER</th><th>POS</th><th class="num">AGE</th>
          <th class="num">WAR / 84</th><th class="num">EVO / EVD</th>
          <th class="num">5v5 RAPM</th><th class="num">CAP → MARKET</th>
          <th class="num">SURPLUS</th><th class="ctr">OVR (±CI)</th>
        </tr></thead>
        <tbody>
          ${top16.map((p, i) => {
            const r = p.rapm;
            const surp = p.cap > 0 ? (p.mv - p.cap) : null;
            const surpHtml = surp == null
              ? `<span style="color:#94A3B8;">ELC / —</span>`
              : `<span class="surp-pill" style="background:${surp>=0?"#ECFDF5":"#FEF2F2"};color:${surp>=0?"#047857":"#DC2626"};">${surp>=0?"+":""}$${surp.toFixed(1)}M</span>`;
            const barW = Math.min(100, (Math.max(0, p.war) / maxWar) * 100);
            return `<tr>
              <td style="color:#64748B;">${i + 1}</td>
              <td>${tmBadge(p.t)} <b style="margin-left:5px;">${esc(p.n)}</b></td>
              <td style="color:#64748B;">${esc(p.pos)}</td>
              <td class="num" style="color:#475569;">${p.age}</td>
              <td class="num" style="width:138px;">
                <div style="display:flex;align-items:center;gap:7px;justify-content:flex-end;">
                  <div class="bar-tr" style="width:60px;"><div class="bar-fl" style="width:${barW}%;background:#059669;"></div></div>
                  <span style="color:#047857;font-weight:900;min-width:44px;">${p.war >= 0 ? "+" : ""}${p.war.toFixed(2)}</span>
                </div>
              </td>
              <td class="num" style="font-size:10.5px;color:#334155;">${p.g===1 ? ("GSAx " + (p.gsax84>=0?"+":"") + p.gsax84) : (`${p.w7.evo>=0?"+":""}${p.w7.evo.toFixed(1)} / ${p.w7.evd>=0?"+":""}${p.w7.evd.toFixed(1)}`)}</td>
              <td class="num" style="color:${r && r.net>=0?"#0284C7":"#DC2626"};font-weight:800;">${r ? ((r.net>=0?"+":"") + r.net.toFixed(3)) : "—"}</td>
              <td class="num" style="font-size:10.5px;color:#475569;">${p.cap ? "$"+p.cap.toFixed(1)+"M" : "—"} → <b style="color:#0F172A;">$${p.mv.toFixed(1)}M</b></td>
              <td class="num">${surpHtml}</td>
              <td class="ctr"><span style="${ovrStyle(p.ovr)}padding:2px 7px;border-radius:4px;font-weight:900;">${p.ovr}</span> <span style="font-size:8.8px;color:#64748B;">±${p.ci}</span></td>
            </tr>`;
          }).join("")}
        </tbody>
      </table></div>`;

      const scopeLbl = (WAR_TEAM !== "ALL" ? WAR_TEAM + " · " : "") + ({ war:"V11 WAR/84", rapm:"TRUE 5v5 RAPM", evd:"5v5 DEFENSE (EVD)", surplus:"CAP SURPLUS" }[WAR_SORT]);
      return headerHtml(`V11.5 ${scopeLbl} LEADERBOARD`,
        "5-Year Rolling Bayesian WAR/84 blended with Team-Adjusted 5v5 Ridge RAPM · Market Values calibrated to $104M Cap",
        ["5-YR BAYESIAN WINDOW", "7-COMPONENT WAR", "TRUE 5v5 RAPM"],
        `${list.length}`, "PLAYERS MATCHED")
        + `<div class="body"><div class="panel fill"><div class="ph"><span class="ph-l"><i class="dot"></i>TOP 16 NHL PLAYERS</span><span>SORTED BY ${scopeLbl}</span></div>${tbl}</div></div>`
        + footerHtml("5-Yr Bayesian WAR + 5v5 RAPM Leaderboard");
    }

    /* ================= 6. MORNING X BRIEFING (LOCKED 2x3 1280x960) ================= */
    function renderBriefing() {
      const stories = ((DB.storylines && DB.storylines.stories) || []).slice(0, 6);
      const cards = stories.map((s, idx) => `
        <div class="story-card">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <span class="story-cat">${esc(s.cat)}</span>
            <button class="btn-lt" data-html2canvas-ignore="true" onclick="copyStory(${idx})">Copy Tweet</button>
          </div>
          <div class="story-t">${esc(s.title)}</div>
          <div class="story-m">${esc(s.metric)}</div>
          <div class="story-x">${esc(s.xDraft)}</div>
        </div>`).join("");

      return headerHtml("NHL MORNING ANALYTICS BRIEFING — 32-TEAM RADAR",
        "Automated daily storyline detection across 10,000 Monte Carlo sims, 5v5 RAPM, Capology & Post-Game xG",
        ["LEAGUE STORYLINE DETECTOR", `${stories.length} DAILY ANGLES`, "READY FOR X"],
        (DB.meta && DB.meta.slate_date) || "LIVE", "DAILY EDITION")
        + `<div class="body"><div class="grid-2x3">${cards}</div></div>`
        + footerHtml("32-Team League Storyline Detector");
    }

    function headerHtml(title, sub, pills, kpiVal, kpiLbl) {
      const sm = title.length > 46 ? " sm" : "";
      return `<div class="hdr">
        <div class="hdr-left">
          <div class="kicker">${pills.map((p, i) => `<span class="pill ${i===1?"gold":(i===2?"blue":"")}">${esc(p)}</span>`).join("")}</div>
          <div class="h-title${sm}">${esc(title)}</div>
          <div class="h-sub">${esc(sub)}</div>
        </div>
        <div class="h-kpi"><div class="h-kpi-v">${esc(kpiVal)}</div><div class="h-kpi-l">${esc(kpiLbl)}</div></div>
      </div>`;
    }

    function footerHtml(modName) {
      const upd = (DB.meta && DB.meta.updated_utc || "").slice(0, 10);
      return `<div class="foot">
        <div class="foot-l">${hiLogo(22)}<span>@HockeyIndex · ${esc(modName)}</span></div>
        <span>${esc((DB.meta && DB.meta.version) || "V11.5")} · Updated ${esc(upd)}</span>
      </div>`;
    }

    function render() {
      const st = document.getElementById("stage");
      if (TAB === "po") st.innerHTML = renderPlayoffs();
      else if (TAB === "lev") st.innerHTML = renderLeverage();
      else if (TAB === "pg") st.innerHTML = renderPostgame();
      else if (TAB === "hm") st.innerHTML = renderHeatmaps();
      else if (TAB === "war") st.innerHTML = renderWarBoard();
      else if (TAB === "brief") st.innerHTML = renderBriefing();
    }

    /* ================= EXPORTS PNG 2560x1920 & POST X ================= */
    function captureStage() {
      return (document.fonts ? document.fonts.ready : Promise.resolve()).then(() =>
        html2canvas(document.getElementById("stage"), { scale: 2, width: 1280, height: 960, backgroundColor: "#0B0F17", useCORS: true })
      );
    }
    function exportPng() {
      setSt("Rendering 2560×1920 PNG HD...");
      captureStage().then(cv => {
        const a = document.createElement("a");
        a.download = `HockeyIndex_V11_${TAB}_4x3.png`;
        a.href = cv.toDataURL("image/png");
        a.click();
        setSt("PNG HD (2560×1920) downloaded ✓");
      });
    }
    function copyPng() {
      setSt("Copying 2560×1920 PNG...");
      captureStage().then(cv => cv.toBlob(blob => {
        if (!blob || !navigator.clipboard || !window.ClipboardItem) { setSt("Use PNG HD button."); return; }
        navigator.clipboard.write([new ClipboardItem({ "image/png": blob })]).then(() => setSt("PNG copied — Ctrl+V on X ✓"));
      }));
    }
    function copyStory(idx) {
      const s = ((DB.storylines && DB.storylines.stories) || [])[idx];
      if (s) navigator.clipboard.writeText(s.xDraft).then(() => setSt(`Storyline #${idx+1} copied ✓`));
    }
    function copyThreadX() {
      const stories = (DB.storylines && DB.storylines.stories) || [];
      if (!stories.length) return;
      const txt = stories.map((s, i) => `${i+1}/${stories.length} ${s.xDraft}`).join("\n\n");
      navigator.clipboard.writeText(txt).then(() => setSt(`Full ${stories.length}-tweet X thread copied ✓`));
    }
    function copyPostX() {
      let txt = "";
      if (TAB === "po") {
        if (PO_FILTER === "LOTTO") {
          const top3 = ((DB.teamsMc && DB.teamsMc.teams) || []).slice().sort((a,b)=>b.lotto1Pct-a.lotto1Pct).slice(0,3).map(x=>`${x.t} ${x.lotto1Pct}%`).join(" · ");
          txt = `2027 NHL Draft Lottery Watch (10,000 V11 Monte Carlo sims): Top #1 Overall Odds — ${top3}. #NHL @HockeyIndex`;
        } else {
          const top3 = (DB.meta && DB.meta.top3_cup || []).map(x => `${x.t} ${x.cupPct}%`).join(" · ");
          txt = `2026-27 NHL Playoff & Stanley Cup Odds (10,000 V11 Monte Carlo sims): Cup Favorites — ${top3}. #NHL @HockeyIndex`;
        }
      } else if (TAB === "lev") {
        const g = ((DB.leverage && DB.leverage.games) || [])[0];
        txt = g ? `Tonight's #1 NHL Playoff Leverage game (${g.date}): ${g.away} @ ${g.home} (${g.totalLeverage}% combined playoff-odds swing · ${g.home} ${g.hWinPct}% favorite). #NHL @HockeyIndex` : "";
      } else if (TAB === "pg" && PG_CURRENT_CARD) {
        const g = PG_CURRENT_CARD;
        txt = `Post-Game Impact (${g.date}): ${g.away} ${g.aScore} @ ${g.home} ${g.hScore} | xG: ${g.aXg}-${g.hXg} | Deserve-to-Win: ${g.home} ${g.dtwHome}% | 1st Star: ${(g.star1||{}).n||""} (${(g.star1||{}).gs||0} GS). #NHL @HockeyIndex`;
      } else if (TAB === "hm") {
        const hm = ((DB.heatmaps && DB.heatmaps.teams) || {})[HM_TEAM];
        txt = hm ? `${HM_TEAM} 5v5 Spatial Threat Profile (${hm.gp} GP): Off Low Slot ${hm.offZones.lowSlot>=0?"+":""}${hm.offZones.lowSlot}% vs NHL avg · Def Low Slot ${hm.defZones.lowSlot>=0?"+":""}${hm.defZones.lowSlot}%. #NHL @HockeyIndex` : "";
      } else {
        const s0 = ((DB.storylines && DB.storylines.stories) || [])[0];
        txt = s0 ? s0.xDraft : "Hockey Index V11.5 — 5-Yr Bayesian WAR + True 5v5 RAPM. #NHL @HockeyIndex";
      }
      navigator.clipboard.writeText(txt).then(() => setSt("Post X copied ✓"));
    }

    async function boot() {
      const files = [
        ["meta", "data/v11_meta.json"],
        ["pbpMeta", "data/v11_pbp_meta.json"],
        ["teamsMc", "data/v11_teams_mc.json"],
        ["leverage", "data/v11_leverage.json"],
        ["postgame", "data/v11_postgame.json"],
        ["pgIndex", "data/postgame/index.json"],
        ["heatmaps", "data/v11_heatmaps.json"],
        ["edge", "data/v11_edge.json"],
        ["players", "data/v11_players.json"],
        ["storylines", "data/v11_storylines.json"],
        ["calibration", "data/v11_calibration.json"]
      ];
      try {
        const res = await Promise.all(files.map(([k, url]) =>
          fetch(url + "?v=" + Date.now()).then(r => r.ok ? r.json() : null).then(d => [k, d]).catch(() => [k, null])
        ));
        res.forEach(([k, d]) => { DB[k] = d; });
        const pgList = getPgIndexGames();
        if (pgList.length) {
          PG_DATE = pgList[0].date;
          PG_GID = pgList[0].gid;
          if (DB.postgame && DB.postgame.date === PG_DATE) {
            PG_DATE_CACHE[PG_DATE] = DB.postgame.games || [];
            PG_CURRENT_CARD = PG_DATE_CACHE[PG_DATE].find(c => c.gid === PG_GID) || PG_DATE_CACHE[PG_DATE][0] || null;
          }
        }
        renderControls();
        render();
        setSt(`V11.5 Live · ${pgList.length} archived games · ${(DB.meta && DB.meta.players_count) || 0} players ✓`);
      } catch (e) {
        setSt("Error loading JSON data.");
      }
    }
    boot();
  </script>
</body>
</html>
