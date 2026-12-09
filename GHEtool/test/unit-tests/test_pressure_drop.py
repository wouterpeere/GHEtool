import numpy as np

from GHEtool import *
from GHEtool.VariableClasses import PressureDrop


def test_borehole():
    single_u = SingleUTube(1.5, 0.013, 0.016, 0.4, 0.035)
    fluid_data = ConstantFluidData(0.568, 998, 4180, 1e-3)
    flow_data = ConstantFlowRate(mfr=0.2)
    pressure_drop = PressureDrop(
        single_u, fluid_data, flow_data, 0, 100, 0.02 - 0.0037 / 2, 15, 0, 0.02 - 0.0037 / 2, 15, 0, 8, 1, 1
    )

    pressure_drop_series = PressureDrop(
        single_u, fluid_data, flow_data, 0, 100, 0.02 - 0.0037 / 2, 15, 0, 0.02 - 0.0037 / 2, 15, 0, 8, 2, 1
    )
    pressure_drop_tichelmann = PressureDrop(
        single_u, fluid_data, flow_data, 0, 100, 0.02 - 0.0037 / 2, 15, 0, 0.02 - 0.0037 / 2, 15, 0, 8, 1, 2
    )
    pressure_drop_both = PressureDrop(
        single_u, fluid_data, flow_data, 0, 100, 0.02 - 0.0037 / 2, 15, 0, 0.02 - 0.0037 / 2, 15, 0, 8, 2, 2
    )

    assert np.isclose(
        pressure_drop.calculate_pressure_drop_borehole(), pressure_drop_series.calculate_pressure_drop_borehole()
    )
    assert np.isclose(
        pressure_drop.calculate_pressure_drop_borehole(), pressure_drop_tichelmann.calculate_pressure_drop_borehole()
    )
    assert np.isclose(
        pressure_drop.calculate_pressure_drop_borehole(), pressure_drop_both.calculate_pressure_drop_borehole()
    )


def test_borehole_variable_flow():
    single_u = SingleUTube(1.5, 0.013, 0.016, 0.4, 0.035)
    fluid_data = ConstantFluidData(0.568, 998, 4180, 1e-3)
    flow_range = np.linspace(0.1, 5, 8760)
    flow_data = VariableHourlyFlowRate(mfr=flow_range)

    pressure_drop = PressureDrop(
        single_u, fluid_data, flow_data, 0, 100, 0.02 - 0.0037 / 2, 15, 0, 0.02 - 0.0037 / 2, 15, 0, 8, 1, 1
    )
    control = []
    for flow in flow_range:
        temp = PressureDrop(
            single_u,
            fluid_data,
            ConstantFlowRate(mfr=flow),
            0,
            100,
            0.02 - 0.0037 / 2,
            15,
            0,
            0.02 - 0.0037 / 2,
            15,
            0,
            8,
            1,
            1,
        )
        control.append(temp.calculate_pressure_drop_borehole())
    assert np.allclose(control, pressure_drop.calculate_pressure_drop_borehole(simulation_period=1))


def test_borehole_flow_borefield():
    single_u = SingleUTube(1.5, 0.013, 0.016, 0.4, 0.035)
    fluid_data = ConstantFluidData(0.568, 998, 4180, 1e-3)
    flow_data = ConstantFlowRate(mfr=0.2 * 8, flow_per_borehole=False)
    pressure_drop = PressureDrop(
        single_u, fluid_data, flow_data, 0, 100, 0.02 - 0.0037 / 2, 15, 0, 0.02 - 0.0037 / 2, 15, 0, 8, 1, 1
    )

    pressure_drop_series = PressureDrop(
        single_u, fluid_data, flow_data, 0, 100, 0.02 - 0.0037 / 2, 15, 0, 0.02 - 0.0037 / 2, 15, 0, 8, 2, 1
    )
    pressure_drop_tichelmann = PressureDrop(
        single_u, fluid_data, flow_data, 0, 100, 0.02 - 0.0037 / 2, 15, 0, 0.02 - 0.0037 / 2, 15, 0, 8, 1, 2
    )
    pressure_drop_both = PressureDrop(
        single_u, fluid_data, flow_data, 0, 100, 0.02 - 0.0037 / 2, 15, 0, 0.02 - 0.0037 / 2, 15, 0, 8, 2, 2
    )

    assert np.isclose(
        pressure_drop.calculate_pressure_drop_borehole(), pressure_drop_series.calculate_pressure_drop_borehole()
    )
    assert np.isclose(
        pressure_drop.calculate_pressure_drop_borehole(), pressure_drop_tichelmann.calculate_pressure_drop_borehole()
    )
    assert np.isclose(
        pressure_drop.calculate_pressure_drop_borehole(), pressure_drop_both.calculate_pressure_drop_borehole()
    )


