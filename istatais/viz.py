"""
Visualization functions for AIS analysis — driver-side only.

These functions require folium, IPython, matplotlib, requests, and h3.
They should NOT be imported on Spark executors.
"""

import pandas as pd
from datetime import datetime

import h3
import h3.api.numpy_int as h3int

import folium
from folium import plugins
from folium.plugins import TimestampedGeoJson
import requests
import matplotlib.colors as mcolors
import random

from IPython.core.interactiveshell import InteractiveShell
from IPython.display import HTML, display

from .core import compute_haversine_distance

# Notebook display settings — driver-only side effects
InteractiveShell.ast_node_interactivity = "all"
pd.set_option('display.max_rows', 100)
pd.set_option('display.max_columns', 100)
pd.options.mode.chained_assignment = None  # default='warn'


def get_color(cog):
    if (cog >= 0.0) & (cog <= 90.0):
        return "purple"
    elif (cog > 90.0) & (cog <= 180.0):
        return "green"
    elif (cog > 180.0) & (cog <= 270.0):
        return "blue"
    else:
        return "yellow"


def random_color_generator():
    color = random.choice(list(mcolors.CSS4_COLORS.keys()))
    return color


def visualize_hexagons(hexagons, color="red", map_center=None, folium_map=None):
    """
    hexagons is a list of hexcluster. Each hexcluster is a list of hexagons.
    eg. [[hex1, hex2], [hex3, hex4]]
    """
    polylines = []
    lat = []
    lng = []
    for hex in hexagons:
        polygons = h3.h3_set_to_multi_polygon([hex], geo_json=False)
        # flatten polygons into loops.
        outlines = [loop for polygon in polygons for loop in polygon]
        polyline = [outline + [outline[0]] for outline in outlines][0]
        lat.extend(map(lambda v: v[0], polyline))
        lng.extend(map(lambda v: v[1], polyline))
        polylines.append(polyline)

    if map_center is None:
        map_center = [sum(lat) / len(lat), sum(lng) / len(lng)]

    if folium_map is None:
        m = folium.Map(location=[map_center[0], map_center[1]], zoom_start=6, tiles='cartodbpositron')
    else:
        m = folium_map
    for polyline in polylines:
        my_PolyLine = folium.PolyLine(locations=polyline, weight=8, color=color)
        m.add_child(my_PolyLine)
    return m


def visualize_hexagonsDF(hexagons, hexagons_field, hexagons_label, color="red", map_center=None, folium_map=None):
    """
    hexagons is a list of hexcluster. Each hexcluster is a list of hexagons.
    eg. [[hex1, hex2], [hex3, hex4]]
    """
    polylines = []
    labels = []
    lat = []
    lng = []

    for index, row in hexagons.iterrows():
        hex = row[hexagons_field]
        label = str(row[hexagons_label]) + ':' + str(row[hexagons_field])
        labels.append(label)
        polygons = h3.h3_set_to_multi_polygon([hex], geo_json=False)
        # flatten polygons into loops.
        outlines = [loop for polygon in polygons for loop in polygon]
        polyline = [outline + [outline[0]] for outline in outlines][0]
        lat.extend(map(lambda v: v[0], polyline))
        lng.extend(map(lambda v: v[1], polyline))
        polylines.append(polyline)

    if map_center is None:
        map_center = [sum(lat) / len(lat), sum(lng) / len(lng)]

    if folium_map is None:
        m = folium.Map(location=[map_center[0], map_center[1]], zoom_start=6, tiles='cartodbpositron')
    else:
        m = folium_map
    for index, polyline in enumerate(polylines):
        my_PolyLine = folium.PolyLine(locations=polyline, tooltip=labels[index], weight=8, color=color, popup=labels[index])
        m.add_child(my_PolyLine)
    return m


