"""
This file contains the test for the pipedata
"""

import pytest

from GHEtool import VariableHourlyFlowRate
from GHEtool.VariableClasses.PipeData import *
from GHEtool.VariableClasses import ConstantFluidData, ConstantFlowRate, TemperatureDependentFluidData, Borehole
import matplotlib.pyplot as plt
import numpy as np
import pygfunction as gt


### Test U-pipes
def test_empty_class():
    assert not SingleUTube().check_values()
    assert not DoubleUTube().check_values()
    assert not MultipleUTube().check_values()


def test_axissym():
    single = SingleUTube(1, 0.016, 0.02, 2, 0.02)
    double = DoubleUTube(1, 0.016, 0.02, 2, 0.02)
    np.testing.assert_array_almost_equal(
        single._axis_symmetrical_pipe, [(-0.02, 2.4492935982947064e-18), (0.02, -4.898587196589413e-18)]
    )
    np.testing.assert_array_almost_equal(
        double._axis_symmetrical_pipe,
        [
            (-0.02, 2.4492935982947064e-18),
            (0.02, -4.898587196589413e-18),
            (-3.673940397442059e-18, -0.02),
            (6.123233995736766e-18, 0.02),
        ],
    )
    np.testing.assert_array_almost_equal(
        single._axis_symmetrical_pipe, MultipleUTube(1, 0.16, 0.02, 2, 0.02, 1)._axis_symmetrical_pipe
    )
    np.testing.assert_array_almost_equal(
        double._axis_symmetrical_pipe, MultipleUTube(1, 0.16, 0.02, 2, 0.02, 2)._axis_symmetrical_pipe
    )


def test_calculate_thermal_resistance():
    fluid_data = ConstantFluidData(0.568, 998, 4180, 1e-3)
    flow_data = ConstantFlowRate(mfr=0.2)
    single = SingleUTube(1, 0.016, 0.02, 2, 0.02)
    double = DoubleUTube(1, 0.016, 0.02, 2, 0.02)
    Us = MultipleUTube(1, 0.016, 0.02, 2, 0.02, 1)
    Ud = MultipleUTube(1, 0.016, 0.02, 2, 0.02, 2)

    single.calculate_resistances(fluid_data, flow_data)
    double.calculate_resistances(fluid_data, flow_data)
    Us.calculate_resistances(fluid_data, flow_data)
    Ud.calculate_resistances(fluid_data, flow_data)
    assert np.isclose(single.R_p, 0.017757199605368243)
    assert np.isclose(single.R_f, 0.008698002460890118)
    assert np.isclose(double.R_p, 0.017757199605368243)
    assert np.isclose(double.R_f, 0.017963387333190542)
    assert np.allclose((single.R_f, single.R_p), (Us.R_f, Us.R_p))
    assert np.allclose((double.R_f, double.R_p), (Ud.R_f, Ud.R_p))


def test_equivalent_borehole_resistance_U_tubes():
    fluid_data = ConstantFluidData(0.568, 998, 4180, 1e-3)
    flow_data = ConstantFlowRate(mfr=0.2)
    single = SingleUTube(1, 0.016, 0.02, 2, 0.04)
    double = DoubleUTube(1, 0.016, 0.02, 2, 0.04)
    single.calculate_resistances(fluid_data, flow_data)
    double.calculate_resistances(fluid_data, flow_data)
    borehole = gt.boreholes.Borehole(100, 1, 0.07, 0, 0)
    pipe = single.pipe_model(2, borehole)
    assert np.isclose(pipe.effective_borehole_thermal_resistance(0.1, 4180), 0.13637413925456277)
    pipe = double.pipe_model(2, borehole)
    assert np.isclose(pipe.effective_borehole_thermal_resistance(0.2, 4180), 0.09065168435087693)

    flow_data = ConstantFlowRate(mfr=0.4, flow_per_borehole=False)
    single.calculate_resistances(fluid_data, flow_data, nb_of_boreholes=2)
    double.calculate_resistances(fluid_data, flow_data, nb_of_boreholes=2)
    pipe = single.pipe_model(2, borehole)
    assert np.isclose(pipe.effective_borehole_thermal_resistance(0.1, 4180), 0.13637413925456277)
    pipe = double.pipe_model(2, borehole)
    assert np.isclose(pipe.effective_borehole_thermal_resistance(0.2, 4180), 0.09065168435087693)


def test_convective_resistance():
    fluid_data = ConstantFluidData(0.568, 998, 4180, 1e-3)
    flow_data = ConstantFlowRate(mfr=0.2)
    single = SingleUTube(1, 0.016, 0.02, 2, 0.04)
    double = DoubleUTube(1, 0.016, 0.02, 2, 0.04)

    assert np.isclose(single.calculate_convective_resistance(flow_data, fluid_data), 0.00869800367167177)
    assert np.isclose(single.calculate_convective_resistance(flow_data, fluid_data, temperature=5), 0.00869800367167177)
    assert np.allclose(
        single.calculate_convective_resistance(flow_data, fluid_data, temperature=np.array([5, 6])),
        [0.00869800367167177, 0.00869800367167177],
    )
    fluid_data = TemperatureDependentFluidData('MPG', 30)
    assert np.isclose(single.calculate_convective_resistance(flow_data, fluid_data, temperature=5), 0.2011253894370123)
    assert np.allclose(
        single.calculate_convective_resistance(flow_data, fluid_data, temperature=np.array([5, 6])),
        [0.2011253894370123, 0.20075604],
    )
    # test array-model
    individual = []
    temp_range = np.arange(-5, 20, 1)
    for temp in temp_range:
        single.calculate_resistances(fluid_data, flow_data, temperature=temp)
        individual.append(single.R_f)
    array = single.calculate_convective_resistance(flow_data, fluid_data, temperature=temp_range)
    assert np.allclose(array, individual)

    temp_range = np.arange(-5, 20, 1)
    individual = []
    for temp in temp_range:
        double.calculate_resistances(fluid_data, flow_data, temperature=temp)
        individual.append(double.R_f)
    array = double.calculate_convective_resistance(flow_data, fluid_data, temperature=temp_range)
    assert np.allclose(array, individual)

    fluid_data = ConstantFluidData(0.568, 998, 4180, 1e-3)
    individual = []
    temp_range = np.arange(-5, 20, 1)
    for temp in temp_range:
        single.calculate_resistances(fluid_data, flow_data, temperature=temp)
        individual.append(single.R_f)
    array = single.calculate_convective_resistance(flow_data, fluid_data, temperature=temp_range)
    assert np.allclose(array, individual)

    temp_range = np.arange(-5, 20, 1)
    individual = []
    for temp in temp_range:
        double.calculate_resistances(fluid_data, flow_data, temperature=temp)
        individual.append(double.R_f)
    array = double.calculate_convective_resistance(flow_data, fluid_data, temperature=temp_range)
    assert np.allclose(array, individual)


def test_draw_internals(monkeypatch):
    pipe = MultipleUTube(1, 0.015, 0.02, 0.4, 0.05)
    monkeypatch.setattr(plt, 'show', lambda: None)
    pipe.draw_borehole_internal(0.075)
    assert pipe.R_f == 0
    assert pipe.R_p == 0
    fluid_data = ConstantFluidData(0.568, 998, 4180, 1e-3)
    flow_data = ConstantFlowRate(mfr=0.2)
    pipe.calculate_resistances(fluid_data, flow_data)
    pipe.draw_borehole_internal(0.075)


def test_pipe_data():
    data = MultipleUTube(1, 0.015, 0.02, 0.4, 0.05, 2)
    assert data.k_g == 1
    assert data.r_in == 0.015
    assert data.r_out == 0.02
    assert data.k_p == 0.4
    assert data.D_s == 0.05
    assert data.number_of_pipes == 2
    assert data.config == 'diagonal'

    with pytest.raises(ValueError):
        MultipleUTube(1, 0.015, 0.02, 0.4, 0.05, 2, config='false')


def test_pipe_data_equal():
    data = MultipleUTube(1, 0.015, 0.02, 0.4, 0.05, 2)
    data2 = MultipleUTube(1, 0.015, 0.02, 0.4, 0.05, 2)
    assert data == data2


def test_pipe_data_unequal():
    data = MultipleUTube(1, 0.015, 0.02, 0.4, 0.05, 2)
    data2 = MultipleUTube(1, 0.016, 0.02, 0.4, 0.05, 2)
    assert data != data2


### Test Coaxial pipes
k_g = 1.0  # Grout thermal conductivity [W/m.K]
k_p = 0.4  # Pipe thermal conductivity [W/m.K]
r_in_in = 0.0221  # Inside pipe inner radius [m]
r_in_out = 0.025  # Inside pipe outer radius [m]
r_out_in = 0.0487  # Outer pipe inside radius [m]
r_out_out = 0.055  # Outer pipe outside radius [m]


def test_empty_coaxial():
    assert not CoaxialPipe().check_values()


def test_draw_coaxial_internals(monkeypatch):
    pipe = CoaxialPipe(r_in_in, r_in_out, r_out_in, r_out_out, k_p, k_g)
    monkeypatch.setattr(plt, 'show', lambda: None)
    pipe.draw_borehole_internal(0.075)
    assert pipe.R_ff == 0
    assert pipe.R_fp == 0
    fluid_data = ConstantFluidData(0.568, 998, 4180, 1e-3)
    flow_data = ConstantFlowRate(mfr=0.2)
    pipe.calculate_resistances(fluid_data, flow_data)
    pipe.draw_borehole_internal(0.075)


def test_calculate_resistance_coaxial():
    pipe = CoaxialPipe(r_in_in, r_in_out, r_out_in, r_out_out, k_p, k_g, is_inner_inlet=True)
    fluid = TemperatureDependentFluidData('MPG', 20)
    flow_data = ConstantFlowRate(mfr=0.5)
    pipe.calculate_resistances(fluid, flow_data, temperature=20)
    assert np.isclose(pipe.R_fp, 0.11803503887356001)
    assert np.isclose(pipe.R_ff, 0.16491519753761458)
    pipe = CoaxialPipe(r_in_in, r_in_out, r_out_in, r_out_out, k_p, k_g, is_inner_inlet=False)
    flow_data = ConstantFlowRate(mfr=0.5)
    pipe.calculate_resistances(fluid, flow_data, temperature=20)
    assert np.isclose(pipe.R_fp, 0.11803503887356001)
    assert np.isclose(pipe.R_ff, 0.16491519753761458)
    flow_data = ConstantFlowRate(mfr=1, flow_per_borehole=False)
    pipe.calculate_resistances(fluid, flow_data, temperature=20, nb_of_boreholes=2)
    assert np.isclose(pipe.R_fp, 0.11803503887356001)
    assert np.isclose(pipe.R_ff, 0.16491519753761458)


