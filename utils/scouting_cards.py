# utils/scouting_cards.py
import base64
import re
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st


def _html(s):
    """Renderitza HTML net sense problemes de sagnia de Markdown."""
    clean = "".join(line.strip() for line in s.splitlines())
    st.markdown(clean, unsafe_allow_html=True)


def _to_f(v, default=0.0):
    x = pd.to_numeric(v, errors="coerce")
    return default if pd.isna(x) else float(x)


def _calc_pctile(series, val, invert=False):
    """Calcula el percentil (P0-P99) d'un valor respecte a una sèrie de la lliga."""
    s = pd.to_numeric(series, errors="coerce").dropna()
    if len(s) <= 1 or val is None or pd.isna(val):
        return 50
    v = float(val)
    p = (s > v).mean() * 100.0 if invert else (s < v).mean() * 100.0
    return int(max(0, min(99, round(p))))


def _pill_color(pctile):
    if pctile >= 67:
        return "#2d7a4f"  # Verd elit
    elif pctile >= 35:
        return "#c99327"  # Groc / mitjana
    return "#c4453d"      # Vermell per sota


def _zone_fill(pctile, fga):
    if fga <= 0:
        return "#e8e4da", "#9ca3af"
    if pctile >= 67:
        return "#96c77c", "#2d7a4f"  # (color pista, color barra)
    elif pctile >= 35:
        return "#e6cf73", "#c99327"
    return "#df8379", "#c4453d"


def _badge_html(pctile):
    bg = _pill_color(pctile)
    return (
        f'<span style="background-color:{bg}; color:#ffffff; font-size:0.68rem; '
        f'font-weight:700; padding:2px 5px; border-radius:4px; display:inline-block; '
        f'line-height:1.1; min-width:28px; text-align:center;">P{pctile}</span>'
    )