def displayRouteNoPort(pd_df, start_date_filter: datetime = None, end_date_filter: datetime = None):
    if start_date_filter is not None:
        pd_df = pd_df[pd.to_datetime(pd_df['dt_pos_utc']) >= start_date_filter]
    if end_date_filter is not None:
        pd_df = pd_df[pd.to_datetime(pd_df['dt_pos_utc']) < end_date_filter]

    pdmmsi_set = pd_df.sort_values(['imo', 'dt_pos_utc'], ascending=[True, True])
    len(pdmmsi_set)

    center_lat_long = [pd_df["latitude"].mean(), pd_df["longitude"].mean()]
    m = folium.Map(location=[center_lat_long[0], center_lat_long[1]])
    loc_red = []
    loc_green = []
    for index, coord in pdmmsi_set.iterrows():
        if coord['sog'] > 0.1:
            loc_green.append((coord['latitude'], coord['longitude']))
        else:
            loc_red.append((coord['latitude'], coord['longitude']))

    for coord in loc_red:
        folium.Marker(location=[coord[0], coord[1]], fill_color='#43d9de', radius=8).add_to(m)
    folium.PolyLine(loc_green,
                color='green',
                weight=5,
                opacity=0.8).add_to(m)
    display(m)


def trackRoute(pd_df, start_date_filter: datetime = None, end_date_filter: datetime = None, res=8):
    if start_date_filter is not None:
        pd_df = pd_df[pd.to_datetime(pd_df['dt_pos_utc']) >= start_date_filter]
    if end_date_filter is not None:
        pd_df = pd_df[pd.to_datetime(pd_df['dt_pos_utc']) < end_date_filter]

    sp = pd_df.sort_values(['imo', 'dt_pos_utc'], ascending=[True, True])
    len(sp)
    pd_port_ita = get_italian_ports_fitted()

    center_lat_long = [pd_df["latitude"].mean(), pd_df["longitude"].mean()]
    m = visualize_hexagonsDF(hexagons=pd_port_ita, hexagons_field='H3_hex_' + str(res), hexagons_label='UNLocode', color="red", map_center=center_lat_long)
    # Lon, Lat order.
    lines = [
        {
            "coordinates": [[y, x] for x, y in zip(sp['latitude'], sp['longitude'])],
            "dates": [str(row) for row in sp['dt_pos_utc']],
            "color": "blue"
        },
    ]
    features = [
        {
            "type": "Feature",
            "geometry": {
                "type": "LineString",
                "coordinates": line["coordinates"],
            },
            "properties": {
                "times": line["dates"],
                "style": {
                    "color": line["color"],
                    "weight": line["weight"] if "weight" in line else 5,
                },
            },
        }
        for line in lines
    ]
    TimestampedGeoJson(
        {
            "type": "FeatureCollection",
            "features": features,
        },
        period="PT1M",
        add_last_point=True,
    ).add_to(m)
    display(m)


def get_italian_ports_fitted(res=8):
    url = 'https://raw.githubusercontent.com/istat-methodology/istat-ais-lib/main/data/Porti_ITA_fitted_RES_' + str(res) + '.csv'
    porti = pd.read_csv(url, delimiter=';', encoding='ISO-8859-1')
    return porti


def displayITAports(res=8):
    m = visualize_hexagonsDF(hexagons=get_italian_ports_fitted(res), hexagons_field='H3_hex_' + str(res), hexagons_label='UNLocode', color="green")
    display(m)


def displayNO_ITAports(res=8):
    m = visualize_hexagonsDF(hexagons=get_NO_ITA_ports(res), hexagons_field='H3_hex_' + str(res), hexagons_label='UNLocode', color="green")
    display(m)


def get_NO_ITA_ports(res=8):
    url = 'https://raw.githubusercontent.com/istat-methodology/istat-ais-lib/main/data/Porti_WORLD_NO_ITA_K3_RES' + str(res) + '_NO_DUP.csv'
    porti = pd.read_csv(url, delimiter=';', encoding='ISO-8859-1')
    return porti