def test_convective_coaxial():
    fluid = TemperatureDependentFluidData('MPG', 25)
    pipe = CoaxialPipe(r_in_in, r_in_out, r_out_in, r_out_out, k_p, k_g, is_inner_inlet=True)

    R_p_in = gt.pipes.conduction_thermal_resistance_circular_pipe(pipe.r_in_in, pipe.r_in_out, pipe.k_p)
    # Outer pipe
    R_p_out = gt.pipes.conduction_thermal_resistance_circular_pipe(pipe.r_out_in, pipe.r_out_out, pipe.k_p_out)
    flow = ConstantFlowRate(mfr=0.5)
    individual = []
    temp_range = np.arange(-5, 20, 1)
    for temp in temp_range:
        pipe.calculate_resistances(fluid, flow, temperature=temp)
        individual.append(pipe.R_ff)
    array = pipe.calculate_convective_resistance(flow, fluid, temperature=temp_range)[0]
    assert np.allclose(array + R_p_in, individual)

    individual = []
    for temp in temp_range:
        pipe.calculate_resistances(fluid, flow, temperature=temp)
        individual.append(pipe.R_fp)
    array = pipe.calculate_convective_resistance(flow, fluid, temperature=temp_range)[1]
    assert np.allclose(array + R_p_out, individual)

    flow = ConstantFlowRate(mfr=0.1)
    individual = []
    temp_range = np.arange(-5, 20, 1)
    for temp in temp_range:
        pipe.calculate_resistances(fluid, flow, temperature=temp)
        individual.append(pipe.R_ff)
    array = pipe.calculate_convective_resistance(flow, fluid, temperature=temp_range)[0]
    assert np.allclose(array + R_p_in, individual)

    individual = []
    for temp in temp_range:
        pipe.calculate_resistances(fluid, flow, temperature=temp)
        individual.append(pipe.R_fp)
    array = pipe.calculate_convective_resistance(flow, fluid, temperature=temp_range)[1]
    assert np.allclose(array + R_p_out, individual)

    flow = ConstantFlowRate(mfr=1.5)
    individual = []
    temp_range = np.arange(-5, 20, 1)
    for temp in temp_range:
        pipe.calculate_resistances(fluid, flow, temperature=temp)
        individual.append(pipe.R_ff)
    array = pipe.calculate_convective_resistance(flow, fluid, temperature=temp_range)[0]
    assert np.allclose(array + R_p_in, individual)

    individual = []
    for temp in temp_range:
        pipe.calculate_resistances(fluid, flow, temperature=temp)
        individual.append(pipe.R_fp)
    array = pipe.calculate_convective_resistance(flow, fluid, temperature=temp_range)[1]
    assert np.allclose(array + R_p_out, individual)

    individual = []
    for temp in temp_range:
        pipe.calculate_resistances(fluid, flow, temperature=temp, haaland=True)
        individual.append(pipe.R_fp)
    array = pipe.calculate_convective_resistance(flow, fluid, temperature=temp_range, haaland=True)[1]
    assert np.allclose(array + R_p_out, individual)


def test_calculate_resistance_coaxial_different_outer_conductivity():
    pipe = CoaxialPipe(r_in_in, r_in_out, r_out_in, r_out_out, k_p, k_g, is_inner_inlet=True, k_p_out=0.2)
    fluid = TemperatureDependentFluidData('MPG', 20)
    flow_data = ConstantFlowRate(mfr=0.5)
    pipe.calculate_resistances(fluid, flow_data, temperature=20)
    assert np.isclose(pipe.R_fp, 0.1664396892206207)
    assert np.isclose(pipe.R_ff, 0.16491519753761458)


def test_calculate_borehole_equivalent_resistance_coaxial():
    pipe = CoaxialPipe(r_in_in, r_in_out, r_out_in, r_out_out, k_p, k_g, is_inner_inlet=True)
    fluid = TemperatureDependentFluidData('MPG', 20)
    flow_data = ConstantFlowRate(mfr=0.5)
    pipe.calculate_resistances(fluid, flow_data, temperature=20)
    borehole = gt.boreholes.Borehole(100, 1, 0.075, 0, 0)
    model = pipe.pipe_model(2, borehole)
    assert np.isclose(model.effective_borehole_thermal_resistance(0.5, 4180), 0.17312532151975354)
    pipe = CoaxialPipe(r_in_in, r_in_out, r_out_in, r_out_out, k_p, k_g, is_inner_inlet=False)
    fluid = TemperatureDependentFluidData('MPG', 20)
    flow_data = ConstantFlowRate(mfr=0.5)
    pipe.calculate_resistances(fluid, flow_data, temperature=20)
    model = pipe.pipe_model(2, borehole)
    assert np.isclose(model.effective_borehole_thermal_resistance(0.5, 4180), 0.17312532151975354)

    # pygfunction itself
    is_inner_inlet = True
    for i in range(1, 12, 2):
        pipe_ghe = CoaxialPipe(r_in_in, r_in_out, r_out_in, r_out_out, k_p, k_g, is_inner_inlet=False)
        fluid = TemperatureDependentFluidData('MPG', 20)
        flow_data = ConstantFlowRate(mfr=0.5)
        pipe_ghe.calculate_resistances(fluid, flow_data, temperature=20)
        pipe = gt.pipes.Coaxial(
            pos=(0.0, 0.0),
            r_in=np.array([r_out_in, r_in_in]) if is_inner_inlet else np.array([r_in_in, r_out_in]),
            r_out=np.array([r_out_out, r_in_out]) if is_inner_inlet else np.array([r_in_out, r_out_out]),
            borehole=borehole,
            k_s=i,
            k_g=k_g,
            R_ff=pipe_ghe.R_ff,
            R_fp=pipe_ghe.R_fp,
            J=2,
        )


def test_calculate_borehole_equivalent_resistance_coaxial_different_outer_conductivity():
    pipe = CoaxialPipe(r_in_in, r_in_out, r_out_in, r_out_out, k_p, k_g, is_inner_inlet=True, k_p_out=0.2)
    fluid = TemperatureDependentFluidData('MPG', 20)
    flow_data = ConstantFlowRate(mfr=0.5)
    pipe.calculate_resistances(fluid, flow_data, temperature=20)
    borehole = gt.boreholes.Borehole(100, 1, 0.075, 0, 0)
    model = pipe.pipe_model(2, borehole)
    assert np.isclose(model.effective_borehole_thermal_resistance(0.5, 4180), 0.22128574562981232)


def test_pipe_data_equal_coaxial():
    data = CoaxialPipe(r_in_in, r_in_out, r_out_in, r_out_out, k_p, k_g, is_inner_inlet=True)
    data2 = CoaxialPipe(r_in_in, r_in_out, r_out_in, r_out_out, k_p, k_g, is_inner_inlet=True)
    assert data == data2


def test_pipe_data_unequal_coaxial():
    data = CoaxialPipe(r_in_in, r_in_out, r_out_in, r_out_out, k_p, k_g, is_inner_inlet=True)
    data2 = CoaxialPipe(r_in_in, r_in_out, r_out_in, r_out_out, k_p, k_g, is_inner_inlet=False)
    assert data != data2


def test_pipe_data_unequal_cross():
    data = MultipleUTube(1, 0.015, 0.02, 0.4, 0.05, 2)
    data2 = CoaxialPipe(r_in_in, r_in_out, r_out_in, r_out_out, k_p, k_g, is_inner_inlet=True)
    assert data != data2
    assert data2 != data


def test_reynolds_number():
    fluid_data = ConstantFluidData(0.568, 998, 4180, 1e-3)
    flow_data = ConstantFlowRate(mfr=0.2)
    double = MultipleUTube(1, 0.015, 0.02, 0.4, 0.05, 2)
    assert np.isclose(double.Re(fluid_data=fluid_data, flow_rate_data=flow_data), 4244.131815783876)
    coaxial = CoaxialPipe(r_in_in, r_in_out, r_out_in, r_out_out, k_p, k_g, is_inner_inlet=True)
    assert np.isclose(coaxial.Re(fluid_data=fluid_data, flow_rate_data=flow_data), 1727.5977540504243)
    assert np.isclose(7234.108922823884, Separatus(1.5).Re(fluid_data, flow_data))

    fluid = TemperatureDependentFluidData('MPG', 30)
    flow = ConstantFlowRate(vfr=0.2)
    assert np.allclose(
        coaxial.Re(fluid_data=fluid, flow_rate_data=flow, temperature=np.array([0, 5]), borehole_length=200),
        [
            coaxial.Re(flow_rate_data=flow, fluid_data=fluid, temperature=0, borehole_length=200),
            coaxial.Re(flow_rate_data=flow, fluid_data=fluid, temperature=5, borehole_length=200),
        ],
    )
    fluid_data = ConstantFluidData(0.568, 998, 4180, 1e-3)

    # now with a flow per borefield
    flow_data = ConstantFlowRate(mfr=0.4, flow_per_borehole=False)
    double = MultipleUTube(1, 0.015, 0.02, 0.4, 0.05, 2)
    assert np.isclose(double.Re(fluid_data=fluid_data, flow_rate_data=flow_data, nb_of_boreholes=2), 4244.131815783876)
    coaxial = CoaxialPipe(r_in_in, r_in_out, r_out_in, r_out_out, k_p, k_g, is_inner_inlet=True)
    assert np.isclose(
        coaxial.Re(fluid_data=fluid_data, flow_rate_data=flow_data, nb_of_boreholes=2), 1727.5977540504243
    )
    assert np.isclose(7234.108922823884, Separatus(1.5).Re(fluid_data, flow_data, nb_of_boreholes=2))

    flow_data = ConstantFlowRate(mfr=0.2, flow_per_borehole=False, series_factor=2)
    double = MultipleUTube(1, 0.015, 0.02, 0.4, 0.05, 2)
    assert np.isclose(double.Re(fluid_data=fluid_data, flow_rate_data=flow_data, nb_of_boreholes=2), 4244.131815783876)
    coaxial = CoaxialPipe(r_in_in, r_in_out, r_out_in, r_out_out, k_p, k_g, is_inner_inlet=True)
    assert np.isclose(
        coaxial.Re(fluid_data=fluid_data, flow_rate_data=flow_data, nb_of_boreholes=2), 1727.5977540504243
    )
    assert np.isclose(7234.108922823884, Separatus(1.5).Re(fluid_data, flow_data, nb_of_boreholes=2))


def test_multiple_reynolds():
    fluid = TemperatureDependentFluidData('MPG', 30)
    flow = ConstantFlowRate(vfr=0.2)
    pipe = SingleUTube(1.5, 0.013, 0.016, 0.4, 0.035)
    assert np.allclose(
        pipe.Re(fluid_data=fluid, flow_rate_data=flow, temperature=np.array([0, 5])),
        [
            pipe.Re(flow_rate_data=flow, fluid_data=fluid, temperature=0),
            pipe.Re(flow_rate_data=flow, fluid_data=fluid, temperature=5),
        ],
    )


