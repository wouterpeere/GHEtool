import copy

import numpy as np
import pytest

from GHEtool import (
    DoubleUTube,
    SingleUTube,
    MultipleUTube,
    ConstantFluidData,
    ConstantFlowRate,
    TemperatureDependentFluidData,
    ConicalPipe,
    VariableHourlyFlowRate,
    ConstantDeltaTFlowRate,
    Turbocollector,
    MuoviEllipse,
)
from GHEtool.VariableClasses import Borehole

fluid_data = ConstantFluidData(0.568, 998, 4180, 1e-3)
flow_data = ConstantFlowRate(mfr=0.2)
pipe_data = DoubleUTube(1, 0.015, 0.02, 0.4, 0.05)


def test_del_flow_data():
    borehole = Borehole()
    assert borehole.flow_data is None
    borehole.flow_data = flow_data
    assert borehole.flow_data == flow_data
    del borehole.flow_data
    assert borehole.flow_data is None


def test_fluid_data_without_pipe():
    borehole = Borehole()
    assert borehole.fluid_data is None
    borehole.fluid_data = fluid_data
    assert borehole.fluid_data == fluid_data
    del borehole.fluid_data
    assert borehole.fluid_data is None


def test_fluid_data_with_pipe_first_added():
    borehole = Borehole()
    borehole.pipe_data = pipe_data
    assert borehole.pipe_data.R_f == 0
    borehole.fluid_data = fluid_data
    assert borehole.pipe_data.R_f == 0
    borehole.pipe_data.calculate_resistances(fluid_data, flow_data)
    assert np.isclose(0.01663038005086118, borehole.pipe_data.R_f)
    assert borehole._interp is None


def test_fluid_data_with_pipe_later_added():
    borehole = Borehole()
    borehole.pipe_data = pipe_data
    borehole.fluid_data = fluid_data
    assert borehole.pipe_data.R_f == 0
    borehole.pipe_data.calculate_resistances(fluid_data, flow_data)
    assert np.isclose(0.01663038005086118, borehole.pipe_data.R_f)


def test_pipe_data():
    borehole = Borehole()
    assert borehole.pipe_data is None
    borehole.pipe_data = pipe_data
    assert borehole.pipe_data == pipe_data
    assert borehole.pipe_data.R_p == 0
    borehole.pipe_data.calculate_resistances(fluid_data, flow_data)
    assert np.isclose(0.11446505967405429, borehole.pipe_data.R_p)
    del borehole.pipe_data
    assert borehole.pipe_data is None


def test_equivalent_loading():
    borehole1 = Borehole()
    borehole2 = Borehole()

    borehole1.fluid_data = fluid_data
    borehole1.pipe_data = copy.copy(pipe_data)

    borehole2.pipe_data = copy.copy(pipe_data)
    borehole2.fluid_data = fluid_data

    assert borehole2 == borehole1
    assert not borehole1 == fluid_data
    borehole1._pipe_data.k_g = 3
    assert not borehole1 == borehole2


def test_calculate_Rb():
    borehole = Borehole()
    borehole.pipe_data = MultipleUTube(1, 0.015, 0.02, 0.4, 0.05, 2)
    borehole.fluid_data = ConstantFluidData(0.568, 998, 4180, 1e-3)
    borehole.flow_data = ConstantFlowRate(mfr=0.2)

    assert np.isclose(borehole.calculate_Rb(100, 1, 0.075, 3), 0.09483159131195469)

    borehole.fluid_data = TemperatureDependentFluidData('MPG', 25)
    with pytest.raises(TypeError):
        np.isclose(borehole.calculate_Rb(100, 1, 0.075, 3), 0.09483159131195469)
    assert np.isclose(borehole.calculate_Rb(100, 1, 0.075, 3, temperature=20), 0.13807578911314267)

    borehole.fluid_data = TemperatureDependentFluidData('Thermox DTX', 25)
    with pytest.raises(TypeError):
        np.isclose(borehole.calculate_Rb(100, 1, 0.075, 3), 0.09483159131195469)
    assert np.isclose(borehole.calculate_Rb(100, 1, 0.075, 3, temperature=20), 0.13513271096418708)


