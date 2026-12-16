"""
This file contains the test for the efficiency data
"""

import matplotlib.pyplot as plt
import pytest

import numpy as np

from GHEtool import FOLDER
from GHEtool.VariableClasses.Efficiency import *
from GHEtool.VariableClasses.Efficiency._Efficiency import (
    plot_heat_pump_envelope,
    combine_n_heat_pumps,
    _find_optimal_heat_pump_configuration,
)

from GHEtool.VariableClasses.Efficiency.COPNonModulating import _cop_carnot
from GHEtool.VariableClasses.Efficiency.EERNonModulating import _eer_carnot

points_HP300 = np.array(
    [
        [-4.5, 32.5, 53.6],
        [-4.5, 32.5, 39.8],
        [-4.5, 32.5, 23.2],
        [-1.5, 32.5, 58.7],
        [-1.5, 32.5, 43.7],
        [-1.5, 32.5, 25.5],
        [3.5, 32.5, 67.9],
        [3.5, 32.5, 50.7],
        [3.5, 32.5, 29.6],
        [8.5, 32.5, 77.6],
        [8.5, 32.5, 58.3],
        [8.5, 32.5, 33.9],
        [11.5, 32.5, 83.9],
        [11.5, 32.5, 62.9],
        [11.5, 32.5, 36.6],
    ]
)
points_HP3 = np.array([[i[0], i[2]] for i in points_HP300])
eff_HP300 = np.array(
    [
        3.86,
        4.28,
        3.93,
        4.08,
        4.60,
        4.18,
        4.53,
        5.12,
        4.70,
        5.04,
        5.72,
        5.30,
        5.41,
        6.17,
        5.63,
    ]
)
points_HP300_new = np.array(
    [
        [-1.5, 32.5, 58.7],
        [-1.5, 32.5, 43.7],
        [-1.5, 32.5, 25.5],
        [3.5, 32.5, 67.9],
        [3.5, 32.5, 50.7],
        [3.5, 32.5, 29.6],
        [8.5, 32.5, 77.6],
        [8.5, 32.5, 58.3],
        [8.5, 32.5, 33.9],
        [11.5, 32.5, 83.9],
        [11.5, 32.5, 62.9],
        [11.5, 32.5, 36.6],
    ]
)
eff_HP300_new = np.array(
    [
        4.08,
        4.60,
        4.18,
        4.53,
        5.12,
        4.70,
        5.04,
        5.72,
        5.30,
        5.41,
        6.17,
        5.63,
    ]
)
points_HP400 = np.array(
    [
        [-4.5, 32.5, 67.2],
        [-4.5, 32.5, 49.9],
        [-4.5, 32.5, 29.1],
        [-1.5, 32.5, 73.7],
        [-1.5, 32.5, 54.8],
        [-1.5, 32.5, 32.0],
        [3.5, 32.5, 85.2],
        [3.5, 32.5, 63.5],
        [3.5, 32.5, 37.2],
        [8.5, 32.5, 97.7],
        [8.5, 32.5, 73.1],
        [8.5, 32.5, 42.7],
        [11.5, 32.5, 105.7],
        [11.5, 32.5, 79.0],
        [11.5, 32.5, 46.0],
    ]
)
points_HP4 = np.array([[i[0], i[2]] for i in points_HP400])

eff_HP400 = np.array(
    [
        3.91,
        4.38,
        3.99,
        4.14,
        4.64,
        4.27,
        4.58,
        5.16,
        4.77,
        5.12,
        5.80,
        5.34,
        5.51,
        6.22,
        5.75,
    ]
)
points_HP500 = np.array(
    [
        [-4.5, 32.5, 84.7],
        [-4.5, 32.5, 66.3],
        [-4.5, 32.5, 38.6],
        [-1.5, 32.5, 93.0],
        [-1.5, 32.5, 72.9],
        [-1.5, 32.5, 42.4],
        [3.5, 32.5, 107.8],
        [3.5, 32.5, 84.6],
        [3.5, 32.5, 49.4],
        [8.5, 32.5, 123.5],
        [8.5, 32.5, 97.4],
        [8.5, 32.5, 56.9],
        [11.5, 32.5, 133.2],
        [11.5, 32.5, 105.4],
        [11.5, 32.5, 61.4],
    ]
)
points_HP5 = np.array([[i[0], i[2]] for i in points_HP500])

eff_HP500 = np.array(
    [
        3.87,
        4.12,
        3.78,
        4.12,
        4.39,
        4.04,
        4.57,
        4.89,
        4.49,
        5.10,
        5.50,
        5.08,
        5.48,
        5.92,
        5.48,
    ]
)


def test_SCOP():
    scop = SCOP(50)
    assert scop.get_SCOP(12, test=5) == 50
    assert scop.get_COP(12, test=5) == 50
    with pytest.raises(ValueError):
        SCOP(0)


def test_SEER():
    seer = SEER(50)
    assert seer.get_SEER(12, test=5) == 50
    assert seer._get_max_power() == 1e16
    assert seer.get_EER(12, test=5) == 50
    with pytest.raises(ValueError):
        SEER(0)


def test_COP_error():
    with pytest.raises(ValueError):
        COP(np.array([-3, 4, 6]), np.array([5, 15, 6]))
    with pytest.raises(ValueError):
        COP(np.array([3, 4, 6]), np.array([5, 10]))
    with pytest.raises(ValueError):  # no efficiencies equal or smaller than 0
        COP(np.array([0, 4, 6]), np.array([5, 10, 15]), part_load=True)


def test_COP_basic():
    cop_basic = COP(np.array([3, 4, 6]), np.array([5, 10, 15]))
    assert not cop_basic._has_secondary
    assert not cop_basic._has_part_load

    assert cop_basic.get_COP(5) == 3
    assert np.array_equal(cop_basic.get_COP(np.array([7.5, 10])), np.array([3.5, 4]))
    assert np.array_equal(cop_basic.get_COP(np.array([7.5, 10, 0])), np.array([3.5, 4, 3]))

    assert np.array_equal(cop_basic.get_COP(np.array([7.5, 10]), secondary_temperature=5), np.array([3.5, 4]))
    assert np.array_equal(
        cop_basic.get_COP(np.array([7.5, 10, 0]), secondary_temperature=np.array([5, 6])), np.array([3.5, 4, 3])
    )

    assert np.array_equal(cop_basic.get_COP(np.array([7.5, 10]), power=5), np.array([3.5, 4]))
    assert np.array_equal(cop_basic.get_COP(np.array([7.5, 10, 0]), power=np.array([5, 6])), np.array([3.5, 4, 3]))
    assert np.allclose(cop_basic._get_max_power(np.array([1, 1.5, 2, 2.5, 3])), 1e16)


def test_COP_secondary():
    cop_sec = COP(np.array([1, 2, 2, 4]), np.array([[1.5, 2.5], [2.5, 2.5], [1.5, 4.5], [2.5, 4.5]]), secondary=True)
    assert cop_sec._has_secondary
    assert not cop_sec._has_part_load

    with pytest.raises(ValueError):
        assert cop_sec.get_COP(5) == 3

    assert cop_sec.get_COP(1.5, 3.5) == 1.5
    assert np.array_equal(cop_sec.get_COP(np.array([1.5, 2]), np.array([3, 4])), np.array([1.25, 2.625]))
    assert np.array_equal(cop_sec.get_COP(np.array([1.5, 3]), np.array([3, 4])), np.array([1.25, 3.5]))

    assert cop_sec.get_COP(1.5, 3.5, 1) == 1.5
    assert np.array_equal(cop_sec.get_COP(np.array([1.5, 2]), np.array([3, 4]), 1), np.array([1.25, 2.625]))
    assert np.array_equal(
        cop_sec.get_COP(np.array([1.5, 3]), np.array([3, 4]), np.array([1, 2])), np.array([1.25, 3.5])
    )
    assert np.array_equal(cop_sec.get_COP(1.5, np.array([2.5, 4.5])), np.array([1, 2]))
    assert np.allclose(cop_sec._get_max_power(np.array([1, 1.5, 2, 2.5, 3])), 1e16)
    assert np.allclose(cop_sec._get_min_power(np.array([1, 1.5, 2, 2.5, 3])), 1e16)


def test_COP_part_load():
    cop_part = COP(np.array([1, 2, 2, 4]), np.array([[1.5, 2.5], [2.5, 2.5], [1.5, 4.5], [2.5, 4.5]]), part_load=True)
    assert cop_part._has_part_load
    assert not cop_part._has_secondary

    with pytest.raises(ValueError):
        assert cop_part.get_COP(5) == 3

    assert cop_part.get_COP(1.5, power=3.5) == 1.5
    assert cop_part.get_COP(1.5, power=5.5) == 2

    assert np.array_equal(cop_part.get_COP(np.array([1.5, 2]), power=np.array([3, 4])), np.array([1.25, 2.625]))
    assert np.array_equal(cop_part.get_COP(np.array([1.5, 3]), power=np.array([3, 4])), np.array([1.25, 3.5]))

    assert cop_part.get_COP(1.5, secondary_temperature=1, power=3.5) == 1.5
    assert np.array_equal(
        cop_part.get_COP(np.array([1.5, 2]), power=np.array([3, 4]), secondary_temperature=1), np.array([1.25, 2.625])
    )
    assert np.array_equal(
        cop_part.get_COP(np.array([1.5, 3]), power=np.array([3, 4]), secondary_temperature=np.array([1, 2])),
        np.array([1.25, 3.5]),
    )
    assert np.array_equal(cop_part.get_COP(1.5, power=np.array([2.5, 4.5])), np.array([1, 2]))

    assert cop_part._get_max_power(1.5) == 4.5
    assert cop_part._get_max_power(1) == 4.5
    cop_part = COP(np.array([1, 2, 2, 4]), np.array([[1.5, 2.5], [2.5, 2.5], [1.5, 4.5], [2.5, 5.5]]), part_load=True)
    assert np.allclose(cop_part._get_max_power(np.array([1, 1.5, 2, 2.5, 3])), [4.5, 4.5, 5, 5.5, 5.5])


def test_COP_part_load_real():
    cop = COP(
        np.array(
            [
                4.42,
                5.21,
                6.04,
                7.52,
                9.5,
                3.99,
                4.58,
                5.21,
                6.02,
                6.83,
                3.86,
                4.39,
                4.97,
                5.62,
                6.19,
                3.8,
                4.3,
                4.86,
                5.44,
                5.9,
                3.76,
                4.25,
                4.79,
                5.34,
                5.74,
            ]
        ),
        np.array(
            [
                [-5, 1.06],
                [0, 1.25],
                [5, 1.45],
                [10, 1.66],
                [15, 1.9],
                [-5, 2.05],
                [0, 2.42],
                [5, 2.81],
                [10, 3.2],
                [15, 3.54],
                [-5, 3.05],
                [0, 3.6],
                [5, 4.17],
                [10, 4.73],
                [15, 5.18],
                [-5, 4.04],
                [0, 4.77],
                [5, 5.54],
                [10, 6.27],
                [15, 6.82],
                [-5, 5.03],
                [0, 5.95],
                [5, 6.9],
                [10, 7.81],
                [15, 8.46],
            ]
        ),
        part_load=True,
    )
    assert np.isclose(cop.get_COP(0, power=1.25), 5.21)
    assert np.allclose(cop.get_COP(np.array([0, 5]), power=np.array([1.25, 1.45])), [5.21, 6.04])
    assert np.allclose(cop._get_max_power(np.array([0, 5])), [5.95, 6.9])


