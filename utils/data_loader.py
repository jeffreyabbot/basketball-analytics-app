import pandas as pd
import numpy as np
import glob
import os
import re
import datetime
import streamlit as st
import base64
import unicodedata
# Afegeix-ho a dalt d'utils/data_loader.py, a sota dels imports:
def standardize_team_name(name):
    """
    Standardizes alternative spellings of team names (e.g. Grup Barna)
    to ensure perfect grouping without duplicates.
    """
    name_str = str(name).strip()
    name_upper = name_str.upper()
    if "GRUP BARNA" in name_upper:
        return "C.B GRUP BARNA A"
    return " ".join(name_str.split())
def resolve_path_case_insensitive(base_dir, *subdirs_and_file):
    """
    Traverses directories case-insensitively on Linux platforms.
    For example: resolve_path_case_insensitive("data/raw", "Copa_2025_2026", "aggregate", "aggregate_season_latest.xlsx")
    """
    current_path = base_dir
    if not os.path.exists(current_path):
        return None
        
    for part in subdirs_and_file:
        try:
            entries = os.listdir(current_path)
        except OSError:
            return None
            
        # Match case-insensitively
        match = None
        for entry in entries:
            if entry.lower() == part.lower():
                match = entry
                break
        
        if match is None:
            # Fallback if looking for a file: check if any xlsx exists in this directory
            if part.endswith(".xlsx"):
                xlsx_files = [e for e in entries if e.lower().endswith(".xlsx")]
                if xlsx_files:
                    match = xlsx_files[0]
                else:
                    return None
            else:
                return None
        
        current_path = os.path.join(current_path, match)
        
    return current_path

def get_available_seasons(raw_data_dir="data/raw"):
    """Scans the raw data folder and returns a list of subfolders (seasons)."""
    if not os.path.exists(raw_data_dir):
        return []
    seasons = [
        d for d in os.listdir(raw_data_dir) 
        if os.path.isdir(os.path.join(raw_data_dir, d)) and not d.startswith(".")
    ]
    return sorted(seasons, reverse=True)

def load_all_game_options(boxscore_dir):
    """Scans the boxscore folder to return a list of available games with clean titles."""
    if not boxscore_dir or not os.path.exists(boxscore_dir):
        return []
    files = glob.glob(os.path.join(boxscore_dir, "*.xlsx"))
    options = []
    for f in files:
        base = os.path.basename(f)
        
        # Clean up the name
        name_part = base.lower().replace("boxscore_", "").replace(".xlsx", "")
        
        # If the filename contains "vs", cleanly separate teams
        if "vs" in name_part:
            parts = name_part.split("vs")
            team1 = parts[0].replace("_", " ").strip().title()
            team2 = parts[1].replace("_", " ").strip().title()
            team1 = " ".join(team1.split())
            team2 = " ".join(team2.split())
            display_name = f"{team1} vs {team2}"
        else:
            cleaned = name_part.replace("_", " ").title()
            display_name = " ".join(cleaned.split())
            
        options.append({"path": f, "name": display_name, "filename": base})
    return options

def parse_boxscore(file_path):
    """
    Parses the custom boxscore spreadsheet.
    Separates the team summaries from the individual player performance blocks.
    """
    team_df = pd.read_excel(file_path, header=0, nrows=2)
    team_df.columns = team_df.columns.str.strip()
    
    # canvi: Estandarditzem els noms de l'equip a la fila resum del partit
    team_df["Team"] = team_df["Team"].apply(standardize_team_name)
    
    full_sheet = pd.read_excel(file_path, header=None)
    jugador_rows = full_sheet[full_sheet.eq("JUGADOR").any(axis=1)].index.tolist()
    
    if len(jugador_rows) < 2:
        raise ValueError("Could not find the 'JUGADOR' header blocks in the boxscore sheet.")
        
    # canvi: Estandarditzem els noms de l'equip de la línia superior de fons
    t1_name = standardize_team_name(full_sheet.iloc[jugador_rows[0] - 1, 0])
    t2_name = standardize_team_name(full_sheet.iloc[jugador_rows[1] - 1, 0])
    
    t1_players = pd.read_excel(file_path, skiprows=jugador_rows[0])
    
    slice_idx = jugador_rows[1] - jugador_rows[0] - 2
    t1_players = t1_players.iloc[:slice_idx].dropna(subset=["JUGADOR"]).copy()
    
    t2_players = pd.read_excel(file_path, skiprows=jugador_rows[1]).dropna(subset=["JUGADOR"]).copy()
    
    # Strip any potential leading/trailing whitespace inside column names
    t1_players.columns = t1_players.columns.str.strip()
    t2_players.columns = t2_players.columns.str.strip()
    
    # Clean and format player TIME columns uniformly
    t1_players["TIME"] = t1_players["TIME"].apply(format_time_cleanly)
    t2_players["TIME"] = t2_players["TIME"].apply(format_time_cleanly)
    
    return team_df, (t1_name, t1_players), (t2_name, t2_players)
def parse_pbp(file_path):
    """Reads the 3 distinct sheets of the PBP file."""
    xls = pd.ExcelFile(file_path)
    pbp_df = pd.read_excel(xls, sheet_name=0)
    shot_zone_df = pd.read_excel(xls, sheet_name=1)
    lineups_df = pd.read_excel(xls, sheet_name=2)
    return pbp_df, shot_zone_df, lineups_df