def test_Rb():
    borehole = Borehole()
    assert borehole.get_Rb(100, 1, 0.07, 2) == 0.12

    # set pipe and fluid data
    borehole.fluid_data = fluid_data
    borehole.pipe_data = pipe_data
    borehole.flow_data = flow_data

    assert np.isclose(borehole.calculate_Rb(100, 1, 0.075, 3), 0.09483159131195469)

    # set Rb
    borehole.Rb = 0.12
    assert borehole.get_Rb(100, 1, 0.07, 2) == 0.12

    # set pipe and fluid data
    borehole.fluid_data = fluid_data
    borehole.pipe_data = pipe_data
    borehole.flow_data = flow_data

    assert np.isclose(borehole.calculate_Rb(100, 1, 0.075, 3), 0.09483159131195469)
    del borehole.pipe_data
    assert borehole.get_Rb(100, 1, 0.07, 2) == 0.12
    borehole.pipe_data = pipe_data
    assert np.isclose(borehole.calculate_Rb(100, 1, 0.075, 3), 0.09483159131195469)
    del borehole.fluid_data
    assert borehole.get_Rb(100, 1, 0.07, 2) == 0.12
    borehole.fluid_data = fluid_data
    assert np.isclose(borehole.calculate_Rb(100, 1, 0.075, 3), 0.09483159131195469)


def test_calculate_Rb_no_data():
    borehole = Borehole()
    with pytest.raises(ValueError):
        borehole.calculate_Rb(100, 1, 0.075, 3)


def test_Rb_values():
    borehole = Borehole()
    mfr_range = np.arange(0.05, 0.55, 0.05)
    pipe_data = MultipleUTube(1, 0.015, 0.02, 0.4, 0.05, number_of_pipes=2, epsilon=1e-6)
    borehole.pipe_data = pipe_data
    Rb_list = []
    fluid_data = ConstantFluidData(0.568, 998, 4180, 1e-3)
    borehole.fluid_data = fluid_data

    for mfr in mfr_range:
        borehole.flow_data = ConstantFlowRate(mfr=mfr)
        Rb_list.append(borehole.get_Rb(100, 1, 0.075, 3))

    assert np.allclose(
        Rb_list,
        [
            0.2696064888020322,
            0.16229265041543758,
            0.11073836048982678,
            0.09483159131195469,
            0.08742765267449451,
            0.08315828854931047,
            0.08046372254501538,
            0.07864703705590415,
            0.07735912210040842,
            0.07640933344353783,
        ],
    )


def test_assign_by_initiation():
    borehole = Borehole(fluid_data, pipe_data, flow_data)
    assert np.isclose(borehole.calculate_Rb(100, 1, 0.075, 3), 0.09483159131195469)
    assert not borehole.use_constant_Rb


def test_repr_():
    borehole = Borehole()
    borehole.pipe_data = MultipleUTube(1, 0.015, 0.02, 0.4, 0.05, 2)
    borehole.fluid_data = ConstantFluidData(0.568, 998, 4180, 1e-3)
    borehole.flow_data = ConstantFlowRate(vfr=0.2)

    assert {
        'fluid': {
            'Pr': 7.359154929577465,
            'cp [J/(kg·K)]': 4180,
            'freezing_point [°C]': None,
            'k_f [W/(m·K)]': 0.568,
            'mu [Pa·s]': 0.001,
            'nu [m²/s]': 1.002004008016032e-06,
            'rho [kg/m³]': 998,
        },
        'pipe': {
            'diameter [mm]': 40,
            'epsilon [mm]': 0.001,
            'k_g [W/(m·K)]': 1,
            'k_p [W/(m·K)]': 0.4,
            'nb_of_tubes': 2,
            'spacing [mm]': 50.0,
            'thickness [mm]': 5.0,
            'type': 'U',
        },
        'flow': {'vfr per borehole [l/s]': 0.2},
    } == borehole.__export__()

    borehole = Borehole()
    assert {'Rb': 0.12} == borehole.__export__()


def test_calculate_rb_range():
    borehole = Borehole()
    borehole.pipe_data = MultipleUTube(1, 0.015, 0.02, 0.4, 0.05, 2)
    borehole.fluid_data = ConstantFluidData(0.568, 998, 4180, 1e-3)
    borehole.flow_data = ConstantFlowRate(mfr=0.2)

    val = borehole.calculate_Rb(100, 1, 0.075, 3, temperature=5)
    assert np.allclose([val, val, val], borehole.calculate_Rb(100, 1, 0.075, 3, temperature=np.array([1, 5, 10])))

    # with temperature dependent range
    borehole.fluid_data = TemperatureDependentFluidData('MPG', 25)

    assert np.allclose(
        np.array(
            [
                borehole.calculate_Rb(100, 1, 0.075, 3, temperature=1),
                borehole.calculate_Rb(100, 1, 0.075, 3, temperature=5),
                borehole.calculate_Rb(100, 1, 0.075, 3, temperature=10),
            ]
        ),
        borehole.calculate_Rb(100, 1, 0.075, 3, temperature=np.array([1, 5, 10])),
    )