def test_pressure_drop():
    fluid_data = ConstantFluidData(0.568, 998, 4180, 1e-3)
    flow_data = ConstantFlowRate(mfr=0.3)
    single = MultipleUTube(1, 0.02, 0.02, 0.4, 0.05, 1)
    double = MultipleUTube(1, 0.013, 0.016, 0.4, 0.05, 2)
    assert np.isclose(single.pressure_drop(fluid_data, flow_data, 100), 4.474549607676448)
    assert np.isclose(single.pressure_drop(fluid_data, flow_data, 100, False), 4.4688388696204555)
    assert np.isclose(double.pressure_drop(fluid_data, flow_data, 100), 10.347836812519452)
    assert np.isclose(double.pressure_drop(fluid_data, flow_data, 100, False), 10.339838859988387)
    coaxial = CoaxialPipe(r_in_in, r_in_out, r_out_in, r_out_out, k_p, k_g, is_inner_inlet=True)
    assert np.isclose(coaxial.pressure_drop(fluid_data, flow_data, 100), 1.5408281632382186)
    assert np.isclose(19.84145159678991, Separatus(1.5).pressure_drop(fluid_data, flow_data, 100))

    # with flow rate per borefield
    flow_data = ConstantFlowRate(mfr=0.6, flow_per_borehole=False)
    single = MultipleUTube(1, 0.02, 0.02, 0.4, 0.05, 1)
    double = MultipleUTube(1, 0.013, 0.016, 0.4, 0.05, 2)
    assert np.isclose(single.pressure_drop(fluid_data, flow_data, 100, nb_of_boreholes=2), 4.474549607676448)
    assert np.isclose(
        single.pressure_drop(fluid_data, flow_data, 100, nb_of_boreholes=2, include_bend=False), 4.4688388696204555
    )
    assert np.isclose(double.pressure_drop(fluid_data, flow_data, 100, nb_of_boreholes=2), 10.347836812519452)
    assert np.isclose(
        double.pressure_drop(fluid_data, flow_data, 100, nb_of_boreholes=2, include_bend=False), 10.339838859988387
    )
    coaxial = CoaxialPipe(r_in_in, r_in_out, r_out_in, r_out_out, k_p, k_g, is_inner_inlet=True)
    assert np.isclose(coaxial.pressure_drop(fluid_data, flow_data, 100, nb_of_boreholes=2), 1.5408281632382186)
    assert np.isclose(19.84145159678991, Separatus(1.5).pressure_drop(fluid_data, flow_data, 100, nb_of_boreholes=2))

    flow_data = ConstantFlowRate(mfr=0.3, flow_per_borehole=False, series_factor=2)
    single = MultipleUTube(1, 0.02, 0.02, 0.4, 0.05, 1)
    double = MultipleUTube(1, 0.013, 0.016, 0.4, 0.05, 2)
    assert np.isclose(single.pressure_drop(fluid_data, flow_data, 100, nb_of_boreholes=2), 4.474549607676448)
    assert np.isclose(
        single.pressure_drop(fluid_data, flow_data, 100, nb_of_boreholes=2, include_bend=False), 4.4688388696204555
    )
    assert np.isclose(double.pressure_drop(fluid_data, flow_data, 100, nb_of_boreholes=2), 10.347836812519452)
    assert np.isclose(
        double.pressure_drop(fluid_data, flow_data, 100, nb_of_boreholes=2, include_bend=False), 10.339838859988387
    )
    coaxial = CoaxialPipe(r_in_in, r_in_out, r_out_in, r_out_out, k_p, k_g, is_inner_inlet=True)
    assert np.isclose(coaxial.pressure_drop(fluid_data, flow_data, 100, nb_of_boreholes=2), 1.5408281632382186)
    assert np.isclose(19.84145159678991, Separatus(1.5).pressure_drop(fluid_data, flow_data, 100, nb_of_boreholes=2))

    flow_range = np.linspace(0.1, 5, 8760)
    flow = VariableHourlyFlowRate(mfr=flow_range)
    control = []
    for val in flow_range:
        control.append(
            single.pressure_drop(
                fluid_data, ConstantFlowRate(mfr=val), 100, nb_of_boreholes=2, simulation_period=1, haaland=False
            )
        )
    assert np.allclose(
        control, single.pressure_drop(fluid_data, flow, 100, nb_of_boreholes=2, simulation_period=1, haaland=False)
    )
    control = []
    for val in flow_range:
        control.append(
            double.pressure_drop(
                fluid_data, ConstantFlowRate(mfr=val), 100, nb_of_boreholes=2, simulation_period=1, haaland=False
            )
        )
    assert np.allclose(
        control, double.pressure_drop(fluid_data, flow, 100, nb_of_boreholes=2, simulation_period=1, haaland=False)
    )
    control = []
    for val in flow_range:
        control.append(
            coaxial.pressure_drop(
                fluid_data, ConstantFlowRate(mfr=val), 100, nb_of_boreholes=2, simulation_period=1, haaland=False
            )
        )
    assert np.allclose(
        control, coaxial.pressure_drop(fluid_data, flow, 100, nb_of_boreholes=2, simulation_period=1, haaland=False)
    )
    control = []
    for val in flow_range:
        control.append(
            single.pressure_drop(
                fluid_data, ConstantFlowRate(mfr=val), 100, nb_of_boreholes=2, simulation_period=1, haaland=True
            )
        )
    assert np.allclose(
        control, single.pressure_drop(fluid_data, flow, 100, nb_of_boreholes=2, simulation_period=1, haaland=True)
    )
    control = []
    for val in flow_range:
        control.append(
            double.pressure_drop(
                fluid_data, ConstantFlowRate(mfr=val), 100, nb_of_boreholes=2, simulation_period=1, haaland=True
            )
        )
    assert np.allclose(
        control, double.pressure_drop(fluid_data, flow, 100, nb_of_boreholes=2, simulation_period=1, haaland=True)
    )
    control = []
    for val in flow_range:
        control.append(
            coaxial.pressure_drop(
                fluid_data, ConstantFlowRate(mfr=val), 100, nb_of_boreholes=2, simulation_period=1, haaland=True
            )
        )
    assert np.allclose(
        control, coaxial.pressure_drop(fluid_data, flow, 100, nb_of_boreholes=2, simulation_period=1, haaland=True)
    )


def test_pressure_drop_coaxial_laminar():
    # analytical solution for laminar flow: f = 64 / Re in both the inner pipe and the annulus
    mu, rho, length, flow = 5e-3, 1000, 100, 0.1e-3
    fluid_data = ConstantFluidData(0.5, rho, 4000, mu)
    flow_data = ConstantFlowRate(vfr=flow * 1000)
    coaxial = CoaxialPipe(0.013, 0.016, 0.0286, 0.0315, 0.4, 1.5)
    assert coaxial.Re(fluid_data, flow_data, type='inner') < 2300
    assert np.isclose(coaxial.Re(fluid_data, flow_data, type='inner'), 2 * rho * flow / (np.pi * mu * 0.013))
    assert coaxial.Re(fluid_data, flow_data, type='annulus') == coaxial.Re(fluid_data, flow_data)

    inner = 8 * mu * length * flow / (np.pi * 0.013**4) / 1000
    velocity = flow / (np.pi * (0.0286**2 - 0.016**2))
    annulus = 32 * mu * length * velocity / (2 * (0.0286 - 0.016)) ** 2 / 1000
    for haaland in (True, False):
        result = coaxial.pressure_drop(fluid_data, flow_data, length, include_bend=False, haaland=haaland)
        assert np.isclose(result, inner + annulus)


@pytest.mark.parametrize('flow', [0.1, 0.3, 0.8])
@pytest.mark.parametrize('haaland', [True, False])
def test_pressure_drop_coaxial_inner_pipe(flow, haaland):
    fluid_data = TemperatureDependentFluidData('MPG', 25, mass_percentage=False).create_constant(5)
    flow_data = ConstantFlowRate(vfr=flow)

    def pressure_drop(pipe, include_bend=False):
        return pipe.pressure_drop(fluid_data, flow_data, 100, include_bend, haaland=haaland)

    wide = CoaxialPipe(0.013, 0.016, 0.0286, 0.0315, 0.4, 1.5)
    narrow = CoaxialPipe(0.0073, 0.016, 0.0286, 0.0315, 0.4, 1.5)
    # the annulus is the same, so the difference is only due to the inner pipe. In a U-tube, the fluid flows twice through
    # a pipe with this radius.
    difference = [pressure_drop(MultipleUTube(1.5, r_in, 0.016, 0.4, 0.035, 1)) / 2 for r_in in (0.0073, 0.013)]
    assert pressure_drop(narrow) > 5 * pressure_drop(wide)
    assert np.isclose(pressure_drop(narrow) - pressure_drop(wide), difference[0] - difference[1])

    # local losses in both the inner pipe and the annulus
    velocities = flow / 1000 / (np.pi * np.array([0.013**2, 0.0286**2 - 0.016**2]))
    losses = np.sum(0.2 * fluid_data.rho() * velocities**2 / 2) / 1000
    assert np.isclose(pressure_drop(wide, True) - pressure_drop(wide), losses)


def test_muoviEllipse():
    test = MuoviEllipse(1.5, 37e-3, 26e-3, 3e-3, 0.3)
    flow_borehole = ConstantFlowRate(vfr=0.25)
    flow_borefield = ConstantFlowRate(vfr=0.5, flow_per_borehole=False)
    fluid = TemperatureDependentFluidData('MPG', 25)

    assert np.isclose(
        test.Re(fluid, flow_borehole, temperature=5), test.Re(fluid, flow_borefield, temperature=5, nb_of_boreholes=2)
    )
    assert np.isclose(test.Re(fluid, flow_borefield, temperature=5, nb_of_boreholes=2), 3088.788139647474)
    assert np.isclose(
        test.pressure_drop(fluid, flow_borehole, 100, temperature=5),
        test.pressure_drop(fluid, flow_borefield, 100, temperature=5, nb_of_boreholes=2),
    )
    assert np.isclose(
        test.pressure_drop(fluid, flow_borehole, 100, temperature=5, nb_of_boreholes=2), 49.37380156904086
    )

    borehole = gt.boreholes.Borehole(100, 1, 0.07, 0, 0)
    turbo1 = test

    assert np.isclose(
        test.explicit_model_borehole_resistance(
            fluid, flow_borehole, 2, borehole, use_explicit_models=True, temperature=5
        ),
        turbo1.explicit_model_borehole_resistance(
            fluid, flow_borehole, 2, borehole, use_explicit_models=True, temperature=5
        ),
    )

    # test array-model
    individual = []
    temp_range = np.arange(-5, 20, 1)
    for temp in temp_range:
        individual.append(test.calculate_convective_resistance(flow_borehole, fluid, temperature=temp))
    array = test.calculate_convective_resistance(flow_borehole, fluid, temperature=temp_range)
    assert np.allclose(array, individual)

    individual = []
    temp_range = np.arange(-5, 20, 1)
    for temp in temp_range:
        individual.append(test.calculate_convective_resistance(flow_borehole, fluid, temperature=temp, haaland=True))
    array = test.calculate_convective_resistance(flow_borehole, fluid, temperature=temp_range, haaland=True)
    assert np.allclose(array, individual)

    flow_range = np.linspace(0.1, 5, 8760)
    flow = VariableHourlyFlowRate(mfr=flow_range)
    control = []
    for val in flow_range:
        control.append(
            test.pressure_drop(
                fluid,
                ConstantFlowRate(mfr=val),
                100,
                nb_of_boreholes=2,
                simulation_period=1,
                temperature=0,
                haaland=False,
            )
        )
    assert np.allclose(
        control,
        test.pressure_drop(fluid, flow, 100, nb_of_boreholes=2, simulation_period=1, temperature=0, haaland=False),
    )
    control = []
    for val in flow_range:
        control.append(
            test.pressure_drop(
                fluid,
                ConstantFlowRate(mfr=val),
                100,
                nb_of_boreholes=2,
                simulation_period=1,
                temperature=0,
                haaland=True,
            )
        )
    assert np.allclose(
        control,
        test.pressure_drop(fluid, flow, 100, nb_of_boreholes=2, simulation_period=1, temperature=0, haaland=True),
    )

    # test other configurations
    MuoviEllipse(1.5, 46e-3, 33e-3, 3e-3, 0.3)
    MuoviEllipse(1.5, 51e-3, 37e-3, 3e-3, 0.3)
    MuoviEllipse(1.5, 58e-3, 41e-3, 3e-3, 0.3)
    MuoviEllipse(1.5, 64e-3, 45e-3, 3e-3, 0.3)
    MuoviEllipse(1.5, 73e-3, 52e-3, 3e-3, 0.3)