def parse_aggregate(file_path):
    """
    Loads Aggregate Offense, Defense, and compiles all team sheets
    into one master seasonal player list.
    """
    xls = pd.ExcelFile(file_path)
    offense_df = pd.read_excel(xls, sheet_name=0)
    defense_df = pd.read_excel(xls, sheet_name=1)
    
    # canvi: Estandarditzem els equips a les dades acumulades de lliga de fons
    offense_df["Team"] = offense_df["Team"].apply(standardize_team_name)
    defense_df["Team"] = defense_df["Team"].apply(standardize_team_name)
    
    all_players = []
    for sheet_name in xls.sheet_names[2:]:
        df_players = pd.read_excel(xls, sheet_name=sheet_name)
        df_players.columns = df_players.columns.str.strip()
        # canvi: Estandarditzem el nom de l'equip del nom de la pestanya
        df_players["Team"] = standardize_team_name(sheet_name)
        df_players = df_players.dropna(subset=["JUGADOR"]).copy()
        
        # Clean and format player aggregate TIME columns
        df_players["TIME"] = df_players["TIME"].apply(format_time_cleanly)
        
        all_players.append(df_players)
        
    master_players = pd.concat(all_players, ignore_index=True)
    return offense_df, defense_df, master_players
# --- HELPERS FOR TIME ROUNDING & MULTI-METRIC PBP ALIGNMENT ---

def parse_time_to_minutes(val):
    """
    Highly resilient converter that parses strings (MM:SS), floats,
    datetime.time, and Excel datetimes to clean decimal minutes.
    """
    if pd.isna(val):
        return 0.0
        
    # 1. Handle Python datetime.time objects
    if isinstance(val, datetime.time):
        return val.hour * 60 + val.minute + val.second / 60.0
        
    # 2. Handle Python datetime.datetime objects (Excel parses MM:SS as HH:MM:00)
    if isinstance(val, datetime.datetime):
        return val.hour + val.minute / 60.0 + val.second / 3600.0
        
    val_str = str(val).strip()
    
    # Strip any date prefixes (e.g. "1899-12-31 22:09:00")
    if " " in val_str:
        val_str = val_str.split(" ")[-1]
        
    if ":" in val_str:
        parts = val_str.split(":")
        if len(parts) == 3:
            try:
                h = float(parts[0])
                m = float(parts[1])
                s = float(parts[2])
                if h == 0:
                    return m + s / 60.0
                else:
                    if s == 0:
                        return h + m / 60.0
                    else:
                        return h * 60 + m + s / 60.0
            except ValueError:
                return 0.0
        elif len(parts) == 2:
            try:
                return float(parts[0]) + float(parts[1]) / 60.0
            except ValueError:
                return 0.0
    else:
        try:
            return float(val_str)
        except ValueError:
            return 0.0

def format_time_cleanly(val):
    """Converts numeric or string times into a clean, unified MM:SS format."""
    if pd.isna(val):
        return "00:00"
    try:
        if isinstance(val, str) and ":" in val:
            return val.strip()
        num_val = float(val)
        minutes = int(num_val)
        seconds = int(round((num_val - minutes) * 60))
        if seconds >= 60:
            minutes += 1
            seconds = 0
        return f"{minutes:02d}:{seconds:02d}"
    except (ValueError, TypeError):
        return str(val).strip()

def get_total_team_minutes(players_df):
    """Sums individual player times to get total team playtime in minutes."""
    if "TIME" not in players_df.columns:
        return 200.0
    total_minutes = 0.0
    for val in players_df["TIME"]:
        total_minutes += parse_time_to_minutes(val)
    return total_minutes

def round_to_plausible_game_time(total_minutes):
    """
    Rounds parsed team minutes to standard regulation/OT durations.
    Added 160 minutes (32-minute cadet/junior) and 180 minutes profiles.
    """
    plausible_times = [150, 160, 180, 200, 225, 250, 275, 300]
    return min(plausible_times, key=lambda x: abs(x - total_minutes))

def estimate_game_duration(players_df1, players_df2, pbp_df=None):
    """
    Estimates the standard game duration (e.g., 32, 40, 45, 50 mins) based on:
    1. Maximum period (quarter) in PBP file (if available).
    2. Sum of player minutes from boxscores (as fallback).
    """
    if pbp_df is not None and not pbp_df.empty and "quarter" in pbp_df.columns:
        max_quarter = pbp_df["quarter"].max()
        if max_quarter <= 4:
            t1_mins = get_total_team_minutes(players_df1)
            t2_mins = get_total_team_minutes(players_df2)
            max_mins = max(t1_mins, t2_mins)
            if max_mins < 180 and max_mins > 0:
                return 32  # Cadet
            return 40  # Regulation 40m
        else:
            ot_periods = max_quarter - 4
            return 40 + ot_periods * 5
            
    t1_mins = get_total_team_minutes(players_df1)
    t2_mins = get_total_team_minutes(players_df2)
    max_mins = max(t1_mins, t2_mins)
    
    if max_mins > 235:
        return 50  # 2 OT
    elif max_mins > 210:
        return 45  # 1 OT
    elif max_mins > 180:
        return 40  # Regulation
    elif max_mins > 145:
        return 32  # Junior
    else:
        return 40  # Fallback

def normalize_and_format_player_times(players_df, target_minutes):
    """
    Scales and normalizes individual player times proportionally so their 
    sum perfectly equals standard target game minutes (e.g. 200 or 225).
    """
    if "TIME" not in players_df.columns or players_df.empty:
        return players_df
        
    raw_minutes = players_df["TIME"].apply(parse_time_to_minutes)
    total_raw = raw_minutes.sum()
    
    if total_raw == 0:
        return players_df
        
    scale_factor = target_minutes / total_raw
    scaled_minutes = raw_minutes * scale_factor
    
    # Format back to standardized clean MM:SS
    players_df["TIME"] = scaled_minutes.apply(format_time_cleanly)
    return players_df