def test_uncertainty():
    borehole = Borehole()
    borehole.pipe_data = MultipleUTube(1, 0.015, 0.02, 0.4, 0.05, 2)
    borehole.fluid_data = TemperatureDependentFluidData('MPG', 25)
    borehole.flow_data = ConstantFlowRate(mfr=0.2)

    nb_of_points = [10, 25, 50, 75, 100]

    for idx, nb in enumerate(nb_of_points):
        calculated = borehole.calculate_Rb(
            100, 1, 0.075, 3, temperature=np.linspace(borehole.fluid_data.freezing_point, 100, 500), nb_of_points=nb
        )
        manual = np.array(
            [
                borehole.calculate_Rb(100, 1, 0.075, 3, temperature=i)
                for i in np.linspace(borehole.fluid_data.freezing_point, 100, 500)
            ]
        )

        diff = calculated - manual
        print(max(diff), max(diff / manual))


def test_saved_data_reynolds():
    borehole = Borehole()
    borehole.pipe_data = MultipleUTube(1, 0.015, 0.02, 0.4, 0.05, 2)
    borehole.fluid_data = TemperatureDependentFluidData('MPG', 25)
    borehole.flow_data = ConstantFlowRate(vfr=0.3)

    resistance1 = borehole.calculate_Rb(100, 1, 0.075, 3, temperature=np.array([0, 1, 2, 5]))
    assert borehole._stored_interp_data == {
        'D': 1,
        'H': 100,
        'flow': "{'vfr per borehole [l/s]': 0.3}",
        'fluid': "{'name': 'MPG', 'percentage': 25, 'type': 'mass percentage'}",
        'k_s': 3,
        'pipe': "{'type': 'U', 'nb_of_tubes': 2, 'thickness [mm]': 5.0, 'diameter "
        "[mm]': 40.0, 'spacing [mm]': 50.0, 'k_g [W/(m·K)]': 1, 'k_p "
        "[W/(m·K)]': 0.4, 'epsilon [mm]': 0.001}",
        'r_b': 0.075,
    }
    resistance2 = borehole.calculate_Rb(110, 1, 0.075, 3, temperature=np.array([0, 1, 2, 5]))
    assert not np.allclose(resistance1, resistance2)
    assert borehole._stored_interp_data == {
        'D': 1,
        'H': 110,
        'flow': "{'vfr per borehole [l/s]': 0.3}",
        'fluid': "{'name': 'MPG', 'percentage': 25, 'type': 'mass percentage'}",
        'k_s': 3,
        'pipe': "{'type': 'U', 'nb_of_tubes': 2, 'thickness [mm]': 5.0, 'diameter "
        "[mm]': 40.0, 'spacing [mm]': 50.0, 'k_g [W/(m·K)]': 1, 'k_p "
        "[W/(m·K)]': 0.4, 'epsilon [mm]': 0.001}",
        'r_b': 0.075,
    }
    assert np.allclose(resistance1, borehole.calculate_Rb(100, 1, 0.075, 3, temperature=np.array([0, 1, 2, 5])))


def test_saved_data_reynolds_commercial():
    borehole = Borehole()
    borehole.pipe_data = MultipleUTube(1, 0.015, 0.02, 0.4, 0.05, 2)
    borehole.fluid_data = TemperatureDependentFluidData('Thermox DTX', 25)
    borehole.flow_data = ConstantFlowRate(vfr=0.3)

    assert np.allclose(
        [0.12849791, 0.12843995, 0.1283812, 0.12820668],
        borehole.calculate_Rb(100, 1, 0.075, 3, temperature=np.array([0, 1, 2, 5])),
    )