def test_lateral():
    single_u = SingleUTube(1.5, 0.013, 0.016, 0.4, 0.035)
    fluid_data = ConstantFluidData(0.568, 998, 4180, 1e-3)
    flow_data = ConstantFlowRate(mfr=0.2)
    pressure_drop = PressureDrop(single_u, fluid_data, flow_data, 0, 100, 0.02 - 0.0037 / 2, 15, 0, 0, 0, 0, 8, 1, 1)
    pressure_drop_double = PressureDrop(
        single_u, fluid_data, ConstantFlowRate(mfr=0.4), 0, 100, 0.02 - 0.0037 / 2, 15, 0, 0, 0, 0, 8, 1, 1
    )

    pressure_drop_series = PressureDrop(
        single_u, fluid_data, flow_data, 0, 100, 0.02 - 0.0037 / 2, 15, 0, 0, 0, 0, 8, 2, 1
    )
    pressure_drop_tichelmann = PressureDrop(
        single_u, fluid_data, flow_data, 0, 100, 0.02 - 0.0037 / 2, 15, 0, 0, 0, 0, 8, 1, 2
    )
    pressure_drop_both = PressureDrop(
        single_u, fluid_data, flow_data, 0, 100, 0.02 - 0.0037 / 2, 15, 0, 0, 0, 0, 8, 2, 2
    )

    assert np.isclose(pressure_drop.calculate_pressure_drop_lateral(), 0.26307939880441045 * 2)
    assert np.isclose(pressure_drop_series.calculate_pressure_drop_lateral(), 0.26307939880441045 * 2)
    assert np.isclose(
        pressure_drop_tichelmann.calculate_pressure_drop_lateral(),
        pressure_drop_double.calculate_pressure_drop_lateral(),
    )
    assert np.isclose(
        pressure_drop_both.calculate_pressure_drop_lateral(), pressure_drop_double.calculate_pressure_drop_lateral()
    )

    pressure_drop.minor_losses_lateral = 2
    assert np.isclose(pressure_drop.calculate_pressure_drop_lateral(), 0.5635804695478487)

    pressure_drop.fluid_data = TemperatureDependentFluidData('MPG', 25)
    assert np.isclose(pressure_drop.calculate_pressure_drop_lateral(temperature=20), 0.7050447750402659)

    control = []
    flow_range = np.linspace(0.1, 5, 8760)
    flow_data = VariableHourlyFlowRate(mfr=flow_range)
    pressure_drop = PressureDrop(single_u, fluid_data, flow_data, 0, 100, 0.02 - 0.0037 / 2, 15, 0, 0, 0, 0, 8, 1, 1)
    for flow in flow_range:
        temp = PressureDrop(
            single_u, fluid_data, ConstantFlowRate(mfr=flow), 0, 100, 0.02 - 0.0037 / 2, 15, 0, 0, 0, 0, 8, 1, 1
        )
        control.append(temp.calculate_pressure_drop_lateral(haaland=False))
    assert np.allclose(control, pressure_drop.calculate_pressure_drop_lateral(simulation_period=1, haaland=False))

    control = []
    for flow in flow_range:
        temp = PressureDrop(
            single_u, fluid_data, ConstantFlowRate(mfr=flow), 0, 100, 0.02 - 0.0037 / 2, 15, 0, 0, 0, 0, 8, 1, 1
        )
        control.append(temp.calculate_pressure_drop_lateral(haaland=True))
    assert np.allclose(control, pressure_drop.calculate_pressure_drop_lateral(simulation_period=1, haaland=True))


