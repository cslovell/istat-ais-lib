"""
Worker-safe core functions for AIS analysis.

These functions depend only on math, pandas, and numpy — no visualization
libraries required.  Safe to import on Spark executors.
"""

import math
import numpy as np
import pandas as pd


def compute_haversine_distance(lat1, long1, lat2, long2):
    """Great-circle distance between two points in km."""
    R = 6371.0  # radius of the Earth in km

    lat1_rad = math.radians(lat1)
    long1_rad = math.radians(long1)
    lat2_rad = math.radians(lat2)
    long2_rad = math.radians(long2)

    dlon = long2_rad - long1_rad
    dlat = lat2_rad - lat1_rad

    a = math.sin(dlat / 2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon / 2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    distance = R * c
    return distance


def move_column(df, col_name, new_col_position):
    """Move a DataFrame column to a new position (in-place)."""
    col_position = df.columns.get_loc(col_name)

    # if col_name is already in the new_col_position we want it to be, leave it as it is
    if col_position != new_col_position:
        target_col = df.pop(col_name)
        df.insert(new_col_position, target_col.name, target_col)


MAX_TIME_MIN = 60


def add_time_distance(df):
    """
    Enrich AIS position data with inter-position time, distance, and speed.

    Adds columns: DT_sec, DT_min, Dist_km, Spd_kmh.
    """
    if 'Dist_km' not in df.columns:

        new_col = ['mmsi', 'imo', 'callsign', 'latitude', 'longitude', 'vessel_name', 'dt_pos_utc', 'sog', 'cog', 'nav_status',
            'flag_code', 'destination', 'H3_int_index_8', 'gt', 'shipType', 'NT', 'DWT', 'StatCode5', 'TEU', 'speedMax', 'cod_Eurostat']

        df = df[new_col].copy()

        # Make sure the 'dt_pos_utc' is in TIME format
        df['dt_pos_utc'] = pd.to_datetime(df['dt_pos_utc'])

        # Sort time movement in correct time order, keep the old index
        df = df.sort_values('dt_pos_utc').reset_index().rename(columns={'index': 'old_ind'})

    # Compute time passed at each position
    Diff = df['dt_pos_utc'].diff().shift(-1)

    Diff_sec = Diff.dt.total_seconds().round(0)
    Diff_min = (Diff.dt.total_seconds() / 60).round(3)

    df_ship = df.copy()

    df_ship['DT_sec'] = Diff_sec
    df_ship['DT_min'] = Diff_min

    # Place those columns after 'dt_pos_utc'
    time_col_position = df_ship.columns.get_loc('dt_pos_utc')
    move_column(df_ship, 'DT_sec', time_col_position + 1)
    move_column(df_ship, 'DT_min', time_col_position + 2)

    # Compute distance — place subsequent long and lat in the same row
    df_ship['Long_2'] = df_ship['longitude'].shift(-1)
    df_ship['Lat_2'] = df_ship['latitude'].shift(-1)

    def compute_distance(row):
        return compute_haversine_distance(row['latitude'], row['longitude'], row['Lat_2'], row['Long_2'])

    df_ship['Dist_km'] = df_ship.apply(compute_distance, axis=1).round(4)
    move_column(df_ship, 'Dist_km', df_ship.columns.get_loc('DT_min') + 1)

    df_ship['Spd_kmh'] = 3600 * (df_ship['Dist_km'] / df_ship['DT_sec']).round(4)
    move_column(df_ship, 'Spd_kmh', df_ship.columns.get_loc('Dist_km') + 1)

    df_ship.drop(['Long_2', 'Lat_2'], axis=1, inplace=True)

    return df_ship


def time_jumps_min_old(df):
    """
    Detect vessel disappearances — periods where a ship goes dark for longer
    than MAX_TIME_MIN minutes and reappears at suspiciously low speed.

    Returns a single-row DataFrame with columns: mmsi, imo, shipType, n_disappear.
    """
    print('**time_jumps_min')
    df_imo = df['imo'].unique()
    imo = df_imo[0]

    df_mmsi = df['mmsi'].unique()
    mmsi = df_mmsi[0]

    df_shipType = df['shipType'].unique()
    shipType = df_shipType[0]

    # Too short a time causes huge output,
    # the function is meant to find big delays
    if MAX_TIME_MIN <= 20:
        print('Chose a Bigger time')
        return

    # Add Time passed between each position (DT_sec)
    # Add Distance travelled (Dist_km)

    ship_td = add_time_distance(df)

    min_speed = 15

    # Check if time delay is greater than max_time, Saves indices of those occurrences

    time_delay_indeces = []
    result_df = pd.DataFrame({'mmsi': pd.Series(dtype='int'),
                   'imo': pd.Series(dtype='int'),
                   'shipType': pd.Series(dtype='str'),
                   'n_disappear': pd.Series(dtype='int')})

    n_disappear = int(len(time_delay_indeces) / 2)

    if (ship_td['DT_min'] > MAX_TIME_MIN).any():
        mask_disappear_slow = (ship_td['DT_min'] > MAX_TIME_MIN) & (ship_td['Spd_kmh'] < min_speed) & (ship_td['Spd_kmh'] > 0.1)
        mask_disappear_slow = mask_disappear_slow | mask_disappear_slow.shift(+1)

        ship_td_disappear_and_slow = ship_td.loc[mask_disappear_slow]

        delays_indeces_new = ship_td_disappear_and_slow.index
        delays_indeces_old = ship_td.iloc[delays_indeces_new]['old_ind'].values

        time_delay_indeces = delays_indeces_old.tolist()
        n_disappear = int(len(time_delay_indeces) / 2)

        new_row = {'mmsi': mmsi, 'imo': imo, 'shipType': shipType, 'n_disappear': n_disappear}
        result_df = pd.concat([result_df, pd.DataFrame([new_row])], ignore_index=True)
        return result_df
    else:
        print('**Good, No Delays')

    new_row = {'mmsi': mmsi, 'imo': imo, 'shipType': shipType, 'n_disappear': n_disappear}
    result_df = pd.concat([result_df, pd.DataFrame([new_row])], ignore_index=True)
    return result_df