def test_COP_full():
    cop_full = COP(
        np.array([1, 2, 2, 4, 2, 4, 4, 8, 10]),
        np.array(
            [
                [1.5, 2.5, 4.5],
                [2.5, 2.5, 4.5],
                [1.5, 4.5, 4.5],
                [2.5, 4.5, 4.5],
                [1.5, 2.5, 8.5],
                [2.5, 2.5, 8.5],
                [1.5, 4.5, 8.5],
                [2.5, 4.5, 8.5],
                [2.5, 5.5, 10.5],
            ]
        ),
        secondary=True,
        part_load=True,
    )

    assert cop_full._has_part_load
    assert cop_full._has_secondary

    with pytest.raises(ValueError):
        assert cop_full.get_COP(5, 3) == 3
    cop_full._default_secondary_temperature = 2.5
    assert cop_full.get_COP(2, 2.5, 4.5) == 1.5
    assert cop_full.get_COP(1.5, 2.5, 8.5) == 2
    assert cop_full.get_COP(1.5, power=8.5) == 2
    cop_full._default_secondary_temperature = 6
    assert cop_full.get_COP(1.5, power=8.5) == 4
    cop_full._default_secondary_temperature = -6
    assert cop_full.get_COP(1.5, power=8.5) == 2
    assert cop_full.get_COP(1.5, 4.5, 8.5) == 4
    assert cop_full.get_COP(1.5, 3.5, 8.5) == 3
    assert np.array_equal(
        cop_full.get_COP(np.array([2, 2.5]), np.array([3.5, 3.5]), np.array([6.5, 8])), np.array([3.375, 5.625])
    )
    assert np.array_equal(
        cop_full.get_COP(np.array([2, 2.5, 5]), np.array([3.5, 3.5, 3.5]), np.array([6.5, 8, 8])),
        np.array([3.375, 5.625, 5.625]),
    )
    assert np.array_equal(
        cop_full.get_COP(1.5, secondary_temperature=np.array([2.5, 4.5]), power=4.5), np.array([1, 2])
    )
    cop_full._default_secondary_temperature = None
    with pytest.raises(ValueError):
        assert cop_full._get_max_power(1.5)
    with pytest.raises(ValueError):
        assert cop_full._get_min_power(1.5)
    assert cop_full._get_max_power(1.5, 4.5) == 8.5
    assert cop_full._get_min_power(1.5, 4.5) == 4.5

    cop_full = COP(
        np.array([1, 2, 2, 4, 2, 4, 4, 8]),
        np.array(
            [
                [1.5, 2.5, 4.5],
                [2.5, 2.5, 4.5],
                [1.5, 4.5, 3.5],
                [2.5, 4.5, 5.5],
                [1.5, 2.5, 8.5],
                [2.5, 2.5, 10.5],
                [1.5, 4.5, 7.5],
                [2.5, 4.5, 9.5],
            ]
        ),
        secondary=True,
        part_load=True,
    )
    assert np.allclose(
        cop_full._get_max_power(np.array([1.5, 1.5, 2.5, 2.5]), np.array([2.5, 4.5, 2.5, 4.5])), [8.5, 7.5, 10.5, 9.5]
    )


def test_COP_full_case_2():
    cop = COP(
        np.array(
            [
                3.86,
                4.28,
                3.93,
                4.08,
                4.6,
                4.18,
                4.53,
                5.12,
                4.7,
                5.04,
                5.72,
                5.3,
                5.41,
                6.17,
                5.63,
                2.53,
                2.89,
                2.52,
                2.88,
                3.02,
                2.68,
                3.14,
                3.25,
                2.89,
                3.61,
                3.52,
                3.12,
                3.83,
                3.68,
                3.32,
            ]
        ),
        np.array(
            [
                [-4.5, 32.5, 53.6],
                [-4.5, 32.5, 39.8],
                [-4.5, 32.5, 23.2],
                [-1.5, 32.5, 58.7],
                [-1.5, 32.5, 43.7],
                [-1.5, 32.5, 25.5],
                [3.5, 32.5, 67.9],
                [3.5, 32.5, 50.7],
                [3.5, 32.5, 29.6],
                [8.5, 32.5, 77.6],
                [8.5, 32.5, 58.3],
                [8.5, 32.5, 33.9],
                [11.5, 32.5, 83.9],
                [11.5, 32.5, 62.9],
                [11.5, 32.5, 36.6],
                [-4.5, 52.5, 44.8],
                [-4.5, 52.5, 34.1],
                [-4.5, 52.5, 18.9],
                [-1.5, 52.5, 49.3],
                [-1.5, 52.5, 37.4],
                [-1.5, 52.5, 20.9],
                [3.5, 52.5, 57.2],
                [3.5, 52.5, 43.2],
                [3.5, 52.5, 24.3],
                [8.5, 52.5, 62.5],
                [8.5, 52.5, 49.7],
                [8.5, 52.5, 28.1],
                [11.5, 52.5, 67.8],
                [11.5, 52.5, 53.7],
                [11.5, 52.5, 30.5],
            ]
        ),
        secondary=True,
        part_load=True,
        default_secondary_temperature=32.5,
    )
    assert cop.get_COP(-4.5, power=53.6) == 3.86
    assert cop.get_COP(-4.5, power=39.8) == 4.28
    assert cop.get_COP(-4.5, power=23.2) == 3.93
    assert cop.get_COP(8.5, power=33.9) == 5.3
    assert cop.get_COP(8.5, power=20) == 5.3


def test_COP_full_case_3():
    points_HP500 = np.array(
        [
            [-4.5, 32.5, 84.7],
            [-4.5, 32.5, 66.3],
            [-4.5, 32.5, 38.6],
            [-1.5, 32.5, 93.0],
            [-1.5, 32.5, 72.9],
            [-1.5, 32.5, 42.4],
            [3.5, 32.5, 107.8],
            [3.5, 32.5, 84.6],
            [3.5, 32.5, 49.4],
            [8.5, 32.5, 123.5],
            [8.5, 32.5, 97.4],
            [8.5, 32.5, 56.9],
            [11.5, 32.5, 133.2],
            [11.5, 32.5, 105.4],
            [11.5, 32.5, 61.4],
        ]
    )
    eff_HP500 = np.array(
        [
            3.87,
            4.12,
            3.78,
            4.12,
            4.39,
            4.04,
            4.57,
            4.89,
            4.49,
            5.10,
            5.50,
            5.08,
            5.48,
            5.92,
            5.48,
        ]
    )
    COP(eff_HP500, coordinates=points_HP500, secondary=True, part_load=True)


def test_COP_full_not_all_secondary_load():
    cop_full = COP(
        np.array([1, 2, 2, 4, 2, 4, 4, 8, 10]),
        np.array(
            [
                [1.5, 2.5, 4.5],
                [2.5, 2.5, 4.5],
                [1.5, 4.5, 4.5],
                [2.5, 4.5, 4.5],
                [1.5, 2.5, 8.5],
                [2.5, 2.5, 8.5],
                [1.5, 4.5, 8.5],
                [2.5, 4.5, 8.5],
                [2.5, 5.5, 10.5],
            ]
        ),
        secondary=True,
        part_load=True,
        default_secondary_temperature=2.5,
    )
    assert cop_full.get_COP(1.5, power=8.5) == 2
    assert cop_full.get_COP(2.5, 5.5, 10.5) == 10
    assert cop_full._get_max_power(2.5, 4.5, power=8.5) == 8.5
    assert cop_full._get_max_power(2.5, 5.5, power=10.5) == 10.5
    assert cop_full._get_max_power(1.5, 4.5) == 8.5
    assert cop_full._get_min_power(2.5, 4.5, power=8.5) == 4.5
    assert cop_full._get_min_power(2.5, 5.5, power=10.5) == 10.5
    assert cop_full._get_min_power(1.5, 4.5) == 4.5
    assert cop_full.get_COP(1.5, 4.5, power=8.5) == 4
    assert cop_full.get_COP(1.5, 4.5, power=10.5) == 4
    assert cop_full.get_COP(2.5, 5.5, power=10.5) == 10
    assert cop_full.get_COP(2.5, 5.5, power=8.5) == 10
    assert cop_full.get_COP(1.5, 5.5, power=10.5) == 4


def test_COP_get_SCOP():
    cop_full = COP(
        np.array([1, 2, 2, 4, 2, 4, 4, 8]),
        np.array(
            [
                [1.5, 2.5, 0],
                [2.5, 2.5, 0],
                [1.5, 4.5, 0],
                [2.5, 4.5, 0],
                [1.5, 2.5, 10],
                [2.5, 2.5, 10],
                [1.5, 4.5, 10],
                [2.5, 4.5, 10],
            ]
        ),
        secondary=True,
        part_load=True,
    )

    with pytest.raises(ValueError):
        cop_full.get_SCOP([10, 5], [2, 3, 4])

    assert np.isclose(cop_full.get_SCOP([10, 10], [1.5, 2.5], [2.5, 2.5]), 16 / 6)
    assert np.isclose(cop_full.get_SCOP([10, 5], [1.5, 2.5], [2.5, 2.5]), 45 / 20)


def test_error_EER():
    with pytest.raises(ValueError):
        EER(np.array([3, 4, 6]), np.array([5, 15]))
    with pytest.raises(ValueError):
        EER(np.array([3, 4, 6]), np.array([5, 10, 15]), True, True)
    with pytest.raises(ValueError):  # no efficiencies equal or smaller than 0
        EER(np.array([0, 4, 6]), np.array([5, 10, 15]))


def test_EER_basic():
    eer_basic = EER(np.array([3, 4, 6]), np.array([5, 10, 15]))
    assert not eer_basic._has_secondary
    assert not eer_basic._has_part_load

    assert eer_basic.get_EER(5) == 3
    assert np.array_equal(eer_basic.get_EER(np.array([7.5, 10])), np.array([3.5, 4]))
    assert np.array_equal(eer_basic.get_EER(np.array([7.5, 10, 0])), np.array([3.5, 4, 3]))

    assert np.array_equal(eer_basic.get_EER(np.array([7.5, 10]), secondary_temperature=5), np.array([3.5, 4]))
    assert np.array_equal(
        eer_basic.get_EER(np.array([7.5, 10, 0]), secondary_temperature=np.array([5, 6])), np.array([3.5, 4, 3])
    )

    assert np.array_equal(eer_basic.get_EER(np.array([7.5, 10]), power=5), np.array([3.5, 4]))
    assert np.array_equal(eer_basic.get_EER(np.array([7.5, 10, 0]), power=np.array([5, 6])), np.array([3.5, 4, 3]))


def test_EER_secondary():
    eer_sec = EER(np.array([1, 2, 2, 4]), np.array([[1.5, 2.5], [2.5, 2.5], [1.5, 4.5], [2.5, 4.5]]), secondary=True)
    assert eer_sec._has_secondary
    assert not eer_sec._has_part_load

    with pytest.raises(ValueError):
        assert eer_sec.get_EER(5) == 3

    assert eer_sec.get_EER(1.5, 3.5) == 1.5
    assert np.array_equal(eer_sec.get_EER(np.array([1.5, 2]), np.array([3, 4])), np.array([1.25, 2.625]))
    assert np.array_equal(eer_sec.get_EER(np.array([1.5, 3]), np.array([3, 4])), np.array([1.25, 3.5]))

    assert eer_sec.get_EER(1.5, 3.5, 1) == 1.5
    assert np.array_equal(eer_sec.get_EER(np.array([1.5, 2]), np.array([3, 4]), 1), np.array([1.25, 2.625]))
    assert np.array_equal(
        eer_sec.get_EER(np.array([1.5, 3]), np.array([3, 4]), np.array([1, 2])), np.array([1.25, 3.5])
    )
    assert np.array_equal(eer_sec.get_EER(1.5, np.array([2.5, 4.5])), np.array([1, 2]))


def test_EER_part_load():
    eer_part = EER(np.array([1, 2, 2, 4]), np.array([[1.5, 2.5], [2.5, 2.5], [1.5, 4.5], [2.5, 4.5]]), part_load=True)
    assert eer_part._has_part_load
    assert not eer_part._has_secondary

    with pytest.raises(ValueError):
        assert eer_part.get_EER(5) == 3

    assert eer_part.get_EER(1.5, power=3.5) == 1.5
    assert np.array_equal(eer_part.get_EER(np.array([1.5, 2]), power=np.array([3, 4])), np.array([1.25, 2.625]))
    assert np.array_equal(eer_part.get_EER(np.array([1.5, 3]), power=np.array([3, 4])), np.array([1.25, 3.5]))

    assert eer_part.get_EER(1.5, secondary_temperature=1, power=3.5) == 1.5
    assert np.array_equal(
        eer_part.get_EER(np.array([1.5, 2]), power=np.array([3, 4]), secondary_temperature=1), np.array([1.25, 2.625])
    )
    assert np.array_equal(
        eer_part.get_EER(np.array([1.5, 3]), power=np.array([3, 4]), secondary_temperature=np.array([1, 2])),
        np.array([1.25, 3.5]),
    )
    assert np.array_equal(eer_part.get_EER(1.5, power=np.array([2.5, 4.5])), np.array([1, 2]))


def test_EER_full():
    eer_full = EER(
        np.array([1, 2, 2, 4, 2, 4, 4, 8]),
        np.array(
            [
                [1.5, 2.5, 4.5],
                [2.5, 2.5, 4.5],
                [1.5, 4.5, 4.5],
                [2.5, 4.5, 4.5],
                [1.5, 2.5, 8.5],
                [2.5, 2.5, 8.5],
                [1.5, 4.5, 8.5],
                [2.5, 4.5, 8.5],
            ]
        ),
        secondary=True,
        part_load=True,
        default_secondary_temperature=2.5,
    )
    assert eer_full._has_part_load
    assert eer_full._has_secondary

    with pytest.raises(ValueError):
        assert eer_full.get_EER(5, 3) == 3

    assert eer_full.get_EER(2, 2.5, 4.5) == 1.5
    assert eer_full.get_EER(1.5, 2.5, 8.5) == 2
    assert eer_full.get_EER(1.5, power=8.5) == 2
    eer_full._default_secondary_temperature = 6
    assert eer_full.get_EER(1.5, power=8.5) == 4
    eer_full._default_secondary_temperature = -6
    assert eer_full.get_EER(1.5, power=8.5) == 2
    assert eer_full.get_EER(1.5, 4.5, 8.5) == 4
    assert eer_full.get_EER(1.5, 3.5, 8.5) == 3
    assert np.array_equal(
        eer_full.get_EER(np.array([2, 2.5]), np.array([3.5, 3.5]), np.array([6.5, 8])), np.array([3.375, 5.625])
    )
    assert np.array_equal(
        eer_full.get_EER(np.array([2, 2.5, 5]), np.array([3.5, 3.5, 3.5]), np.array([6.5, 8, 8])),
        np.array([3.375, 5.625, 5.625]),
    )
    assert np.array_equal(
        eer_full.get_EER(1.5, secondary_temperature=np.array([2.5, 4.5]), power=4.5), np.array([1, 2])
    )