def find_best_matching_pbp(t1_name, t2_name, pbp_dir, boxscore_filename):
    """
    Finds PBP files via multiple matching fallbacks:
    0. Exact/Case/Unicode independent filename match (by stripping spaces, accents, and extensions)
    1. Team Name Overlaps (stripping accents and common terms)
    2. Date/ID matching based on filename numbers
    3. Flat file directories fallback (if only 1 file exists)
    """
    if not pbp_dir or not os.path.exists(pbp_dir):
        return None
        
    pbp_files = [f for f in os.listdir(pbp_dir) if f.lower().endswith((".xlsx", ".xls"))]
    if not pbp_files:
        return None
        
    # Helper programàtic per normalitzar codificació, treure accents, espais, guions i extensions
    def clean_filename(fname):
        s = str(fname).lower().strip()
        # 1. Normalitzem unicode a NFC per assegurar compatibilitat multiplataforma (Win/Mac)
        s = unicodedata.normalize("NFC", s)
        # 2. Eliminem els prefixos i sufixos habituals de fons
        s = s.replace("boxscore_", "").replace("pbp_", "").replace("_analysis", "").replace(".xlsx", "").replace(".xls", "")
        # 3. Eliminem tots els accents de fons (ex: "sarrià" -> "sarria")
        s = ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')
        # 4. Eliminem espais, guions baixos i guions de text
        s = re.sub(r'[\s_\-]', '', s)
        return s
        
    box_clean = clean_filename(boxscore_filename)
    
    # Attempt 0: Coincidència de nom exacte de fitxer blindat contra accents de disc (Lliga d' Atac i Defensa)
    for pf in pbp_files:
        if clean_filename(pf) == box_clean:
            return os.path.join(pbp_dir, pf)
            
    # Helper de text de suport per treure accents de paraules individuals
    def strip_accents(s):
        return ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')
        
    # Attempt 1: Match by Team Name keywords (Strongest)
    t1_words = set(re.findall(r'\w+', t1_name.lower()))
    t2_words = set(re.findall(r'\w+', t2_name.lower()))
    for common in ["cb", "c", "b", "1", "2", "3", "a", "basket", "basquet", "club", "unio", "esportiva"]:
        t1_words.discard(common)
        t2_words.discard(common)
        
    t1_words = set(strip_accents(w) for w in t1_words)
    t2_words = set(strip_accents(w) for w in t2_words)
    
    best_file = None
    best_score = 0
    
    for pf in pbp_files:
        pf_lower = pf.lower()
        pf_clean_accents = strip_accents(pf_lower)
        
        t1_matches = sum(1 for w in t1_words if w in pf_clean_accents)
        t2_matches = sum(1 for w in t2_words if w in pf_clean_accents)
        
        if t1_matches >= 1 and t2_matches >= 1:
            score = t1_matches + t2_matches
            if score > best_score:
                best_score = score
                best_file = pf
                
    if best_file:
        return os.path.join(pbp_dir, best_file)
        
    box_numbers = re.findall(r'\d+', boxscore_filename)
    if box_numbers:
        longest_num = max(box_numbers, key=len)
        if len(longest_num) >= 4:
            for pf in pbp_files:
                if longest_num in pf:
                    return os.path.join(pbp_dir, pf)
                    
    if len(pbp_files) == 1:
        return os.path.join(pbp_dir, pbp_files[0])
        
    return None

def tag_shot_team(pbp_df, t1_name, t2_name):
    """Tags each play with the correct team name based on team stats columns."""
    pbp_df = pbp_df.copy()
    pbp_df["Shot_Team"] = "Desconegut"
    
    team_a_mask = (pbp_df["FGA_A"] == 1) | (pbp_df["FGM_A"] == 1) | (pbp_df["2PA_A"] == 1) | (pbp_df["3PA_A"] == 1) | (pbp_df["FTA_A"] == 1)
    pbp_df.loc[team_a_mask, "Shot_Team"] = t1_name
    
    team_b_mask = (pbp_df["FGA_B"] == 1) | (pbp_df["FGM_B"] == 1) | (pbp_df["2PA_B"] == 1) | (pbp_df["3PA_B"] == 1) | (pbp_df["FTA_B"] == 1)
    pbp_df.loc[team_b_mask, "Shot_Team"] = t2_name
    
    return pbp_df

def get_dir_cache_key(directory):
    """Calculates a unique cache key based on the count and modification times of files."""
    if not directory or not os.path.exists(directory):
        return 0
    try:
        files = [os.path.join(directory, f) for f in os.listdir(directory) if f.lower().endswith((".xlsx", ".xls"))]
        if not files:
            return 0
        return sum(os.path.getmtime(f) for f in files) + len(files)
    except OSError:
        return len(os.listdir(directory))