def test_muoviEllipse_error():
    with pytest.raises(ValueError):
        MuoviEllipse(1.5, 0.2, 0.2, 0.04, 0.03)
    with pytest.raises(ValueError):
        MuoviEllipse(1.5, 0.2, 0.2, 0.04, 0.3)

    test = MuoviEllipse(1.5, 37e-3, 26e-3, 3e-3, 0.3)

    with pytest.raises(NotImplementedError):
        test.pipe_model(3, gt.boreholes.Borehole(100, 1, 0.075, 0, 0))

    flow_borefield = ConstantFlowRate(vfr=0.5, flow_per_borehole=False)
    fluid = TemperatureDependentFluidData('MPG', 25)

    with pytest.raises(NotImplementedError):
        test.calculate_resistances(fluid, flow_borefield)


def test_muoviEllipse_repr():
    test = MuoviEllipse(1.5, 37e-3, 26e-3, 3e-3, 0.03)
    assert {
        'a [mm]': 37.0,
        'b [mm]': 26.0,
        'k_g [W/(m·K)]': 1.5,
        'spacing [mm]': 30.0,
        'thickness [mm]': 3.0,
        'type': 'MuoviELLIPSE',
    } == test.__export__()


def test_draw_muoviellipse(monkeypatch):
    monkeypatch.setattr(plt, 'show', lambda: None)
    test = MuoviEllipse(1.5, 37e-3, 26e-3, 3, 0.3)
    test.draw_borehole_internal(90e-3)


def test_powerwave_coax_repr():
    test = PowerwaveCoax(1.5)
    assert {'k_g [W/(m·K)]': 1.5, 'type': 'JANSEN powerwave coax'} == test.__export__()


def test_draw_powerwave_coax(monkeypatch):
    monkeypatch.setattr(plt, 'show', lambda: None)
    test = PowerwaveCoax(1.5)
    test.draw_borehole_internal(90e-3)


def test_powerwave_coax_re():
    test = PowerwaveCoax(1.5)
    fluid = TemperatureDependentFluidData('MPG', 25).create_constant(5)
    flow = ConstantFlowRate(mfr=0.3)
    assert np.isclose(test.Re(fluid, flow, 'inner'), 3318.780919222091)
    assert np.isclose(test.Re(fluid, flow, 'annulus'), 1020.5640854884844)
    assert np.isclose(test.Re(fluid, flow, 'avg'), 0.5 * 1020.5640854884844 + 0.5 * 3318.780919222091)
    single = SingleUTube(1.5, 0.0131, 0.016, 0.4, 0.035)
    assert np.isclose(single.Re(fluid, flow), 3318.780919222091)


def test_powerwave_coax_laminar_lower_bound():
    # in the laminar regime, the corrugated annulus cannot have a lower pressure drop than the smooth annulus
    # which fully encloses it (analytical solution)
    test = PowerwaveCoax(1.5)
    fluid = TemperatureDependentFluidData('MPG', 25).create_constant(5)
    flow = ConstantFlowRate(vfr=0.1)
    length = 100
    r_o, r_i = 57.2e-3 / 2, test.r_in_out
    shape = r_o**4 - r_i**4 - (r_o**2 - r_i**2) ** 2 / np.log(r_o / r_i)
    dp_annulus = 8 * fluid.mu() * 0.1e-3 * length / (np.pi * shape) / 1000
    dp_inner = 8 * fluid.mu() * 0.1e-3 * length / (np.pi * test.r_in_in**4) / 1000
    assert test.pressure_drop(fluid, flow, length) > dp_inner + dp_annulus


def test_powerwave_coax_include_bend():
    test = PowerwaveCoax(1.5)
    fluid = TemperatureDependentFluidData('MPG', 25).create_constant(5)
    flow = ConstantFlowRate(vfr=0.3)
    with_bend = test.pressure_drop(fluid, flow, 100)
    without_bend = test.pressure_drop(fluid, flow, 100, include_bend=False)

    # local losses in both the inner pipe and the annulus
    v_inner = 0.3e-3 / (np.pi * test.r_in_in**2)
    v_annulus = 0.3e-3 / (np.pi * (test.r_eq**2 - test.r_in_out**2))
    assert np.isclose(with_bend - without_bend, 0.2 * fluid.rho() * (v_inner**2 + v_annulus**2) / 2 / 1000)
    # without the bend, the pressure drop is proportional to the length
    assert np.isclose(test.pressure_drop(fluid, flow, 200, include_bend=False), 2 * without_bend)


def test_powerwave_not_implemeneted():
    test = PowerwaveCoax(1.5)
    with pytest.raises(NotImplementedError):
        test.pipe_model(3, gt.boreholes.Borehole(100, 1, 0.075, 0, 0))
    with pytest.raises(NotImplementedError):
        test.calculate_resistances(None, None)


def test_powerwave_coax():
    test = PowerwaveCoax(1.5)
    flow_borehole = ConstantFlowRate(vfr=0.25)
    flow_borefield = ConstantFlowRate(vfr=0.5, flow_per_borehole=False)
    fluid = TemperatureDependentFluidData('MPG', 25)

    assert np.isclose(
        test.Re(fluid, flow_borehole, temperature=5), test.Re(fluid, flow_borefield, temperature=5, nb_of_boreholes=2)
    )
    assert np.isclose(
        test.pressure_drop(fluid, flow_borehole, 100, temperature=5),
        test.pressure_drop(fluid, flow_borefield, 100, temperature=5, nb_of_boreholes=2),
    )
    assert np.isclose(test.pressure_drop(fluid, flow_borehole, 100, temperature=5), 31.988710792222538)

    borehole = gt.boreholes.Borehole(100, 1, 0.07, 0, 0)
    turbo1 = test

    assert np.isclose(
        test.explicit_model_borehole_resistance(
            fluid, flow_borehole, 2, borehole, use_explicit_models=True, temperature=5
        ),
        turbo1.explicit_model_borehole_resistance(
            fluid, flow_borehole, 2, borehole, use_explicit_models=True, temperature=5
        ),
    )
    assert np.isclose(
        test.explicit_model_borehole_resistance(
            fluid, flow_borehole, 2, borehole, use_explicit_models=True, temperature=5
        ),
        0.16053062881328492,
    )

    # test array-model
    individual = []
    temp_range = np.arange(-5, 20, 1)
    for temp in temp_range:
        individual.append(test.calculate_convective_resistance(flow_borehole, fluid, temperature=temp)[0])
    array = test.calculate_convective_resistance(flow_borehole, fluid, temperature=temp_range)[0]
    assert np.allclose(array, individual)

    individual = []
    temp_range = np.arange(-5, 20, 1)
    for temp in temp_range:
        individual.append(test.calculate_convective_resistance(flow_borehole, fluid, temperature=temp)[1])
    array = test.calculate_convective_resistance(flow_borehole, fluid, temperature=temp_range)[1]
    assert np.allclose(array, individual)
    individual = []
    temp_range = np.arange(-5, 20, 1)
    for temp in temp_range:
        individual.append(test.calculate_convective_resistance(flow_borehole, fluid, temperature=temp, haaland=True)[1])
    array = test.calculate_convective_resistance(flow_borehole, fluid, temperature=temp_range, haaland=True)[1]
    assert np.allclose(array, individual)

    flow_range = np.linspace(0.1, 5, 8760)
    flow = VariableHourlyFlowRate(mfr=flow_range)
    control = []
    for val in flow_range:
        control.append(
            test.pressure_drop(
                fluid,
                ConstantFlowRate(mfr=val),
                100,
                nb_of_boreholes=2,
                simulation_period=1,
                temperature=0,
                haaland=False,
            )
        )
    assert np.allclose(
        control,
        test.pressure_drop(fluid, flow, 100, nb_of_boreholes=2, simulation_period=1, temperature=0, haaland=False),
    )
    control = []
    for val in flow_range:
        control.append(
            test.pressure_drop(
                fluid,
                ConstantFlowRate(mfr=val),
                100,
                nb_of_boreholes=2,
                simulation_period=1,
                temperature=0,
                haaland=True,
            )
        )
    assert np.allclose(
        control,
        test.pressure_drop(fluid, flow, 100, nb_of_boreholes=2, simulation_period=1, temperature=0, haaland=True),
    )