def test_EER_get_SEER():
    eer_full = EER(
        np.array([1, 2, 2, 4, 2, 4, 4, 8]),
        np.array(
            [
                [1.5, 2.5, 0],
                [2.5, 2.5, 0],
                [1.5, 4.5, 0],
                [2.5, 4.5, 0],
                [1.5, 2.5, 10],
                [2.5, 2.5, 10],
                [1.5, 4.5, 10],
                [2.5, 4.5, 10],
            ]
        ),
        secondary=True,
        part_load=True,
    )

    with pytest.raises(ValueError):
        eer_full.get_SEER([10, 5], [2, 3, 4])

    assert np.isclose(eer_full.get_SEER([10, 10], [1.5, 2.5], [2.5, 2.5]), 16 / 6)
    assert np.isclose(eer_full.get_SEER([10, 5], [1.5, 2.5], [2.5, 2.5]), 45 / 20)


def test_eq():
    scop1 = SCOP(5)
    scop2 = SCOP(6)
    scop3 = SCOP(6)
    seer1 = SEER(5)
    seer2 = SEER(6)
    seer3 = SEER(6)

    assert scop1 != scop2
    assert seer1 != seer2
    assert scop1 != seer1
    assert seer1 != scop1
    assert scop2 == scop3
    assert seer2 == seer3

    cop_basic1 = COP(np.array([1, 10]), np.array([1, 10]))
    eer_basic1 = EER(np.array([1, 10]), np.array([1, 10]))
    cop_pl1 = COP(np.array([1, 10, 2, 20]), np.array([[1, 0.5], [10, 0.5], [1, 1], [10, 1]]), part_load=True)
    eer_pl1 = EER(np.array([1, 10, 2, 20]), np.array([[1, 0.5], [10, 0.5], [1, 1], [10, 1]]), part_load=True)
    cop_basic2 = COP(np.array([2, 10]), np.array([1, 10]))
    eer_basic2 = EER(np.array([2, 10]), np.array([1, 10]))
    cop_pl2 = COP(np.array([2, 10, 2, 20]), np.array([[1, 0.5], [10, 0.5], [1, 1], [10, 1]]), part_load=True)
    eer_pl2 = EER(np.array([2, 10, 2, 20]), np.array([[1, 0.5], [10, 0.5], [1, 1], [10, 1]]), part_load=True)
    cop_basic3 = COP(np.array([1, 10]), np.array([1, 10]))
    eer_basic3 = EER(np.array([1, 10]), np.array([1, 10]))
    cop_pl3 = COP(np.array([1, 10, 2, 20]), np.array([[1, 0.5], [10, 0.5], [1, 1], [10, 1]]), part_load=True)
    eer_pl3 = EER(np.array([1, 10, 2, 20]), np.array([[1, 0.5], [10, 0.5], [1, 1], [10, 1]]), part_load=True)

    assert cop_basic1 != cop_basic2
    assert eer_basic1 != eer_basic2
    assert cop_basic1 != eer_basic1
    assert eer_basic1 != cop_basic1
    assert cop_basic1 == cop_basic3
    assert eer_basic1 == eer_basic3
    assert cop_pl1 != cop_pl2
    assert eer_pl1 != eer_pl2
    assert cop_pl1 != eer_pl1
    assert eer_pl1 != cop_pl1
    assert cop_pl1 == cop_pl3
    assert eer_pl1 == eer_pl3


def test_scale_EER():
    with pytest.raises(ValueError):
        eer_full = EER(
            np.array([1, 2, 2, 4, 2, 4, 4, 8]),
            np.array(
                [
                    [1.5, 2.5, 0],
                    [2.5, 2.5, 0],
                    [1.5, 4.5, 0],
                    [2.5, 4.5, 0],
                    [1.5, 2.5, 10],
                    [2.5, 2.5, 10],
                    [1.5, 4.5, 10],
                    [2.5, 4.5, 10],
                ]
            ),
            secondary=True,
            part_load=True,
            nominal_power=8,
        )
    eer_full = EER(
        np.array([1, 2, 2, 4, 2, 4, 4, 8]),
        np.array(
            [
                [1.5, 2.5, 0],
                [2.5, 2.5, 0],
                [1.5, 4.5, 0],
                [2.5, 4.5, 0],
                [1.5, 2.5, 10],
                [2.5, 2.5, 10],
                [1.5, 4.5, 10],
                [2.5, 4.5, 10],
            ]
        ),
        secondary=True,
        part_load=True,
        nominal_power=1,
        reference_nominal_power=10,
    )
    assert np.array_equal(eer_full._range_part_load, np.array([0, 1]))
    assert np.array_equal(eer_full._points[-1], np.array([0, 1]))


def test_scale_COP():
    with pytest.raises(ValueError):
        cop_full = COP(
            np.array([1, 2, 2, 4, 2, 4, 4, 8]),
            np.array(
                [
                    [1.5, 2.5, 0],
                    [2.5, 2.5, 0],
                    [1.5, 4.5, 0],
                    [2.5, 4.5, 0],
                    [1.5, 2.5, 10],
                    [2.5, 2.5, 10],
                    [1.5, 4.5, 10],
                    [2.5, 4.5, 10],
                ]
            ),
            secondary=True,
            part_load=True,
            nominal_power=8,
        )
    cop_full = COP(
        np.array([1, 2, 2, 4, 2, 4, 4, 8]),
        np.array(
            [
                [1.5, 2.5, 0],
                [2.5, 2.5, 0],
                [1.5, 4.5, 0],
                [2.5, 4.5, 0],
                [1.5, 2.5, 10],
                [2.5, 2.5, 10],
                [1.5, 4.5, 10],
                [2.5, 4.5, 10],
            ]
        ),
        secondary=True,
        part_load=True,
        nominal_power=1,
        reference_nominal_power=10,
    )
    assert np.array_equal(cop_full._range_part_load, np.array([0, 1]))
    assert np.array_equal(cop_full._points[-1], np.array([0, 1]))


def test_interpolation():
    cop = COP(np.array([1, 2, 2, 3]), np.array([[1, 1], [1, 3], [2, 1], [2, 2]]), part_load=True)
    assert np.array_equal(cop._range_part_load, np.array([1, 2, 3]))
    assert np.array_equal(cop._data, np.array([[1, 1.5, 2], [2, 3, 3]]))

    cop = COP(
        np.array([1, 2, 2, 3, 1, 2, 2, 3]),
        np.array([[1, 1, 1], [1, 1, 3], [2, 1, 1], [2, 1, 2], [1, 2, 1], [1, 2, 3], [2, 2, 1], [2, 2, 2]]),
        part_load=True,
        secondary=True,
    )
    assert np.array_equal(cop._range_part_load, np.array([1, 2, 3]))
    assert np.array_equal(cop._data, np.array([[[1, 1.5, 2], [1, 1.5, 2]], [[2, 3, 3], [2, 3, 3]]]))


def test_EERCombined():
    with pytest.raises(ValueError):
        EERCombined(20, 5)

    # with threshold
    eer = EERCombined(20, 5, 10)
    assert eer.get_EER(1, 0, 0, 0) == 20
    assert eer.get_EER(10, 0, 0, 0) == 20
    assert eer.get_EER(20, 0, 0, 0) == 5
    assert np.allclose(eer.get_EER(np.array([1, 10, 20])), np.array([20, 20, 5]))
    assert np.allclose(
        eer.get_time_series_active_cooling(np.array([1, 10, 20]), month_indices=np.array([5, 6, 7])),
        np.array([False, False, True]),
    )
    # with month array
    eer = EERCombined(20, 5, months_active_cooling=np.array([7, 8, 9]))
    with pytest.raises(ValueError):
        eer.get_EER(1)
    with pytest.raises(ValueError):
        eer.get_EER(np.array([1, 10, 20]))
    assert eer.get_EER(1, 0, 0, month_indices=1) == 20
    assert eer.get_EER(15, 0, 0, month_indices=1) == 20
    assert eer.get_EER(20, 0, 0, month_indices=7) == 5
    assert np.allclose(eer.get_EER(np.array([1, 15, 20]), month_indices=np.array([5, 6, 7])), np.array([20, 20, 5]))
    assert np.allclose(
        eer.get_time_series_active_cooling(np.array([1, 10, 20]), month_indices=np.array([5, 6, 7])),
        np.array([False, False, True]),
    )
    # with threshold and month array
    eer = EERCombined(20, 5, 10, months_active_cooling=np.array([7, 8, 9]))
    with pytest.raises(ValueError):
        eer.get_EER(1)
    with pytest.raises(ValueError):
        eer.get_EER(np.array([1, 10, 20]))
    assert eer.get_EER(1, 0, 0, month_indices=1) == 20
    assert eer.get_EER(15, 0, 0, month_indices=1) == 5
    assert eer.get_EER(20, 0, 0, month_indices=7) == 5
    assert np.allclose(eer.get_EER(np.array([1, 15, 20]), month_indices=np.array([5, 6, 7])), np.array([20, 5, 5]))
    assert np.allclose(eer.get_EER(1, month_indices=np.array([5, 6, 7])), np.array([20, 20, 5]))

    assert np.allclose(
        eer.get_time_series_active_cooling(np.array([1, 15, 20]), month_indices=np.array([5, 6, 7])),
        np.array([False, True, True]),
    )

    with pytest.raises(ValueError):
        eer.get_SEER(np.array([10, 10, 10]), np.array([1, 15, 20]), month_indices=np.array([6, 7]))
    assert np.isclose(
        eer.get_SEER(np.array([10, 10, 10]), np.array([1, 15, 20]), month_indices=np.array([5, 6, 7])), 30 / 4.5
    )


def test_EERCombined_max_power():
    # with threshold
    eer = EERCombined(20, 5, 10)
    assert eer._get_max_power(1, 0, 0) == 1e16
    assert np.allclose(eer._get_max_power(np.array([1, 10, 20])), np.array([1e16, 1e16, 1e16]))

    # with month array
    eer = EERCombined(20, 5, months_active_cooling=np.array([7, 8, 9]))
    assert eer._get_max_power(1, 0, 0) == 1e16
    assert np.allclose(
        eer._get_max_power(np.array([1, 10, 20]), month_indices=np.array([6, 7, 8])), np.array([1e16, 1e16, 1e16])
    )

    # with threshold and month array
    eer = EERCombined(20, 5, 10, months_active_cooling=np.array([7, 8, 9]))
    assert eer._get_max_power(1, 0, 0) == 1e16
    assert np.allclose(
        eer._get_max_power(np.array([1, 10, 20]), month_indices=np.array([6, 7, 8])), np.array([1e16, 1e16, 1e16])
    )

    eer_part = EER(np.array([1, 2, 2, 4]), np.array([[1.5, 2.5], [2.5, 2.5], [1.5, 4.5], [2.5, 4.5]]), part_load=True)
    # with threshold
    eer = EERCombined(20, eer_part, 10)
    assert eer._get_max_power(1, 0, 0) == 1e16
    assert eer._get_max_power(11, 0, 0) == 4.5
    assert np.allclose(eer._get_max_power(np.array([1, 11, 20])), np.array([1e16, 4.5, 4.5]))

    eer = EERCombined(eer_part, 20, 10)
    assert eer._get_max_power(1, 0, 0) == 4.5
    assert eer._get_max_power(11, 0, 0) == 1e16
    assert np.allclose(eer._get_max_power(np.array([1, 11, 20])), np.array([4.5, 1e16, 1e16]))

    # with month array
    eer = EERCombined(20, eer_part, months_active_cooling=np.array([7, 8, 9]))
    with pytest.raises(ValueError):
        eer._get_max_power(1)
    with pytest.raises(ValueError):
        eer._get_max_power(np.array([1, 10, 20]))
    assert eer._get_max_power(1, 0, 0) == 1e16
    assert eer._get_max_power(11, 0, 0) == 1e16
    assert np.allclose(
        eer._get_max_power(np.array([1, 11, 20]), month_indices=np.array([6, 7, 8])), np.array([1e16, 4.5, 4.5])
    )
    eer = EERCombined(eer_part, 10, months_active_cooling=np.array([7, 8, 9]))
    assert eer._get_max_power(1, 0, 0) == 4.5
    assert eer._get_max_power(11, 0, 0) == 4.5
    assert np.allclose(
        eer._get_max_power(np.array([1, 11, 20]), month_indices=np.array([6, 7, 8])), np.array([4.5, 1e16, 1e16])
    )
    assert np.allclose(eer._get_max_power(1, month_indices=np.array([6, 7, 8])), np.array([4.5, 1e16, 1e16]))

    # with threshold and month array
    eer = EERCombined(20, eer_part, 10, months_active_cooling=np.array([7, 8, 9]))
    assert eer._get_max_power(1, 0, 0) == 1e16
    assert np.allclose(
        eer._get_max_power(np.array([1, 10, 20]), month_indices=np.array([6, 7, 8])), np.array([1e16, 4.5, 4.5])
    )