@st.cache_data
def load_and_aggregate_season_lineups(pbp_dir, selected_team, cache_key):
    """
    Scans PBP directory, aggregates lineups, and calculates advanced stats 
    (Rebounds, 2P/3P Volumes & Percentages) with dynamic caching.
    Returns both aggregated and raw combined dataframes.
    """
    if not pbp_dir or not os.path.exists(pbp_dir):
        return pd.DataFrame(), pd.DataFrame()
        
    pbp_files = [os.path.join(pbp_dir, f) for f in os.listdir(pbp_dir) if f.lower().endswith((".xlsx", ".xls"))]
    if not pbp_files:
        return pd.DataFrame(), pd.DataFrame()
        
    all_lineups = []
    for pf in pbp_files:
        try:
            xls = pd.ExcelFile(pf)
            if len(xls.sheet_names) < 3:
                continue
            df_lineups = pd.read_excel(xls, sheet_name=2)
            
            team_col = None
            for col in df_lineups.columns:
                if df_lineups[col].astype(str).str.contains(selected_team, na=False).any():
                    team_col = col
                    break
                    
            if team_col is not None:
                # canvi: Estandarditzem tota la columna de l'excel de fons per permetre la unificació del Grup Barna al 100% de files
                df_lineups[team_col] = df_lineups[team_col].apply(standardize_team_name)
                
                # Ara la igualtat estricta de text es validarà perfectament (True)
                df_team = df_lineups[df_lineups[team_col] == selected_team].copy()
                all_lineups.append(df_team)
        except Exception:
            continue
            
    if not all_lineups:
        return pd.DataFrame(), pd.DataFrame()
        
    combined_df = pd.concat(all_lineups, ignore_index=True)
    combined_df.columns = combined_df.columns.str.strip()
    
    for col in combined_df.columns:
        col_lower = col.lower()
        if "oreb_for" in col_lower or "orb_for" in col_lower:
            combined_df["RO_For"] = combined_df[col]
        elif "dreb_for" in col_lower or "drb_for" in col_lower:
            combined_df["RD_For"] = combined_df[col]
        elif "oreb_agn" in col_lower or "orb_agn" in col_lower:
            combined_df["RO_Agn"] = combined_df[col]
        elif "dreb_agn" in col_lower or "drb_agn" in col_lower:
            combined_df["RD_Agn"] = combined_df[col]

    if "Lineup" not in combined_df.columns:
        if all(c in combined_df.columns for c in ["P1", "P2", "P3", "P4", "P5"]):
            combined_df["Lineup"] = combined_df[["P1", "P2", "P3", "P4", "P5"]].apply(
                lambda row: ", ".join(sorted([str(row["P1"]), str(row["P2"]), str(row["P3"]), str(row["P4"]), str(row["P5"])])), axis=1
            )
        else:
            return pd.DataFrame(), pd.DataFrame()
            
    numeric_cols = [
        "PTS_For", "PTS_Agn", "+/-", "FTM_For", "FTA_For", "FTM_Agn", "FTA_Agn", 
        "FOULS_Cor", "FOULS_Dra", "TOV_For", "TOV_Agn",
        "RO_For", "RD_For", "RO_Agn", "RD_Agn"
    ]
    
    for col in combined_df.columns:
        col_lower = col.lower()
        if any(z in col_lower for z in ["rim", "paint", "mr", "cor", "atb"]):
            if any(term in col_lower for term in ["fga", "fgm", "%", "pct"]):
                numeric_cols.append(col)
                
    available_numeric = [c for c in list(set(numeric_cols)) if c in combined_df.columns]
    
    for c in available_numeric:
        combined_df[c] = pd.to_numeric(combined_df[c], errors="coerce").fillna(0.0)
        
    agg_dict = {c: "sum" for c in available_numeric}
    for c in ["P1", "P2", "P3", "P4", "P5"]:
        if c in combined_df.columns:
            agg_dict[c] = "first"
            
    aggregated = combined_df.groupby("Lineup").agg(agg_dict).reset_index()
    
    for suffix in ["_For", "_Agn"]:
        fga_2p = f"2PA{suffix}"
        fgm_2p = f"2PM{suffix}"
        pct_2p = f"2P%{suffix}"
        if fga_2p in aggregated.columns and fgm_2p in aggregated.columns:
            aggregated[pct_2p] = (aggregated[fgm_2p] / aggregated[fga_2p] * 100.0).fillna(0.0)
            
        fga_3p = f"3PA{suffix}"
        fgm_3p = f"3PM{suffix}"
        pct_3p = f"3P%{suffix}"
        if fga_3p in aggregated.columns and fgm_3p in aggregated.columns:
            aggregated[pct_3p] = (aggregated[fgm_3p] / aggregated[fga_3p] * 100.0).fillna(0.0)
            
    if "+/-" in aggregated.columns:
        aggregated = aggregated.sort_values("+/-", ascending=False)
        
    return aggregated, combined_df

# Cerca la funció load_all_raw_game_boxscores a utils/data_loader.py i substitueix-la:
# Substitueix la darrera funció d'utils/data_loader.py per aquesta versió neta i lliure de cache:
def load_all_raw_game_boxscores(boxscore_dir, pbp_dir, cache_key):
    """
    Scans the boxscores directory, reads team-level summaries for all games,
    and dynamically aligns them with their correct Week (Jornada) by looking up 
    strictly the 'Week' column in PBP lineups. Uncached to prevent stale memory.
    """
    if not boxscore_dir or not os.path.exists(boxscore_dir):
        return pd.DataFrame()
        
    files = glob.glob(os.path.join(boxscore_dir, "*.xlsx"))
    all_game_summaries = []
    
    for f in files:
        try:
            # 1. Read team aggregate totals (first 2 rows)
            team_df = pd.read_excel(f, header=0, nrows=2)
            team_df.columns = team_df.columns.str.strip()
            
            # Estandarditzem els equips en la lectura massiva de partits en viu de la lliga
            team_df["Team"] = team_df["Team"].apply(standardize_team_name)
            
            # Clean and format game names
            base = os.path.basename(f)
            game_name = base.replace("boxscore_", "").replace(".xlsx", "").replace("_", " ").title()
            game_name = " ".join(game_name.split())
            
            team_df["Game_File"] = base
            team_df["Game_Name"] = game_name
            
            # 2. Extract Week (Jornada) from the matching PBP lineups sheet
            t1_name = str(team_df.iloc[0].get("Team", "")).strip()
            t2_name = str(team_df.iloc[1].get("Team", "")).strip()
            pbp_path = find_best_matching_pbp(t1_name, t2_name, pbp_dir, base)
            
            week_val = None
            if pbp_path and os.path.exists(pbp_path):
                try:
                    xls = pd.ExcelFile(pbp_path)
                    if len(xls.sheet_names) >= 3:
                        # Carreguem el full normalment per buscar el nom de columna "week"
                        df_lin = pd.read_excel(xls, sheet_name=2, nrows=5)
                        df_lin.columns = df_lin.columns.str.strip().str.lower()
                        
                        # Busquem estrictament la columna "week"
                        week_cols = [c for c in df_lin.columns if "week" in str(c)]
                        raw_val = None
                        if week_cols and not df_lin.empty:
                            raw_val = df_lin[week_cols[0]].dropna().iloc[0]
                        else:
                            # Fallback de seguretat estricte a la segona columna física (index 1) si no hi ha nom de capçalera
                            df_lin_no_header = pd.read_excel(xls, sheet_name=2, header=None, nrows=5)
                            if len(df_lin_no_header.columns) > 1:
                                # Escaneja verticalment només la segona columna saltant la capçalera
                                for r in range(1, len(df_lin_no_header)):
                                    val = df_lin_no_header.iloc[r, 1]
                                    if pd.notna(val):
                                        raw_val = val
                                        break
                                        
                        if raw_val is not None:
                            num = float(str(raw_val).replace(",", ".").strip())
                            if num.is_integer() and 1 <= num <= 40:
                                week_val = int(num)
                except Exception:
                    pass
                    
            # Si no es troba la jornada real del PBP, es classifica directament com a "Altres"
            if week_val is None or pd.isna(week_val):
                week_val = "Altres / Sense Jornada"
            else:
                week_val = f"Jornada {week_val}"
                
            team_df["Week"] = week_val
            all_game_summaries.append(team_df)
        except Exception:
            continue
            
    if not all_game_summaries:
        return pd.DataFrame()
        
    return pd.concat(all_game_summaries, ignore_index=True)