def test_lateral_flow_borefield():
    single_u = SingleUTube(1.5, 0.013, 0.016, 0.4, 0.035)
    fluid_data = ConstantFluidData(0.568, 998, 4180, 1e-3)
    flow_data = ConstantFlowRate(mfr=0.2 * 8, flow_per_borehole=False)
    pressure_drop = PressureDrop(single_u, fluid_data, flow_data, 0, 100, 0.02 - 0.0037 / 2, 15, 0, 0, 0, 0, 8, 1, 1)
    pressure_drop_double = PressureDrop(
        single_u,
        fluid_data,
        ConstantFlowRate(mfr=0.4 * 8, flow_per_borehole=False),
        0,
        100,
        0.02 - 0.0037 / 2,
        15,
        0,
        0,
        0,
        0,
        8,
        1,
        1,
    )

    pressure_drop_series = PressureDrop(
        single_u, fluid_data, flow_data, 0, 100, 0.02 - 0.0037 / 2, 15, 0, 0, 0, 0, 8, 2, 1
    )
    pressure_drop_tichelmann = PressureDrop(
        single_u, fluid_data, flow_data, 0, 100, 0.02 - 0.0037 / 2, 15, 0, 0, 0, 0, 8, 1, 2
    )
    pressure_drop_both = PressureDrop(
        single_u, fluid_data, flow_data, 0, 100, 0.02 - 0.0037 / 2, 15, 0, 0, 0, 0, 8, 2, 2
    )

    assert np.isclose(pressure_drop.calculate_pressure_drop_lateral(), 0.26307939880441045 * 2)
    assert np.isclose(pressure_drop_series.calculate_pressure_drop_lateral(), 0.26307939880441045 * 2)
    assert np.isclose(
        pressure_drop_tichelmann.calculate_pressure_drop_lateral(),
        pressure_drop_double.calculate_pressure_drop_lateral(),
    )
    assert np.isclose(
        pressure_drop_both.calculate_pressure_drop_lateral(), pressure_drop_double.calculate_pressure_drop_lateral()
    )

    pressure_drop.minor_losses_lateral = 2
    assert np.isclose(pressure_drop.calculate_pressure_drop_lateral(), 0.5635804695478487)

    pressure_drop.fluid_data = TemperatureDependentFluidData('MPG', 25)
    assert np.isclose(pressure_drop.calculate_pressure_drop_lateral(temperature=20), 0.7050447750402659)