def test_eq_eer_combined():
    eer_combined = EERCombined(20, 5, 10)
    eer_combined2 = EERCombined(20, 50, 10)
    eer_combined3 = EERCombined(20, 50, 10)

    seer = SEER(20)

    assert eer_combined != seer
    assert eer_combined2 != eer_combined
    assert eer_combined2 == eer_combined3


def test_repr_():
    scop = SCOP(5)
    seer = SEER(5)
    assert {'SCOP [-]': 5} == scop.__export__()
    assert {'SEER [-]': 5} == seer.__export__()
    cop_basic = COP(np.array([3, 4, 6]), np.array([5, 10, 15]))
    eer_basic = EER(np.array([3, 4, 6]), np.array([5, 10, 15]))
    cop_sec = COP(np.array([1, 2, 2, 4]), np.array([[1.5, 2.5], [2.5, 2.5], [1.5, 4.5], [2.5, 4.5]]), secondary=True)
    cop_part = COP(np.array([1, 2, 2, 4]), np.array([[1.5, 2.5], [2.5, 2.5], [1.5, 4.5], [2.5, 4.5]]), part_load=True)
    cop_full = COP(
        np.array([1, 2, 2, 4, 2, 4, 4, 8]),
        np.array(
            [
                [1.5, 2.5, 4.5],
                [2.5, 2.5, 4.5],
                [1.5, 4.5, 4.5],
                [2.5, 4.5, 4.5],
                [1.5, 2.5, 8.5],
                [2.5, 2.5, 8.5],
                [1.5, 4.5, 8.5],
                [2.5, 4.5, 8.5],
            ]
        ),
        secondary=True,
        part_load=True,
    )
    eer_sec = EER(np.array([1, 2, 2, 4]), np.array([[1.5, 2.5], [2.5, 2.5], [1.5, 4.5], [2.5, 4.5]]), secondary=True)
    eer_part = EER(np.array([1, 2, 2, 4]), np.array([[1.5, 2.5], [2.5, 2.5], [1.5, 4.5], [2.5, 4.5]]), part_load=True)
    eer_full = EER(
        np.array([1, 2, 2, 4, 2, 4, 4, 8]),
        np.array(
            [
                [1.5, 2.5, 4.5],
                [2.5, 2.5, 4.5],
                [1.5, 4.5, 4.5],
                [2.5, 4.5, 4.5],
                [1.5, 2.5, 8.5],
                [2.5, 2.5, 8.5],
                [1.5, 4.5, 8.5],
                [2.5, 4.5, 8.5],
            ]
        ),
        secondary=True,
        part_load=True,
    )
    assert {'type': 'Temperature dependent COP'} == cop_basic.__export__()
    assert {'type': 'Temperature dependent EER'} == eer_basic.__export__()
    assert {'type': 'Temperature dependent COP'} == cop_sec.__export__()
    assert {'type': 'Temperature and part-load dependent COP'} == cop_part.__export__()
    assert {'type': 'Temperature and part-load dependent COP'} == cop_full.__export__()
    assert {'type': 'Temperature dependent EER'} == eer_sec.__export__()
    assert {'type': 'Temperature and part-load dependent EER'} == eer_part.__export__()
    assert {'type': 'Temperature and part-load dependent EER'} == eer_full.__export__()

    eer_combined = EERCombined(20, 5, 10)
    assert {
        'Active cooling': {'SEER [-]': 5},
        'Passive cooling': {'SEER [-]': 20},
        'With active cooling above [°C]': 10,
    } == eer_combined.__export__()

    eer_combined = EERCombined(20, 5, months_active_cooling=[5, 6])
    assert {
        'Active cooling': {'SEER [-]': 5},
        'Passive cooling': {'SEER [-]': 20},
        'With active cooling in months [-]': [5, 6],
    } == eer_combined.__export__()


def test_graph_efficiency(monkeypatch):
    monkeypatch.setattr(plt, "show", lambda: None)
    plot_heat_pump_envelope(points_HP300, eff_HP300)


# def test_graph_efficiency_2(monkeypatch):
#     data = [[-4.5, 32.5, 53.6], [-4.5, 32.5, 39.8], [-4.5, 32.5, 23.2], [-1.5, 32.5, 58.7], [-1.5, 32.5, 43.7],
#             [-1.5, 32.5, 25.5], [3.5, 32.5, 67.9], [3.5, 32.5, 50.7], [3.5, 32.5, 29.6], [8.5, 32.5, 77.6],
#             [8.5, 32.5, 58.3], [8.5, 32.5, 33.9], [11.5, 32.5, 83.9], [11.5, 32.5, 62.9], [11.5, 32.5, 36.6],
#             [-4.5, 52.5, 44.8], [-4.5, 52.5, 34.1], [-4.5, 52.5, 18.9], [-1.5, 52.5, 49.3], [-1.5, 52.5, 37.4],
#             [-1.5, 52.5, 20.9], [3.5, 52.5, 57.2], [3.5, 52.5, 43.2], [3.5, 52.5, 24.3], [8.5, 52.5, 62.5],
#             [8.5, 52.5, 49.7], [8.5, 52.5, 28.1], [11.5, 52.5, 67.8], [11.5, 52.5, 53.7], [11.5, 52.5, 30.5]]
#     eff = [3.86, 4.28, 3.93, 4.08, 4.6, 4.18, 4.53, 5.12, 4.7, 5.04, 5.72, 5.3, 5.41, 6.17, 5.63, 2.53, 2.89, 2.52,
#            2.88, 3.02, 2.68, 3.14, 3.25, 2.89, 3.61, 3.52, 3.12, 3.83, 3.68, 3.32]
#     # data = [
#     #     [-4.5, 52.5, 44.8], [-4.5, 52.5, 34.1], [-4.5, 52.5, 18.9], [-1.5, 52.5, 49.3], [-1.5, 52.5, 37.4],
#     #     [-1.5, 52.5, 20.9], [3.5, 52.5, 57.2], [3.5, 52.5, 43.2], [3.5, 52.5, 24.3], ]
#     # eff = [2.53, 2.89, 2.52,
#     #        2.88, 3.02, 2.68, 3.14, 3.25, 2.89, ]
#     cop = COP(np.array(eff), np.array(data), part_load=True, secondary=True)
#     range = np.linspace(-5, 49.3, 100)
#     # plot_heat_pump_envelope([[-1.5, 52.5, i] for i in range], [cop.get_COP(-1.5, 52.5, i) for i in range], )
#     #
#     # plot_heat_pump_envelope(data, eff)
#     # plt.show()
#     hp = COPNonModulating(np.array([35, 35, 35]), np.array([0, 2, 4]), np.array([9, 10, 11]), np.array([4, 4, 4]),
#                           default_condenser_temperature=35)
#     hp = hp.convert_to_regular_COP(-10, 35)
#     cascaded_system_points, cascaded_system_eff = combine_n_heat_pumps([data, hp._coordinates_], [eff, hp._data_])
#     cop = COP(np.array(cascaded_system_eff), np.array(cascaded_system_points), part_load=True, secondary=True)
#     plt.figure()
#     plt.plot(range, cop._get_max_power(range, 35))
#     plt.show()
#     plot_heat_pump_envelope([[-1.5, 52.5, i] for i in range], [cop.get_COP(-1.5, 52.5, i) for i in range], )
#
#     plot_heat_pump_envelope(data, eff)
#     plt.show()
#     plot_heat_pump_envelope(cascaded_system_points, cascaded_system_eff)
#     plt.show()


def test_combine_heat_pumps_2():
    hp = COPNonModulating(
        np.array([35, 35, 35]),
        np.array([0, 2, 4]),
        np.array([9, 10, 11]),
        np.array([4, 4, 4]),
        default_condenser_temperature=35,
    )
    hp = hp.convert_to_regular_COP(0, 5)
    cascaded_system_points, cascaded_system_eff = combine_n_heat_pumps([hp._coordinates_] * 2, [hp._data_] * 2)
    hp = COP(cascaded_system_eff, cascaded_system_points, secondary=True, part_load=True)
    assert np.isclose(hp._get_max_power(0, 35), 18)

    hp = COPNonModulating(
        np.array([35, 35, 35]),
        np.array([0, 2, 4]),
        np.array([9, 10, 11]),
        np.array([4, 4, 4]),
        default_condenser_temperature=35,
    )
    hp = hp.convert_to_regular_COP(-15, 31)
    cascaded_system_points, cascaded_system_eff = combine_n_heat_pumps([hp._coordinates_] * 2, [hp._data_] * 2)
    hp = COP(cascaded_system_eff, cascaded_system_points, secondary=True, part_load=True)

    assert np.isclose(hp._get_max_power(0, 35), 18)
    hp = COPNonModulating(
        np.array([35, 35, 35]),
        np.array([0, 2, 4]),
        np.array([10, 10, 10]),
        np.array([4, 4, 4]),
        default_condenser_temperature=35,
    )
    hp = hp.convert_to_regular_COP(-15, 31)
    cascaded_system_points, cascaded_system_eff = combine_n_heat_pumps([hp._coordinates_] * 2, [hp._data_] * 2)
    hp = COP(cascaded_system_eff, cascaded_system_points, secondary=True, part_load=True)

    assert np.isclose(hp._get_max_power(0, 35), 20)

    eff2 = [
        3.80433719,
        3.86231136,
        3.92028552,
        3.97825969,
        4.03623385,
        4.09420802,
        4.15218218,
        4.21015635,
        4.26813051,
        4.32610468,
        3.80433719,
        3.86231136,
        3.92028552,
        3.97825969,
        4.03623385,
        4.09420802,
        4.15218218,
        4.21015635,
        4.26813051,
        4.32610468,
        3.80433719,
        3.86231136,
        3.92028552,
        3.97825969,
        4.03623385,
        4.09420802,
        4.15218218,
        4.21015635,
        4.26813051,
        4.32610468,
        3.80433719,
        3.86231136,
        3.92028552,
        3.97825969,
        4.03623385,
        4.09420802,
        4.15218218,
        4.21015635,
        4.26813051,
        4.32610468,
        3.80433719,
        3.86231136,
        3.92028552,
        3.97825969,
        4.03623385,
        4.09420802,
        4.15218218,
        4.21015635,
        4.26813051,
        4.32610468,
        3.82245412,
        3.86231136,
        3.92028552,
        3.97825969,
        4.03623385,
        4.09420802,
        4.15218218,
        4.21015635,
        4.26813051,
        4.32610468,
        3.84564378,
        3.86231136,
        3.92028552,
        3.97825969,
        4.03623385,
        4.09420802,
        4.15218218,
        4.21015635,
        4.26813051,
        4.32610468,
        3.86883345,
        3.86883345,
        3.92028552,
        3.97825969,
        4.03623385,
        4.09420802,
        4.15218218,
        4.21015635,
        4.26813051,
        4.32610468,
        3.89202312,
        3.89202312,
        3.92028552,
        3.97825969,
        4.03623385,
        4.09420802,
        4.15218218,
        4.21015635,
        4.26813051,
        4.32610468,
        3.91521278,
        3.91521278,
        3.92028552,
        3.97825969,
        4.03623385,
        4.09420802,
        4.15218218,
        4.21015635,
        4.26813051,
        4.32610468,
    ]
    data2 = [
        [1.0, 18.5, 11.0],
        [1.0, 22.94444444, 11.0],
        [1.0, 27.38888889, 11.0],
        [1.0, 31.83333333, 11.0],
        [1.0, 36.27777778, 11.0],
        [1.0, 40.72222222, 11.0],
        [1.0, 45.16666667, 11.0],
        [1.0, 49.61111111, 11.0],
        [1.0, 54.05555556, 11.0],
        [1.0, 58.5, 11.0],
        [2.77777778, 18.5, 12.0],
        [2.77777778, 22.94444444, 12.0],
        [2.77777778, 27.38888889, 12.0],
        [2.77777778, 31.83333333, 12.0],
        [2.77777778, 36.27777778, 12.0],
        [2.77777778, 40.72222222, 12.0],
        [2.77777778, 45.16666667, 12.0],
        [2.77777778, 49.61111111, 12.0],
        [2.77777778, 54.05555556, 12.0],
        [2.77777778, 58.5, 12.0],
        [4.55555556, 18.5, 12.0],
        [4.55555556, 22.94444444, 12.0],
        [4.55555556, 27.38888889, 12.0],
        [4.55555556, 31.83333333, 12.0],
        [4.55555556, 36.27777778, 12.0],
        [4.55555556, 40.72222222, 12.0],
        [4.55555556, 45.16666667, 12.0],
        [4.55555556, 49.61111111, 12.0],
        [4.55555556, 54.05555556, 12.0],
        [4.55555556, 58.5, 12.0],
        [6.33333333, 18.5, 12.0],
        [6.33333333, 22.94444444, 12.0],
        [6.33333333, 27.38888889, 12.0],
        [6.33333333, 31.83333333, 12.0],
        [6.33333333, 36.27777778, 12.0],
        [6.33333333, 40.72222222, 12.0],
        [6.33333333, 45.16666667, 12.0],
        [6.33333333, 49.61111111, 12.0],
        [6.33333333, 54.05555556, 12.0],
        [6.33333333, 58.5, 12.0],
        [8.11111111, 18.5, 12.0],
        [8.11111111, 22.94444444, 12.0],
        [8.11111111, 27.38888889, 12.0],
        [8.11111111, 31.83333333, 12.0],
        [8.11111111, 36.27777778, 12.0],
        [8.11111111, 40.72222222, 12.0],
        [8.11111111, 45.16666667, 12.0],
        [8.11111111, 49.61111111, 12.0],
        [8.11111111, 54.05555556, 12.0],
        [8.11111111, 58.5, 12.0],
        [9.88888889, 18.5, 12.0],
        [9.88888889, 22.94444444, 12.0],
        [9.88888889, 27.38888889, 12.0],
        [9.88888889, 31.83333333, 12.0],
        [9.88888889, 36.27777778, 12.0],
        [9.88888889, 40.72222222, 12.0],
        [9.88888889, 45.16666667, 12.0],
        [9.88888889, 49.61111111, 12.0],
        [9.88888889, 54.05555556, 12.0],
        [9.88888889, 58.5, 12.0],
        [11.66666667, 18.5, 12.0],
        [11.66666667, 22.94444444, 12.0],
        [11.66666667, 27.38888889, 12.0],
        [11.66666667, 31.83333333, 12.0],
        [11.66666667, 36.27777778, 12.0],
        [11.66666667, 40.72222222, 12.0],
        [11.66666667, 45.16666667, 12.0],
        [11.66666667, 49.61111111, 12.0],
        [11.66666667, 54.05555556, 12.0],
        [11.66666667, 58.5, 12.0],
        [13.44444444, 18.5, 12.0],
        [13.44444444, 22.94444444, 12.0],
        [13.44444444, 27.38888889, 12.0],
        [13.44444444, 31.83333333, 12.0],
        [13.44444444, 36.27777778, 12.0],
        [13.44444444, 40.72222222, 12.0],
        [13.44444444, 45.16666667, 12.0],
        [13.44444444, 49.61111111, 12.0],
        [13.44444444, 54.05555556, 12.0],
        [13.44444444, 58.5, 12.0],
        [15.22222222, 18.5, 12.0],
        [15.22222222, 22.94444444, 12.0],
        [15.22222222, 27.38888889, 12.0],
        [15.22222222, 31.83333333, 12.0],
        [15.22222222, 36.27777778, 12.0],
        [15.22222222, 40.72222222, 12.0],
        [15.22222222, 45.16666667, 12.0],
        [15.22222222, 49.61111111, 12.0],
        [15.22222222, 54.05555556, 12.0],
        [15.22222222, 58.5, 12.0],
        [17.0, 18.5, 12.0],
        [17.0, 22.94444444, 12.0],
        [17.0, 27.38888889, 12.0],
        [17.0, 31.83333333, 12.0],
        [17.0, 36.27777778, 12.0],
        [17.0, 40.72222222, 12.0],
        [17.0, 45.16666667, 12.0],
        [17.0, 49.61111111, 12.0],
        [17.0, 54.05555556, 12.0],
        [17.0, 58.5, 12.0],
    ]
    cop = COP(np.array(eff2), np.array(data2), secondary=True, part_load=True)
    assert np.isclose(cop._get_efficiency(8.5, 32.5, 10), 3.98695581)