def test_turbocollector():
    turbo = Turbocollector(1.5, 0.013, 0.016, 0.035, 1)
    flow_borehole = ConstantFlowRate(vfr=0.25)
    flow_borefield = ConstantFlowRate(vfr=0.5, flow_per_borehole=False)
    fluid = TemperatureDependentFluidData('MPG', 25)

    assert np.isclose(
        turbo.Re(fluid, flow_borehole, temperature=5), turbo.Re(fluid, flow_borefield, temperature=5, nb_of_boreholes=2)
    )
    # TODO test Rb en Dp
    assert np.isclose(
        turbo.pressure_drop(fluid, flow_borehole, 100, temperature=5),
        turbo.pressure_drop(fluid, flow_borefield, 100, temperature=5, nb_of_boreholes=2),
    )
    borehole = gt.boreholes.Borehole(100, 1, 0.07, 0, 0)
    turbo1 = turbo
    turbo.calculate_resistances(fluid, flow_borehole, temperature=5)
    turbo1.calculate_resistances(fluid, flow_borefield, temperature=5, nb_of_boreholes=2)

    assert np.isclose(
        turbo.pipe_model(2, borehole).effective_borehole_thermal_resistance(
            flow_borehole.mfr_borehole(fluid, temperature=5), fluid.cp(temperature=5)
        ),
        turbo1.pipe_model(2, borehole).effective_borehole_thermal_resistance(
            flow_borefield.mfr_borehole(fluid, temperature=5, nb_of_boreholes=2), fluid.cp(temperature=5)
        ),
    )

    # test array-model
    individual = []
    temp_range = np.arange(-5, 20, 1)
    for temp in temp_range:
        turbo.calculate_resistances(fluid, flow_borehole, temperature=temp)
        individual.append(turbo.R_f)
    array = turbo.calculate_convective_resistance(flow_borehole, fluid, temperature=temp_range)
    assert np.allclose(array, individual)

    individual = []
    temp_range = np.arange(-5, 20, 1)
    turbo.number_of_pipes = 2
    for temp in temp_range:
        turbo.calculate_resistances(fluid, flow_borehole, temperature=temp)
        individual.append(turbo.R_f)
    array = turbo.calculate_convective_resistance(flow_borehole, fluid, temperature=temp_range)
    assert np.allclose(array, individual)
    flow_borehole = ConstantFlowRate(vfr=1)

    individual = []
    temp_range = np.arange(-5, 20, 1)
    turbo.number_of_pipes = 1
    for temp in temp_range:
        turbo.calculate_resistances(fluid, flow_borehole, temperature=temp, haaland=True)
        individual.append(turbo.R_f)
    array = turbo.calculate_convective_resistance(flow_borehole, fluid, temperature=temp_range, haaland=True)
    assert np.allclose(array, individual)

    flow_range = np.linspace(0.1, 5, 8760)
    flow = VariableHourlyFlowRate(mfr=flow_range)
    control = []
    for val in flow_range:
        control.append(
            turbo.pressure_drop(
                fluid,
                ConstantFlowRate(mfr=val),
                100,
                nb_of_boreholes=2,
                simulation_period=1,
                temperature=0,
                haaland=False,
            )
        )
    assert np.allclose(
        control,
        turbo.pressure_drop(fluid, flow, 100, nb_of_boreholes=2, simulation_period=1, temperature=0, haaland=False),
    )
    control = []
    for val in flow_range:
        control.append(
            turbo.pressure_drop(
                fluid,
                ConstantFlowRate(mfr=val),
                100,
                nb_of_boreholes=2,
                simulation_period=1,
                temperature=0,
                haaland=True,
            )
        )
    assert np.allclose(
        control,
        turbo.pressure_drop(fluid, flow, 100, nb_of_boreholes=2, simulation_period=1, temperature=0, haaland=True),
    )


def test_conical_pipe_get_pipe_model():
    pipe = ConicalPipe(1.5, 0.0135, 0.013, 80, 160, 0.016, 0.4, 0.035, 1)
    with pytest.raises(ValueError):
        pipe._get_pipe_model(1)
    with pytest.raises(ValueError):
        pipe._get_pipe_model(170)

    assert pipe._top_pipe == MultipleUTube(1.5, 0.0135, 0.016, 0.4, 0.035, 1)
    assert pipe._end_pipe == MultipleUTube(1.5, 0.013, 0.016, 0.4, 0.035, 1)

    assert pipe._top_pipe == pipe._get_pipe_model(80)[0]
    assert pipe._top_pipe == pipe._get_pipe_model(80)[1]
    assert MultipleUTube(1.5, 0.01325, 0.016, 0.4, 0.035, 1) == pipe._get_pipe_model(160)[0]
    assert pipe._end_pipe == pipe._get_pipe_model(160)[1]


def test_conical_resistances():
    pipe = ConicalPipe(1.5, 0.0135, 0.013, 80, 160, 0.016, 0.4, 0.035, 1)
    pipe.use_approx = True
    begin_pipe = SingleUTube(1.5, 0.0135, 0.016, 0.4, 0.035)
    fluid = TemperatureDependentFluidData('MPG', 20).create_constant(0)
    flow = ConstantFlowRate(vfr=0.2)

    # below threshold
    pipe.calculate_resistances(fluid, flow, 60)
    begin_pipe.calculate_resistances(fluid, flow, borehole_length=60)

    assert pipe.R_p == begin_pipe.R_p
    assert pipe.R_f == begin_pipe.R_f

    pipe.calculate_resistances(fluid, flow, 100)
    assert np.isclose(0.06797080927504552, pipe.R_p)
    assert np.isclose(0.18460159035588664, pipe.R_f)

    pipe.calculate_resistances(fluid, flow, 200)
    assert np.isclose(0.07360723858372777, pipe.R_p)
    assert np.isclose(0.17492415197256533, pipe.R_f)

    flow = ConstantFlowRate(vfr=0.4, flow_per_borehole=False)

    pipe.calculate_resistances(fluid, flow, 60, nb_of_boreholes=2)
    begin_pipe.calculate_resistances(fluid, flow, borehole_length=60, nb_of_boreholes=2)

    assert pipe.R_p == begin_pipe.R_p
    assert pipe.R_f == begin_pipe.R_f

    pipe.calculate_resistances(fluid, flow, 100, nb_of_boreholes=2)
    assert np.isclose(0.06797080927504552, pipe.R_p)
    assert np.isclose(0.18460159035588664, pipe.R_f)

    pipe.calculate_resistances(fluid, flow, 200, nb_of_boreholes=2)
    assert np.isclose(0.07360723858372777, pipe.R_p)
    assert np.isclose(0.17492415197256533, pipe.R_f)

    flow = ConstantFlowRate(vfr=0.2)

    pipe.use_approx = False
    # below threshold
    pipe.calculate_resistances(fluid, flow, 60)
    begin_pipe.calculate_resistances(fluid, flow, borehole_length=60)

    assert np.isclose(pipe.R_p, begin_pipe.R_p)
    assert np.isclose(pipe.R_f, begin_pipe.R_f)

    pipe.calculate_resistances(fluid, flow, 100)
    assert np.isclose(0.06797080927504552, pipe.R_p)
    assert np.isclose(0.18460159035588664, pipe.R_f)

    pipe.calculate_resistances(fluid, flow, 200)
    assert np.isclose(0.07358834823796871, pipe.R_p)
    assert np.isclose(0.17827314935787522, pipe.R_f)


def test_conical_convective_resistance():
    pipe = ConicalPipe(1.5, 0.0135, 0.013, 80, 160, 0.016, 0.4, 0.035, 1)
    pipe.use_approx = True
    fluid = TemperatureDependentFluidData('MPG', 20)

    flow = ConstantFlowRate(vfr=0.2)
    temp_range = np.arange(-5, 20, 1)
    individual = []
    for temp in temp_range:
        pipe.calculate_resistances(fluid, flow, temperature=temp, borehole_length=200)
        individual.append(pipe.R_f)
    array = pipe.calculate_convective_resistance(flow, fluid, temperature=temp_range, borehole_length=200)
    assert np.allclose(array, individual)
    pipe.use_approx = False
    individual = []
    for temp in temp_range:
        pipe.calculate_resistances(fluid, flow, temperature=temp, borehole_length=200)
        individual.append(pipe.R_f)
    array = pipe.calculate_convective_resistance(flow, fluid, temperature=temp_range, borehole_length=200)
    assert np.allclose(array, individual)


def test_conical_pressure_drop():
    pipe = ConicalPipe(1.5, 0.0135, 0.013, 80, 160, 0.016, 0.4, 0.035, 1)
    fluid = TemperatureDependentFluidData('MPG', 20).create_constant(0)
    flow = ConstantFlowRate(vfr=0.2)
    assert 0 == pipe._pressure_conical(fluid, flow, end=80)
    flow_range = np.linspace(0.1, 5, 8760)
    flow = VariableHourlyFlowRate(mfr=flow_range)
    control = []
    for val in flow_range[:100]:
        control.append(
            pipe.pressure_drop(
                fluid,
                ConstantFlowRate(mfr=val),
                100,
                nb_of_boreholes=2,
                simulation_period=1,
                temperature=0,
                haaland=False,
            )
        )
    assert np.allclose(
        control,
        pipe.pressure_drop(fluid, flow, 100, nb_of_boreholes=2, simulation_period=1, temperature=0, haaland=False)[
            :100
        ],
    )
    control = []
    for val in flow_range[:100]:
        control.append(
            pipe.pressure_drop(
                fluid,
                ConstantFlowRate(mfr=val),
                100,
                nb_of_boreholes=2,
                simulation_period=1,
                temperature=0,
                haaland=True,
            )
        )
    assert np.allclose(
        control,
        pipe.pressure_drop(fluid, flow, 100, nb_of_boreholes=2, simulation_period=1, temperature=0, haaland=True)[:100],
    )


def test_conical_pressure_drop_total():
    pipe = ConicalPipe(1.5, 0.0135, 0.013, 80, 160, 0.016, 0.4, 0.035, 1)
    pipe_double = ConicalPipe(1.5, 0.0135, 0.013, 80, 160, 0.016, 0.4, 0.035, 2)
    pipe.use_approx = True
    pipe_double.use_approx = True
    fluid = TemperatureDependentFluidData('MPG', 20).create_constant(0)
    flow = ConstantFlowRate(vfr=0.2)

    assert pipe._top_pipe.pressure_drop(fluid, flow, 60) == pipe.pressure_drop(fluid, flow, 60)
    assert np.isclose(13.287983793150875, pipe.pressure_drop(fluid, flow, 100))
    assert np.isclose(31.27107478947142, pipe.pressure_drop(fluid, flow, 180))
    assert pipe_double._top_pipe.pressure_drop(fluid, flow, 60) == pipe_double.pressure_drop(fluid, flow, 60)
    assert np.isclose(6.640762214442462, pipe_double.pressure_drop(fluid, flow, 100))
    assert np.isclose(12.552561831103098, pipe_double.pressure_drop(fluid, flow, 180))

    # more accurate simulate using the average integral theorem
    pipe.use_approx = False
    pipe_double.use_approx = False
    fluid = TemperatureDependentFluidData('MPG', 20).create_constant(0)
    flow = ConstantFlowRate(vfr=0.2)

    assert np.isclose(7.94740480425995, pipe.pressure_drop(fluid, flow, 60))
    assert np.isclose(13.287595907784938, pipe.pressure_drop(fluid, flow, 100))
    # this is significantly lower than the approximation, since there is a laminar-transient boundary crossed
    # in the approximation, this causes the whole conical section to become transient, where the more accurate method
    # only makes part of it transient, leading to a lower pressure drop in the end
    assert np.isclose(28.719002126170835, pipe.pressure_drop(fluid, flow, 180))
    assert np.isclose(pipe_double._top_pipe.pressure_drop(fluid, flow, 60), pipe_double.pressure_drop(fluid, flow, 60))
    assert np.isclose(6.640568081247919, pipe_double.pressure_drop(fluid, flow, 100))
    assert np.isclose(12.539012292217867, pipe_double.pressure_drop(fluid, flow, 180))

    fluid = TemperatureDependentFluidData('MPG', 20)
    flow = ConstantFlowRate(mfr=0.2)

    assert np.isclose(7.790713878176526, pipe.pressure_drop(fluid, flow, 60, temperature=0))
    assert np.isclose(13.025770150586625, pipe.pressure_drop(fluid, flow, 100, temperature=0))
    assert np.isclose(12.292102456222025, pipe_double.pressure_drop(fluid, flow, 180, temperature=0))

    flow = ConstantFlowRate(mfr=0.4, flow_per_borehole=False)
    assert np.isclose(7.790713878176526, pipe.pressure_drop(fluid, flow, 60, temperature=0, nb_of_boreholes=2))
    assert np.isclose(13.025770150586625, pipe.pressure_drop(fluid, flow, 100, temperature=0, nb_of_boreholes=2))
    assert np.isclose(12.292102456222025, pipe_double.pressure_drop(fluid, flow, 180, temperature=0, nb_of_boreholes=2))