def _build_fiba_court_svg_b64(zone_stats):
    """
    Genera una mitja pista FIBA en SVG (cistella a baix, triple amunt) amb els colors
    d'eficiència per zona i les etiquetes exactes com a les fitxes de referència.
    zone_stats: dict amb claus 'Rim', 'Paint', 'MR', 'Cor3', 'ATB3' -> {'pct', 'fgm', 'fga', 'pctile'}
    """
    def zinfo(k):
        d = zone_stats.get(k, {"pct": 0.0, "fgm": 0, "fga": 0, "pctile": 50})
        fill, _ = _zone_fill(d["pctile"], d["fga"])
        pct_txt = f"{d['pct']:.0f}%" if d["fga"] > 0 else "-"
        cnt_txt = f"{int(round(d['fgm']))}/{int(round(d['fga']))}"
        return fill, pct_txt, cnt_txt

    c_atb, p_atb, n_atb = zinfo("ATB3")
    c_c3, p_c3, n_c3 = zinfo("Cor3")
    c_mr, p_mr, n_mr = zinfo("MR")
    c_pnt, p_pnt, n_pnt = zinfo("Paint")
    c_rim, p_rim, n_rim = zinfo("Rim")

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 290" width="100%" style="border-radius:6px;">
      <!-- 1. Fons Triple Frontal / 45° -->
      <rect x="4" y="4" width="352" height="282" fill="{c_atb}" />
      <!-- 2. Córners 3 (Esquerra i Dreta) -->
      <rect x="4" y="215" width="22" height="71" fill="{c_c3}" />
      <rect x="334" y="215" width="22" height="71" fill="{c_c3}" />
      <!-- 3. Mitja Distància (dins l'arc de 3P) -->
      <path d="M 26,286 L 26,215 A 157.5,157.5 0 0,1 334,215 L 334,286 Z" fill="{c_mr}" />
      <!-- 4. Pintura -->
      <rect x="123" y="150" width="114" height="136" fill="{c_pnt}" />
      <!-- 5. Cèrcol (Rim) -->
      <path d="M 140,286 L 140,248 A 40,40 0 0,1 220,248 L 220,286 Z" fill="{c_rim}" />

      <!-- Línies oficials de la pista -->
      <rect x="4" y="4" width="352" height="282" fill="none" stroke="#1e293b" stroke-width="2" />
      <path d="M 26,286 L 26,215 A 157.5,157.5 0 0,1 334,215 L 334,286" fill="none" stroke="#1e293b" stroke-width="1.8" />
      <rect x="123" y="150" width="114" height="136" fill="none" stroke="#1e293b" stroke-width="1.6" />
      <path d="M 138,150 A 42,42 0 0,1 222,150" fill="none" stroke="#1e293b" stroke-width="1.5" />
      <path d="M 138,150 A 42,42 0 0,0 222,150" fill="none" stroke="#1e293b" stroke-width="1.3" stroke-dasharray="4,4" />
      <path d="M 140,248 A 40,40 0 0,1 220,248" fill="none" stroke="#1e293b" stroke-width="1.4" />
      <!-- Tauler i Cèrcol -->
      <line x1="158" y1="265" x2="202" y2="265" stroke="#1e293b" stroke-width="2.5" />
      <circle cx="180" cy="254" r="6" fill="none" stroke="#d96b27" stroke-width="2.2" />

      <!-- Etiquetes netes -->
      <!-- Triple Frontal -->
      <rect x="108" y="28" width="144" height="32" rx="4" fill="rgba(255,255,255,0.88)" stroke="#1e293b" stroke-width="0.7" />
      <text x="180" y="42" text-anchor="middle" font-family="sans-serif" font-size="9" font-weight="700" fill="#111827">TRIPLE FRONTAL/45° {p_atb}</text>
      <text x="180" y="54" text-anchor="middle" font-family="sans-serif" font-size="9" font-weight="600" fill="#374151">{n_atb}</text>

      <!-- Mitja Distància -->
      <rect x="124" y="106" width="112" height="30" rx="4" fill="rgba(255,255,255,0.88)" stroke="#1e293b" stroke-width="0.7" />
      <text x="180" y="119" text-anchor="middle" font-family="sans-serif" font-size="8.5" font-weight="700" fill="#111827">MITJA DISTÀNCIA {p_mr}</text>
      <text x="180" y="130" text-anchor="middle" font-family="sans-serif" font-size="8.5" font-weight="600" fill="#374151">{n_mr}</text>

      <!-- Pintura -->
      <rect x="136" y="170" width="88" height="28" rx="4" fill="rgba(255,255,255,0.88)" stroke="#1e293b" stroke-width="0.7" />
      <text x="180" y="182" text-anchor="middle" font-family="sans-serif" font-size="8.5" font-weight="700" fill="#111827">PINTURA {p_pnt}</text>
      <text x="180" y="193" text-anchor="middle" font-family="sans-serif" font-size="8.5" font-weight="600" fill="#374151">{n_pnt}</text>

      <!-- Aro -->
      <rect x="144" y="218" width="72" height="26" rx="4" fill="rgba(255,255,255,0.9)" stroke="#1e293b" stroke-width="0.7" />
      <text x="180" y="229" text-anchor="middle" font-family="sans-serif" font-size="8.5" font-weight="700" fill="#111827">ARO {p_rim}</text>
      <text x="180" y="239" text-anchor="middle" font-family="sans-serif" font-size="8.5" font-weight="600" fill="#374151">{n_rim}</text>

      <!-- Cantonades C3 -->
      <rect x="7" y="226" width="16" height="48" rx="3" fill="rgba(255,255,255,0.85)" />
      <text x="15" y="250" text-anchor="middle" font-family="sans-serif" font-size="8" font-weight="700" fill="#111827" transform="rotate(-90 15,250)">C3 {p_c3}</text>
      <rect x="337" y="226" width="16" height="48" rx="3" fill="rgba(255,255,255,0.85)" />
      <text x="345" y="250" text-anchor="middle" font-family="sans-serif" font-size="8" font-weight="700" fill="#111827" transform="rotate(90 345,250)">{n_c3}</text>
    </svg>'''

    b64 = base64.b64encode(svg.encode("utf-8")).decode("utf-8")
    return f"data:image/svg+xml;base64,{b64}"


def _build_zone_bars_html(zone_stats):
    """Dibuixa les 5 barres horitzontals de % de tirs per zona amb eFG%, intents i Percentil."""
    labels = [
        ("Rim", "Aro"),
        ("Paint", "Pintura"),
        ("MR", "Mitja Distància"),
        ("Cor3", "Triple Cantonada"),
        ("ATB3", "Triple Frontal/45°"),
    ]
    max_share = max([zone_stats[z]["share"] for z, _ in labels] + [1.0])
    rows_html = ""
    for z_key, z_lbl in labels:
        d = zone_stats[z_key]
        _, bar_col = _zone_fill(d["pctile"], d["fga"])
        w_pct = int(max(3, min(100, (d["share"] / max(max_share, 45.0)) * 100.0))) if d["fga"] > 0 else 0
        pct_str = f"{d['pct']:.0f}%" if d["fga"] > 0 else "-"
        cnt_str = f"{int(round(d['fgm']))}/{int(round(d['fga']))}"
        delta_html = ""
        if "lg_pct" in d and d["fga"] > 0:
            delta = d["pct"] - d["lg_pct"]
            d_col = "#2d7a4f" if delta >= 0 else "#c4453d"
            delta_html = f'<div style="width:46px; text-align:right; font-size:0.72rem; font-weight:700; color:{d_col}; font-variant-numeric:tabular-nums;">{delta:+.1f}</div>'
        rows_html += f'''
        <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:7px; font-size:0.8rem;">
            <div style="width:118px; color:#1f2937; font-weight:600; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">{z_lbl}</div>
            <div style="flex-grow:1; margin:0 8px; display:flex; align-items:center; gap:6px;">
                <div style="flex-grow:1; background-color:#eceae2; height:11px; border-radius:3px; overflow:hidden;">
                    <div style="background-color:{bar_col}; width:{w_pct}%; height:100%; border-radius:3px;"></div>
                </div>
                <div style="width:30px; text-align:right; color:#4b5563; font-size:0.74rem;">{d['share']:.0f}%</div>
            </div>
            <div style="width:78px; text-align:right; color:#111827; font-weight:700; font-variant-numeric:tabular-nums;">{pct_str} <span style="font-weight:400; color:#4b5563;">{cnt_str}</span></div>
            {delta_html}
            <div style="margin-left:6px;">{_badge_html(d['pctile'])}</div>
        </div>'''
    return rows_html


def _build_percentile_radar(categories, values):
    """Crea el gràfic radar estil Baskeroseno (línia P50 blava + àrea taronja)."""
    cats_closed = categories + [categories[0]]
    vals_closed = values + [values[0]]
    p50_closed = [50] * len(cats_closed)

    fig = go.Figure()
    fig.add_trace(go.Scatterpolar(
        r=p50_closed,
        theta=cats_closed,
        mode="lines",
        name="Mediana Lliga (P50)",
        line=dict(color="#2b6cb0", width=2),
        hoverinfo="skip",
    ))
    fig.add_trace(go.Scatterpolar(
        r=vals_closed,
        theta=cats_closed,
        mode="lines+markers",
        fill="toself",
        name="Percentil",
        line=dict(color="#d96b27", width=2.5),
        fillcolor="rgba(217, 107, 39, 0.28)",
        marker=dict(size=6, color="#d96b27"),
        hovertemplate="<b>%{theta}</b>: P%{r:.0f}<extra></extra>",
    ))
    fig.update_layout(
        polar=dict(
            bgcolor="rgba(0,0,0,0)",
            radialaxis=dict(
                visible=True, range=[0, 100],
                tickvals=[25, 50, 75, 100], ticktext=["25", "50", "75", "100"],
                tickfont=dict(size=9, color="#6b7280"),
                gridcolor="#e2dfd5", linecolor="rgba(0,0,0,0)",
            ),
            angularaxis=dict(
                tickfont=dict(size=10, color="#1f2937"),
                gridcolor="#e2dfd5", linecolor="#d1cec4",
            ),
        ),
        showlegend=False,
        height=295,
        margin=dict(l=45, r=45, t=22, b=22),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def _render_shooting_splits_card(splits):
    """Renderitza la targeta TIR (2P · 3P · TL) amb eficiència i volum."""
    rows_html = ""
    for i, item in enumerate(splits):
        border = "border-bottom:1px solid #eceae2; padding-bottom:10px; margin-bottom:10px;" if i < len(splits) - 1 else ""
        rows_html += f'''
        <div style="display:flex; align-items:center; justify-content:space-between; {border}">
            <div style="display:flex; align-items:baseline; gap:14px;">
                <div style="width:26px; font-size:0.85rem; font-weight:700; color:#4b5563;">{item['label']}</div>
                <div style="width:52px; font-size:1.35rem; font-weight:800; color:#111827;">{item['pct_str']}</div>
                <div style="font-size:0.82rem; font-weight:600; color:#374151;">{item['pg']:.1f} int/partit <span style="color:#6b7280; font-weight:400;">({item['tot_str']})</span></div>
            </div>
            <div style="display:flex; flex-direction:column; gap:4px; align-items:flex-end;">
                <div style="display:flex; align-items:center; gap:6px; font-size:0.72rem; color:#6b7280;">eficiència {_badge_html(item['eff_p'])}</div>
                <div style="display:flex; align-items:center; gap:6px; font-size:0.72rem; color:#6b7280;">volum {_badge_html(item['vol_p'])}</div>
            </div>
        </div>'''

    _html(f'''
    <div style="background-color:#ffffff; border:1px solid #e5e2d9; border-radius:10px; padding:16px; margin-top:12px;">
        <div style="font-size:0.82rem; font-weight:800; color:#1f2937; text-transform:uppercase; letter-spacing:0.6px; margin-bottom:12px;">TIR (2P · 3P · TL)</div>
        {rows_html}
    </div>''')


def _render_4f_impact_card(
    total_np, total_p, atac_np, atac_p, def_np, def_p, factor_bars, footer_left, footer_right,
    title="IMPACTE 4-FACTORS NET POINTS",
    lbl1="Total NP", lbl2="Atac NP", lbl3="Def NP",
):
    """Renderitza la targeta IMPACTE 4-FACTORS NET POINTS."""
    max_bar = max([abs(b["val"]) for b in factor_bars] + [1.0])
    bars_html = ""
    for b in factor_bars:
        val = b["val"]
        col = "#2d7a4f" if val >= 0 else "#c4453d"
        w_pct = int(max(4, min(100, (abs(val) / max_bar) * 100.0))) if abs(val) > 0.01 else 0
        bars_html += f'''
        <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:8px; font-size:0.8rem;">
            <div style="width:95px; color:#1f2937; font-weight:600;">{b['label']}</div>
            <div style="flex-grow:1; margin:0 10px; background-color:#eceae2; height:12px; border-radius:3px; overflow:hidden;">
                <div style="background-color:{col}; width:{w_pct}%; height:100%; border-radius:3px;"></div>
            </div>
            <div style="width:52px; text-align:right; font-weight:700; color:{col}; font-variant-numeric:tabular-nums;">{val:+.2f}</div>
            <div style="margin-left:8px;">{_badge_html(b['pctile'])}</div>
        </div>'''

    _html(f'''
    <div style="background-color:#ffffff; border:1px solid #e5e2d9; border-radius:10px; padding:16px; margin-top:12px;">
        <div style="font-size:0.82rem; font-weight:800; color:#1f2937; text-transform:uppercase; letter-spacing:0.6px; margin-bottom:10px;">{title}</div>
        <div style="display:grid; grid-template-columns:1fr 1fr 1fr; gap:8px; background-color:#f9f8f4; border:1px solid #eceae2; border-radius:6px; padding:8px 12px; margin-bottom:12px;">
            <div>
                <div style="font-size:0.7rem; color:#6b7280; font-weight:600;">{lbl1}</div>
                <div style="display:flex; align-items:center; gap:6px; margin-top:2px;">
                    <span style="font-size:1.1rem; font-weight:800; color:#111827;">{total_np:+.2f}</span>{_badge_html(total_p)}
                </div>
            </div>
            <div>
                <div style="font-size:0.7rem; color:#6b7280; font-weight:600;">{lbl2}</div>
                <div style="display:flex; align-items:center; gap:6px; margin-top:2px;">
                    <span style="font-size:1.1rem; font-weight:800; color:#111827;">{atac_np:+.2f}</span>{_badge_html(atac_p)}
                </div>
            </div>
            <div>
                <div style="font-size:0.7rem; color:#6b7280; font-weight:600;">{lbl3}</div>
                <div style="display:flex; align-items:center; gap:6px; margin-top:2px;">
                    <span style="font-size:1.1rem; font-weight:800; color:#111827;">{def_np:+.2f}</span>{_badge_html(def_p)}
                </div>
            </div>
        </div>
        {bars_html}
        <div style="display:flex; justify-content:space-between; border-top:1px solid #eceae2; padding-top:8px; margin-top:6px; font-size:0.74rem; color:#4b5563; font-weight:600;">
            <span>{footer_left}</span>
            <span>{footer_right}</span>
        </div>
    </div>''')


def _render_metrics_grid_card(metrics_items):
    """Renderitza la graella 3xN de MÈTRIQUES AVANÇADES I SITUACIONALS."""
    cells_html = ""
    for m in metrics_items:
        cells_html += f'''
        <div style="background-color:#f9f8f4; border:1px solid #eceae2; border-radius:6px; padding:8px 10px; display:flex; justify-content:space-between; align-items:center;">
            <div>
                <div style="font-size:0.68rem; color:#6b7280; font-weight:600;">{m['label']}</div>
                <div style="font-size:1.0rem; font-weight:800; color:#111827; margin-top:2px;">{m['val_str']}</div>
            </div>
            {_badge_html(m['pctile'])}
        </div>'''

    _html(f'''
    <div style="background-color:#ffffff; border:1px solid #e5e2d9; border-radius:10px; padding:16px; margin-top:12px;">
        <div style="font-size:0.82rem; font-weight:800; color:#1f2937; text-transform:uppercase; letter-spacing:0.6px; margin-bottom:10px;">MÈTRIQUES AVANÇADES I SITUACIONALS</div>
        <div style="display:grid; grid-template-columns:1fr 1fr 1fr; gap:8px;">
            {cells_html}
        </div>
    </div>''')


# =====================================================================
# 1. FITXA VISUAL D'EQUIP (ESTIL BARÇA ATLÈTIC)
# =====================================================================
def render_team_scouting_card(
    selected_team, offense_df, defense_df, df_4f_filt, master_players,
    selected_season, get_logo_b64_fn, teams_match_fn, compute_4f_dict_fn, lg_eff, lg_or,
    use_cal=False,
):
    if offense_df.empty or selected_team not in offense_df["Team"].values:
        st.info("No hi ha dades suficients per generar la fitxa d'aquest equip.")
        return

    # 1. Dades de l'equip seleccionat i taula de tota la lliga per a percentils
    off_all = offense_df.copy()
    def_all = defense_df.copy()
    merged_lg = off_all.merge(def_all, on="Team", suffixes=("_Off", "_Def"), how="left")

    # Calculem splits de tir (2P, 3P, FT) i 4F Points per a tots els equips de la lliga des de df_4f_filt
    team_rows = []
    if not df_4f_filt.empty:
        # Calculem 4F points per cada partit
        game_pts_records = []
        for _, grp in df_4f_filt.groupby("Game_File"):
            if len(grp) != 2:
                continue
            rA, rB = grp.iloc[0], grp.iloc[1]
            drb_key = "DRBcal" if use_cal and "DRBcal" in grp.columns else "DRB"
            pA = compute_4f_dict_fn(rA, rB[drb_key], lg_eff, lg_or, use_cal=use_cal)
            pB = compute_4f_dict_fn(rB, rA[drb_key], lg_eff, lg_or, use_cal=use_cal)
            for me, my_p, opp_p in [(rA, pA, pB), (rB, pB, pA)]:
                game_pts_records.append({
                    "Team": me["Team"],
                    "Win": 1 if me["PTS"] > me["Opp_PTS"] else 0,
                    "Loss": 1 if me["PTS"] < me["Opp_PTS"] else 0,
                    "PTS": me["PTS"], "Opp_PTS": me["Opp_PTS"],
                    "2PM": me["2PM"], "2PA": me["2PA"],
                    "3PM": me["3PM"], "3PA": me["3PA"],
                    "FTM": me["FTM"], "FTA": me["FTA"],
                    "Atac_NP": my_p["Total"],
                    "Def_NP": -opp_p["Total"],
                    "Total_NP": my_p["Total"] - opp_p["Total"],
                    "Tir_2P_Net": my_p["Tirs 2P"] - opp_p["Tirs 2P"],
                    "Tir_3P_Net": my_p["Tirs 3P"] - opp_p["Tirs 3P"],
                    "Tir_Net": (my_p["Tirs 2P"] + my_p["Tirs 3P"]) - (opp_p["Tirs 2P"] + opp_p["Tirs 3P"]),
                    "TOV_Net": my_p["Pèrdues"] - opp_p["Pèrdues"],
                    "ORB_Net": my_p["Rebot Of"] - opp_p["Rebot Of"],
                    "FT_Net": my_p["Tirs Ll"] - opp_p["Tirs Ll"],
                })
        df_gp_4f = pd.DataFrame(game_pts_records)
        if not df_gp_4f.empty:
            agg_4f = df_gp_4f.groupby("Team").agg(
                PJ=("PTS", "count"), W=("Win", "sum"), L=("Loss", "sum"),
                PTS_tot=("PTS", "sum"), Opp_PTS_tot=("Opp_PTS", "sum"),
                _2PM=("2PM", "sum"), _2PA=("2PA", "sum"),
                _3PM=("3PM", "sum"), _3PA=("3PA", "sum"),
                _FTM=("FTM", "sum"), _FTA=("FTA", "sum"),
                Atac_NP=("Atac_NP", "mean"), Def_NP=("Def_NP", "mean"), Total_NP=("Total_NP", "mean"),
                Tir_2P_Net=("Tir_2P_Net", "mean"), Tir_3P_Net=("Tir_3P_Net", "mean"),
                Tir_Net=("Tir_Net", "mean"), TOV_Net=("TOV_Net", "mean"),
                ORB_Net=("ORB_Net", "mean"), FT_Net=("FT_Net", "mean"),
            ).reset_index()
            agg_4f["PF_pg"] = agg_4f["PTS_tot"] / agg_4f["PJ"]
            agg_4f["PC_pg"] = agg_4f["Opp_PTS_tot"] / agg_4f["PJ"]
            agg_4f["2PA_pg"] = agg_4f["_2PA"] / agg_4f["PJ"]
            agg_4f["3PA_pg"] = agg_4f["_3PA"] / agg_4f["PJ"]
            agg_4f["FTA_pg"] = agg_4f["_FTA"] / agg_4f["PJ"]
            agg_4f["2P%"] = np.where(agg_4f["_2PA"] > 0, agg_4f["_2PM"] / agg_4f["_2PA"] * 100.0, 0.0)
            agg_4f["3P%"] = np.where(agg_4f["_3PA"] > 0, agg_4f["_3PM"] / agg_4f["_3PA"] * 100.0, 0.0)
            agg_4f["FT%"] = np.where(agg_4f["_FTA"] > 0, agg_4f["_FTM"] / agg_4f["_FTA"] * 100.0, 0.0)
            merged_lg = merged_lg.merge(agg_4f, on="Team", how="left")

    # Dades derivades de la lliga sencera
    merged_lg["Net_Rtg"] = merged_lg["OERcal_Off"] - merged_lg["DERcal_Off"]
    merged_lg["DRB%"] = 100.0 - merged_lg["ORB%cal_Def"]
    tot_fga_lg = sum(merged_lg[f"{z} FGA_Off"] for z in ["Rim", "Paint", "MR", "Cor3", "ATB3"])
    merged_lg["3PAr"] = np.where(tot_fga_lg > 0, (merged_lg["Cor3 FGA_Off"] + merged_lg["ATB3 FGA_Off"]) / tot_fga_lg * 100.0, 0.0)
    if "PF_pg" in merged_lg.columns and "FTA_pg" in merged_lg.columns:
        tsa_pg = (tot_fga_lg / 1.0) + 0.44 * merged_lg["FTA_pg"]
        merged_lg["TS%"] = np.where(tsa_pg > 0, merged_lg["PF_pg"] / (2.0 * tsa_pg) * 100.0, 0.0)
    else:
        merged_lg["TS%"] = merged_lg["eFG%_Off"]

    row_t = merged_lg[merged_lg["Team"] == selected_team].iloc[0]

    # --- CAPÇALERA D'IDENTITAT ---
    pj = int(_to_f(row_t.get("PJ", 0)))
    wins = int(_to_f(row_t.get("W", 0)))
    losses = int(_to_f(row_t.get("L", 0)))
    pf_pg = _to_f(row_t.get("PF_pg", 0.0))
    pc_pg = _to_f(row_t.get("PC_pg", 0.0))
    logo_b64 = get_logo_b64_fn(selected_team, selected_season)
    logo_img = f'<img src="{logo_b64}" style="max-height:68px; max-width:80px; object-fit:contain;">' if logo_b64 else ""
    mode_badge = (
        '<span style="background-color:#2b6cb0; color:#fff; font-size:0.68rem; font-weight:800; padding:3px 7px; border-radius:4px;">MODE CALIBRAT</span>'
        if use_cal else
        '<span style="background-color:#6b7280; color:#fff; font-size:0.68rem; font-weight:800; padding:3px 7px; border-radius:4px;">MODE CRU</span>'
    )
    # Etiquetes automàtiques de perfil
    tags = []
    if _calc_pctile(merged_lg["DERcal_Off"], row_t["DERcal_Off"], invert=True) >= 70:
        tags.append("Defensa Elit")
    if _calc_pctile(merged_lg["OERcal_Off"], row_t["OERcal_Off"]) >= 70:
        tags.append("Atac Elit")
    if _calc_pctile(merged_lg["Rim %_Off"], row_t["Rim %_Off"]) >= 70 or _calc_pctile(merged_lg["Rim FGA_Off"], row_t["Rim FGA_Off"]) >= 75:
        tags.append("Domini Pintura/Aro")
    if _calc_pctile(merged_lg["3PAr"], row_t["3PAr"]) >= 70:
        tags.append("Perill Exterior (3P)")
    if _calc_pctile(merged_lg["ORB%cal_Off"], row_t["ORB%cal_Off"]) >= 70 or _calc_pctile(merged_lg["DRB%"], row_t["DRB%"]) >= 70:
        tags.append("Domini del Rebot")
    if _calc_pctile(merged_lg["POSScal_Off"], row_t["POSScal_Off"]) >= 70:
        tags.append("Ritme Alt")
    tags_html = "".join(
        f'<span style="background-color:#2a6f5b; color:#ffffff; font-size:0.72rem; font-weight:700; padding:3px 9px; border-radius:4px; margin-right:6px;">{t}</span>'
        for t in tags[:4]
    )

    _html(f'''
    <div style="background-color:#f6f4ee; border:1px solid #e2dfd5; border-radius:12px; padding:18px 22px; margin-bottom:14px;">
        <div style="display:flex; justify-content:space-between; align-items:center;">
            <div>
                <div style="display:flex; align-items:center; gap:8px; margin-bottom:6px;">
                    <span style="background-color:#d96b27; color:#ffffff; font-size:0.72rem; font-weight:800; padding:3px 8px; border-radius:4px; letter-spacing:0.4px;">{selected_season.replace('_', ' ').upper()}</span>
                    <span style="color:#6b7280; font-size:0.76rem; font-weight:700; letter-spacing:0.6px;">FITXA D'EQUIP</span>
                    {mode_badge}
                </div>
                <div style="display:inline-block; background-color:#242933; color:#ffffff; font-size:1.55rem; font-weight:800; padding:5px 14px; border-radius:5px; letter-spacing:0.3px;">{selected_team}</div>
                <div style="color:#374151; font-size:0.9rem; font-weight:600; margin-top:8px;">Balanç: {wins}-{losses} ({pj} partits) &middot; PF: {pf_pg:.1f} &middot; PC: {pc_pg:.1f}</div>
                <div style="margin-top:8px;">{tags_html}</div>
            </div>
            <div>{logo_img}</div>
        </div>
    </div>''')

    # --- COS PRINCIPAL EN 2 COLUMNES ---
    col_l, col_r = st.columns([1.0, 1.05])

    with col_l:
        # 1. Pista i Zones de Tir
        z_keys = ["Rim", "Paint", "MR", "Cor3", "ATB3"]
        tot_fga_team = sum(_to_f(row_t.get(f"{z} FGA_Off", 0.0)) for z in z_keys)
        zone_stats = {}
        for z in z_keys:
            fga_pg = _to_f(row_t.get(f"{z} FGA_Off", 0.0))
            fgm_pg = _to_f(row_t.get(f"{z} FGM_Off", 0.0))
            pct = _to_f(row_t.get(f"{z} %_Off", 0.0))
            share = (fga_pg / tot_fga_team * 100.0) if tot_fga_team > 0 else 0.0
            pctile = _calc_pctile(merged_lg[f"{z} %_Off"], pct)
            zone_stats[z] = {
                "pct": pct,
                "fgm": fgm_pg * max(pj, 1),
                "fga": fga_pg * max(pj, 1),
                "share": share,
                "pctile": pctile,
            }

        court_b64 = _build_fiba_court_svg_b64(zone_stats)
        bars_html = _build_zone_bars_html(zone_stats)
        _html(f'''
        <div style="background-color:#ffffff; border:1px solid #e5e2d9; border-radius:10px; padding:16px;">
            <div style="font-size:0.85rem; font-weight:800; color:#1f2937; text-transform:uppercase; letter-spacing:0.5px;">ON LLANÇA L'EQUIP &middot; ZONES DE TIR</div>
            <div style="font-size:0.73rem; color:#6b7280; margin-bottom:10px;">Color = % encert vs mitjana de lliga (Vermell = per sota &middot; Groc = mitjana &middot; Verd = elit)</div>
            <div style="text-align:center; margin-bottom:12px;">
                <img src="{court_b64}" style="width:100%; max-width:440px;">
            </div>
            <div style="display:flex; justify-content:space-between; font-size:0.72rem; color:#6b7280; font-weight:700; border-bottom:1px solid #eceae2; padding-bottom:4px; margin-bottom:8px;">
                <span style="width:125px;">Zona</span>
                <span style="flex-grow:1; margin:0 10px;">% dels seus tirs (color = encert)</span>
                <span>% &middot; Tirs &middot; Percentil</span>
            </div>
            {bars_html}
        </div>''')

        # 2. Targeta TIR (2P · 3P · TL)
        splits = [
            {
                "label": "2P",
                "pct_str": f"{_to_f(row_t.get('2P%', 0)):.0f}%",
                "pg": _to_f(row_t.get("2PA_pg", 0)),
                "tot_str": f"{int(round(_to_f(row_t.get('_2PM', 0))))}/{int(round(_to_f(row_t.get('_2PA', 0))))}",
                "eff_p": _calc_pctile(merged_lg.get("2P%", pd.Series()), row_t.get("2P%")),
                "vol_p": _calc_pctile(merged_lg.get("2PA_pg", pd.Series()), row_t.get("2PA_pg")),
            },
            {
                "label": "3P",
                "pct_str": f"{_to_f(row_t.get('3P%', 0)):.0f}%",
                "pg": _to_f(row_t.get("3PA_pg", 0)),
                "tot_str": f"{int(round(_to_f(row_t.get('_3PM', 0))))}/{int(round(_to_f(row_t.get('_3PA', 0))))}",
                "eff_p": _calc_pctile(merged_lg.get("3P%", pd.Series()), row_t.get("3P%")),
                "vol_p": _calc_pctile(merged_lg.get("3PA_pg", pd.Series()), row_t.get("3PA_pg")),
            },
            {
                "label": "FT",
                "pct_str": f"{_to_f(row_t.get('FT%', 0)):.0f}%",
                "pg": _to_f(row_t.get("FTA_pg", 0)),
                "tot_str": f"{int(round(_to_f(row_t.get('_FTM', 0))))}/{int(round(_to_f(row_t.get('_FTA', 0))))}",
                "eff_p": _calc_pctile(merged_lg.get("FT%", pd.Series()), row_t.get("FT%")),
                "vol_p": _calc_pctile(merged_lg.get("FTA_pg", pd.Series()), row_t.get("FTA_pg")),
            },
        ]
        _render_shooting_splits_card(splits)

    with col_r:
        # 1. Radar en Percentils vs Lliga
        radar_cats = [
            "Atac: eFG%", "Atac: Seguretat", "Atac: ORB%", "Atac: FTR",
            "Def: Tirs Rivals", "Def: Pèrd. Forçades", "Def: DRB%", "Net Points"
        ]
        radar_vals = [
            _calc_pctile(merged_lg["eFG%_Off"], row_t["eFG%_Off"]),
            _calc_pctile(merged_lg["TOV%cal_Off"], row_t["TOV%cal_Off"], invert=True),
            _calc_pctile(merged_lg["ORB%cal_Off"], row_t["ORB%cal_Off"]),
            _calc_pctile(merged_lg["FTR_Off"], row_t["FTR_Off"]),
            _calc_pctile(merged_lg["eFG%_Def"], row_t["eFG%_Def"], invert=True),
            _calc_pctile(merged_lg["TOV%cal_Def"], row_t["TOV%cal_Def"]),
            _calc_pctile(merged_lg["DRB%"], row_t["DRB%"]),
            _calc_pctile(merged_lg.get("Total_NP", merged_lg["Net_Rtg"]), row_t.get("Total_NP", row_t["Net_Rtg"])),
        ]
        _html('''
        <div style="background-color:#ffffff; border:1px solid #e5e2d9; border-radius:10px; padding:16px 16px 4px 16px;">
            <div style="font-size:0.85rem; font-weight:800; color:#1f2937; text-transform:uppercase; letter-spacing:0.5px;">PERFIL EN PERCENTILS VS LLIGA</div>
            <div style="font-size:0.73rem; color:#6b7280;">Línia blava = mediana lliga (P50) &middot; Àrea taronja = equip (cap enfora = millor)</div>
        </div>''')
        st.plotly_chart(_build_percentile_radar(radar_cats, radar_vals), use_container_width=True, config={"displayModeBar": False})

        # 2. Impacte 4-Factors Net Points
        tot_np = _to_f(row_t.get("Total_NP", 0.0))
        atac_np = _to_f(row_t.get("Atac_NP", 0.0))
        def_np = _to_f(row_t.get("Def_NP", 0.0))
        f_bars = [
            {"label": "Tir", "val": _to_f(row_t.get("Tir_Net", 0.0)), "pctile": _calc_pctile(merged_lg.get("Tir_Net", pd.Series()), row_t.get("Tir_Net"))},
            {"label": "Pèrdues", "val": _to_f(row_t.get("TOV_Net", 0.0)), "pctile": _calc_pctile(merged_lg.get("TOV_Net", pd.Series()), row_t.get("TOV_Net"))},
            {"label": "Rebot", "val": _to_f(row_t.get("ORB_Net", 0.0)), "pctile": _calc_pctile(merged_lg.get("ORB_Net", pd.Series()), row_t.get("ORB_Net"))},
            {"label": "Tirs Lliures", "val": _to_f(row_t.get("FT_Net", 0.0)), "pctile": _calc_pctile(merged_lg.get("FT_Net", pd.Series()), row_t.get("FT_Net"))},
        ]
        _render_4f_impact_card(
            tot_np, _calc_pctile(merged_lg.get("Total_NP", pd.Series()), tot_np),
            atac_np, _calc_pctile(merged_lg.get("Atac_NP", pd.Series()), atac_np),
            def_np, _calc_pctile(merged_lg.get("Def_NP", pd.Series()), def_np),
            f_bars,
            f"Tir 2P Net: {_to_f(row_t.get('Tir_2P_Net', 0.0)):+.2f}",
            f"Tir 3P Net: {_to_f(row_t.get('Tir_3P_Net', 0.0)):+.2f}",
        )

        # 3. Mètriques Avançades i Situacionals
        adv_items = [
            {"label": "Off Rtg (/100)", "val_str": f"{_to_f(row_t['OERcal_Off']):.1f}", "pctile": _calc_pctile(merged_lg["OERcal_Off"], row_t["OERcal_Off"])},
            {"label": "Def Rtg (/100)", "val_str": f"{_to_f(row_t['DERcal_Off']):.1f}", "pctile": _calc_pctile(merged_lg["DERcal_Off"], row_t["DERcal_Off"], invert=True)},
            {"label": "Net Rtg (/100)", "val_str": f"{_to_f(row_t['Net_Rtg']):+.1f}", "pctile": _calc_pctile(merged_lg["Net_Rtg"], row_t["Net_Rtg"])},
            {"label": "Ritme (Poss/p)", "val_str": f"{_to_f(row_t['POSScal_Off']):.1f}", "pctile": _calc_pctile(merged_lg["POSScal_Off"], row_t["POSScal_Off"])},
            {"label": "eFG%", "val_str": f"{_to_f(row_t['eFG%_Off']):.1f}%", "pctile": _calc_pctile(merged_lg["eFG%_Off"], row_t["eFG%_Off"])},
            {"label": "TO%", "val_str": f"{_to_f(row_t['TOV%cal_Off']):.1f}%", "pctile": _calc_pctile(merged_lg["TOV%cal_Off"], row_t["TOV%cal_Off"], invert=True)},
            {"label": "ORB%", "val_str": f"{_to_f(row_t['ORB%cal_Off']):.1f}%", "pctile": _calc_pctile(merged_lg["ORB%cal_Off"], row_t["ORB%cal_Off"])},
            {"label": "DRB%", "val_str": f"{_to_f(row_t['DRB%']):.1f}%", "pctile": _calc_pctile(merged_lg["DRB%"], row_t["DRB%"])},
            {"label": "FTR", "val_str": f"{_to_f(row_t['FTR_Off']):.3f}", "pctile": _calc_pctile(merged_lg["FTR_Off"], row_t["FTR_Off"])},
            {"label": "Riv eFG%", "val_str": f"{_to_f(row_t['eFG%_Def']):.1f}%", "pctile": _calc_pctile(merged_lg["eFG%_Def"], row_t["eFG%_Def"], invert=True)},
            {"label": "Riv TO%", "val_str": f"{_to_f(row_t['TOV%cal_Def']):.1f}%", "pctile": _calc_pctile(merged_lg["TOV%cal_Def"], row_t["TOV%cal_Def"])},
            {"label": "Riv ORB%", "val_str": f"{_to_f(row_t['ORB%cal_Def']):.1f}%", "pctile": _calc_pctile(merged_lg["ORB%cal_Def"], row_t["ORB%cal_Def"], invert=True)},
            {"label": "TS%", "val_str": f"{_to_f(row_t['TS%']):.1f}%", "pctile": _calc_pctile(merged_lg["TS%"], row_t["TS%"])},
            {"label": "3PAr (% Triples)", "val_str": f"{_to_f(row_t['3PAr']):.1f}%", "pctile": _calc_pctile(merged_lg["3PAr"], row_t["3PAr"])},
            {"label": "Punts/Partit", "val_str": f"{pf_pg:.1f}", "pctile": _calc_pctile(merged_lg.get("PF_pg", pd.Series()), pf_pg)},
        ]
        _render_metrics_grid_card(adv_items)

    # --- JUGADORS CLAU DE L'EQUIP (AMPLE COMPLET) ---
    if master_players is not None and not master_players.empty:
        mp = master_players.copy()
        team_p = mp[mp["Team"].apply(lambda v: teams_match_fn(v, selected_team))].copy()
        if not team_p.empty:
            for c in ["PTS", "eFG%", "USG%cal", "GamesPlayed", "EFI", "PTS/PLAYcal"]:
                if c in team_p.columns:
                    team_p[c] = pd.to_numeric(team_p[c], errors="coerce").fillna(0.0)
            top5 = team_p.sort_values("PTS", ascending=False).head(5)

            t_rows_html = ""
            for _, pr in top5.iterrows():
                j_nom = re.sub(r"^#\d+\s*", "", str(pr.get("JUGADOR", ""))).strip()
                t_rows_html += f'''
                <tr style="border-bottom:1px solid #eceae2; font-size:0.8rem;">
                    <td style="padding:7px 8px; font-weight:700; color:#111827;">{j_nom}</td>
                    <td style="padding:7px 8px; text-align:right; color:#374151;">{int(_to_f(pr.get("GamesPlayed", 0)))}</td>
                    <td style="padding:7px 8px; text-align:right; color:#374151;">{pr.get("TIME", "00:00")}</td>
                    <td style="padding:7px 8px; text-align:right; font-weight:700; color:#111827;">{_to_f(pr.get("PTS", 0)):.1f}</td>
                    <td style="padding:7px 8px; text-align:right; color:#374151;">{_to_f(pr.get("eFG%", 0)):.1f}%</td>
                    <td style="padding:7px 8px; text-align:right; color:#374151;">{_to_f(pr.get("USG%cal", 0)):.1f}%</td>
                    <td style="padding:7px 8px; text-align:right; font-weight:700; color:#1f2937;">{_to_f(pr.get("EFI", 0)):.1f}</td>
                </tr>'''

            _html(f'''
            <div style="background-color:#ffffff; border:1px solid #e5e2d9; border-radius:10px; padding:16px; margin-top:14px;">
                <div style="font-size:0.82rem; font-weight:800; color:#1f2937; text-transform:uppercase; letter-spacing:0.6px; margin-bottom:10px;">JUGADORS CLAU DE L'EQUIP</div>
                <table style="width:100%; border-collapse:collapse;">
                    <thead>
                        <tr style="border-bottom:1px solid #d1cec4; font-size:0.74rem; color:#6b7280; text-align:left;">
                            <th style="padding:6px 8px;">Jugador</th>
                            <th style="padding:6px 8px; text-align:right;">PJ</th>
                            <th style="padding:6px 8px; text-align:right;">MIN</th>
                            <th style="padding:6px 8px; text-align:right;">PTS</th>
                            <th style="padding:6px 8px; text-align:right;">eFG%</th>
                            <th style="padding:6px 8px; text-align:right;">USG%</th>
                            <th style="padding:6px 8px; text-align:right;">EFI</th>
                        </tr>
                    </thead>
                    <tbody>{t_rows_html}</tbody>
                </table>
            </div>''')

    _html('<div style="text-align:center; font-size:0.72rem; color:#6b7280; margin-top:12px;">4Factors Net Points &middot; Percentils (P0–P99) calculats entre tots els equips de la lliga.</div>')


# =====================================================================
# 2. FITXA VISUAL DE JUGADOR (ESTIL O. ALVARADO / BASKEROSENO)
# =====================================================================
def render_player_scouting_card(
    selected_player_card, master_players, player_logs, selected_season,
    get_logo_b64_fn, lg_eff=0.884, lg_or=35.3,
    on_court_shares_df=None, use_cal=False, df_4f_league=None,
):
    if master_players is None or master_players.empty:
        st.info("No hi ha dades de jugadors disponibles.")
        return

    mp = master_players.copy()
    lg_or_dec = (lg_or / 100.0) if lg_or > 1.0 else lg_or

    def _compute_player_4f_df(df):
        d = df.copy()
        fga_2p = pd.to_numeric(d.get("FGA_2P", 0), errors="coerce").fillna(0.0)
        fgm_2p = fga_2p * pd.to_numeric(d.get("2P%", 0), errors="coerce").fillna(0.0) / 100.0
        fga_3p = pd.to_numeric(d.get("FGA_3P", 0), errors="coerce").fillna(0.0)
        fgm_3p = fga_3p * pd.to_numeric(d.get("3P%", 0), errors="coerce").fillna(0.0) / 100.0
        pts = pd.to_numeric(d.get("PTS", 0), errors="coerce").fillna(0.0)
        fga = fga_2p + fga_3p

        if "FTM" in d.columns:
            ftm = pd.to_numeric(d["FTM"], errors="coerce").fillna(0.0)
        else:
            ftm = (pts - (2.0 * fgm_2p + 3.0 * fgm_3p)).clip(lower=0.0)

        if "FTA" in d.columns:
            fta = pd.to_numeric(d["FTA"], errors="coerce").fillna(0.0)
        elif "FT%" in d.columns:
            ft_pct_s = pd.to_numeric(d["FT%"], errors="coerce")
            fta = np.where(ft_pct_s > 0, ftm / (ft_pct_s / 100.0), ftm * 1.35)
        else:
            fta = pd.to_numeric(d.get("FTR", 0), errors="coerce").fillna(0.0) * fga

        fgx_2p = (fga_2p - fgm_2p).clip(lower=0.0)
        fgx_3p = (fga_3p - fgm_3p).clip(lower=0.0)

        p_2p = (2.0 * fgm_2p) - (fgm_2p * lg_eff) - ((1.0 - lg_or_dec) * fgx_2p * lg_eff)
        p_3p = (3.0 * fgm_3p) - (fgm_3p * lg_eff) - ((1.0 - lg_or_dec) * fgx_3p * lg_eff)
        p_ft = ftm - (0.4 * fta * lg_eff) + (0.06 * (fta - ftm) * lg_eff)

        d["_FTM_pg"] = ftm
        d["_FTA_pg"] = fta
        d["_4F_2P"] = p_2p
        d["_4F_3P"] = p_3p
        d["_4F_Tir"] = p_2p + p_3p
        d["_4F_FT"] = p_ft
        d["_4F_Atac"] = p_2p + p_3p + p_ft
        return d

    mp = _compute_player_4f_df(mp)

    def _norm_p(name):
        import unicodedata
        s = re.sub(r"^#\d+\s*", "", str(name).strip())
        s = unicodedata.normalize("NFKD", s).encode("ASCII", "ignore").decode("utf-8")
        return re.sub(r"\s+", " ", s).strip().lower()

    mp["_Clean_Key"] = mp["JUGADOR"].apply(_norm_p)
    has_on_court = on_court_shares_df is not None and not on_court_shares_df.empty

    if has_on_court:
        to_scale, orb_scale, drb_scale = 1.0, 1.0, 1.0
        if use_cal and df_4f_league is not None and not df_4f_league.empty:
            if "TOcal" in df_4f_league.columns and df_4f_league["TO"].sum() > 0:
                to_scale = float(df_4f_league["TOcal"].sum() / df_4f_league["TO"].sum())
            if "ORBcal" in df_4f_league.columns and df_4f_league["ORB"].sum() > 0:
                orb_scale = float(df_4f_league["ORBcal"].sum() / df_4f_league["ORB"].sum())
            if "DRBcal" in df_4f_league.columns and df_4f_league["DRB"].sum() > 0:
                drb_scale = float(df_4f_league["DRBcal"].sum() / df_4f_league["DRB"].sum())

        oc = on_court_shares_df.copy()
        use_tocal_col = use_cal and (oc["TOcal_20_pg"].sum() > oc["TO_20_pg"].sum() * 1.01)
        oc_to = oc["TOcal_20_pg"] if use_tocal_col else (oc["TO_20_pg"] * to_scale)
        use_opp_tocal_col = use_cal and ("Opp_TOcal_20_pg" in oc.columns) and (oc["Opp_TOcal_20_pg"].sum() > oc["Opp_TO_20_pg"].sum() * 1.01)
        oc_opp_to = oc["Opp_TOcal_20_pg"] if use_opp_tocal_col else (oc["Opp_TO_20_pg"] * to_scale)
        oc_orb = oc["ORB_20_pg"] * orb_scale
        oc_drb = oc["DRB_20_pg"] * drb_scale
        oc_opp_orb = oc["Opp_ORB_20_pg"] * orb_scale
        oc_opp_drb = oc["Opp_DRB_20_pg"] * drb_scale

        oc["_4F_ORB_20"] = ((1.0 - lg_or_dec) * oc_orb - lg_or_dec * oc_opp_drb) * lg_eff
        oc["_4F_DRB_20"] = (lg_or_dec * oc_drb - (1.0 - lg_or_dec) * oc_opp_orb) * lg_eff
        oc["_4F_REB_20"] = oc["_4F_ORB_20"] + oc["_4F_DRB_20"]
        oc["_4F_TOV_20"] = lg_eff * (oc_opp_to - oc_to)

        oc_merge = oc.groupby("Clean_Name", as_index=False)[
            ["_4F_ORB_20", "_4F_DRB_20", "_4F_REB_20", "_4F_TOV_20"]
        ].mean()
        mp = mp.merge(oc_merge, left_on="_Clean_Key", right_on="Clean_Name", how="left")
        for c in ["_4F_ORB_20", "_4F_DRB_20", "_4F_REB_20", "_4F_TOV_20"]:
            mp[c] = mp[c].fillna(0.0)
        mp["_4F_Total_Est"] = mp["_4F_Tir"] + mp["_4F_FT"] + mp["_4F_REB_20"] + mp["_4F_TOV_20"]
    else:
        for c in ["_4F_ORB_20", "_4F_DRB_20", "_4F_REB_20", "_4F_TOV_20"]:
            mp[c] = 0.0
        mp["_4F_Total_Est"] = mp["_4F_Tir"] + mp["_4F_FT"]

    qual_df = mp[mp["GamesPlayed"] >= 3].copy()
    if len(qual_df) < 5:
        qual_df = mp.copy()

    p_row = mp[mp["JUGADOR"] == selected_player_card].iloc[0]
    p_team = str(p_row["Team"])
    p_gp = max(int(_to_f(p_row["GamesPlayed"], 1)), 1)
    p_min_dec = _to_f(p_row.get("MinPerGame", 0.0))
    p_clean_display = re.sub(r"^#\d+\s+", "", str(selected_player_card)).strip()
    m_num = re.search(r"#(\d+)", str(selected_player_card))
    p_num_txt = f"#{m_num.group(1)}" if m_num else ""
    num_badge = (
        f'<span style="background-color:#242933; color:#e5e2d9; font-size:1.15rem; font-weight:800; padding:5px 10px; border-radius:5px; margin-right:6px;">{p_num_txt}</span>'
        if p_num_txt else ""
    )

    logo_b64 = get_logo_b64_fn(p_team, selected_season)
    logo_img = f'<img src="{logo_b64}" style="max-height:64px; max-width:75px; object-fit:contain;">' if logo_b64 else ""

    p_tags = []
    if _calc_pctile(qual_df["PTS"], p_row["PTS"]) >= 75:
        p_tags.append("Anotador")
    if _calc_pctile(qual_df["FGA_3P"], p_row["FGA_3P"]) >= 75 and _calc_pctile(qual_df["3P%"], p_row["3P%"]) >= 60:
        p_tags.append("Tirador 3P")
    if _calc_pctile(qual_df["FTR"], p_row["FTR"]) >= 75:
        p_tags.append("Força Faltes")
    if _calc_pctile(qual_df["Rim FGA"], p_row["Rim FGA"]) >= 75:
        p_tags.append("Finalitzador Aro")
    p_tags_html = "".join(
        f'<span style="background-color:#2a6f5b; color:#ffffff; font-size:0.72rem; font-weight:700; padding:3px 9px; border-radius:4px; margin-right:6px;">{t}</span>'
        for t in p_tags[:4]
    )

    # --- CAPÇALERA ---
    _html(f'''
    <div style="background-color:#f6f4ee; border:1px solid #e2dfd5; border-radius:12px; padding:18px 22px; margin-bottom:14px;">
        <div style="display:flex; justify-content:space-between; align-items:center;">
            <div>
                <div style="display:flex; align-items:center; gap:8px; margin-bottom:6px;">
                    <span style="background-color:#d96b27; color:#ffffff; font-size:0.72rem; font-weight:800; padding:3px 8px; border-radius:4px; letter-spacing:0.4px;">{selected_season.replace('_', ' ').upper()}</span>
                    <span style="color:#6b7280; font-size:0.76rem; font-weight:700; letter-spacing:0.6px;">FITXA DE SCOUTING</span>
                </div>
                <div style="display:flex; align-items:center;">{num_badge}<div style="display:inline-block; background-color:#242933; color:#ffffff; font-size:1.55rem; font-weight:800; padding:5px 14px; border-radius:5px; letter-spacing:0.3px;">{p_clean_display}</div></div>
                <div style="color:#374151; font-size:0.9rem; font-weight:600; margin-top:8px;">{p_team} &middot; {p_gp} partits &middot; {p_min_dec:.1f} min/p</div>
                <div style="margin-top:8px;">{p_tags_html}</div>
            </div>
            <div>{logo_img}</div>
        </div>
    </div>''')

    col_l, col_r = st.columns([1.0, 1.05])

    with col_l:
        # 1. Pista i Zones de Tir
        z_keys = ["Rim", "Paint", "MR", "Cor3", "ATB3"]
        tot_fga_p = sum(_to_f(p_row.get(f"{z} FGA", 0.0)) for z in z_keys)
        zone_stats = {}
        for z in z_keys:
            fga_pg = _to_f(p_row.get(f"{z} FGA", 0.0))
            pct = _to_f(p_row.get(f"{z} %", 0.0))
            fga_tot = fga_pg * p_gp
            fgm_tot = fga_tot * (pct / 100.0)
            share = (fga_pg / tot_fga_p * 100.0) if tot_fga_p > 0 else 0.0
            pctile = _calc_pctile(qual_df[f"{z} %"], pct)
            _gp_s = pd.to_numeric(mp.get("GamesPlayed", 1), errors="coerce").fillna(1.0)
            _fga_s = pd.to_numeric(mp.get(f"{z} FGA", 0), errors="coerce").fillna(0.0)
            _pct_s = pd.to_numeric(mp.get(f"{z} %", 0), errors="coerce").fillna(0.0)
            _tot_a = (_fga_s * _gp_s).sum()
            lg_pct = ((_fga_s * _pct_s / 100.0 * _gp_s).sum() / _tot_a * 100.0) if _tot_a > 0 else 0.0
            zone_stats[z] = {"pct": pct, "fgm": fgm_tot, "fga": fga_tot, "share": share, "pctile": pctile, "lg_pct": lg_pct}

        court_b64 = _build_fiba_court_svg_b64(zone_stats)
        bars_html = _build_zone_bars_html(zone_stats)
        _html(f'''
        <div style="background-color:#ffffff; border:1px solid #e5e2d9; border-radius:10px; padding:16px;">
            <div style="font-size:0.85rem; font-weight:800; color:#1f2937; text-transform:uppercase; letter-spacing:0.5px;">ON LLANÇA &middot; ZONES DE TIR</div>
            <div style="font-size:0.73rem; color:#6b7280; margin-bottom:10px;">Color = % encert vs mitjana de lliga (Vermell = per sota &middot; Groc = mitjana &middot; Verd = elit)</div>
            <div style="text-align:center; margin-bottom:12px;">
                <img src="{court_b64}" style="width:100%; max-width:440px;">
            </div>
            <div style="display:flex; justify-content:space-between; font-size:0.72rem; color:#6b7280; font-weight:700; border-bottom:1px solid #eceae2; padding-bottom:4px; margin-bottom:8px;">
                <span style="width:118px;">Zona</span>
                <span style="flex-grow:1; margin:0 8px;">% tirs (color = encert)</span>
                <span>% &middot; Tirs &middot; &Delta; pp &middot; Pxx</span>
            </div>
            {bars_html}
        </div>''')

        # 2. Targeta TIR (2P · 3P · TL)
        if player_logs is not None and not player_logs.empty and player_logs["3PA"].sum() > 0:
            t2m, t2a = int(player_logs["2PM"].sum()), int(player_logs["2PA"].sum())
            t3m, t3a = int(player_logs["3PM"].sum()), int(player_logs["3PA"].sum())
            ftm_t, fta_t = int(player_logs["FTM"].sum()), int(player_logs["FTA"].sum())
            p2_pct = (t2m / t2a * 100.0) if t2a > 0 else 0.0
            p3_pct = (t3m / t3a * 100.0) if t3a > 0 else 0.0
            pft_pct = (ftm_t / fta_t * 100.0) if fta_t > 0 else np.nan
            fga2_pg, fga3_pg, fta_pg_disp = t2a / len(player_logs), t3a / len(player_logs), fta_t / len(player_logs)
        else:
            fga2_pg = _to_f(p_row["FGA_2P"])
            fga3_pg = _to_f(p_row["FGA_3P"])
            p2_pct = _to_f(p_row["2P%"])
            p3_pct = _to_f(p_row["3P%"])
            t2a, t2m = int(round(fga2_pg * p_gp)), int(round(fga2_pg * p2_pct / 100.0 * p_gp))
            t3a, t3m = int(round(fga3_pg * p_gp)), int(round(fga3_pg * p3_pct / 100.0 * p_gp))
            ftm_t = int(round(_to_f(p_row["_FTM_pg"]) * p_gp))
            fta_t = int(round(_to_f(p_row["_FTA_pg"]) * p_gp))
            fta_pg_disp = _to_f(p_row["_FTA_pg"])
            pft_pct = (ftm_t / fta_t * 100.0) if fta_t > 0 else _to_f(p_row.get("FT%", np.nan), np.nan)

        ft_pct_s = f"{pft_pct:.0f}%" if pd.notna(pft_pct) else "–"
        splits = [
            {"label": "2P", "pct_str": f"{p2_pct:.0f}%", "pg": fga2_pg, "tot_str": f"{t2m}/{t2a}",
             "eff_p": _calc_pctile(qual_df["2P%"], p2_pct), "vol_p": _calc_pctile(qual_df["FGA_2P"], fga2_pg)},
            {"label": "3P", "pct_str": f"{p3_pct:.0f}%", "pg": fga3_pg, "tot_str": f"{t3m}/{t3a}",
             "eff_p": _calc_pctile(qual_df["3P%"], p3_pct), "vol_p": _calc_pctile(qual_df["FGA_3P"], fga3_pg)},
            {"label": "FT", "pct_str": ft_pct_s, "pg": fta_pg_disp, "tot_str": f"{ftm_t}/{fta_t}",
             "eff_p": _calc_pctile(qual_df.get("FT%", pd.Series()), pft_pct), "vol_p": _calc_pctile(qual_df["_FTA_pg"], fta_pg_disp)},
        ]
        _render_shooting_splits_card(splits)

    with col_r:
        # 1. Radar en Percentils vs Lliga
        radar_cats = ["Punts", "eFG%", "Usage%", "Volum 3P", "FTR (Faltes)", "TS%", "PPS", "Minuts"]
        radar_vals = [
            _calc_pctile(qual_df["PTS"], p_row["PTS"]),
            _calc_pctile(qual_df["eFG%"], p_row["eFG%"]),
            _calc_pctile(qual_df["USG%cal"], p_row["USG%cal"]),
            _calc_pctile(qual_df["FGA_3P"], p_row["FGA_3P"]),
            _calc_pctile(qual_df["FTR"], p_row["FTR"]),
            _calc_pctile(qual_df["TS%"], p_row["TS%"]),
            _calc_pctile(qual_df["PPS_Global"], p_row["PPS_Global"]),
            _calc_pctile(qual_df["MinPerGame"], p_row["MinPerGame"]),
        ]
        _html('''
        <div style="background-color:#ffffff; border:1px solid #e5e2d9; border-radius:10px; padding:16px 16px 4px 16px;">
            <div style="font-size:0.85rem; font-weight:800; color:#1f2937; text-transform:uppercase; letter-spacing:0.5px;">PERFIL EN PERCENTILS VS LLIGA</div>
            <div style="font-size:0.73rem; color:#6b7280;">Línia blava = mediana lliga (P50) &middot; Àrea taronja = jugador</div>
        </div>''')
        st.plotly_chart(_build_percentile_radar(radar_cats, radar_vals), use_container_width=True, config={"displayModeBar": False})

        # 2. Impacte Individual (Tir + TL) + Context en Pista (Rebot i Pèrdues 20%)
        p_2p_val = _to_f(p_row["_4F_2P"])
        p_3p_val = _to_f(p_row["_4F_3P"])
        p_tir_val = _to_f(p_row["_4F_Tir"])
        p_ft_val = _to_f(p_row["_4F_FT"])
        indiv_val = p_tir_val + p_ft_val

        if has_on_court:
            p_reb_20 = _to_f(p_row["_4F_REB_20"])
            p_orb_20 = _to_f(p_row["_4F_ORB_20"])
            p_drb_20 = _to_f(p_row["_4F_DRB_20"])
            p_tov_20 = _to_f(p_row["_4F_TOV_20"])
            tot_est = _to_f(p_row["_4F_Total_Est"])

            f_bars = [
                {"label": "Tir (ind.)", "val": p_tir_val, "pctile": _calc_pctile(qual_df["_4F_Tir"], p_tir_val)},
                {"label": "Tirs Ll. (ind.)", "val": p_ft_val, "pctile": _calc_pctile(qual_df["_4F_FT"], p_ft_val)},
                {"label": "Rebot (20%)", "val": p_reb_20, "pctile": _calc_pctile(qual_df["_4F_REB_20"], p_reb_20)},
                {"label": "Pèrdues (20%)", "val": p_tov_20, "pctile": _calc_pctile(qual_df["_4F_TOV_20"], p_tov_20)},
            ]
            mode_tag = "Cal." if use_cal else "Cru"
            _render_4f_impact_card(
                tot_est, _calc_pctile(qual_df["_4F_Total_Est"], tot_est),
                indiv_val, _calc_pctile(qual_df["_4F_Atac"], indiv_val),
                p_reb_20 + p_tov_20, _calc_pctile(qual_df["_4F_REB_20"] + qual_df["_4F_TOV_20"], p_reb_20 + p_tov_20),
                f_bars,
                f"2P: {p_2p_val:+.2f} · 3P: {p_3p_val:+.2f}",
                f"RO 20%: {p_orb_20:+.2f} · RD 20%: {p_drb_20:+.2f} ({mode_tag})",
                title=f"4-FACTORS EST. ({mode_tag.upper()}) · TIR/TL IND. + 20% PISTA",
                lbl1="Total Est.",
                lbl2="Tir+TL (Ind.)",
                lbl3="Reb+Pèrd (20%)",
            )
        else:
            f_bars = [
                {"label": "Tir (2P+3P)", "val": p_tir_val, "pctile": _calc_pctile(qual_df["_4F_Tir"], p_tir_val)},
                {"label": "Tirs Lliures", "val": p_ft_val, "pctile": _calc_pctile(qual_df["_4F_FT"], p_ft_val)},
            ]
            _render_4f_impact_card(
                indiv_val, _calc_pctile(qual_df["_4F_Atac"], indiv_val),
                p_tir_val, _calc_pctile(qual_df["_4F_Tir"], p_tir_val),
                p_ft_val, _calc_pctile(qual_df["_4F_FT"], p_ft_val),
                f_bars,
                f"2P Net: {p_2p_val:+.2f} /p",
                f"3P Net: {p_3p_val:+.2f} /p",
                title="IMPACTE OFENSIU (TIR + TIRS LLIURES)",
                lbl1="Total Tir+TL",
                lbl2="Tir (2P+3P)",
                lbl3="Tirs Lliures",
            )

        # 3. Mètriques Avançades i Situacionals
        adv_items = [
            {"label": "PTS", "val_str": f"{_to_f(p_row['PTS']):.1f}", "pctile": _calc_pctile(qual_df["PTS"], p_row["PTS"])},
            {"label": "TS%", "val_str": f"{_to_f(p_row['TS%']):.1f}%", "pctile": _calc_pctile(qual_df["TS%"], p_row["TS%"])},
            {"label": "eFG%", "val_str": f"{_to_f(p_row['eFG%']):.1f}%", "pctile": _calc_pctile(qual_df["eFG%"], p_row["eFG%"])},
            {"label": "USG%", "val_str": f"{_to_f(p_row['USG%cal']):.1f}%", "pctile": _calc_pctile(qual_df["USG%cal"], p_row["USG%cal"])},
            {"label": "3P%", "val_str": f"{_to_f(p_row['3P%']):.1f}%", "pctile": _calc_pctile(qual_df["3P%"], p_row["3P%"])},
            {"label": "FTR", "val_str": f"{_to_f(p_row['FTR']):.3f}", "pctile": _calc_pctile(qual_df["FTR"], p_row["FTR"])},
            {"label": "PPS Global", "val_str": f"{_to_f(p_row['PPS_Global']):.2f}", "pctile": _calc_pctile(qual_df["PPS_Global"], p_row["PPS_Global"])},
            {"label": "3PAr", "val_str": f"{_to_f(p_row['3PAr']):.1f}%", "pctile": _calc_pctile(qual_df["3PAr"], p_row["3PAr"])},
            {"label": "EFI", "val_str": f"{_to_f(p_row['EFI']):.1f}", "pctile": _calc_pctile(qual_df["EFI"], p_row["EFI"])},
        ]
        if "PTS/PLAYcal" in mp.columns:
            adv_items.append({"label": "Pts/Play", "val_str": f"{_to_f(p_row['PTS/PLAYcal']):.2f}", "pctile": _calc_pctile(qual_df["PTS/PLAYcal"], p_row["PTS/PLAYcal"])})
        if "2CPts" in mp.columns and pd.to_numeric(mp["2CPts"], errors="coerce").fillna(0).sum() > 0:
            adv_items.append({"label": "2a Oport./p", "val_str": f"{_to_f(p_row['2CPts']):.1f}", "pctile": _calc_pctile(qual_df["2CPts"], p_row["2CPts"])})
        if "F+" in mp.columns and pd.to_numeric(mp["F+"], errors="coerce").fillna(0).sum() > 0:
            adv_items.append({"label": "Faltes Reb./p", "val_str": f"{_to_f(p_row['F+']):.1f}", "pctile": _calc_pctile(qual_df["F+"], p_row["F+"])})

        _render_metrics_grid_card(adv_items)

    # --- BLOC INFERIOR: EVOLUCIÓ DE PUNTS + ÚLTIMS 5 PARTITS (ESTIL BLANC) ---
    col_g1, col_g2 = st.columns([1.1, 0.9])

    with col_g1:
        high_pts = float(player_logs["PTS"].max()) if (player_logs is not None and not player_logs.empty) else _to_f(p_row["PTS"])
        n_logs = len(player_logs) if (player_logs is not None and not player_logs.empty) else 0
        _html(f'''
        <div style="background-color:#ffffff; border:1px solid #e5e2d9; border-radius:10px 10px 0 0; border-bottom:none; padding:14px 16px 6px 16px; margin-top:14px;">
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <div>
                    <div style="font-size:0.82rem; font-weight:800; color:#1f2937; text-transform:uppercase; letter-spacing:0.6px;">PUNTS PER PARTIT (EVOLUCIÓ)</div>
                    <div style="font-size:0.73rem; color:#6b7280;">Temporada &middot; {n_logs} partits registrats</div>
                </div>
                <div style="background-color:#f6f4ee; border:1px solid #e2dfd5; color:#d96b27; font-size:0.78rem; font-weight:800; padding:3px 9px; border-radius:4px;">Màxim: {high_pts:.0f} pts</div>
            </div>
        </div>''')

        if player_logs is not None and not player_logs.empty:
            logs_plot = player_logs.copy()
            logs_plot["Game_Label"] = [
                r["Round_Str"] if r.get("Round_Str") else f"P{i + 1}"
                for i, (_, r) in enumerate(logs_plot.iterrows())
            ]
            fig_pts = go.Figure(go.Bar(
                x=logs_plot["Game_Label"],
                y=logs_plot["PTS"],
                customdata=logs_plot[["Opponent", "TIME"]],
                marker_color="#d96b27",
                hovertemplate="<b>%{x}</b> vs %{customdata[0]}<br>%{y:.0f} PTS &middot; %{customdata[1]}<extra></extra>",
            ))
            fig_pts.update_layout(
                height=190,
                margin=dict(l=16, r=16, t=10, b=24),
                plot_bgcolor="#ffffff",
                paper_bgcolor="#ffffff",
                xaxis=dict(showgrid=False, tickfont=dict(size=10, color="#4b5563")),
                yaxis=dict(showgrid=True, gridcolor="#eceae2", tickfont=dict(size=10, color="#6b7280")),
            )
            st.plotly_chart(fig_pts, use_container_width=True, config={"displayModeBar": False})
        else:
            _html("""<div style="background-color:#ffffff; border:1px solid #e5e2d9; border-radius:0 0 10px 10px; padding:24px; color:#6b7280; font-size:0.8rem; text-align:center;">Sense registre de partits individuals.</div>""")

    with col_g2:
        recent_html = ""
        if player_logs is not None and not player_logs.empty:
            for _, rl in player_logs.tail(5).iloc[::-1].iterrows():
                fgm_t = int(rl["2PM"] + rl["3PM"])
                fga_t = int(rl["2PA"] + rl["3PA"])
                r_lbl = f"[{rl['Round_Str']}] " if rl.get("Round_Str") else ""
                sc_info = f" &middot; {rl['Score_Result']}" if rl.get("Score_Result") else ""
                pps_g = ((rl["2PM"] * 2.0 + rl["3PM"] * 3.0) / fga_t) if fga_t > 0 else 0.0
                recent_html += f'''
                <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid #eceae2; padding:7px 0;">
                    <div>
                        <div style="color:#111827; font-size:0.8rem; font-weight:700;">{r_lbl}vs {rl['Opponent']}</div>
                        <div style="color:#6b7280; font-size:0.71rem;">{rl['TIME']}{sc_info} &middot; FG: {fgm_t}/{fga_t}</div>
                    </div>
                    <div style="text-align:right;">
                        <div style="color:#d96b27; font-size:0.95rem; font-weight:800;">{rl['PTS']:.0f} <span style="font-size:0.72rem; color:#6b7280; font-weight:600;">PTS</span></div>
                        <div style="color:#6b7280; font-size:0.71rem;">{pps_g:.2f} PPS</div>
                    </div>
                </div>'''
        else:
            recent_html = """<div style="color:#6b7280; font-size:0.8rem; padding:12px 0;">Sense registre de partits individuals.</div>"""

        _html(f'''
        <div style="background-color:#ffffff; border:1px solid #e5e2d9; border-radius:10px; padding:14px 16px; margin-top:14px;">
            <div style="font-size:0.82rem; font-weight:800; color:#1f2937; text-transform:uppercase; letter-spacing:0.6px;">ÚLTIMS 5 PARTITS</div>
            <div style="font-size:0.73rem; color:#6b7280; margin-bottom:6px;">PTS / PPS / MIN</div>
            {recent_html}
        </div>''')

    _html("""<div style="text-align:center; font-size:0.72rem; color:#6b7280; margin-top:12px;">Tir/TL individuals (FCBQ) + Rebot/Pèrdues nets estimats (20% en pista) &middot; Percentils (P0–P99) sobre jugadors amb mínim 3 PJ.</div>""")