def test_combine_heat_pumps():
    import pickle

    path = FOLDER.joinpath("test/unit-tests/data/test_combine_heat_pumps.pkl")

    with open(path, 'rb') as f:
        expected = pickle.load(f)

    actual = [
        combine_n_heat_pumps([points_HP300, points_HP300, points_HP300], [eff_HP300, eff_HP300, eff_HP300]),
        combine_n_heat_pumps([points_HP300], [eff_HP300]),
        combine_n_heat_pumps([points_HP300, points_HP400], [eff_HP300, eff_HP400]),
        combine_n_heat_pumps([points_HP300, points_HP300_new], [eff_HP300, eff_HP300_new]),
        combine_n_heat_pumps([points_HP300, points_HP400, points_HP500], [eff_HP300, eff_HP400, eff_HP500]),
    ]
    # with open(path, 'wb') as f:
    #     pickle.dump(actual, f)
    #
    for expected_result, actual_result in zip(expected, actual):
        assert np.allclose(expected_result[0], actual_result[0])
        assert np.allclose(expected_result[1], actual_result[1])


def test_find_optimal_heat_pump_configuration():
    hp_300 = COP(eff_HP300, points_HP3, part_load=True)
    hp_400 = COP(eff_HP400, points_HP4, part_load=True)
    hp_500 = COP(eff_HP500, points_HP5, part_load=True)

    assert np.allclose(_find_optimal_heat_pump_configuration([hp_300, hp_400, hp_500], 30, prim_temp=-1), [1, 0, 0])
    assert np.allclose(_find_optimal_heat_pump_configuration([hp_300, hp_400, hp_500], 70, prim_temp=-1), [0, 1, 0])
    assert np.allclose(_find_optimal_heat_pump_configuration([hp_300, hp_400, hp_500], 80, prim_temp=-1), [0, 0, 1])
    assert np.allclose(_find_optimal_heat_pump_configuration([hp_300, hp_500, hp_400], 120, prim_temp=-1), [1, 0, 1])


def test_cop_carnot():
    with pytest.raises(ValueError):
        _cop_carnot(300, 200)

    assert np.isclose(_cop_carnot(0, 10), 283.15 / 10)


def test_eer_carnot():
    with pytest.raises(ValueError):
        _eer_carnot(300, 200)

    assert np.isclose(_eer_carnot(0, 10), 283.15 / 10 - 1)
    assert np.isclose(_eer_carnot(0, 10), _cop_carnot(0, 10) - 1)


def test_cop_eer_non_modulating_error():
    with pytest.raises(ValueError):
        COPNonModulating(np.array([10, 10, 10]), np.array([0, 1, 2]), np.array([5, 5, 5]), np.array([4, 4]))
    with pytest.raises(ValueError):
        COPNonModulating(np.array([10, 10, 10]), np.array([0, 0, 0]), np.array([5, 5, 5]), np.array([4, 4, 4]))
    with pytest.raises(ValueError):
        COPNonModulating(np.array([10, 10, 10]), np.array([0, 1, 12]), np.array([5, 5, 5]), np.array([4, 4, 4]))
    with pytest.raises(ValueError):
        COPNonModulating(np.array([10, 10, 10]), np.array([0, 1, 2]), np.array([5, 5, -5]), np.array([4, 4, 4]))
    with pytest.raises(ValueError):
        EERNonModulating(np.array([10, 10, 10]), np.array([0, 1, 2]), np.array([5, 5, 5]), np.array([4, 4]))
    with pytest.raises(ValueError):
        EERNonModulating(np.array([10, 10, 10]), np.array([0, 0, 0]), np.array([5, 5, 5]), np.array([4, 4, 4]))
    with pytest.raises(ValueError):
        EERNonModulating(np.array([10, 10, 10]), np.array([0, 1, 12]), np.array([5, 5, 5]), np.array([4, 4, 4]))
    with pytest.raises(ValueError):
        EERNonModulating(np.array([10, 10, 10]), np.array([0, 1, 2]), np.array([5, 5, -5]), np.array([4, 4, 4]))


def test_cop_non_modulating_ranges():
    cop = COPNonModulating(
        np.array([35, 45, 55, 60, 65] * 6),
        np.repeat([0, 2, 4, 6, 8, 10], 5),
        np.array(
            [
                3.52,
                3.19,
                2.86,
                2.65,
                2.44,
                3.69,
                3.36,
                3.01,
                2.8,
                2.61,
                3.86,
                3.51,
                3.16,
                2.94,
                2.76,
                4.02,
                3.67,
                3.3,
                3.08,
                2.88,
                4.18,
                3.88,
                3.44,
                3.2,
                3.00,
                4.33,
                3.95,
                3.57,
                3.33,
                3.11,
            ]
        ),
        np.array(
            [
                3.52,
                3.19,
                2.86,
                2.65,
                2.44,
                3.69,
                3.36,
                3.01,
                2.8,
                2.61,
                3.86,
                3.51,
                3.16,
                2.94,
                2.76,
                4.02,
                3.67,
                3.3,
                3.08,
                2.88,
                4.18,
                3.88,
                3.44,
                3.2,
                3.00,
                4.33,
                3.95,
                3.57,
                3.33,
                3.11,
            ]
        ),
        min_condenser_temperature=25,
        max_condenser_temperature=55,
    )

    assert 25 == cop._fit_within_range(-5)
    assert 55 == cop._fit_within_range(500)


def test_cop_non_modulating_convert():
    cop_non_mod = COPNonModulating(
        np.array([35, 45, 55, 60, 65] * 6),
        np.repeat([0, 2, 4, 6, 8, 10], 5),
        np.array(
            [
                3.03,
                2.83,
                2.54,
                2.35,
                2.16,
                3.26,
                3.06,
                2.77,
                2.6,
                2.39,
                3.49,
                3.3,
                3.01,
                2.84,
                2.64,
                2.74,
                2.54,
                3.26,
                3.09,
                2.89,
                3.99,
                3.8,
                3.51,
                3.34,
                3.14,
                4.25,
                4.06,
                3.78,
                3.6,
                3.41,
            ]
        ),
        np.array(
            [
                3.52,
                3.19,
                2.86,
                2.65,
                2.44,
                3.69,
                3.36,
                3.01,
                2.8,
                2.61,
                3.86,
                3.51,
                3.16,
                2.94,
                2.76,
                4.02,
                3.67,
                3.3,
                3.08,
                2.88,
                4.18,
                3.88,
                3.44,
                3.2,
                3.00,
                4.33,
                3.95,
                3.57,
                3.33,
                3.11,
            ]
        ),
        min_condenser_temperature=25,
        max_condenser_temperature=55,
        efficiency_model="quadratic",
    )
    cop_reg = cop_non_mod.convert_to_regular_COP(-10, 20, 40)  # the higher the number, the more it converges

    # test efficiency
    assert np.isclose(cop_non_mod.get_COP(0, 35, 1), cop_reg.get_COP(0, 35, 1))
    assert np.isclose(cop_non_mod.get_COP(0, 15, 1), cop_reg.get_COP(0, 15, 1))
    assert np.isclose(cop_non_mod.get_COP(0, 45, 1), cop_reg.get_COP(0, 45, 1))
    assert np.isclose(cop_non_mod.get_COP(5, 35, 1), cop_reg.get_COP(5, 35, 1), rtol=1e-3)
    assert np.isclose(cop_non_mod.get_COP(-5, 35, 1), cop_reg.get_COP(-5, 35, 1))
    assert np.isclose(cop_non_mod.get_COP(-5.5, 35, 1), cop_reg.get_COP(-5.5, 35, 1))

    # test max power
    assert np.isclose(cop_non_mod._get_max_power(0, 35), cop_reg._get_max_power(0, 35))
    assert np.isclose(cop_non_mod._get_max_power(0, 45), cop_reg._get_max_power(0, 45))
    assert np.isclose(cop_non_mod._get_max_power(5, 35), cop_reg._get_max_power(5, 35))
    assert np.isclose(cop_non_mod._get_max_power(-5, 35), cop_reg._get_max_power(-5, 35))
    assert np.isclose(cop_non_mod._get_max_power(-5.5, 35), cop_reg._get_max_power(-5.5, 35))