def test_conical_reynolds():
    pipe = ConicalPipe(1.5, 0.0135, 0.013, 80, 160, 0.016, 0.4, 0.035, 1)
    pipe_double = ConicalPipe(1.5, 0.0135, 0.013, 80, 160, 0.016, 0.4, 0.035, 2)
    begin_pipe = SingleUTube(1.5, 0.0135, 0.016, 0.4, 0.035)
    fluid = TemperatureDependentFluidData('MPG', 20).create_constant(0)
    flow = ConstantFlowRate(vfr=0.2)
    assert begin_pipe.Re(fluid, flow) == pipe.Re(fluid, flow, borehole_length=60)
    assert np.isclose(begin_pipe.Re(fluid, flow) / 2, pipe_double.Re(fluid, flow, borehole_length=60))
    pipe = ConicalPipe(1.5, 0.0135, 0.013, 0, 100, 0.016, 0.4, 0.035, 1)
    assert np.isclose(2273.275997711447, pipe.Re(fluid, flow, borehole_length=100))
    assert np.isclose(1116.4960021656223, pipe_double.Re(fluid, flow, borehole_length=100))
    pipe = ConicalPipe(1.5, 0.0135, 0.013, 0, 100, 0.016, 0.4, 0.035, 1)
    assert np.isclose(2294.99693335425, pipe.Re(fluid, flow, borehole_length=200))

    pipe = ConicalPipe(1.5, 0.0135, 0.013, 80, 160, 0.016, 0.4, 0.035, 1)
    pipe_double = ConicalPipe(1.5, 0.0135, 0.013, 80, 160, 0.016, 0.4, 0.035, 2)
    begin_pipe = SingleUTube(1.5, 0.0135, 0.016, 0.4, 0.035)
    fluid = TemperatureDependentFluidData('MPG', 20).create_constant(0)
    flow = ConstantFlowRate(vfr=0.4, flow_per_borehole=False)
    assert begin_pipe.Re(fluid, flow, nb_of_boreholes=2) == pipe.Re(fluid, flow, borehole_length=60, nb_of_boreholes=2)
    assert np.isclose(
        begin_pipe.Re(fluid, flow, nb_of_boreholes=2) / 2,
        pipe_double.Re(fluid, flow, borehole_length=60, nb_of_boreholes=2),
    )
    pipe = ConicalPipe(1.5, 0.0135, 0.013, 0, 100, 0.016, 0.4, 0.035, 1)
    assert np.isclose(2273.275997711447, pipe.Re(fluid, flow, borehole_length=100, nb_of_boreholes=2))
    assert np.isclose(1116.4960021656223, pipe_double.Re(fluid, flow, borehole_length=100, nb_of_boreholes=2))
    pipe = ConicalPipe(1.5, 0.0135, 0.013, 0, 100, 0.016, 0.4, 0.035, 1)
    assert np.isclose(2294.99693335425, pipe.Re(fluid, flow, borehole_length=200, nb_of_boreholes=2))

    flow = ConstantFlowRate(mfr=0.2)
    pipe = ConicalPipe(1.5, 0.0135, 0.013, 80, 160, 0.016, 0.4, 0.035, 1)

    assert begin_pipe.Re(fluid, flow) == pipe.Re(fluid, flow, borehole_length=70)
    assert np.isclose(begin_pipe.Re(fluid, flow) / 2, pipe_double.Re(fluid, flow, borehole_length=60))
    pipe = ConicalPipe(1.5, 0.0135, 0.013, 0, 100, 0.016, 0.4, 0.035, 1)
    assert np.isclose(2228.5248303199014, pipe.Re(fluid, flow, borehole_length=100))
    assert np.isclose(1094.5169289975574, pipe_double.Re(fluid, flow, borehole_length=100))
    pipe = ConicalPipe(1.5, 0.0135, 0.013, 0, 100, 0.016, 0.4, 0.035, 1)
    assert np.isclose(2249.818172820547, pipe.Re(fluid, flow, borehole_length=200))

    fluid = TemperatureDependentFluidData('MPG', 30)
    flow = ConstantFlowRate(vfr=0.2)
    assert np.allclose(
        pipe.Re(fluid_data=fluid, flow_rate_data=flow, temperature=np.array([0, 5]), borehole_length=200),
        [
            pipe.Re(flow_rate_data=flow, fluid_data=fluid, temperature=0, borehole_length=200),
            pipe.Re(flow_rate_data=flow, fluid_data=fluid, temperature=5, borehole_length=200),
        ],
    )


def test_separatus():
    separatus = Separatus(1.5)
    single = SingleUTube(r_in=(35.74 / 2 - 3) * 0.001, r_out=(35.74 / 2) * 0.001, k_p=0.44, D_s=36 / 2 * 0.001)
    fluid = TemperatureDependentFluidData('MPG', 30)
    flow = ConstantFlowRate(vfr=0.2)
    temp_range = np.arange(-5, 20, 1)

    assert np.allclose(
        separatus.calculate_convective_resistance(flow, fluid, temperature=temp_range),
        single.calculate_convective_resistance(flow, fluid, temperature=temp_range),
    )

    fluid_data = ConstantFluidData(0.568, 998, 4180, 1e-3)
    flow_data = ConstantFlowRate(mfr=0.2)
    separatus = Separatus(1.5)

    # test array-model
    individual = []
    temp_range = np.arange(-5, 20, 1)
    for temp in temp_range:
        separatus.calculate_resistances(fluid_data, flow_data, temperature=temp)
        individual.append(separatus.R_f)
    array = separatus.calculate_convective_resistance(flow_data, fluid_data, temperature=temp_range)
    assert np.allclose(array, individual)

    # test array-model
    individual = []
    fluid_data = TemperatureDependentFluidData('MPG', 25)
    temp_range = np.arange(-5, 20, 1)
    for temp in temp_range:
        separatus.calculate_resistances(fluid_data, flow_data, temperature=temp)
        individual.append(separatus.R_f)
    array = separatus.calculate_convective_resistance(flow_data, fluid_data, temperature=temp_range)
    assert np.allclose(array, individual)

    # test array-model
    individual = []
    fluid_data = TemperatureDependentFluidData('MPG', 25)
    temp_range = np.arange(-5, 20, 1)
    borehole = Borehole(fluid_data, separatus, flow_data)
    for temp in temp_range:
        Rb = borehole.get_Rb(100, 1, 0.075, 2, temperature=temp, use_explicit_models=False)
        individual.append(Rb)
    array = borehole.get_Rb(100, 1, 0.075, 2, temperature=temp_range, use_explicit_models=True)
    assert np.allclose(array, individual)
    flow_range = np.linspace(0.1, 5, 8760)
    flow = VariableHourlyFlowRate(mfr=flow_range)
    control = []
    for val in flow_range:
        control.append(
            separatus.pressure_drop(
                fluid,
                ConstantFlowRate(mfr=val),
                100,
                nb_of_boreholes=2,
                simulation_period=1,
                temperature=0,
                haaland=False,
            )
        )
    assert np.allclose(
        control,
        separatus.pressure_drop(fluid, flow, 100, nb_of_boreholes=2, simulation_period=1, temperature=0, haaland=False),
    )
    control = []
    for val in flow_range:
        control.append(
            separatus.pressure_drop(
                fluid,
                ConstantFlowRate(mfr=val),
                100,
                nb_of_boreholes=2,
                simulation_period=1,
                temperature=0,
                haaland=True,
            )
        )
    assert np.allclose(
        control,
        separatus.pressure_drop(fluid, flow, 100, nb_of_boreholes=2, simulation_period=1, temperature=0, haaland=True),
    )


def test_explicit_method_errors():
    single = SingleUTube(1.5, 0.013, 0.016, 0.04, 0.035)
    double = DoubleUTube(1.5, 0.013, 0.016, 0.04, 0.035)
    triple = MultipleUTube(1.5, 0.013, 0.016, 0.04, 0.035, 3)
    flow_borehole = ConstantFlowRate(vfr=0.25)
    fluid = TemperatureDependentFluidData('MPG', 25).create_constant(0)
    borehole = gt.boreholes.Borehole(100, 1, 0.075, 0, 0)

    with pytest.raises(NotImplementedError):
        single.explicit_model_borehole_resistance(fluid, flow_borehole, 2, borehole, order=3)
    with pytest.raises(NotImplementedError):
        double.explicit_model_borehole_resistance(fluid, flow_borehole, 2, borehole, order=2)
    with pytest.raises(NotImplementedError):
        triple.explicit_model_borehole_resistance(fluid, flow_borehole, 2, borehole, order=2)


def test_explicit_models_double_U():
    fluid = ConstantFluidData(0.5, 997, 4180, 1e-3)
    flow = ConstantFlowRate(vfr=1.5 / 3.6)
    pipe = DoubleUTube(1.5, 0.013, 0.016, 0.04, 0.02263, config='adjacent')

    borehole = gt.boreholes.Borehole(200, 1, 0.0575, 0, 0)
    assert np.isclose(0.11158, pipe.explicit_model_borehole_resistance(fluid, flow, 3, borehole, 0, R_p=0.05))
    assert np.isclose(
        0.10619291343027408, pipe.explicit_model_borehole_resistance(fluid, flow, 3, borehole, 1, R_p=0.05)
    )

    pipe = DoubleUTube(1.5, 0.013, 0.016, 0.04, 0.02811, config='adjacent')
    borehole = gt.boreholes.Borehole(200, 1, 0.0575, 0, 0)
    assert np.isclose(
        0.09129134992731155, pipe.explicit_model_borehole_resistance(fluid, flow, 3, borehole, 0, R_p=0.05)
    )
    assert np.isclose(
        0.08651348537507986, pipe.explicit_model_borehole_resistance(fluid, flow, 3, borehole, 1, R_p=0.05)
    )

    pipe = DoubleUTube(1.5, 0.013, 0.016, 0.04, 0.04150, config='adjacent')
    borehole = gt.boreholes.Borehole(200, 1, 0.0575, 0, 0)
    assert np.isclose(
        0.05621610475625225, pipe.explicit_model_borehole_resistance(fluid, flow, 3, borehole, 0, R_p=0.05)
    )
    assert np.isclose(
        0.05277181048770085, pipe.explicit_model_borehole_resistance(fluid, flow, 3, borehole, 1, R_p=0.05)
    )

    fluid = ConstantFluidData(0.5, 997, 4180, 1e-3)
    flow = ConstantFlowRate(vfr=1.5 / 3.6)
    pipe = DoubleUTube(1.5, 0.013, 0.016, 0.04, 0.02263, config='diagonal')

    borehole = gt.boreholes.Borehole(200, 1, 0.0575, 0, 0)
    assert np.isclose(
        0.13035143887026063, pipe.explicit_model_borehole_resistance(fluid, flow, 3, borehole, 0, R_p=0.05)
    )
    assert np.isclose(
        0.12352580854979858, pipe.explicit_model_borehole_resistance(fluid, flow, 3, borehole, 1, R_p=0.05)
    )

    pipe = DoubleUTube(1.5, 0.013, 0.016, 0.04, 0.02811, config='diagonal')
    borehole = gt.boreholes.Borehole(200, 1, 0.0575, 0, 0)
    assert np.isclose(
        0.10393757819451128, pipe.explicit_model_borehole_resistance(fluid, flow, 3, borehole, 0, R_p=0.05)
    )
    assert np.isclose(
        0.09823530789411018, pipe.explicit_model_borehole_resistance(fluid, flow, 3, borehole, 1, R_p=0.05)
    )

    pipe = DoubleUTube(1.5, 0.013, 0.016, 0.04, 0.04150, config='diagonal')
    borehole = gt.boreholes.Borehole(200, 1, 0.0575, 0, 0)
    assert np.isclose(
        0.06347912807774306, pipe.explicit_model_borehole_resistance(fluid, flow, 3, borehole, 0, R_p=0.05)
    )
    assert np.isclose(
        0.0595478420593229, pipe.explicit_model_borehole_resistance(fluid, flow, 3, borehole, 1, R_p=0.05)
    )