def test_borehole_resistance_conical():
    borehole = Borehole()
    borehole.pipe_data = ConicalPipe(1.5, 0.0135, 0.013, 80, 160, 0.016, 0.4, 0.035, 1)
    borehole.fluid_data = TemperatureDependentFluidData('MEG', 25)
    borehole.flow_data = ConstantFlowRate(vfr=0.3)
    assert np.allclose(
        [0.12693282, 0.12664951, 0.12644177, 0.12588726],
        borehole.calculate_Rb(60, 1, 0.075, 3, temperature=np.array([0, 1, 2, 5])),
    )
    borehole.pipe_data = SingleUTube(1.5, 0.0135, 0.016, 0.4, 0.035)
    assert np.allclose(
        [0.12693282, 0.12664951, 0.12644177, 0.12588726],
        borehole.calculate_Rb(60, 1, 0.075, 3, temperature=np.array([0, 1, 2, 5])),
    )
    borehole.pipe_data = ConicalPipe(1.5, 0.0135, 0.013, 80, 160, 0.016, 0.4, 0.035, 1)
    borehole.fluid_data = TemperatureDependentFluidData('MEG', 25)
    borehole.flow_data = ConstantFlowRate(vfr=0.3)
    assert np.allclose(
        [0.13330983, 0.13305051, 0.13285073, 0.13231631],
        borehole.calculate_Rb(120, 1, 0.075, 3, temperature=np.array([0, 1, 2, 5])),
    )


def test_flow_rate_borefield():
    control_bor = Borehole()
    control_bor.pipe_data = DoubleUTube(1.5, 0.013, 0.016, 0.4, 0.035)
    control_bor.fluid_data = TemperatureDependentFluidData('MEG', 25)
    control_bor.flow_data = ConstantFlowRate(mfr=0.3)
    bor = Borehole()
    bor.pipe_data = DoubleUTube(1.5, 0.013, 0.016, 0.4, 0.035)
    bor.fluid_data = TemperatureDependentFluidData('MEG', 25)
    bor.flow_data = ConstantFlowRate(mfr=0.6, flow_per_borehole=False)

    assert np.isclose(
        control_bor.get_Rb(100, 1, 0.075, 2, 101, temperature=5, nb_of_boreholes=2),
        bor.get_Rb(100, 1, 0.075, 2, 101, temperature=5, nb_of_boreholes=2),
    )
    bor.flow_data = ConstantFlowRate(vfr=0.6, flow_per_borehole=False)
    control_bor.flow_data = ConstantFlowRate(vfr=0.3)
    assert np.isclose(
        control_bor.get_Rb(100, 1, 0.075, 2, 101, temperature=5, nb_of_boreholes=2),
        bor.get_Rb(100, 1, 0.075, 2, 101, temperature=5, nb_of_boreholes=2),
    )


def test_error_borehole_variable_flow_rate():
    control_bor = Borehole()
    control_bor.pipe_data = DoubleUTube(1.5, 0.013, 0.016, 0.4, 0.035)
    control_bor.fluid_data = TemperatureDependentFluidData('MEG', 25)
    control_bor.flow_data = VariableHourlyFlowRate(mfr=np.full(8760, 0.3))

    with pytest.raises(ValueError):
        control_bor.calculate_Rb(100, 1, 0.075, 2, 101, temperature=5, nb_of_boreholes=2, use_explicit_models=False)


def test_with_inlet_outlet():
    borehole = Borehole()
    borehole.pipe_data = MultipleUTube(1, 0.015, 0.02, 0.4, 0.05, 2)
    borehole.fluid_data = ConstantFluidData(0.5, 1200, 4000, 0.001)
    borehole.flow_data = ConstantFlowRate(mfr=1)
    borehole.use_constant_Rb = False

    assert np.allclose(borehole._calculate_borefield_inlet_outlet_temperature(10, 1, nb_of_boreholes=1), (2.25, -0.25))
    assert np.allclose(
        borehole._calculate_borefield_inlet_outlet_temperature(-10, -1, nb_of_boreholes=1), (-2.25, 0.25)
    )

    assert np.allclose(
        borehole._calculate_borefield_inlet_outlet_temperature(10, 1, borehole_wall=0.5, nb_of_boreholes=1), (1.5, 0.5)
    )
    assert np.allclose(
        borehole._calculate_borefield_inlet_outlet_temperature(-10, -1, borehole_wall=0.5, nb_of_boreholes=1),
        (-2.25, 0.25),
    )
    assert np.allclose(
        borehole._calculate_borefield_inlet_outlet_temperature(-10, -1, borehole_wall=0, nb_of_boreholes=1), (-2, 0.0)
    )


