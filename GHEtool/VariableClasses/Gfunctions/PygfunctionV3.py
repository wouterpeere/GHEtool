"""
Interface to pygfunction v3 (package ``pygfunction3``). If you have it, it can be used for tilted borefields.
"""

from typing import Optional

import numpy as np

try:  # pragma: no cover - depends on the environment
    import pygfunction3 as gt3

    HAS_PYGFUNCTION3 = True
    try:
        from pygfunction3.heat_transfer import moving_line_source as _mls3  # noqa: F401

        HAS_PYGFUNCTION3_MFLS = True
    except ImportError:
        HAS_PYGFUNCTION3_MFLS = False
except ImportError:  # pragma: no cover
    gt3 = None
    HAS_PYGFUNCTION3 = False
    HAS_PYGFUNCTION3_MFLS = False

MAX_NODES = 12  # maximum number of nodes per borehole


def use_pygfunction3(borefield, groundwater_flow: bool = False) -> bool:
    """
    True when pygfunction v3 is available for this borefield (with at least one tilted borehole).
    """
    if not HAS_PYGFUNCTION3 or not np.any(np.abs(np.asarray(borefield.tilt)) > 1e-6):
        return False
    return HAS_PYGFUNCTION3_MFLS or not groundwater_flow


def gfunction_pygfunction3(  # pragma: no cover - depends on the environment
    borefield,
    alpha: float,
    time: np.ndarray,
    n_nodes: int = 8,
    u_flow: float = 0.0,
    flow_direction: float = 0.0,
    flow_layers: Optional[list] = None,
) -> np.ndarray:
    """
    g-function (uniform borehole wall temperature) of a pygfunction 2.x Borefield with pygfunction v3.

    Parameters
    ----------
    borefield : pygfunction.borefield.Borefield
        Borefield (pygfunction 2.x object; converted here).
    alpha : float
        Ground thermal diffusivity [m²/s].
    time : np.ndarray
        Increasing time values [s].
    n_nodes : int
        Nodes per borehole (GHEtool's nSegments); capped at MAX_NODES.
    u_flow : float
        Effective groundwater velocity [m/s]; 0 for the FLS.
    flow_direction : float
        Direction the groundwater flows towards [rad], counter-clockwise from the x-axis.
    flow_layers : list, optional
        (depth_top [m], depth_bottom [m], U [m/s], direction [rad]) per layer, when the flow differs between
        the ground layers. Every point of a borehole emits heat with the velocity of the layer it lies in.
        When given, u_flow and flow_direction are not used.

    Returns
    -------
    np.ndarray
        g-function values at ``time``.
    """
    bf3 = gt3.Borefield(
        L=np.asarray(borefield.H, float),
        D=np.asarray(borefield.D, float),
        r_b=np.asarray(borefield.r_b, float),
        p_head=np.column_stack([borefield.x, borefield.y]).astype(float),
        tilt=np.asarray(borefield.tilt, float),
        orientation=np.asarray(borefield.orientation, float),
    )
    options = {'velocity': float(u_flow), 'flow_direction': float(flow_direction)} if u_flow > 0 else {}
    if flow_layers:
        options = {'flow_layers': flow_layers}
    # k_s is only used by the MIFT boundary condition; any positive value works for UBWT
    return np.asarray(
        gt3.g_function(
            bf3,
            np.asarray(time, float),
            alpha,
            1.0,
            gt3.Basis(min(int(n_nodes), MAX_NODES)),
            boundary_condition='UBWT',
            disp=False,
            options=options,
        )
    )
