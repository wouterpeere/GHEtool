"""
Tests for the speed-ups that must give the same results as before:
the batched Gauss-Legendre FLS integration in Cylindrical_correction.py, the cached ANN data in GFunction,
the vectorised GFunction._check_borefield and the cached load FFT in Borefield.
"""

import numpy as np
import pygfunction as gt
import pytest
from pygfunction.heat_transfer import (
    finite_line_source_equivalent_boreholes_vectorized,
    finite_line_source_vectorized,
)
from scipy.signal import convolve

import GHEtool.VariableClasses.Cylindrical_correction as cc
from GHEtool import Borefield, GroundConstantTemperature
from GHEtool.Borefield import _convolve_load
from GHEtool.VariableClasses.Gfunctions.CustomGFunction import _time_values
from GHEtool.VariableClasses.Gfunctions.GFunction import GFunction

TIMES = {
    "dense_20y": _time_values(t_max=20 * 8760 * 3600.0),
    "dense_100y": _time_values(),
    "three_pulses": np.array([6 * 3600.0, 730 * 3600.0, 20 * 8760 * 3600.0]),
    "two_points": np.array([3600.0, 100 * 8760 * 3600.0]),
    "one_point": np.array([1e9]),
}
FIELDS = [
    (10, 12, 110.0, 1.0, 6.0, 0.075, 8.75e-7),
    (3, 2, 60.0, 4.0, 4.0, 0.1, 1.5e-6),
    (1, 1, 200.0, 0.0, 6.0, 0.06, 5e-7),
    (10, 10, 300.0, 1.0, 8.0, 0.075, 8.75e-7),
]


def _capture_fls_calls(monkeypatch):
    """Record the arguments the solver passes to the FLS functions (with the original pygfunction functions)."""
    calls = {}

    def eq(time, alpha, dis, wDis, H1, D1, H2, D2, N2):
        calls["eq"] = (time, alpha, dis, wDis, H1, D1, H2, D2, N2)
        return finite_line_source_equivalent_boreholes_vectorized(time, alpha, dis, wDis, H1, D1, H2, D2, N2)

    def self_term(time, alpha, dis, H1, D1, H2, D2):
        calls["self"] = (time, alpha, dis, H1, D1, H2, D2)
        return finite_line_source_vectorized(time, alpha, dis, H1, D1, H2, D2)

    monkeypatch.setattr(cc, "_fls_equivalent_boreholes_fast", eq)
    monkeypatch.setattr(cc, "_fls_self_fast", self_term)
    return calls


@pytest.mark.parametrize("field", FIELDS)
@pytest.mark.parametrize("times", list(TIMES))
@pytest.mark.parametrize("cylindrical_correction", [False, True])
def test_fast_fls_equals_quad_vec(monkeypatch, field, times, cylindrical_correction):
    n1, n2, H, D, B, r_b, alpha = field
    calls = _capture_fls_calls(monkeypatch)
    borefield = gt.borefield.Borefield.rectangle_field(n1, n2, B, B, H, D, r_b)
    gt.gfunction.gFunction(
        borefield,
        alpha,
        TIMES[times],
        options={"method": "equivalent", "cylindrical_correction": cylindrical_correction},
        method="equivalent",
    )
    monkeypatch.undo()

    if "eq" in calls:
        ref = finite_line_source_equivalent_boreholes_vectorized(*calls["eq"])
        fast = cc._fls_equivalent_boreholes_fast(*calls["eq"])
        assert fast.shape == ref.shape
        if ref.size:
            assert np.max(np.abs(fast - ref)) <= 1e-12 * np.max(np.abs(ref))
    ref = finite_line_source_vectorized(*calls["self"])
    fast = cc._fls_self_fast(*calls["self"])
    assert fast.shape == ref.shape
    assert np.max(np.abs(fast - ref)) <= 1e-12 * np.max(np.abs(ref))