def test_groundwater_filled():
    fluid = TemperatureDependentFluidData('MEA', 25)
    flow = ConstantFlowRate(vfr=1.5 * 2 / 3.6)
    pipe = MultipleUTube(1.5, 0.0354 / 2, 0.02, 0.4, 0.035, number_of_pipes=1, groundwater_filled=True)
    borehole = gt.boreholes.Borehole(80, 0, 0.110 / 2, 0, 0)

    pipe.explicit_model_borehole_resistance(
        fluid,
        flow,
        3,
        borehole,
        temperature_borehole_wall=10,
        temperature=10,
        power=-30 * 80 * 9 / 1000,
        nb_of_boreholes=9,
    )

    with pytest.raises(ValueError):
        pipe.explicit_model_borehole_resistance(
            fluid, flow, 3, borehole, temperature=10, power=-30 * 80 * 9 / 1000, nb_of_boreholes=9
        )
    with pytest.raises(ValueError):
        pipe.pipe_model(2, borehole)
    # also with a geometry where the pipes do not touch the borehole wall
    pipe_free = MultipleUTube(1.5, 0.013, 0.016, 0.4, 0.03, number_of_pipes=1, groundwater_filled=True)
    with pytest.raises(ValueError):
        pipe_free.pipe_model(2, borehole)

    # array input gives the same result as scalar input
    fluid_mpg = TemperatureDependentFluidData('MPG', 25)
    flow_gw = ConstantFlowRate(vfr=0.3)
    bh = gt.boreholes.Borehole(200, 0, 0.115 / 2, 0, 0)
    for nb_pipes in (1, 2):
        pipe_gw = MultipleUTube(1.5, 0.013, 0.016, 0.4, 0.04, number_of_pipes=nb_pipes, groundwater_filled=True)
        T_f = np.array([2.6, 3.8, 13.2, 14.4])
        T_b = np.array([5.0, 5.0, 12.0, 12.0])
        power = np.array([-8.0, -4.0, 4.0, 8.0])
        scalar = [
            pipe_gw.explicit_model_borehole_resistance(
                fluid_mpg,
                flow_gw,
                3,
                bh,
                temperature=T_f[i],
                temperature_borehole_wall=T_b[i],
                power=power[i],
                nb_of_boreholes=1,
            )
            for i in range(4)
        ]
        array = pipe_gw.explicit_model_borehole_resistance(
            fluid_mpg, flow_gw, 3, bh, temperature=T_f, temperature_borehole_wall=T_b, power=power, nb_of_boreholes=1
        )
        assert np.allclose(scalar, array, rtol=2e-3)


# Spitler, J. D., Javed, S., & Ramstad, R. K. (2016). Natural convection in groundwater-filled boreholes used as ground
# heat exchangers. Applied Energy, 164, 352-365. https://doi.org/10.1016/j.apenergy.2015.11.041
# Table 3: TRT, heat rejection rate q [W/m] (negative = extraction, test 5), mean fluid temperature [°C],
# effective borehole resistance Rb* [mK/W], local borehole resistance Rb [mK/W], h_poc [W/(m²K)], h_BHW [W/(m²K)]
SPITLER_TABLE_3 = np.array(
    [
        [1, 67.26, 19.69, 0.0573, 0.0551, 258, 209],
        [1, 66.55, 20.16, 0.0578, 0.0556, 251, 207],
        [1, 67.46, 20.72, 0.0570, 0.0549, 252, 216],
        [1, 66.66, 21.10, 0.0557, 0.0536, 268, 223],
        [1, 67.76, 21.66, 0.0549, 0.0528, 232, 291],
        [1, 67.15, 20.92, 0.0562, 0.0541, 214, 295],
        [2, 68.43, 20.46, 0.0638, 0.0617, 236, 152],
        [2, 69.35, 20.95, 0.0626, 0.0604, 243, 158],
        [2, 69.23, 21.45, 0.0624, 0.0602, 259, 152],
        [2, 68.99, 21.91, 0.0618, 0.0597, 269, 150],
        [2, 69.25, 22.41, 0.0612, 0.0591, 285, 149],
        [2, 68.96, 21.64, 0.0621, 0.0600, 262, 152],
        [3, 24.93, 14.05, 0.0981, 0.0955, 141, 72],
        [3, 24.86, 14.56, 0.0978, 0.0951, 150, 70],
        [3, 24.85, 14.93, 0.0970, 0.0939, 176, 66],
        [3, 24.88, 14.65, 0.0975, 0.0947, 159, 68],
        [4, 24.77, 13.44, 0.0713, 0.0687, 212, 125],
        [4, 24.62, 14.05, 0.0707, 0.0681, 232, 120],
        [4, 24.64, 13.94, 0.0708, 0.0682, 228, 121],
        [4, 49.38, 18.35, 0.0590, 0.0550, 291, 200],
        [4, 49.78, 18.85, 0.0587, 0.0542, 297, 210],
        [4, 49.89, 19.42, 0.0587, 0.0539, 305, 209],
        [4, 49.78, 19.10, 0.0587, 0.0542, 300, 208],
        [4, 75.14, 23.57, 0.0510, 0.0456, 369, 358],
        [4, 75.41, 24.10, 0.0502, 0.0453, 383, 343],
        [4, 75.21, 24.50, 0.0485, 0.0438, 416, 368],
        [4, 75.56, 24.97, 0.0469, 0.0423, 428, 434],
        [4, 75.36, 24.48, 0.0485, 0.0437, 407, 383],
        [5, -44.61, 0.12, 0.0910, 0.0889, 124, 106],
        [5, -43.24, 0.16, 0.0865, 0.0842, 131, 119],
        [5, -41.73, 0.20, 0.0847, 0.0822, 171, 99],
        [5, -40.81, 0.55, 0.0854, 0.0828, 178, 95],
        [5, -36.97, 0.09, 0.0848, 0.0822, 174, 97],
        [5, -35.67, 0.30, 0.0859, 0.0834, 157, 101],
        [5, -37.85, 0.18, 0.0848, 0.0823, 170, 99],
        [5, -37.73, 0.02, 0.0820, 0.0794, 176, 107],
        [5, -38.94, 0.39, 0.0829, 0.0803, 175, 104],
        [5, -39.02, 0.57, 0.0816, 0.0790, 190, 103],
        [5, -39.61, 0.21, 0.0843, 0.0817, 169, 102],
    ]
)


def _spitler_setup(test, q):
    """Borehole, pipe, fluid and flow rate of the Chalmers test borehole (Spitler et al., 2016, section 2.1, Table 2)."""
    if test == 4:
        vfr = {25: 2.4, 50: 2.0, 75: 2.1}[int(round(abs(q) / 25) * 25)]  # m³/h, three heat input steps
    else:
        vfr = {1: 2.86, 2: 2.82, 3: 2.10, 5: 2.30}[test]  # m³/h
    fluid = TemperatureDependentFluidData('MEA', 26.4)  # 26.4 wt% ethanol
    pipe = MultipleUTube(1.5, 0.0354 / 2, 0.020, 0.4, 0.035, number_of_pipes=1, groundwater_filled=True)
    borehole = gt.boreholes.Borehole(80, 0, 0.110 / 2, 0, 0)
    return fluid, pipe, borehole, ConstantFlowRate(vfr=vfr / 3.6)


def test_groundwater_filled_network_spitler_table3():
    # with the measured convection coefficients, the resistance network should reproduce the local borehole
    # resistance of Table 3 (differences are due to R_p, which is calculated here and estimated in the paper).
    # Counting the lumped outer pipe resistance twice (i.e. halving it) gives deviations of -8 to -16 %.
    for test, q, T_f, Rb_star, Rb, h_po, h_bhw in SPITLER_TABLE_3:
        fluid, pipe, borehole, flow = _spitler_setup(int(test), q)
        R_p = pipe.calculate_conductive_resistance() + pipe.calculate_convective_resistance(
            flow, fluid, temperature=T_f
        )
        R_b = pipe._groundwater_filled_resistances(R_p, h_po, h_bhw, borehole.r_b)[0]
        assert np.isclose(R_b, Rb, rtol=0.05)


def test_groundwater_filled_spitler_table3():
    # full model with the correlations of Spitler et al. (2016) for the borehole on which they were fitted.
    # The correlations underpredict the measured Nusselt numbers by 5-14 % on average (cf. Table 5 of the paper),
    # so the model is conservative on average, as reported in the paper.
    rel_error = []
    results = []
    for test, q, T_f, Rb_star, Rb, h_po, h_bhw in SPITLER_TABLE_3:
        fluid, pipe, borehole, flow = _spitler_setup(int(test), q)
        T_b = T_f - q * Rb_star  # eq. 5
        result = pipe.explicit_model_borehole_resistance(
            fluid,
            flow,
            3,
            borehole,
            temperature=T_f,
            temperature_borehole_wall=T_b,
            power=q * 80 / 1000,
            nb_of_boreholes=1,
        )
        results.append(result)
        rel_error.append(result / Rb_star - 1)
    rel_error = np.array(rel_error)
    assert 0 < np.mean(rel_error) < 0.2
    assert np.sqrt(np.mean(rel_error**2)) < 0.2
    assert np.all((rel_error > -0.25) & (rel_error < 0.35))
    # regression values (injection at 67 W/m, injection at 25 W/m and extraction at 45 W/m)
    assert np.allclose(
        [results[0], results[12], results[28]],
        [0.061752008961304936, 0.07945879280474817, 0.10453888666895976],
        rtol=1e-3,
    )