def displayRoute(pd_df, start_date_filter: datetime = None, end_date_filter: datetime = None, res=8):
    if start_date_filter is not None:
        pd_df = pd_df[pd.to_datetime(pd_df['dt_pos_utc']) >= start_date_filter]
    if end_date_filter is not None:
        pd_df = pd_df[pd.to_datetime(pd_df['dt_pos_utc']) < end_date_filter]

    pdmmsi_set = pd_df.sort_values(['imo', 'dt_pos_utc'], ascending=[True, True])
    len(pdmmsi_set)

    pd_port_ita = get_italian_ports_fitted()

    center_lat_long = [pd_df["latitude"].mean(), pd_df["longitude"].mean()]
    m = visualize_hexagonsDF(hexagons=pd_port_ita, hexagons_field='H3_hex_' + str(res), hexagons_label='UNLocode', color="red", map_center=center_lat_long)

    loc_red = []
    loc_green = []
    for index, coord in pdmmsi_set.iterrows():
        if coord['sog'] > 0.1:
            loc_green.append((coord['latitude'], coord['longitude']))
        else:
            loc_red.append((coord['latitude'], coord['longitude']))

    for coord in loc_red:
        folium.Marker(location=[coord[0], coord[1]], fill_color='#43d9de', radius=8).add_to(m)
    folium.PolyLine(loc_green,
                color='green',
                weight=5,
                opacity=0.8).add_to(m)
    display(m)


def displayRoute_points(pd_df, start_date_filter: datetime = None, end_date_filter: datetime = None, res=8):
    if start_date_filter is not None:
        pd_df = pd_df[pd.to_datetime(pd_df['dt_pos_utc']) >= start_date_filter]
    if end_date_filter is not None:
        pd_df = pd_df[pd.to_datetime(pd_df['dt_pos_utc']) < end_date_filter]

    pdmmsi_set = pd_df.sort_values(['imo', 'dt_pos_utc'], ascending=[True, True])

    pd_port_ita = get_italian_ports_fitted()

    center_lat_long = [pd_df["latitude"].mean(), pd_df["longitude"].mean()]
    m = visualize_hexagonsDF(hexagons=pd_port_ita, hexagons_field='H3_hex_' + str(res), hexagons_label='UNLocode', color="red", map_center=center_lat_long)

    loc_red = []
    loc_green = []

    for index, coord in pdmmsi_set.iterrows():
        if coord['sog'] > 0.1:
            loc_green.append((coord['latitude'], coord['longitude'], coord['sog'], coord['cog'], coord['dt_pos_utc'], coord['heading']))
        else:
            loc_red.append((coord['latitude'], coord['longitude'], coord['sog'], coord['cog'], coord['dt_pos_utc'], coord['heading']))

    for coord in loc_green:
        label = "SOG: " + str(coord[2]) + "; COG: " + str(coord[5]) + "\n\n" + str(coord[4])
        rotation = coord[5]
        folium.RegularPolygonMarker(location=[coord[0], coord[1]], color=get_color(coord[3]), fill='True', number_of_sides=3, radius=10, rotation=rotation, popup=label).add_to(m)

    for coord in loc_red:
        folium.Marker(location=[coord[0], coord[1]], fill_color='#43d9de', color='red', radius=8).add_to(m)

    display(m)


def visualize_polygon(polyline, color):
    polyline.append(polyline[0])
    lat = [p[0] for p in polyline]
    lng = [p[1] for p in polyline]
    m = folium.Map(location=[sum(lat) / len(lat), sum(lng) / len(lng)], zoom_start=13, tiles='cartodbpositron')
    my_PolyLine = folium.PolyLine(locations=polyline, weight=8, color=color)
    m.add_child(my_PolyLine)
    return m


def initializeEnvs(sparkLocal):
    sparkLocal.conf.set("spark.sql.parquet.enableVectorizedReader", "false")
    sparkLocal.conf.set("spark.sql.legacy.setCommandRejectsSparkCoreConfs", "false")
    sparkLocal.conf.set("spark.driver.extraJavaOptions", "-Dio.netty.tryReflectionSetAccessible=true")
    sparkLocal.conf.set("spark.executor.extraJavaOptions", "-Dio.netty.tryReflectionSetAccessible=true")
    sparkLocal.conf.set("spark.kryoserializer.buffer.mb", "128")
    return sparkLocal
