# Worker-safe functions — always available, no heavy deps
from .core import (
    compute_haversine_distance,
    add_time_distance,
    time_jumps_min_old,
    move_column,
)

# Viz functions — lazy-loaded on first access so workers don't need folium


def __getattr__(name):
    _viz_functions = {
        'displayRoute', 'displayRouteNoPort', 'displayRoute_points',
        'trackRoute', 'visualize_hexagons', 'visualize_hexagonsDF',
        'displayITAports', 'displayNO_ITAports', 'visualize_polygon',
        'get_italian_ports_fitted', 'get_NO_ITA_ports',
        'get_color', 'random_color_generator', 'initializeEnvs',
    }
    if name in _viz_functions:
        from . import viz
        return getattr(viz, name)
    raise AttributeError(f"module 'istatais' has no attribute {name!r}")