def test_main_header():
    single_u = SingleUTube(1.5, 0.013, 0.016, 0.4, 0.035)
    fluid_data = ConstantFluidData(0.568, 998, 4180, 1e-3)
    flow_data = ConstantFlowRate(mfr=0.2)
    pressure_drop = PressureDrop(
        single_u, fluid_data, flow_data, 0, 100, 0.02 - 0.0037 / 2, 15, 0, 0.02 - 0.0037 / 2, 15, 0, 8, 1, 1
    )
    pressure_drop_eight = PressureDrop(
        single_u,
        fluid_data,
        ConstantFlowRate(mfr=1.6),
        0,
        100,
        0.02 - 0.0037 / 2,
        15,
        0,
        0.02 - 0.0037 / 2,
        15,
        0,
        8,
        1,
        1,
    )
    pressure_drop_four = PressureDrop(
        single_u,
        fluid_data,
        ConstantFlowRate(mfr=0.8),
        0,
        100,
        0.02 - 0.0037 / 2,
        15,
        0,
        0.02 - 0.0037 / 2,
        15,
        0,
        8,
        1,
        1,
    )

    pressure_drop_series = PressureDrop(
        single_u, fluid_data, flow_data, 0, 100, 0.02 - 0.0037 / 2, 15, 0, 0.02 - 0.0037 / 2, 15, 0, 8, 2, 1
    )
    pressure_drop_tichelmann = PressureDrop(
        single_u, fluid_data, flow_data, 0, 100, 0.02 - 0.0037 / 2, 15, 0, 0.02 - 0.0037 / 2, 15, 0, 8, 1, 2
    )
    pressure_drop_both = PressureDrop(
        single_u, fluid_data, flow_data, 0, 100, 0.02 - 0.0037 / 2, 15, 0, 0.02 - 0.0037 / 2, 15, 0, 8, 2, 2
    )

    assert np.isclose(
        pressure_drop.calculate_pressure_drop_main(), pressure_drop_eight.calculate_pressure_drop_lateral()
    )
    assert np.isclose(
        pressure_drop_series.calculate_pressure_drop_main(), pressure_drop_four.calculate_pressure_drop_lateral()
    )
    assert np.isclose(
        pressure_drop_tichelmann.calculate_pressure_drop_main(), pressure_drop_eight.calculate_pressure_drop_lateral()
    )
    assert np.isclose(
        pressure_drop_both.calculate_pressure_drop_main(), pressure_drop_four.calculate_pressure_drop_lateral()
    )

    pressure_drop.minor_losses_main = 2
    pressure_drop_eight.minor_losses_lateral = 2
    assert np.isclose(
        pressure_drop.calculate_pressure_drop_main(), pressure_drop_eight.calculate_pressure_drop_lateral()
    )

    pressure_drop.fluid_data = TemperatureDependentFluidData('MPG', 25)
    pressure_drop_eight.fluid_data = TemperatureDependentFluidData('MPG', 25)
    assert np.isclose(
        pressure_drop.calculate_pressure_drop_main(temperature=20),
        pressure_drop_eight.calculate_pressure_drop_lateral(temperature=20),
    )

    flow_range = np.linspace(0.1, 5, 8760)
    flow_data = VariableHourlyFlowRate(mfr=flow_range)
    pressure_drop = PressureDrop(
        single_u, fluid_data, flow_data, 0, 100, 0.02 - 0.0037 / 2, 15, 0, 0.02 - 0.0037 / 2, 15, 0, 8, 2, 2
    )
    control = []
    for flow in flow_range:
        temp = PressureDrop(
            single_u,
            fluid_data,
            ConstantFlowRate(mfr=flow),
            0,
            100,
            0.02 - 0.0037 / 2,
            15,
            0,
            0.02 - 0.0037 / 2,
            15,
            0,
            8,
            2,
            2,
        )

        control.append(temp.calculate_pressure_drop_main(temperature=0, haaland=False))
    assert np.allclose(
        control, pressure_drop.calculate_pressure_drop_main(simulation_period=1, temperature=0, haaland=False)
    )
    control = []
    for flow in flow_range:
        temp = PressureDrop(
            single_u,
            fluid_data,
            ConstantFlowRate(mfr=flow),
            0,
            100,
            0.02 - 0.0037 / 2,
            15,
            0,
            0.02 - 0.0037 / 2,
            15,
            0,
            8,
            2,
            2,
        )

        control.append(temp.calculate_pressure_drop_main(temperature=0, haaland=True))
    assert np.allclose(
        control, pressure_drop.calculate_pressure_drop_main(simulation_period=1, temperature=0, haaland=True)
    )