def test_eer_non_modulating_convert():
    eer_non_mod = EERNonModulating(
        np.array([35, 45, 55, 60, 65] * 6),
        np.repeat([0, 2, 4, 6, 8, 10], 5),
        np.array(
            [
                3.03,
                2.83,
                2.54,
                2.35,
                2.16,
                3.26,
                3.06,
                2.77,
                2.6,
                2.39,
                3.49,
                3.3,
                3.01,
                2.84,
                2.64,
                2.74,
                2.54,
                3.26,
                3.09,
                2.89,
                3.99,
                3.8,
                3.51,
                3.34,
                3.14,
                4.25,
                4.06,
                3.78,
                3.6,
                3.41,
            ]
        ),
        np.array(
            [
                3.52,
                3.19,
                2.86,
                2.65,
                2.44,
                3.69,
                3.36,
                3.01,
                2.8,
                2.61,
                3.86,
                3.51,
                3.16,
                2.94,
                2.76,
                4.02,
                3.67,
                3.3,
                3.08,
                2.88,
                4.18,
                3.88,
                3.44,
                3.2,
                3.00,
                4.33,
                3.95,
                3.57,
                3.33,
                3.11,
            ]
        ),
        min_condenser_temperature=25,
        max_condenser_temperature=55,
        efficiency_model="quadratic",
    )
    eer_reg = eer_non_mod.convert_to_regular_EER(-10, 20, 100)

    # test efficiency
    assert np.isclose(eer_non_mod.get_EER(35, 0, 1), eer_reg.get_EER(35, 0, 1))
    assert np.isclose(eer_non_mod.get_EER(35, 7, 1), eer_reg.get_EER(35, 7, 1))
    assert np.isclose(eer_non_mod.get_EER(35, 17, 1), eer_reg.get_EER(35, 17, 1))
    assert np.isclose(eer_non_mod.get_EER(45, 10, 1), eer_reg.get_EER(45, 10, 1))

    # test max power
    assert np.isclose(eer_non_mod._get_max_power(35, 0), eer_reg._get_max_power(35, 0))
    assert np.isclose(eer_non_mod._get_max_power(35, 7), eer_reg._get_max_power(35, 7))
    assert np.isclose(eer_non_mod._get_max_power(35, 17), eer_reg._get_max_power(35, 17))
    assert np.isclose(eer_non_mod._get_max_power(45, 10), eer_reg._get_max_power(45, 10))


def test_eer_non_modulating_ranges():
    eer = EERNonModulating(
        np.array([35, 45, 55, 60, 65] * 6),
        np.repeat([0, 2, 4, 6, 8, 10], 5),
        np.array(
            [
                3.52,
                3.19,
                2.86,
                2.65,
                2.44,
                3.69,
                3.36,
                3.01,
                2.8,
                2.61,
                3.86,
                3.51,
                3.16,
                2.94,
                2.76,
                4.02,
                3.67,
                3.3,
                3.08,
                2.88,
                4.18,
                3.88,
                3.44,
                3.2,
                3.00,
                4.33,
                3.95,
                3.57,
                3.33,
                3.11,
            ]
        ),
        np.array(
            [
                3.52,
                3.19,
                2.86,
                2.65,
                2.44,
                3.69,
                3.36,
                3.01,
                2.8,
                2.61,
                3.86,
                3.51,
                3.16,
                2.94,
                2.76,
                4.02,
                3.67,
                3.3,
                3.08,
                2.88,
                4.18,
                3.88,
                3.44,
                3.2,
                3.00,
                4.33,
                3.95,
                3.57,
                3.33,
                3.11,
            ]
        ),
        min_condenser_temperature=25,
        max_condenser_temperature=55,
    )

    assert 25 == eer._fit_within_range(-5)
    assert 55 == eer._fit_within_range(500)


def test_cop_non_modulating_envelope(monkeypatch):
    monkeypatch.setattr(plt, "show", lambda: None)
    cop = COPNonModulating(
        np.array([35, 45, 55, 60, 65] * 6),
        np.repeat([0, 2, 4, 6, 8, 10], 5),
        np.array(
            [
                3.52,
                3.19,
                2.86,
                2.65,
                2.44,
                3.69,
                3.36,
                3.01,
                2.8,
                2.61,
                3.86,
                3.51,
                3.16,
                2.94,
                2.76,
                4.02,
                3.67,
                3.3,
                3.08,
                2.88,
                4.18,
                3.88,
                3.44,
                3.2,
                3.00,
                4.33,
                3.95,
                3.57,
                3.33,
                3.11,
            ]
        ),
        np.array(
            [
                3.52,
                3.19,
                2.86,
                2.65,
                2.44,
                3.69,
                3.36,
                3.01,
                2.8,
                2.61,
                3.86,
                3.51,
                3.16,
                2.94,
                2.76,
                4.02,
                3.67,
                3.3,
                3.08,
                2.88,
                4.18,
                3.88,
                3.44,
                3.2,
                3.00,
                4.33,
                3.95,
                3.57,
                3.33,
                3.11,
            ]
        ),
        min_condenser_temperature=25,
        max_condenser_temperature=55,
    )
    cop.plot_efficiency_curve()


def test_eer_non_modulating_envelope(monkeypatch):
    monkeypatch.setattr(plt, "show", lambda: None)
    eer = EERNonModulating(
        np.array([35, 45, 55, 60, 65] * 6),
        np.repeat([0, 2, 4, 6, 8, 10], 5),
        np.array(
            [
                3.52,
                3.19,
                2.86,
                2.65,
                2.44,
                3.69,
                3.36,
                3.01,
                2.8,
                2.61,
                3.86,
                3.51,
                3.16,
                2.94,
                2.76,
                4.02,
                3.67,
                3.3,
                3.08,
                2.88,
                4.18,
                3.88,
                3.44,
                3.2,
                3.00,
                4.33,
                3.95,
                3.57,
                3.33,
                3.11,
            ]
        ),
        np.array(
            [
                3.52,
                3.19,
                2.86,
                2.65,
                2.44,
                3.69,
                3.36,
                3.01,
                2.8,
                2.61,
                3.86,
                3.51,
                3.16,
                2.94,
                2.76,
                4.02,
                3.67,
                3.3,
                3.08,
                2.88,
                4.18,
                3.88,
                3.44,
                3.2,
                3.00,
                4.33,
                3.95,
                3.57,
                3.33,
                3.11,
            ]
        ),
        min_condenser_temperature=25,
        max_condenser_temperature=55,
    )
    eer.plot_efficiency_curve()


def test_cop_non_modulating_cop():
    cop = COPNonModulating(
        np.array([35, 45, 55, 60, 65] * 6),
        np.repeat([0, 2, 4, 6, 8, 10], 5),
        np.array(
            [
                3.52,
                3.19,
                2.86,
                2.65,
                2.44,
                3.69,
                3.36,
                3.01,
                2.8,
                2.61,
                3.86,
                3.51,
                3.16,
                2.94,
                2.76,
                4.02,
                3.67,
                3.3,
                3.08,
                2.88,
                4.18,
                3.88,
                3.44,
                3.2,
                3.00,
                4.33,
                3.95,
                3.57,
                3.33,
                3.11,
            ]
        ),
        np.array(
            [
                3.52,
                3.19,
                2.86,
                2.65,
                2.44,
                3.69,
                3.36,
                3.01,
                2.8,
                2.61,
                3.86,
                3.51,
                3.16,
                2.94,
                2.76,
                4.02,
                3.67,
                3.3,
                3.08,
                2.88,
                4.18,
                3.88,
                3.44,
                3.2,
                3.00,
                4.33,
                3.95,
                3.57,
                3.33,
                3.11,
            ]
        ),
        min_condenser_temperature=25,
        max_condenser_temperature=55,
        default_condenser_temperature=35,
        efficiency_model="quadratic",
        min_temperature_lift=22,
    )
    assert np.isclose(cop._r_squared, 0.9386003022252285)
    assert np.isclose(cop.get_COP(0, 35), 3.73314402328)
    assert cop.get_COP(0) == cop.get_COP(0, 35)
    assert cop.get_COP(0, 10) == cop.get_COP(0, 22)
    assert cop.get_COP(0, 60) == cop.get_COP(0, 55)
    assert cop.get_COP(50, 55) == cop.get_COP(50, 65)


def test_eer_non_modulating_cop():
    eer = EERNonModulating(
        np.array([35, 45, 55, 60, 65] * 6),
        np.repeat([0, 2, 4, 6, 8, 10], 5),
        np.array(
            [
                3.52,
                3.19,
                2.86,
                2.65,
                2.44,
                3.69,
                3.36,
                3.01,
                2.8,
                2.61,
                3.86,
                3.51,
                3.16,
                2.94,
                2.76,
                4.02,
                3.67,
                3.3,
                3.08,
                2.88,
                4.18,
                3.88,
                3.44,
                3.2,
                3.00,
                4.33,
                3.95,
                3.57,
                3.33,
                3.11,
            ]
        ),
        np.array(
            [
                3.52,
                3.19,
                2.86,
                2.65,
                2.44,
                3.69,
                3.36,
                3.01,
                2.8,
                2.61,
                3.86,
                3.51,
                3.16,
                2.94,
                2.76,
                4.02,
                3.67,
                3.3,
                3.08,
                2.88,
                4.18,
                3.88,
                3.44,
                3.2,
                3.00,
                4.33,
                3.95,
                3.57,
                3.33,
                3.11,
            ]
        ),
        min_condenser_temperature=25,
        max_condenser_temperature=55,
        efficiency_model="quadratic",
        default_evaporator_temperature=7,
        min_temperature_lift=22,
    )
    assert np.isclose(eer._r_squared, 0.9667074164346418)
    assert np.isclose(eer.get_EER(35, 0), 3.7308134424125146)
    assert eer.get_EER(0) == eer.get_EER(29, 7)
    assert eer.get_EER(44, 22) == eer.get_EER(0, 22)
    assert eer.get_EER(55, 7) == eer.get_EER(60, 7)


def test_cop_non_modulating_get_max_power():
    cop = COPNonModulating(
        np.array([35, 45, 55, 60, 65] * 6),
        np.repeat([0, 2, 4, 6, 8, 10], 5),
        np.array(
            [
                3.52,
                3.19,
                2.86,
                2.65,
                2.44,
                3.69,
                3.36,
                3.01,
                2.8,
                2.61,
                3.86,
                3.51,
                3.16,
                2.94,
                2.76,
                4.02,
                3.67,
                3.3,
                3.08,
                2.88,
                4.18,
                3.88,
                3.44,
                3.2,
                3.00,
                4.33,
                3.95,
                3.57,
                3.33,
                3.11,
            ]
        ),
        np.array(
            [
                3.52,
                3.19,
                2.86,
                2.65,
                2.44,
                3.69,
                3.36,
                3.01,
                2.8,
                2.61,
                3.86,
                3.51,
                3.16,
                2.94,
                2.76,
                4.02,
                3.67,
                3.3,
                3.08,
                2.88,
                4.18,
                3.88,
                3.44,
                3.2,
                3.00,
                4.33,
                3.95,
                3.57,
                3.33,
                3.11,
            ]
        ),
        min_condenser_temperature=25,
        max_condenser_temperature=55,
        default_condenser_temperature=35,
        efficiency_model="quadratic",
        min_temperature_lift=22,
    )

    assert cop._get_max_power(0) == 3.52
    assert cop._get_max_power(0, 35) == 3.52
    assert cop._get_max_power(10, 45) == 3.95
    cop = COPNonModulating(
        np.array([35, 45, 55, 60, 65] * 6 + [70]),
        np.concatenate([np.repeat([0, 2, 4, 6, 8, 10], 5), [3]]),
        np.array(
            [
                3.52,
                3.19,
                2.86,
                2.65,
                2.44,
                3.69,
                3.36,
                3.01,
                2.8,
                2.61,
                3.86,
                3.51,
                3.16,
                2.94,
                2.76,
                4.02,
                3.67,
                3.3,
                3.08,
                2.88,
                4.18,
                3.88,
                3.44,
                3.2,
                3.00,
                4.33,
                3.95,
                3.57,
                3.33,
                3.11,
                8,
            ]
        ),
        np.array(
            [
                3.52,
                3.19,
                2.86,
                2.65,
                2.44,
                3.69,
                3.36,
                3.01,
                2.8,
                2.61,
                3.86,
                3.51,
                3.16,
                2.94,
                2.76,
                4.02,
                3.67,
                3.3,
                3.08,
                2.88,
                4.18,
                3.88,
                3.44,
                3.2,
                3.00,
                4.33,
                3.95,
                3.57,
                3.33,
                3.11,
                8,
            ]
        ),
        min_condenser_temperature=25,
        max_condenser_temperature=75,
        default_condenser_temperature=35,
        efficiency_model="quadratic",
        min_temperature_lift=22,
    )
    assert cop._get_max_power(3, 70) == 8