def test_borehole_interp_reset():
    borehole = Borehole()
    borehole.pipe_data = MultipleUTube(1, 0.015, 0.02, 0.4, 0.05, 2)
    borehole.fluid_data = ConstantFluidData(0.5, 1200, 4000, 0.001)
    borehole.flow_data = ConstantFlowRate(mfr=1)
    assert borehole._interp is None
    borehole._interp = 2
    assert borehole._interp == 2
    borehole.pipe_data = MultipleUTube(1, 0.015, 0.02, 0.4, 0.05, 2)
    assert borehole._interp is None
    borehole._interp = 2
    assert borehole._interp == 2
    borehole.fluid_data = ConstantFluidData(0.5, 1200, 4000, 0.001)
    assert borehole._interp is None
    borehole._interp = 2
    assert borehole._interp == 2
    borehole.flow_data = ConstantFlowRate(mfr=1)
    assert borehole._interp is None
    borehole._interp = 2
    assert borehole._interp == 2


def test_borehole_set_interpolator():
    borehole = Borehole()
    borehole.pipe_data = MultipleUTube(1, 0.015, 0.02, 0.4, 0.05, 2)
    constant_fluid = ConstantFluidData(0.5, 1200, 4000, 0.001)
    variable_fluid = TemperatureDependentFluidData('MEG', 25)
    constant_flow = ConstantFlowRate(mfr=1)
    variable_flow = ConstantDeltaTFlowRate(delta_temp_extraction=3, delta_temp_injection=3)

    # both constant
    borehole.fluid_data = constant_fluid
    borehole.flow_data = constant_flow
    borehole2 = copy.deepcopy(borehole)
    borehole.set_interpolator(100, 1, 0.075, 2, 101, 1)
    assert np.isclose(
        borehole._interp([0, 1]), borehole.get_Rb(100, 1, 0.075, 2, 101, nb_of_boreholes=1, temperature=1)
    )
    assert np.allclose(
        borehole._interp(np.column_stack([[0, 5], [1, 1]])),
        [borehole.get_Rb(100, 1, 0.075, 2, 101, nb_of_boreholes=1, temperature=5)] * 2,
    )
    assert np.isclose(
        borehole._interp([0, 1]), borehole2.get_Rb(100, 1, 0.075, 2, 101, nb_of_boreholes=1, temperature=1)
    )
    assert np.allclose(
        borehole._interp(np.column_stack([[0, 5], [1, 1]])),
        [borehole2.get_Rb(100, 1, 0.075, 2, 101, nb_of_boreholes=1, temperature=5)] * 2,
    )

    # variable fluid, constant flow
    borehole.fluid_data = variable_fluid
    borehole.flow_data = constant_flow
    borehole2 = copy.deepcopy(borehole)

    borehole.set_interpolator(100, 1, 0.075, 2, 101, 1)
    assert np.isclose(
        borehole._interp([variable_fluid._spacing[0], 1]),
        borehole.get_Rb(100, 1, 0.075, 2, 101, nb_of_boreholes=1, temperature=variable_fluid._spacing[0]),
    )
    assert np.allclose(
        borehole._interp(np.column_stack([[variable_fluid._spacing[0], variable_fluid._spacing[20]], [1, 1]])),
        borehole2.get_Rb(
            100,
            1,
            0.075,
            2,
            101,
            nb_of_boreholes=1,
            temperature=np.array([variable_fluid._spacing[0], variable_fluid._spacing[20]]),
        ),
    )
    assert np.isclose(
        borehole._interp([variable_fluid._spacing[0], 1]),
        borehole.get_Rb(100, 1, 0.075, 2, 101, nb_of_boreholes=1, temperature=variable_fluid._spacing[0]),
    )
    assert np.allclose(
        borehole._interp(np.column_stack([[variable_fluid._spacing[0], variable_fluid._spacing[20]], [1, 1]])),
        borehole2.get_Rb(
            100,
            1,
            0.075,
            2,
            101,
            nb_of_boreholes=1,
            temperature=np.array([variable_fluid._spacing[0], variable_fluid._spacing[20]]),
        ),
    )

    # variable fluid, variable flow
    borehole.fluid_data = variable_fluid
    borehole.flow_data = variable_flow
    borehole2 = copy.deepcopy(borehole)

    power = np.array([-5, 3])
    flows = variable_flow.mfr_borehole(
        borehole.fluid_data,
        1,
        power=power,
        temperature=np.array([variable_fluid._spacing[0], variable_fluid._spacing[20]]),
    )
    borehole.set_interpolator(100, 1, 0.075, 2, 101, 1, n_mfr=5000)
    assert np.isclose(
        borehole._interp([variable_fluid._spacing[0], flows[0]]),
        borehole.get_Rb(
            100,
            1,
            0.075,
            2,
            101,
            nb_of_boreholes=1,
            temperature=variable_fluid._spacing[0],
            use_explicit_models=True,
            power=power[0],
        ),
    )
    assert np.allclose(
        borehole._interp(np.column_stack([[variable_fluid._spacing[0], variable_fluid._spacing[20]], flows])),
        borehole.get_Rb(
            100,
            1,
            0.075,
            2,
            101,
            nb_of_boreholes=1,
            temperature=np.array([variable_fluid._spacing[0], variable_fluid._spacing[20]]),
            use_explicit_models=True,
            power=power,
        ),
    )
    assert np.isclose(
        borehole._interp([variable_fluid._spacing[0], flows[0]]),
        borehole2.get_Rb(
            100,
            1,
            0.075,
            2,
            101,
            nb_of_boreholes=1,
            temperature=variable_fluid._spacing[0],
            use_explicit_models=True,
            power=power[0],
        ),
    )
    assert np.allclose(
        borehole._interp(np.column_stack([[variable_fluid._spacing[0], variable_fluid._spacing[20]], flows])),
        borehole2.get_Rb(
            100,
            1,
            0.075,
            2,
            101,
            nb_of_boreholes=1,
            temperature=np.array([variable_fluid._spacing[0], variable_fluid._spacing[20]]),
            use_explicit_models=True,
            power=power,
        ),
    )

    # constant fluid, variable flow
    borehole.fluid_data = constant_fluid
    borehole.flow_data = variable_flow
    borehole2 = copy.deepcopy(borehole)

    power = np.array([-5, 3])
    flows = variable_flow.mfr_borehole(
        borehole.fluid_data,
        1,
        power=power,
        temperature=np.array([variable_fluid._spacing[0], variable_fluid._spacing[20]]),
    )
    borehole.set_interpolator(100, 1, 0.075, 2, 101, 1, n_mfr=5000)
    assert np.isclose(
        borehole._interp([variable_fluid._spacing[0], flows[0]]),
        borehole.get_Rb(
            100,
            1,
            0.075,
            2,
            101,
            nb_of_boreholes=1,
            temperature=variable_fluid._spacing[0],
            use_explicit_models=True,
            power=power[0],
        ),
    )
    assert np.allclose(
        borehole._interp(np.column_stack([[variable_fluid._spacing[0], variable_fluid._spacing[20]], flows])),
        borehole.get_Rb(
            100,
            1,
            0.075,
            2,
            101,
            nb_of_boreholes=1,
            temperature=np.array([variable_fluid._spacing[0], variable_fluid._spacing[20]]),
            use_explicit_models=True,
            power=power,
        ),
    )
    assert np.isclose(
        borehole._interp([variable_fluid._spacing[0], flows[0]]),
        borehole2.get_Rb(
            100,
            1,
            0.075,
            2,
            101,
            nb_of_boreholes=1,
            temperature=variable_fluid._spacing[0],
            use_explicit_models=True,
            power=power[0],
        ),
    )
    assert np.allclose(
        borehole._interp(np.column_stack([[variable_fluid._spacing[0], variable_fluid._spacing[20]], flows])),
        borehole2.get_Rb(
            100,
            1,
            0.075,
            2,
            101,
            nb_of_boreholes=1,
            temperature=np.array([variable_fluid._spacing[0], variable_fluid._spacing[20]]),
            use_explicit_models=True,
            power=power,
        ),
    )


def test_borehole_set_interpolator_special_probes():
    borehole = Borehole()
    borehole.pipe_data = Turbocollector(1, 0.015, 0.02, 0.04, 2)
    constant_fluid = ConstantFluidData(0.5, 1200, 4000, 0.001)
    variable_fluid = TemperatureDependentFluidData('MEG', 25)
    constant_flow = ConstantFlowRate(mfr=1)
    variable_flow = ConstantDeltaTFlowRate(delta_temp_extraction=3, delta_temp_injection=3)
    borehole.fluid_data = variable_fluid
    borehole.flow_data = variable_flow
    borehole.set_interpolator(100, 1, 0.075, 2, 101, 1)
    borehole.pipe_data = MuoviEllipse(2, 37e-3, 26e-3, 3e-3, 0.03)
    borehole.set_interpolator(100, 1, 0.075, 2, 101, 10)
    borehole.pipe_data = ConicalPipe(1.5, 0.0135, 0.013, 80, 160, 0.016, 0.4, 0.035, 1)
    borehole.set_interpolator(100, 1, 0.075, 2, 101, 1)