def test_gfunction_unchanged():
    borefield = gt.borefield.Borefield.rectangle_field(10, 12, 6, 6, 110, 1, 0.075)
    time = TIMES["dense_20y"]
    fast = gt.gfunction.gFunction(borefield, 8.75e-7, time, options={"method": "equivalent"}, method="equivalent").gFunc
    # reference with the approximation flag path disabled and pygfunction's own quad_vec integrals
    original_eq, original_self = cc._fls_equivalent_boreholes_fast, cc._fls_self_fast
    try:
        cc._fls_equivalent_boreholes_fast = finite_line_source_equivalent_boreholes_vectorized
        cc._fls_self_fast = lambda time, alpha, dis, H1, D1, H2, D2: finite_line_source_vectorized(
            time, alpha, dis, H1, D1, H2, D2
        )
        ref = gt.gfunction.gFunction(
            borefield, 8.75e-7, time, options={"method": "equivalent"}, method="equivalent"
        ).gFunc
    finally:
        cc._fls_equivalent_boreholes_fast, cc._fls_self_fast = original_eq, original_self
    assert np.allclose(fast, ref, rtol=1e-12, atol=0)


def test_ann_data_loaded_once():
    a = GFunction()
    b = GFunction()
    assert a.model_weights is b.model_weights
    assert a._g_store is b._g_store
    assert len(a.model_weights) == 5 and all(len(w) == 6 for w in a.model_weights.values())


def test_check_borefield_vectorised():
    g = GFunction()
    field = gt.borefield.Borefield.rectangle_field(4, 3, 6, 6, 100, 1, 0.075)
    g.borefield = field
    assert g._check_borefield(gt.borefield.Borefield.rectangle_field(4, 3, 6, 6, 150, 1, 0.075))
    assert not g._check_borefield(gt.borefield.Borefield.rectangle_field(4, 3, 6, 7, 100, 1, 0.075))
    assert not g._check_borefield(gt.borefield.Borefield.rectangle_field(4, 3, 6, 6, 100, 2, 0.075))
    assert not g._check_borefield(gt.borefield.Borefield.rectangle_field(4, 3, 6, 6, 100, 1, 0.07))
    assert not g._check_borefield(gt.borefield.Borefield.rectangle_field(3, 3, 6, 6, 100, 1, 0.075))


def test_convolve_load_equals_scipy():
    rng = np.random.default_rng(2)
    for n in (240, 175200):
        load, kernel = rng.normal(size=n), rng.random(n)
        ref = convolve(load, kernel)
        assert np.max(np.abs(_convolve_load(load, kernel) - ref)) <= 1e-12 * np.max(np.abs(ref))
        # second call uses the cached FFT of the load
        kernel2 = rng.random(n)
        ref2 = convolve(load, kernel2)
        assert np.max(np.abs(_convolve_load(load, kernel2) - ref2)) <= 1e-12 * np.max(np.abs(ref2))


def test_ann_data_not_loaded_without_ann():
    GFunction._load_ann_data.cache_clear()
    borefield = Borefield()
    borefield.create_rectangular_borefield(4, 3, 6, 6, 100, 1, 0.075)
    borefield.ground_data = GroundConstantTemperature(3, 10)
    borefield.gfunction([3600.0, 3600.0 * 8760])
    assert GFunction._load_ann_data.cache_info().currsize == 0


def test_ann_data_loaded_once_when_ann_is_used():
    GFunction._load_ann_data.cache_clear()
    borefield = Borefield()
    borefield.create_rectangular_borefield(4, 3, 6, 6, 100, 1, 0.075)
    borefield.set_options_gfunction_calculation({"method": "equivalent"})
    gfunc = GFunction()
    gfunc.calculate(
        [3600.0, 3600.0 * 8760],
        borefield.borefield,
        1e-6,
        use_neural_network=True,
        borefield_description={"N_1": 4, "N_2": 3, "B_1": 6, "B_2": 6, "type": 3},
    )
    assert GFunction._load_ann_data.cache_info().currsize == 1
    assert GFunction._load_ann_data.cache_info().misses == 1
    GFunction().calculate(
        [3600.0, 3600.0 * 8760],
        borefield.borefield,
        1e-6,
        use_neural_network=True,
        borefield_description={"N_1": 4, "N_2": 3, "B_1": 6, "B_2": 6, "type": 3},
    )
    assert GFunction._load_ann_data.cache_info().misses == 1