def test_eer_non_modulating_get_max_power():
    eer = EERNonModulating(
        np.array([35, 45, 55, 60, 65] * 6),
        np.repeat([0, 2, 4, 6, 8, 10], 5),
        np.array(
            [
                3.52,
                3.19,
                2.86,
                2.65,
                2.44,
                3.69,
                3.36,
                3.01,
                2.8,
                2.61,
                3.86,
                3.51,
                3.16,
                2.94,
                2.76,
                4.02,
                3.67,
                3.3,
                3.08,
                2.88,
                4.18,
                3.88,
                3.44,
                3.2,
                3.00,
                4.33,
                3.95,
                3.57,
                3.33,
                3.11,
            ]
        ),
        np.array(
            [
                3.52,
                3.19,
                2.86,
                2.65,
                2.44,
                3.69,
                3.36,
                3.01,
                2.8,
                2.61,
                3.86,
                3.51,
                3.16,
                2.94,
                2.76,
                4.02,
                3.67,
                3.3,
                3.08,
                2.88,
                4.18,
                3.88,
                3.44,
                3.2,
                3.00,
                4.33,
                3.95,
                3.57,
                3.33,
                3.11,
            ]
        ),
        min_condenser_temperature=25,
        max_condenser_temperature=55,
        efficiency_model="quadratic",
        default_evaporator_temperature=7,
        min_temperature_lift=22,
    )

    assert eer._get_max_power(0) == 4.33
    assert eer._get_max_power(0, 22) == 4.33
    assert eer._get_max_power(0) == eer._get_max_power(29)


def test_cop_non_modulating_scop():
    cop = COPNonModulating(
        np.array([35, 45, 55, 60, 65] * 6),
        np.repeat([0, 2, 4, 6, 8, 10], 5),
        np.array(
            [
                3.52,
                3.19,
                2.86,
                2.65,
                2.44,
                3.69,
                3.36,
                3.01,
                2.8,
                2.61,
                3.86,
                3.51,
                3.16,
                2.94,
                2.76,
                4.02,
                3.67,
                3.3,
                3.08,
                2.88,
                4.18,
                3.88,
                3.44,
                3.2,
                3.00,
                4.33,
                3.95,
                3.57,
                3.33,
                3.11,
            ]
        ),
        np.array(
            [
                3.52,
                3.19,
                2.86,
                2.65,
                2.44,
                3.69,
                3.36,
                3.01,
                2.8,
                2.61,
                3.86,
                3.51,
                3.16,
                2.94,
                2.76,
                4.02,
                3.67,
                3.3,
                3.08,
                2.88,
                4.18,
                3.88,
                3.44,
                3.2,
                3.00,
                4.33,
                3.95,
                3.57,
                3.33,
                3.11,
            ]
        ),
        min_condenser_temperature=25,
        max_condenser_temperature=55,
        default_condenser_temperature=35,
        efficiency_model="quadratic",
        min_temperature_lift=22,
    )
    with pytest.raises(ValueError):
        cop.get_SCOP(np.array([1, 2]), np.array([1, 2, 3]))

    assert cop.get_SCOP(np.array([1, 2, 3]), np.array([1, 2, 3])) == cop.get_SCOP(
        np.array([1, 2, 3]), np.array([1, 2, 3]), np.array([35, 35, 35])
    )
    assert np.isclose(cop.get_SCOP(np.array([1, 2, 3]), np.array([1, 2, 3])), 3.842963510674943)
    cop._min_lift = 35
    assert np.isclose(cop.get_SCOP(np.array([1, 2, 3]), np.array([1, 2, 3])), 3.7613899408578737)


def test_eer_non_modulating_seer():
    eer = EERNonModulating(
        np.array([35, 45, 55, 60, 65] * 6),
        np.repeat([0, 2, 4, 6, 8, 10], 5),
        np.array(
            [
                3.52,
                3.19,
                2.86,
                2.65,
                2.44,
                3.69,
                3.36,
                3.01,
                2.8,
                2.61,
                3.86,
                3.51,
                3.16,
                2.94,
                2.76,
                4.02,
                3.67,
                3.3,
                3.08,
                2.88,
                4.18,
                3.88,
                3.44,
                3.2,
                3.00,
                4.33,
                3.95,
                3.57,
                3.33,
                3.11,
            ]
        ),
        np.array(
            [
                3.52,
                3.19,
                2.86,
                2.65,
                2.44,
                3.69,
                3.36,
                3.01,
                2.8,
                2.61,
                3.86,
                3.51,
                3.16,
                2.94,
                2.76,
                4.02,
                3.67,
                3.3,
                3.08,
                2.88,
                4.18,
                3.88,
                3.44,
                3.2,
                3.00,
                4.33,
                3.95,
                3.57,
                3.33,
                3.11,
            ]
        ),
        min_condenser_temperature=25,
        max_condenser_temperature=55,
        efficiency_model="quadratic",
        default_evaporator_temperature=7,
        min_temperature_lift=22,
    )
    with pytest.raises(ValueError):
        eer.get_SEER(np.array([1, 2]), np.array([1, 2, 3]))

    assert eer.get_SEER(np.array([1, 2, 3]), np.array([1, 2, 3])) == eer.get_SEER(
        np.array([1, 2, 3]), np.array([1, 2, 3]), np.array([7, 7, 7])
    )
    assert np.isclose(eer.get_SEER(np.array([1, 2, 3]), np.array([1, 2, 3])), 4.198785808630919)
    eer._min_lift = 35
    assert np.isclose(eer.get_SEER(np.array([1, 2, 3]), np.array([1, 2, 3])), 3.826422792941117)


def test_cop_non_modulating_export():
    cop = COPNonModulating(
        np.array([35, 45, 55, 60, 65] * 6),
        np.repeat([0, 2, 4, 6, 8, 10], 5),
        np.array(
            [
                3.52,
                3.19,
                2.86,
                2.65,
                2.44,
                3.69,
                3.36,
                3.01,
                2.8,
                2.61,
                3.86,
                3.51,
                3.16,
                2.94,
                2.76,
                4.02,
                3.67,
                3.3,
                3.08,
                2.88,
                4.18,
                3.88,
                3.44,
                3.2,
                3.00,
                4.33,
                3.95,
                3.57,
                3.33,
                3.11,
            ]
        ),
        np.array(
            [
                3.52,
                3.19,
                2.86,
                2.65,
                2.44,
                3.69,
                3.36,
                3.01,
                2.8,
                2.61,
                3.86,
                3.51,
                3.16,
                2.94,
                2.76,
                4.02,
                3.67,
                3.3,
                3.08,
                2.88,
                4.18,
                3.88,
                3.44,
                3.2,
                3.00,
                4.33,
                3.95,
                3.57,
                3.33,
                3.11,
            ]
        ),
        min_condenser_temperature=25,
        max_condenser_temperature=55,
        default_condenser_temperature=35,
        min_temperature_lift=22,
    )
    assert {'type': 'Non-modulating COP', 'efficiency model': 'model B'} == cop.__export__()


def test_eer_non_modulating_export():
    eer = EERNonModulating(
        np.array([35, 45, 55, 60, 65] * 6),
        np.repeat([0, 2, 4, 6, 8, 10], 5),
        np.array(
            [
                3.52,
                3.19,
                2.86,
                2.65,
                2.44,
                3.69,
                3.36,
                3.01,
                2.8,
                2.61,
                3.86,
                3.51,
                3.16,
                2.94,
                2.76,
                4.02,
                3.67,
                3.3,
                3.08,
                2.88,
                4.18,
                3.88,
                3.44,
                3.2,
                3.00,
                4.33,
                3.95,
                3.57,
                3.33,
                3.11,
            ]
        ),
        np.array(
            [
                3.52,
                3.19,
                2.86,
                2.65,
                2.44,
                3.69,
                3.36,
                3.01,
                2.8,
                2.61,
                3.86,
                3.51,
                3.16,
                2.94,
                2.76,
                4.02,
                3.67,
                3.3,
                3.08,
                2.88,
                4.18,
                3.88,
                3.44,
                3.2,
                3.00,
                4.33,
                3.95,
                3.57,
                3.33,
                3.11,
            ]
        ),
        min_condenser_temperature=25,
        max_condenser_temperature=55,
        default_evaporator_temperature=35,
        min_temperature_lift=22,
    )
    assert {'type': 'Non-modulating EER', 'efficiency model': 'model B'} == eer.__export__()


def test_convert_cop_to_eer():
    cop = COPNonModulating(
        np.array([35, 45, 55, 60, 65] * 6),
        np.repeat([0, 2, 4, 6, 8, 10], 5),
        np.array(
            [
                3.52,
                3.19,
                2.86,
                2.65,
                2.44,
                3.69,
                3.36,
                3.01,
                2.8,
                2.61,
                3.86,
                3.51,
                3.16,
                2.94,
                2.76,
                4.02,
                3.67,
                3.3,
                3.08,
                2.88,
                4.18,
                3.88,
                3.44,
                3.2,
                3.00,
                4.33,
                3.95,
                3.57,
                3.33,
                3.11,
            ]
        ),
        np.array(
            [
                3.52,
                3.19,
                2.86,
                2.65,
                2.44,
                3.69,
                3.36,
                3.01,
                2.8,
                2.61,
                3.86,
                3.51,
                3.16,
                2.94,
                2.76,
                4.02,
                3.67,
                3.3,
                3.08,
                2.88,
                4.18,
                3.88,
                3.44,
                3.2,
                3.00,
                4.33,
                3.95,
                3.57,
                3.33,
                3.11,
            ]
        ),
        min_condenser_temperature=25,
        max_condenser_temperature=55,
        default_condenser_temperature=35,
        min_temperature_lift=22,
    )
    eer = cop.convert_to_eer_non_modulating(7)
    assert eer._min_lift == 22
    assert eer._min_temperature == 25
    assert eer._max_temperature == 55
    assert np.isclose(eer._power[0], 2.5199999999999996)
    assert eer._efficiency[0] == 2.52


def test_convert_eer_to_cop():
    eer = EERNonModulating(
        np.array([35, 45, 55, 60, 65] * 6),
        np.repeat([0, 2, 4, 6, 8, 10], 5),
        np.array(
            [
                3.52,
                3.19,
                2.86,
                2.65,
                2.44,
                3.69,
                3.36,
                3.01,
                2.8,
                2.61,
                3.86,
                3.51,
                3.16,
                2.94,
                2.76,
                4.02,
                3.67,
                3.3,
                3.08,
                2.88,
                4.18,
                3.88,
                3.44,
                3.2,
                3.00,
                4.33,
                3.95,
                3.57,
                3.33,
                3.11,
            ]
        ),
        np.array(
            [
                3.52,
                3.19,
                2.86,
                2.65,
                2.44,
                3.69,
                3.36,
                3.01,
                2.8,
                2.61,
                3.86,
                3.51,
                3.16,
                2.94,
                2.76,
                4.02,
                3.67,
                3.3,
                3.08,
                2.88,
                4.18,
                3.88,
                3.44,
                3.2,
                3.00,
                4.33,
                3.95,
                3.57,
                3.33,
                3.11,
            ]
        ),
        min_condenser_temperature=25,
        max_condenser_temperature=55,
        default_evaporator_temperature=7,
        min_temperature_lift=22,
    )
    cop = eer.convert_to_cop_non_modulating(35)
    assert cop._min_lift == 22
    assert cop._min_temperature == 25
    assert cop._max_temperature == 55
    # Ql = 3.52 kW with an EER of 3.52 gives W = 1 kW, so Qh = 4.52 kW
    assert np.isclose(cop._power[0], 4.52)
    assert cop._efficiency[0] == 4.52


### non-modulating heat pumps with a temperature difference over the secondary side
# With delta_t_secondary, all secondary temperatures are outlet temperatures. The model itself is still based on the
# average temperatures, so the results should be identical to the ones with the equivalent average temperatures.
_DELTA_T_COND = 5
_DELTA_T_EVA = 3
_TEMP_COND_AVG = np.array([35, 45, 55, 60, 65] * 6, dtype=float)
_TEMP_EVA_AVG = np.repeat([0, 2, 4, 6, 8, 10], 5).astype(float)
_NON_MODULATING_DATA = np.array(
    [
        3.52,
        3.19,
        2.86,
        2.65,
        2.44,
        3.69,
        3.36,
        3.01,
        2.8,
        2.61,
        3.86,
        3.51,
        3.16,
        2.94,
        2.76,
        4.02,
        3.67,
        3.3,
        3.08,
        2.88,
        4.18,
        3.88,
        3.44,
        3.2,
        3.00,
        4.33,
        3.95,
        3.57,
        3.33,
        3.11,
    ]
)


def _cop_average(default_condenser_temperature=35.0):
    return COPNonModulating(
        _TEMP_COND_AVG,
        _TEMP_EVA_AVG,
        _NON_MODULATING_DATA,
        _NON_MODULATING_DATA,
        min_temperature_lift=22,
        min_condenser_temperature=25,
        max_condenser_temperature=55,
        default_condenser_temperature=default_condenser_temperature,
    )