import unicodedata
import re
from pathlib import Path

def clean_str_logo(name):
    """Elimina accents, espais i caràcters especials."""
    s = "".join(c for c in unicodedata.normalize("NFD", str(name)) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-zA-Z0-9]", "", s).lower()

def get_team_logo_path(team_name, selected_season, raw_dir="data/raw"):
    """Troba el fitxer de l'escut fent cerca recursiva (subcarpetes) i tolerant noms oficials."""
    if not team_name or pd.isna(team_name) or str(team_name).lower() in ["none", "nan", ""]:
        return None

    # Carpetes base on buscar
    base_dirs = [
        Path("assets/logos"),
        Path("assets/escudos"),
        Path("assets"),
        Path(raw_dir) / str(selected_season) / "logos",
        Path(raw_dir) / "logos",
        Path("data"),
    ]

    t_raw = str(team_name).strip()
    t_clean = clean_str_logo(t_raw)

    KEYWORDS_MAP = {
        "argentona": ["argentona", "ibersofas"],
        "palamos": ["palamos", "canpaco"],
        "gaudi": ["gaudi", "sardenya", "forus", "uegaudi"],
        "bas": ["valldenbas", "vall_den_bas", "vdb"],  # <-- Treiem "bas" i "vall" sols!
        "martinenc": ["martinenc"],
        "salt": ["salt", "ramonsoler"],
        "masnou": ["masnou"],
        "claret": ["claret"],
        "prat": ["prat"],
        "santjordi": ["santjordi"],
        "adepaf": ["adepaf"],
        "aecam": ["aecam", "canxam"],
        "castellet": ["castellet", "arimany"],
        "aese": ["aese"],
    }

    matched_key = None
    for key, aliases in KEYWORDS_MAP.items():
        if any(alias in t_clean for alias in aliases):
            matched_key = key
            break

    # Cerca a fons (recursiva a totes les subcarpetes)
    for folder in base_dirs:
        if not folder.exists():
            continue
            
        # rglob cerca a la carpeta i a qualsevol subcarpeta que contingui
        for f in folder.rglob("*"):
            if not f.is_file() or f.suffix.lower() not in [".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif"]:
                continue

            # 1. COINCIDÈNCIA EXACTA DIRECTA (si el fitxer es diu tal qual l'equip)
            if f.stem.strip().lower() == t_raw.lower():
                return str(f).replace("\\", "/")

            f_clean = clean_str_logo(f.stem)

            # 2. Coincidència neta directa
            if f_clean == t_clean:
                return str(f).replace("\\", "/")

            # 3. Coincidència per paraula clau (ex: "gaudi" o "sardenya")
            if matched_key and (matched_key in f_clean or f_clean in matched_key):
                return str(f).replace("\\", "/")

            # 4. Coincidència parcial
            if f_clean and (f_clean in t_clean or t_clean in f_clean):
                return str(f).replace("\\", "/")

    return None

def _pick_first_col(df_cols, candidates):
    """Retorna la primera columna existent d'una llista d'àlies (insensible a majúscules)."""
    low_map = {str(c).strip().lower(): c for c in df_cols}
    for cand in candidates:
        if cand.lower() in low_map:
            return low_map[cand.lower()]
    return None


def _extract_team_counting_stats(df_p):
    """Extreu PTS, tirs, i tant els comptatges crus (ORB, DRB, TO) com calibrats (*cal)."""
    base_cols = ["PTS", "2PM", "2PA", "3PM", "3PA", "FTM", "FTA", "ORB", "DRB", "TO"]
    cal_aliases = {
        "ORBcal": ["ORBcal", "OREBcal", "ROcal", "ORB_cal"],
        "DRBcal": ["DRBcal", "DREBcal", "RDcal", "DRB_cal"],
        "TOcal":  ["TOcal", "TOVcal", "TO_cal"],
    }
    all_keys = base_cols + list(cal_aliases.keys())
    if df_p is None or df_p.empty or "JUGADOR" not in df_p.columns:
        return {c: 0.0 for c in all_keys}

    df = df_p.copy()
    df.columns = df.columns.astype(str).str.strip()
    j_upper = df["JUGADOR"].astype(str).str.upper().str.strip()
    tot_mask = j_upper.isin(["TOTAL", "TOTALS", "TOTAL EQUIP"])

    def _read_val(col_name, use_row=None):
        if col_name is None or col_name not in df.columns:
            return None
        if use_row is not None:
            v = pd.to_numeric(str(use_row.get(col_name, 0)).replace(",", "."), errors="coerce")
            return float(v) if pd.notna(v) else 0.0
        clean = df[~j_upper.str.contains("TOTAL|FALTE", na=False)]
        return float(
            pd.to_numeric(clean[col_name].astype(str).str.replace(",", "."), errors="coerce")
            .fillna(0.0).sum()
        )

    use_row = None
    if tot_mask.any():
        cand_row = df.loc[tot_mask].iloc[0]
        pts_tot = pd.to_numeric(str(cand_row.get("PTS", 0)).replace(",", "."), errors="coerce")
        if pd.notna(pts_tot) and pts_tot > 0:
            use_row = cand_row

    res = {}
    for c in base_cols:
        v = _read_val(c, use_row)
        res[c] = v if v is not None else 0.0

    # Si existeix columna calibrada (*cal) l'agafem; sinó fallback al valor cru
    for target, aliases in cal_aliases.items():
        found = _pick_first_col(df.columns, aliases)
        raw_fallback_key = target.replace("cal", "")
        v = _read_val(found, use_row)
        res[target] = v if v is not None else res[raw_fallback_key]

    return res