def test_main_header_flow_field():
    single_u = SingleUTube(1.5, 0.013, 0.016, 0.4, 0.035)
    fluid_data = ConstantFluidData(0.568, 998, 4180, 1e-3)
    flow_data = ConstantFlowRate(mfr=0.2 * 8, flow_per_borehole=False)
    pressure_drop = PressureDrop(
        single_u, fluid_data, flow_data, 0, 100, 0.02 - 0.0037 / 2, 15, 0, 0.02 - 0.0037 / 2, 15, 0, 8, 1, 1
    )
    pressure_drop_eight = PressureDrop(
        single_u,
        fluid_data,
        ConstantFlowRate(mfr=1.6 * 8, flow_per_borehole=False),
        0,
        100,
        0.02 - 0.0037 / 2,
        15,
        0,
        0.02 - 0.0037 / 2,
        15,
        0,
        8,
        1,
        1,
    )
    pressure_drop_four = PressureDrop(
        single_u,
        fluid_data,
        ConstantFlowRate(mfr=0.8 * 8, flow_per_borehole=False),
        0,
        100,
        0.02 - 0.0037 / 2,
        15,
        0,
        0.02 - 0.0037 / 2,
        15,
        0,
        8,
        1,
        1,
    )

    pressure_drop_series = PressureDrop(
        single_u,
        fluid_data,
        ConstantFlowRate(mfr=0.2 * 4, flow_per_borehole=False),
        0,
        100,
        0.02 - 0.0037 / 2,
        15,
        0,
        0.02 - 0.0037 / 2,
        15,
        0,
        8,
        2,
        1,
    )
    pressure_drop_tichelmann = PressureDrop(
        single_u, fluid_data, flow_data, 0, 100, 0.02 - 0.0037 / 2, 15, 0, 0.02 - 0.0037 / 2, 15, 0, 8, 1, 2
    )
    pressure_drop_both = PressureDrop(
        single_u,
        fluid_data,
        ConstantFlowRate(mfr=0.2 * 4, flow_per_borehole=False),
        0,
        100,
        0.02 - 0.0037 / 2,
        15,
        0,
        0.02 - 0.0037 / 2,
        15,
        0,
        8,
        2,
        2,
    )

    assert np.isclose(
        pressure_drop.calculate_pressure_drop_main(), pressure_drop_eight.calculate_pressure_drop_lateral()
    )
    assert np.isclose(
        pressure_drop_series.calculate_pressure_drop_main(), pressure_drop_four.calculate_pressure_drop_lateral()
    )
    assert np.isclose(
        pressure_drop_tichelmann.calculate_pressure_drop_main(), pressure_drop_eight.calculate_pressure_drop_lateral()
    )
    assert np.isclose(
        pressure_drop_both.calculate_pressure_drop_main(), pressure_drop_four.calculate_pressure_drop_lateral()
    )

    pressure_drop.minor_losses_main = 2
    pressure_drop_eight.minor_losses_lateral = 2
    assert np.isclose(
        pressure_drop.calculate_pressure_drop_main(), pressure_drop_eight.calculate_pressure_drop_lateral()
    )

    pressure_drop.fluid_data = TemperatureDependentFluidData('MPG', 25)
    pressure_drop_eight.fluid_data = TemperatureDependentFluidData('MPG', 25)
    assert np.isclose(
        pressure_drop.calculate_pressure_drop_main(temperature=20),
        pressure_drop_eight.calculate_pressure_drop_lateral(temperature=20),
    )


def test_total_pressure_drop():
    single_u = SingleUTube(1.5, 0.013, 0.016, 0.4, 0.035)
    fluid_data = ConstantFluidData(0.568, 998, 4180, 1e-3)
    flow_data = ConstantFlowRate(mfr=0.2)
    pressure_drop = PressureDrop(
        single_u, fluid_data, flow_data, 0, 100, 0.02 - 0.0037 / 2, 15, 1, 0.02 - 0.0037 / 2, 15, 2, 8, 1, 1
    )
    assert np.isclose(
        pressure_drop.calculate_total_pressure_drop(),
        pressure_drop.calculate_pressure_drop_borehole()
        + pressure_drop.calculate_pressure_drop_lateral()
        + pressure_drop.calculate_pressure_drop_main(),
    )
    pressure_drop = PressureDrop(
        single_u, fluid_data, flow_data, 0, 100, 0.02 - 0.0037 / 2, 15, 1, 0.02 - 0.0037 / 2, 15, 2, 8, 2, 1
    )
    assert np.isclose(
        pressure_drop.calculate_total_pressure_drop(),
        pressure_drop.calculate_pressure_drop_borehole() * 2
        + pressure_drop.calculate_pressure_drop_lateral()
        + pressure_drop.calculate_pressure_drop_main(),
    )