def _cop_outlet(default_condenser_temperature=35.0 + _DELTA_T_COND / 2):
    return COPNonModulating(
        _TEMP_COND_AVG + _DELTA_T_COND / 2,
        _TEMP_EVA_AVG,
        _NON_MODULATING_DATA,
        _NON_MODULATING_DATA,
        min_temperature_lift=22,
        min_condenser_temperature=25 + _DELTA_T_COND / 2,
        max_condenser_temperature=55 + _DELTA_T_COND / 2,
        default_condenser_temperature=default_condenser_temperature,
        delta_t_secondary=_DELTA_T_COND,
    )


def _eer_average(default_evaporator_temperature=8.5):
    return EERNonModulating(
        _TEMP_COND_AVG,
        _TEMP_EVA_AVG,
        _NON_MODULATING_DATA,
        _NON_MODULATING_DATA,
        min_temperature_lift=22,
        min_condenser_temperature=25,
        max_condenser_temperature=55,
        default_evaporator_temperature=default_evaporator_temperature,
    )


def _eer_outlet(default_evaporator_temperature=8.5 - _DELTA_T_EVA / 2):
    return EERNonModulating(
        _TEMP_COND_AVG,
        _TEMP_EVA_AVG - _DELTA_T_EVA / 2,
        _NON_MODULATING_DATA,
        _NON_MODULATING_DATA,
        min_temperature_lift=22,
        min_condenser_temperature=25,
        max_condenser_temperature=55,
        default_evaporator_temperature=default_evaporator_temperature,
        delta_t_secondary=_DELTA_T_EVA,
    )


def test_non_modulating_delta_t_secondary_error():
    with pytest.raises(ValueError):
        COPNonModulating(
            _TEMP_COND_AVG, _TEMP_EVA_AVG, _NON_MODULATING_DATA, _NON_MODULATING_DATA, delta_t_secondary=-1
        )
    with pytest.raises(ValueError):
        EERNonModulating(
            _TEMP_COND_AVG, _TEMP_EVA_AVG, _NON_MODULATING_DATA, _NON_MODULATING_DATA, delta_t_secondary=-1
        )
    # the check on the condenser temperature is done with the average temperatures
    with pytest.raises(ValueError):
        COPNonModulating(
            np.array([11, 12, 13.0]), np.array([10, 10, 10.0]), np.ones(3), np.ones(3), delta_t_secondary=4
        )
    with pytest.raises(ValueError):
        EERNonModulating(
            np.array([11, 12, 13.0]), np.array([10, 10, 10.0]), np.ones(3), np.ones(3), delta_t_secondary=4
        )
    # without the temperature difference, these are valid
    COPNonModulating(np.array([11, 12, 13.0]), np.array([10, 10, 10.0]), np.ones(3), np.ones(3))
    EERNonModulating(np.array([11, 12, 13.0]), np.array([10, 10, 10.0]), np.ones(3), np.ones(3))


def test_cop_non_modulating_delta_t_secondary():
    cop_avg = _cop_average()
    cop_out = _cop_outlet()

    # the model is based on the average temperatures
    assert cop_out._delta_t_secondary == _DELTA_T_COND
    assert np.allclose(cop_out._temp_cond, cop_avg._temp_cond)
    assert np.allclose(cop_out.model.coefficients, cop_avg.model.coefficients)
    assert np.isclose(cop_out._min_temperature, 25)
    assert np.isclose(cop_out._max_temperature, 55)
    assert cop_out._secondary_temp == 35 + _DELTA_T_COND / 2

    primary = np.linspace(-5, 15, 50)
    secondary_avg = np.linspace(20, 60, 50)  # also covers the limits of the working range
    # default secondary temperature
    assert np.allclose(cop_out.get_COP(primary), cop_avg.get_COP(primary))
    assert np.allclose(cop_out._get_max_power(primary), cop_avg._get_max_power(primary))
    # given secondary temperature
    assert np.allclose(
        cop_out.get_COP(primary, secondary_avg + _DELTA_T_COND / 2), cop_avg.get_COP(primary, secondary_avg)
    )
    assert np.allclose(
        cop_out._get_max_power(primary, secondary_avg + _DELTA_T_COND / 2),
        cop_avg._get_max_power(primary, secondary_avg),
    )
    assert np.isclose(cop_out.get_COP(5, 40), cop_avg.get_COP(5, 40 - _DELTA_T_COND / 2))
    assert np.isclose(cop_out._get_max_power(5, 40), cop_avg._get_max_power(5, 40 - _DELTA_T_COND / 2))
    assert np.allclose(cop_out.get_COP(np.array([0, 5.0]), [40, 45]), cop_avg.get_COP(np.array([0, 5.0]), [37.5, 42.5]))
    assert np.isclose(
        cop_out.get_SCOP(np.ones(50), primary, secondary_avg + _DELTA_T_COND / 2),
        cop_avg.get_SCOP(np.ones(50), primary, secondary_avg),
    )
    # it is different from the same temperatures without delta T
    assert not np.isclose(cop_out.get_COP(5, 40), cop_avg.get_COP(5, 40))


def test_eer_non_modulating_delta_t_secondary():
    eer_avg = _eer_average()
    eer_out = _eer_outlet()

    # the model is based on the average temperatures
    assert eer_out._delta_t_secondary == _DELTA_T_EVA
    assert np.allclose(eer_out._temp_eva, eer_avg._temp_eva)
    assert np.allclose(eer_out.model.coefficients, eer_avg.model.coefficients)
    assert eer_out._min_temperature == 25
    assert eer_out._max_temperature == 55
    assert eer_out._secondary_temp == 8.5 - _DELTA_T_EVA / 2

    primary = np.linspace(15, 60, 50)
    secondary_avg = np.linspace(5, 20, 50)
    # default secondary temperature
    assert np.allclose(eer_out.get_EER(primary), eer_avg.get_EER(primary))
    assert np.allclose(eer_out._get_max_power(primary), eer_avg._get_max_power(primary))
    # given secondary temperature
    assert np.allclose(
        eer_out.get_EER(primary, secondary_avg - _DELTA_T_EVA / 2), eer_avg.get_EER(primary, secondary_avg)
    )
    assert np.allclose(
        eer_out._get_max_power(primary, secondary_avg - _DELTA_T_EVA / 2),
        eer_avg._get_max_power(primary, secondary_avg),
    )
    assert np.isclose(eer_out.get_EER(30, 7), eer_avg.get_EER(30, 7 + _DELTA_T_EVA / 2))
    assert np.isclose(eer_out._get_max_power(30, 7), eer_avg._get_max_power(30, 7 + _DELTA_T_EVA / 2))
    assert np.allclose(
        eer_out.get_EER(np.array([30, 35.0]), [7, 12]), eer_avg.get_EER(np.array([30, 35.0]), [8.5, 13.5])
    )
    assert np.isclose(
        eer_out.get_SEER(np.ones(50), primary, secondary_avg - _DELTA_T_EVA / 2),
        eer_avg.get_SEER(np.ones(50), primary, secondary_avg),
    )
    # it is different from the same temperatures without delta T
    assert not np.isclose(eer_out.get_EER(30, 7), eer_avg.get_EER(30, 7))


def test_cop_non_modulating_delta_t_secondary_convert_regular():
    regular_avg = _cop_average().convert_to_regular_COP(-5, 15)
    regular_out = _cop_outlet().convert_to_regular_COP(-5, 15)

    # same efficiencies, but the condenser coordinates are outlet temperatures
    assert np.allclose(regular_out._data_, regular_avg._data_)
    assert np.allclose(regular_out._coordinates_[:, 0], regular_avg._coordinates_[:, 0])
    assert np.allclose(regular_out._coordinates_[:, 1], regular_avg._coordinates_[:, 1] + _DELTA_T_COND / 2)
    assert np.allclose(regular_out._coordinates_[:, 2], regular_avg._coordinates_[:, 2])
    assert np.min(regular_out._coordinates_[:, 1]) == 25 + _DELTA_T_COND / 2
    assert np.max(regular_out._coordinates_[:, 1]) == 55 + _DELTA_T_COND / 2
    assert regular_out._default_secondary_temperature == 35 + _DELTA_T_COND / 2


def test_eer_non_modulating_delta_t_secondary_convert_regular():
    regular_avg = _eer_average().convert_to_regular_EER(5, 20)
    regular_out = _eer_outlet().convert_to_regular_EER(5 - _DELTA_T_EVA / 2, 20 - _DELTA_T_EVA / 2)

    # same efficiencies, but the evaporator coordinates are outlet temperatures
    assert np.allclose(regular_out._data_, regular_avg._data_)
    assert np.allclose(regular_out._coordinates_[:, 0], regular_avg._coordinates_[:, 0])
    assert np.allclose(regular_out._coordinates_[:, 1], regular_avg._coordinates_[:, 1] - _DELTA_T_EVA / 2)
    assert np.allclose(regular_out._coordinates_[:, 2], regular_avg._coordinates_[:, 2])
    assert regular_out._default_secondary_temperature == 8.5 - _DELTA_T_EVA / 2


def test_convert_cop_to_eer_delta_t_secondary():
    # the COP is defined with condenser outlet temperatures, the EER with evaporator outlet temperatures
    eer_out = _cop_outlet().convert_to_eer_non_modulating(7, delta_t_secondary=_DELTA_T_EVA)
    eer_avg = _cop_average().convert_to_eer_non_modulating(7 + _DELTA_T_EVA / 2)

    assert eer_out._delta_t_secondary == _DELTA_T_EVA
    assert eer_out._min_lift == 22
    assert np.isclose(eer_out._min_temperature, 25)
    assert np.isclose(eer_out._max_temperature, 55)
    assert np.allclose(eer_out._temp_cond, _TEMP_COND_AVG)
    assert np.allclose(eer_out._temp_eva, _TEMP_EVA_AVG)
    assert eer_out._secondary_temp == 7
    assert np.allclose(eer_out.model.coefficients, eer_avg.model.coefficients)

    primary = np.linspace(15, 60, 50)
    assert np.allclose(eer_out.get_EER(primary), eer_avg.get_EER(primary))
    assert np.allclose(eer_out._get_max_power(primary), eer_avg._get_max_power(primary))


def test_convert_eer_to_cop_delta_t_secondary():
    # the EER is defined with evaporator outlet temperatures, the COP with condenser outlet temperatures
    cop_out = _eer_outlet().convert_to_cop_non_modulating(40, delta_t_secondary=_DELTA_T_COND)
    cop_avg = _eer_average().convert_to_cop_non_modulating(40 - _DELTA_T_COND / 2)

    assert cop_out._delta_t_secondary == _DELTA_T_COND
    assert cop_out._min_lift == 22
    assert np.isclose(cop_out._min_temperature, 25)
    assert np.isclose(cop_out._max_temperature, 55)
    assert np.allclose(cop_out._temp_cond, _TEMP_COND_AVG)
    assert np.allclose(cop_out._temp_eva, _TEMP_EVA_AVG)
    assert cop_out._secondary_temp == 40
    assert np.allclose(cop_out.model.coefficients, cop_avg.model.coefficients)

    primary = np.linspace(-5, 15, 50)
    assert np.allclose(cop_out.get_COP(primary), cop_avg.get_COP(primary))
    assert np.allclose(cop_out._get_max_power(primary), cop_avg._get_max_power(primary))


def test_convert_cop_eer_cop_delta_t_secondary():
    # converting back and forth gives the same heat pump
    cop = _cop_outlet()
    cop_back = cop.convert_to_eer_non_modulating(7, _DELTA_T_EVA).convert_to_cop_non_modulating(
        35 + _DELTA_T_COND / 2, _DELTA_T_COND
    )
    primary = np.linspace(-5, 15, 50)
    assert np.allclose(cop_back.get_COP(primary), cop.get_COP(primary))
    assert np.allclose(cop_back._get_max_power(primary), cop._get_max_power(primary))
    assert np.allclose(cop_back._efficiency, cop._efficiency)
    assert np.allclose(cop_back._power, cop._power)
    assert np.allclose(cop_back._temp_cond, cop._temp_cond)
    assert np.allclose(cop_back._temp_eva, cop._temp_eva)
    assert np.isclose(cop_back._min_temperature, cop._min_temperature)
    assert np.isclose(cop_back._max_temperature, cop._max_temperature)


def test_convert_cop_eer_round_trip():
    # converting COP -> EER -> COP and EER -> COP -> EER gives the same heat pump
    cop = _cop_average()
    cop_back = cop.convert_to_eer_non_modulating(8.5).convert_to_cop_non_modulating(35)
    assert np.allclose(cop_back._efficiency, cop._efficiency)
    assert np.allclose(cop_back._power, cop._power)

    eer = _eer_average()
    eer_back = eer.convert_to_cop_non_modulating(35).convert_to_eer_non_modulating(8.5)
    assert np.allclose(eer_back._efficiency, eer._efficiency)
    assert np.allclose(eer_back._power, eer._power)