@st.cache_data(show_spinner=False)
def load_all_league_4f_counting_data(boxscore_dir, pbp_dir, cache_key):
    """Carrega les dades reals de tots els partits de la lliga per calcular LgEffic, LgOR% i 4F Points."""
    if not boxscore_dir or not os.path.exists(boxscore_dir):
        return pd.DataFrame()

    raw_df = load_all_raw_game_boxscores(boxscore_dir, pbp_dir, cache_key)
    file_to_week = {}
    if not raw_df.empty and "Game_File" in raw_df.columns and "Week" in raw_df.columns:
        file_to_week = dict(zip(raw_df["Game_File"], raw_df["Week"]))

    files = sorted(glob.glob(os.path.join(boxscore_dir, "*.xlsx")))
    records = []

    for f in files:
        base = os.path.basename(f)
        try:
            _, (t1_name, t1_p), (t2_name, t2_p) = parse_boxscore(f)
        except Exception:
            continue

        s1 = _extract_team_counting_stats(t1_p)
        s2 = _extract_team_counting_stats(t2_p)
        week_val = file_to_week.get(base, "Altres / Sense Jornada")

        m_j = re.search(r"\d+", str(week_val))
        if not m_j:
            m_j = re.search(r"(?:jornada|week|round|j)[\s_]*0*(\d+)", base, re.IGNORECASE)
        round_num = int(m_j.group(0)) if m_j else 999
        round_str = f"J{round_num}" if round_num != 999 else ""

        game_label = base.replace("boxscore_", "").replace(".xlsx", "").replace("_", " ").title()
        game_label = " ".join(game_label.split())

        for me_name, opp_name, me_s, opp_s in [
            (t1_name, t2_name, s1, s2),
            (t2_name, t1_name, s2, s1),
        ]:
            records.append({
                "Team": me_name,
                "Opponent": opp_name,
                "Game_File": base,
                "Game_Name": game_label,
                "Week": week_val,
                "Round_Num": round_num,
                "Round_Str": round_str,
                "Opp_PTS": opp_s["PTS"],
                "Opp_DRB": opp_s["DRB"],
                "Opp_DRBcal": opp_s["DRBcal"],   # <- NOVA LÍNIA
                **me_s,
            })

    return pd.DataFrame(records)
def get_team_logo_base64_url(team_name, selected_season):
    """
    Finds the team logo, reads it, encodes it, and returns a fully qualified
    base64 Data URL safe for st.column_config.ImageColumn in table cells.
    """
    path = get_team_logo_path(team_name, selected_season)
    if not path or not os.path.exists(path):
        return None
    try:
        with open(path, "rb") as f:
            encoded = base64.b64encode(f.read()).decode()
        ext = os.path.splitext(path)[1].lower().replace(".", "")
        if ext not in ["png", "jpg", "jpeg"]:
            ext = "png"
        return f"data:image/{ext};base64,{encoded}"
    except Exception:
        return None
    # Afegeix-ho a baix de tot de /utils/data_loader.py:
def calculate_combo_stats_metrics(df):
    """
    Calculates advanced statistics (eFG%, TO%, RO, RD) on an aggregated lineup subset
    using the exact zone-level columns from the excel sheet.
    """
    if df.empty:
        return 0.0, 0.0, 0.0, 0.0, 0, 0, 0, 0
        
    # Classificació dinàmica d'un sol pas
    ro = 0
    rd = 0
    ro_ag = 0
    rd_ag = 0
    
    tov_for = 0.0
    fta_for = 0.0
    tov_agn = 0.0
    fta_agn = 0.0
    
    for col in df.columns:
        col_lower = col.lower()
        col_sum = df[col].sum()
        
        # Pèrdues
        if "tov" in col_lower:
            if "for" in col_lower:
                tov_for += col_sum
            elif "agn" in col_lower or "ag" in col_lower:
                tov_agn += col_sum
                
        # Tirs lliures
        elif "fta" in col_lower:
            if "for" in col_lower:
                fta_for += col_sum
            elif "agn" in col_lower or "ag" in col_lower:
                fta_agn += col_sum
                
        # Rebot Ofensiu (RO)
        elif any(p in col_lower for p in ["oreb", "orb", "ro_"]):
            is_off_reb = any(p in col_lower for p in ["oreb", "orb"]) or col_lower.startswith("ro") or "ro_for" in col_lower or "ro_agn" in col_lower or "ro_ag" in col_lower
            if is_off_reb:
                if "for" in col_lower:
                    ro += int(col_sum)
                elif "agn" in col_lower or "ag" in col_lower:
                    ro_ag += int(col_sum)
                    
        # Rebot Defensiu (RD)
        elif any(p in col_lower for p in ["dreb", "drb", "rd_"]):
            is_def_reb = any(p in col_lower for p in ["dreb", "drb"]) or col_lower.startswith("rd") or "rd_for" in col_lower or "rd_agn" in col_lower or "rd_ag" in col_lower
            if is_def_reb:
                if "for" in col_lower:
                    rd += int(col_sum)
                elif "agn" in col_lower or "ag" in col_lower:
                    rd_ag += int(col_sum)

    # Recompte de zones de tir
    def sum_cols_matching(patterns):
        total = 0.0
        for col in df.columns:
            col_lower = col.lower()
            if all(p in col_lower for p in patterns):
                total += df[col].sum()
        return total

    rim_fga_for = sum_cols_matching(["rim", "fga", "for"])
    rim_fgm_for = sum_cols_matching(["rim", "fgm", "for"])
    paint_fga_for = sum_cols_matching(["paint", "fga", "for"])
    paint_fgm_for = sum_cols_matching(["paint", "fgm", "for"])
    mr_fga_for = sum_cols_matching(["mr", "fga", "for"])
    mr_fgm_for = sum_cols_matching(["mr", "fgm", "for"])
    cor_fga_for = sum_cols_matching(["cor", "fga", "for"])
    cor_fgm_for = sum_cols_matching(["cor", "fgm", "for"])
    atb_fga_for = sum_cols_matching(["atb", "fga", "for"])
    atb_fgm_for = sum_cols_matching(["atb", "fgm", "for"])
    
    rim_fga_agn = sum_cols_matching(["rim", "fga", "ag"])
    rim_fgm_agn = sum_cols_matching(["rim", "fgm", "ag"])
    paint_fga_agn = sum_cols_matching(["paint", "fga", "ag"])
    paint_fgm_agn = sum_cols_matching(["paint", "fgm", "ag"])
    mr_fga_agn = sum_cols_matching(["mr", "fga", "ag"])
    mr_fgm_agn = sum_cols_matching(["mr", "fgm", "ag"])
    cor_fga_agn = sum_cols_matching(["cor", "fga", "ag"])
    cor_fgm_agn = sum_cols_matching(["cor", "fgm", "ag"])
    atb_fga_agn = sum_cols_matching(["atb", "fga", "ag"])
    atb_fgm_agn = sum_cols_matching(["atb", "fgm", "ag"])
    
    fga_2p_for = rim_fga_for + paint_fga_for + mr_fga_for
    fgm_2p_for = rim_fgm_for + paint_fgm_for + mr_fgm_for
    fga_3p_for = cor_fga_for + atb_fga_for
    fgm_3p_for = cor_fgm_for + atb_fgm_for
    
    fga_for = fga_2p_for + fga_3p_for
    fgm_for_weighted = fgm_2p_for + 1.5 * fgm_3p_for
    
    fga_2p_agn = rim_fga_agn + paint_fga_agn + mr_fga_agn
    fgm_2p_agn = rim_fgm_agn + paint_fgm_agn + mr_fgm_agn
    fga_3p_agn = cor_fga_agn + atb_fga_agn
    fgm_3p_agn = cor_fgm_agn + atb_fgm_agn
    
    fga_agn = fga_2p_agn + fga_3p_agn
    fgm_agn_weighted = fgm_2p_agn + 1.5 * fgm_3p_agn
    
    off_efg = (fgm_for_weighted / fga_for * 100.0) if fga_for > 0 else 0.0
    def_efg = (fgm_agn_weighted / fga_agn * 100.0) if fga_agn > 0 else 0.0
    
    poss_for = fga_for + 0.44 * fta_for + tov_for
    to_pct = (tov_for / poss_for * 100.0) if poss_for > 0 else 0.0
    
    poss_agn = fga_agn + 0.44 * fta_agn + tov_agn
    to_pct_ag = (tov_agn / poss_agn * 100.0) if poss_agn > 0 else 0.0
    
    return off_efg, def_efg, to_pct, to_pct_ag, ro, ro_ag, rd, rd_ag
# Afegeix-ho a baix de tot de /utils/data_loader.py:
@st.cache_data
def load_all_league_players_on_off(pbp_dir, teams_list, cache_key):
    """
    Calculates On-Court, Off-Court, and Net Swings for ALL players in the ENTIRE league
    by iterating through all teams and caching the result dynamically.
    """
    all_players_list = []
    
    for team in teams_list:
        # Carreguem els quintets acumulats (ja en cache, velocitat gairebé instantània)
        agg_lineups, combined_df = load_and_aggregate_season_lineups(pbp_dir, team, cache_key)
        if combined_df.empty:
            continue
            
        # Extraiem el roster de jugadors únics de l'equip
        roster = set()
        for c in ["P1", "P2", "P3", "P4", "P5"]:
            if c in combined_df.columns:
                roster.update(combined_df[c].dropna().unique())
        
        for player in sorted(list(roster)):
            on_court = combined_df[combined_df["Lineup"].str.contains(player, na=False)]
            off_court = combined_df[~combined_df["Lineup"].str.contains(player, na=False)]
            
            if on_court.empty or off_court.empty:
                continue
                
            o_efg_on, d_efg_on, to_on, to_ag_on, _, _, _, _ = calculate_combo_stats_metrics(on_court)
            o_efg_off, d_efg_off, to_off, to_ag_off, _, _, _, _ = calculate_combo_stats_metrics(off_court)
            
            all_players_list.append({
                "JUGADOR": player,
                "Team": team,
                "On_eFG_Off": o_efg_on,
                "Off_eFG_Off": o_efg_off,
                "Net_eFG_Off": o_efg_on - o_efg_off,
                
                "On_eFG_Def": d_efg_on,
                "Off_eFG_Def": d_efg_off,
                "Net_eFG_Def": d_efg_on - d_efg_off,
                
                "On_TO_Off": to_on,
                "Off_TO_Off": to_off,
                "Net_TO_Off": to_on - to_off,
                
                "On_TO_Def": to_ag_on,
                "Off_TO_Def": to_ag_off,
                "Net_TO_Def": to_ag_on - to_ag_off
            })
            
    return pd.DataFrame(all_players_list)
def _clean_player_key(name):
    """Normalitza nom de jugador (sense dorsal ni accents) per creuar PBP i aggregate."""
    s = str(name).strip()
    s = re.sub(r"^#\d+\s*", "", s)
    s = unicodedata.normalize("NFKD", s).encode("ASCII", "ignore").decode("utf-8")
    return re.sub(r"\s+", " ", s).strip().lower()