def test_groundwater_filled_continuous_near_density_maximum():
    # near 4 °C the self-consistent annulus temperature has multiple solutions, which gave jumps in Rb*;
    # Rb* should change smoothly with the heat extraction rate
    fluid = TemperatureDependentFluidData('MEA', 25)
    flow = ConstantFlowRate(vfr=0.8)
    pipe = MultipleUTube(1.5, 0.013, 0.016, 0.4, 0.075 / 2, number_of_pipes=1, groundwater_filled=True)
    borehole = gt.boreholes.Borehole(100, 0, 0.075, 0, 0)
    q = np.arange(-35, -25, 0.1)
    rb = pipe.explicit_model_borehole_resistance(
        fluid,
        flow,
        3,
        borehole,
        temperature=np.zeros(q.shape),
        temperature_borehole_wall=np.full(q.shape, 5.0),
        power=q * 100 / 1000,
        nb_of_boreholes=1,
    )
    assert np.max(np.abs(np.diff(rb))) < 1e-3


def test_convective_resistance_variable_flow_constant_fluid():
    single = SingleUTube(1.5, 0.013, 0.016, 0.4, 0.035)
    coaxial = CoaxialPipe(r_in_in, r_in_out, r_out_in, r_out_out, k_p, k_g, is_inner_inlet=True)
    conical = ConicalPipe(1.5, 0.0135, 0.013, 80, 160, 0.016, 0.4, 0.035, 1)
    separatus = Separatus(1.5)
    turbo = Turbocollector(1.5, 0.013, 0.016, 0.035, 1)

    constant_fluid = TemperatureDependentFluidData('MPG', 25).create_constant(0)

    flow_range = np.linspace(0.01, 10, 8760)
    variable_flow = VariableHourlyFlowRate(mfr=flow_range)

    control = []
    for flow in flow_range:
        const_flow = ConstantFlowRate(mfr=flow)
        control.append(single.calculate_convective_resistance(const_flow, constant_fluid))
    results_var = single.calculate_convective_resistance(variable_flow, constant_fluid, simulation_period=1)
    assert np.allclose(control, results_var)
    control = []
    for flow in flow_range:
        const_flow = ConstantFlowRate(mfr=flow)
        control.append(coaxial.calculate_convective_resistance(const_flow, constant_fluid))
    results_var = coaxial.calculate_convective_resistance(variable_flow, constant_fluid, simulation_period=1)
    assert np.allclose(np.transpose(control), results_var)
    control = []
    for flow in flow_range[100:200]:
        const_flow = ConstantFlowRate(mfr=flow)
        control.append(conical.calculate_convective_resistance(const_flow, constant_fluid, borehole_length=200))
    results_var = conical.calculate_convective_resistance(
        variable_flow, constant_fluid, simulation_period=1, borehole_length=200
    )[100:200]
    assert np.allclose(control, results_var)
    control = []
    for flow in flow_range:
        const_flow = ConstantFlowRate(mfr=flow)
        control.append(separatus.calculate_convective_resistance(const_flow, constant_fluid))
    results_var = separatus.calculate_convective_resistance(variable_flow, constant_fluid, simulation_period=1)
    assert np.allclose(control, results_var)
    control = []
    for flow in flow_range:
        const_flow = ConstantFlowRate(mfr=flow)
        control.append(turbo.calculate_convective_resistance(const_flow, constant_fluid))
    results_var = turbo.calculate_convective_resistance(variable_flow, constant_fluid, simulation_period=1)
    assert np.allclose(control, results_var)


def test_convective_resistance_variable_flow_constant_var_fluid():
    single = SingleUTube(1.5, 0.013, 0.016, 0.4, 0.035)
    coaxial = CoaxialPipe(r_in_in, r_in_out, r_out_in, r_out_out, k_p, k_g, is_inner_inlet=True)
    conical = ConicalPipe(1.5, 0.0135, 0.013, 80, 160, 0.016, 0.4, 0.035, 1)
    separatus = Separatus(1.5)
    turbo = Turbocollector(1.5, 0.013, 0.016, 0.035, 1)

    var_fluid = TemperatureDependentFluidData('MPG', 25)

    flow_range = np.linspace(0.01, 10, 8760)
    variable_flow = VariableHourlyFlowRate(mfr=flow_range)
    temperatures = np.linspace(-5, 25, 8760)

    control = []
    for idx, flow in enumerate(flow_range):
        const_flow = ConstantFlowRate(mfr=flow)
        control.append(single.calculate_convective_resistance(const_flow, var_fluid, temperature=temperatures[idx]))
    results_var = single.calculate_convective_resistance(
        variable_flow, var_fluid, simulation_period=1, temperature=temperatures
    )
    assert np.allclose(control, results_var)
    control = []
    for idx, flow in enumerate(flow_range):
        const_flow = ConstantFlowRate(mfr=flow)
        control.append(coaxial.calculate_convective_resistance(const_flow, var_fluid, temperature=temperatures[idx]))
    results_var = coaxial.calculate_convective_resistance(
        variable_flow, var_fluid, simulation_period=1, temperature=temperatures
    )
    assert np.allclose(np.transpose(control), results_var)
    control = []
    for idx, flow in enumerate(flow_range[:100]):
        const_flow = ConstantFlowRate(mfr=flow)
        control.append(
            conical.calculate_convective_resistance(
                const_flow, var_fluid, borehole_length=200, temperature=temperatures[idx]
            )
        )
    results_var = conical.calculate_convective_resistance(
        variable_flow, var_fluid, simulation_period=1, borehole_length=200, temperature=temperatures
    )[:100]
    assert np.allclose(control, results_var)
    control = []
    for idx, flow in enumerate(flow_range):
        const_flow = ConstantFlowRate(mfr=flow)
        control.append(separatus.calculate_convective_resistance(const_flow, var_fluid, temperature=temperatures[idx]))
    results_var = separatus.calculate_convective_resistance(
        variable_flow, var_fluid, simulation_period=1, temperature=temperatures
    )
    assert np.allclose(control, results_var)
    control = []
    for idx, flow in enumerate(flow_range):
        const_flow = ConstantFlowRate(mfr=flow)
        control.append(turbo.calculate_convective_resistance(const_flow, var_fluid, temperature=temperatures[idx]))
    results_var = turbo.calculate_convective_resistance(
        variable_flow, var_fluid, simulation_period=1, temperature=temperatures
    )
    assert np.allclose(control, results_var)


def test_audit():
    fluid_data = ConstantFluidData(0.568, 998, 4180, 1e-3)
    flow_data = ConstantFlowRate(mfr=0.2)
    pipe_data = DoubleUTube(1, 0.015, 0.02, 0.4, 0.05)
    from GHEtool import Borehole

    borehole = Borehole(fluid_data, pipe_data, flow_data)
    print(borehole.get_Rb(103.761, 4, 0.075, 3))
    print(borehole.get_Rb(103.761, 4, 0.075, 3, use_explicit_models=True))


def test_repr_():
    single = MultipleUTube(1, 0.018, 0.02, 0.4, 0.05, 1)
    double = MultipleUTube(1, 0.013, 0.016, 0.4, 0.05, 2)
    coaxial = CoaxialPipe(r_in_in, r_in_out, r_out_in, r_out_out, k_p, k_g, is_inner_inlet=True)
    separatus = Separatus(2)
    turbo = Turbocollector(1.5, 0.013, 0.016, 0.05, 1)
    vario = ConicalPipe(1.5, 0.0135, 0.013, 80, 160, 0.016, 0.4, 0.035, 1)
    assert {
        'diameter [mm]': 40,
        'epsilon [mm]': 0.001,
        'k_g [W/(m·K)]': 1,
        'k_p [W/(m·K)]': 0.4,
        'nb_of_tubes': 1,
        'spacing [mm]': 50.0,
        'thickness [mm]': 2.0,
        'type': 'U',
    } == single.__export__()
    assert {
        'diameter [mm]': 32,
        'epsilon [mm]': 0.001,
        'k_g [W/(m·K)]': 1,
        'k_p [W/(m·K)]': 0.4,
        'nb_of_tubes': 2,
        'spacing [mm]': 50.0,
        'thickness [mm]': 3.0,
        'type': 'U',
    } == double.__export__()
    assert {
        'epsilon [mm]': 1e-06,
        'inner_diameter [mm]': 50.0,
        'inner_thickness [mm]': 2.8999999999999986,
        'k_g [W/(m·K)]': 1.0,
        'k_p_in [W/(m·K)]': 0.4,
        'k_p_out [W/(m·K)]': 0.4,
        'outer_diameter [mm]': 110.0,
        'outer_thickness [mm]': 6.299999999999997,
        'type': 'Coaxial',
    } == coaxial.__export__()
    assert {'k_g [W/(m·K)]': 2, 'type': 'Separatus'} == separatus.__export__()
    assert {
        'diameter [mm]': 32.0,
        'k_g [W/(m·K)]': 1.5,
        'nb_of_tubes': 1,
        'spacing [mm]': 50.0,
        'thickness [mm]': 3.0,
        'type': 'Turbocollector',
    } == turbo.__export__()
    assert {
        'begin conical [m]': 80,
        'diameter [mm]': 32.0,
        'end conical [m]': 160,
        'end thickness [mm]': 3.0,
        'epsilon [mm]': 0.001,
        'k_g [W/(m·K)]': 1.5,
        'k_p [W/(m·K)]': 0.4,
        'nb_of_tubes': 1,
        'spacing [mm]': 35.0,
        'start thickness [mm]': 2.5,
        'type': 'Conical',
    } == vario.__export__()


def test_groundwater_filled_input_checks_and_mfr():
    fluid = TemperatureDependentFluidData('MPG', 25)
    flow = ConstantFlowRate(vfr=0.3)
    pipe = MultipleUTube(1.5, 0.013, 0.016, 0.4, 0.04, number_of_pipes=1, groundwater_filled=True)
    borehole = gt.boreholes.Borehole(200, 0, 0.115 / 2, 0, 0)
    kwargs = dict(temperature=3.0, temperature_borehole_wall=5.0, power=-8.0, nb_of_boreholes=1)
    # each of power, nb_of_boreholes and temperature is required
    for missing in ('power', 'nb_of_boreholes'):
        incomplete = {key: value for key, value in kwargs.items() if key != missing}
        with pytest.raises(ValueError):
            pipe.explicit_model_borehole_resistance(fluid, flow, 3, borehole, **incomplete)
    # a given mass flow rate per borehole is used instead of the flow rate data
    reference = pipe.explicit_model_borehole_resistance(fluid, flow, 3, borehole, **kwargs)
    mfr = flow.mfr_borehole(fluid_data=fluid, temperature=3.0)
    assert np.isclose(
        pipe.explicit_model_borehole_resistance(fluid, flow, 3, borehole, mfr_borehole=mfr, **kwargs), reference
    )
    assert not np.isclose(
        pipe.explicit_model_borehole_resistance(fluid, flow, 3, borehole, mfr_borehole=mfr / 2, **kwargs), reference
    )