def test_total_pressure_drop_flow_borefield():
    single_u = SingleUTube(1.5, 0.013, 0.016, 0.4, 0.035)
    fluid_data = ConstantFluidData(0.568, 998, 4180, 1e-3)
    flow_data = ConstantFlowRate(mfr=0.2 * 8, flow_per_borehole=False)
    pressure_drop = PressureDrop(
        single_u, fluid_data, flow_data, 0, 100, 0.02 - 0.0037 / 2, 15, 1, 0.02 - 0.0037 / 2, 15, 2, 8, 1, 1
    )
    assert np.isclose(
        pressure_drop.calculate_total_pressure_drop(),
        pressure_drop.calculate_pressure_drop_borehole()
        + pressure_drop.calculate_pressure_drop_lateral()
        + pressure_drop.calculate_pressure_drop_main(),
    )
    pressure_drop = PressureDrop(
        single_u, fluid_data, flow_data, 0, 100, 0.02 - 0.0037 / 2, 15, 1, 0.02 - 0.0037 / 2, 15, 2, 8, 2, 1
    )
    assert np.isclose(
        pressure_drop.calculate_total_pressure_drop(),
        pressure_drop.calculate_pressure_drop_borehole() * 2
        + pressure_drop.calculate_pressure_drop_lateral()
        + pressure_drop.calculate_pressure_drop_main(),
    )


def test_range_pressure_drop():
    single_u = SingleUTube(1.5, 0.013, 0.016, 0.4, 0.035)
    flow_data = ConstantFlowRate(mfr=0.2)
    fluid_data = TemperatureDependentFluidData('Water', 0)
    pressure_drop = PressureDrop(
        single_u, fluid_data, flow_data, 0, 100, 0.02 - 0.0037 / 2, 15, 1, 0.02 - 0.0037 / 2, 15, 2, 8, 1, 1
    )

    pressure_pipe, pressure_lat, pressure_main, flow = pressure_drop.create_pressure_drop_curve(2, 30, temperature=20)
    assert pressure_drop.flow_data == ConstantFlowRate(mfr=0.2)

    for idx, val in enumerate(flow):
        if idx == 0:
            continue
        pressure_drop = PressureDrop(
            single_u,
            fluid_data,
            ConstantFlowRate(vfr=val),
            0,
            100,
            0.02 - 0.0037 / 2,
            15,
            1,
            0.02 - 0.0037 / 2,
            15,
            2,
            8,
            1,
            1,
        )
        assert np.isclose(pressure_drop.calculate_pressure_drop_borehole(temperature=20), pressure_pipe[idx])
        assert np.isclose(pressure_drop.calculate_pressure_drop_lateral(temperature=20), pressure_lat[idx])
        assert np.isclose(pressure_drop.calculate_pressure_drop_main(temperature=20), pressure_main[idx])


def test_range_pressure_drop_borefield_flow():
    single_u = SingleUTube(1.5, 0.013, 0.016, 0.4, 0.035)
    flow_data = ConstantFlowRate(mfr=0.2 * 8, flow_per_borehole=False)
    fluid_data = TemperatureDependentFluidData('Water', 0)
    pressure_drop = PressureDrop(
        single_u, fluid_data, flow_data, 0, 100, 0.02 - 0.0037 / 2, 15, 1, 0.02 - 0.0037 / 2, 15, 2, 8, 1, 1
    )

    pressure_pipe, pressure_lat, pressure_main, flow = pressure_drop.create_pressure_drop_curve(2, 30, temperature=20)
    assert pressure_drop.flow_data == ConstantFlowRate(mfr=1.6, flow_per_borehole=False)

    for idx, val in enumerate(flow):
        if idx == 0:
            continue
            # flow is per borehole
        pressure_drop = PressureDrop(
            single_u,
            fluid_data,
            ConstantFlowRate(vfr=val * 8, flow_per_borehole=False),
            0,
            100,
            0.02 - 0.0037 / 2,
            15,
            1,
            0.02 - 0.0037 / 2,
            15,
            2,
            8,
            1,
            1,
        )
        assert np.isclose(pressure_drop.calculate_pressure_drop_borehole(temperature=20), pressure_pipe[idx])
        assert np.isclose(pressure_drop.calculate_pressure_drop_lateral(temperature=20), pressure_lat[idx])
        assert np.isclose(pressure_drop.calculate_pressure_drop_main(temperature=20), pressure_main[idx])