@st.cache_data(show_spinner=False)
def load_all_players_on_court_4f_shares(pbp_dir, cache_key):
    """
    Llegeix sheet_name=2 (lineups) de tots els PBP i reparteix el 20% de RO_For, RD_For,
    RO_Agn, RD_Agn i TOV_For a cada jugador present a P1..P5.
    """
    if not pbp_dir or not os.path.exists(pbp_dir):
        return pd.DataFrame()

    pbp_files = sorted(glob.glob(os.path.join(pbp_dir, "*.xlsx")))
    if not pbp_files:
        return pd.DataFrame()

    player_acc = {}

    def _find_col(cols, patterns):
        for c in cols:
            cl = str(c).strip().lower()
            if any(p in cl for p in patterns):
                return c
        return None

    for pf in pbp_files:
        try:
            xls = pd.ExcelFile(pf)
            if len(xls.sheet_names) < 3:
                continue
            df = pd.read_excel(xls, sheet_name=2)
        except Exception:
            continue

        df.columns = df.columns.astype(str).str.strip()
        p_cols = [c for c in ["P1", "P2", "P3", "P4", "P5"] if c in df.columns]
        if len(p_cols) < 5:
            continue

        t_col = _find_col(df.columns, ["team", "equip"])
        c_ro_for = _find_col(df.columns, ["oreb_for", "orb_for", "ro_for"])
        c_rd_for = _find_col(df.columns, ["dreb_for", "drb_for", "rd_for"])
        c_ro_agn = _find_col(df.columns, ["oreb_agn", "orb_agn", "ro_agn", "ro_ag"])
        c_rd_agn = _find_col(df.columns, ["dreb_agn", "drb_agn", "rd_agn", "rd_ag"])
        c_tov_for = _find_col(df.columns, ["tov_for", "to_for"])
        c_tov_cal_for = _find_col(df.columns, ["tovcal_for", "tocal_for", "tov_cal_for"])
        c_tov_agn = _find_col(df.columns, ["tov_agn", "tov_ag", "to_agn", "to_ag"])
        c_tov_cal_agn = _find_col(df.columns, ["tovcal_agn", "tocal_agn", "tov_cal_agn", "tovcal_ag"])

        if not any([c_ro_for, c_rd_for, c_tov_for]):
            continue

        ro_f = pd.to_numeric(df[c_ro_for], errors="coerce").fillna(0.0) if c_ro_for else None
        rd_f = pd.to_numeric(df[c_rd_for], errors="coerce").fillna(0.0) if c_rd_for else None
        ro_a = pd.to_numeric(df[c_ro_agn], errors="coerce").fillna(0.0) if c_ro_agn else None
        rd_a = pd.to_numeric(df[c_rd_agn], errors="coerce").fillna(0.0) if c_rd_agn else None
        tv_f = pd.to_numeric(df[c_tov_for], errors="coerce").fillna(0.0) if c_tov_for else None
        tvc_f = pd.to_numeric(df[c_tov_cal_for], errors="coerce").fillna(0.0) if c_tov_cal_for else tv_f
        tv_a = pd.to_numeric(df[c_tov_agn], errors="coerce").fillna(0.0) if c_tov_agn else None
        tvc_a = pd.to_numeric(df[c_tov_cal_agn], errors="coerce").fillna(0.0) if c_tov_cal_agn else tv_a

        game_seen = set()
        for idx in df.index:
            team_raw = str(df.at[idx, t_col]).strip() if t_col else ""
            team_std = standardize_team_name(team_raw) if team_raw else ""

            v_ro_f = float(ro_f.at[idx]) * 0.20 if ro_f is not None else 0.0
            v_rd_f = float(rd_f.at[idx]) * 0.20 if rd_f is not None else 0.0
            v_ro_a = float(ro_a.at[idx]) * 0.20 if ro_a is not None else 0.0
            v_rd_a = float(rd_a.at[idx]) * 0.20 if rd_a is not None else 0.0
            v_tv_f = float(tv_f.at[idx]) * 0.20 if tv_f is not None else 0.0
            v_tvc_f = float(tvc_f.at[idx]) * 0.20 if tvc_f is not None else 0.0
            v_tv_a = float(tv_a.at[idx]) * 0.20 if tv_a is not None else 0.0
            v_tvc_a = float(tvc_a.at[idx]) * 0.20 if tvc_a is not None else 0.0

            for pc in p_cols:
                raw_p = df.at[idx, pc]
                if pd.isna(raw_p) or not str(raw_p).strip():
                    continue
                p_key = _clean_player_key(raw_p)
                if not p_key or "team" in p_key or "999" in p_key:
                    continue
                acc_key = (team_std, p_key)
                if acc_key not in player_acc:
                    player_acc[acc_key] = {
                        "Team": team_std,
                        "Clean_Name": p_key,
                        "PJ_PBP": 0,
                        "ORB_20": 0.0,
                        "DRB_20": 0.0,
                        "Opp_ORB_20": 0.0,
                        "Opp_DRB_20": 0.0,
                        "TO_20": 0.0,
                        "TOcal_20": 0.0,
                        "Opp_TO_20": 0.0,
                        "Opp_TOcal_20": 0.0,
                    }
                rec = player_acc[acc_key]
                rec["ORB_20"] += v_ro_f
                rec["DRB_20"] += v_rd_f
                rec["Opp_ORB_20"] += v_ro_a
                rec["Opp_DRB_20"] += v_rd_a
                rec["TO_20"] += v_tv_f
                rec["TOcal_20"] += v_tvc_f
                rec["Opp_TO_20"] += v_tv_a
                rec["Opp_TOcal_20"] += v_tvc_a
                if acc_key not in game_seen:
                    rec["PJ_PBP"] += 1
                    game_seen.add(acc_key)

    if not player_acc:
        return pd.DataFrame()

    out = pd.DataFrame(player_acc.values())
    pj = out["PJ_PBP"].replace(0, np.nan)
    for col in ["ORB_20", "DRB_20", "Opp_ORB_20", "Opp_DRB_20", "TO_20", "TOcal_20", "Opp_TO_20", "Opp_TOcal_20"]:
        out[f"{col}_pg"] = (out[col] / pj).fillna(0.0)
    return out