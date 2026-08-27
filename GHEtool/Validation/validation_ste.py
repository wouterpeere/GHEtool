"""
This file contains the code to validate the STE.
This is done based on the data of (Peere et al., 2023).

Peere, W., Hermans, L., Boydens, W., and Helsen, L. (2023). Evaluation of the oversizing and computational speed of different open-source borefield sizing methods. In Proceedings of International Building Simulation Conference 2023. Shanghai (Belgium), 4-6 September 2023.
"""

from GHEtool import *

import matplotlib.pyplot as plt
import pandas as pd


def auditorium():
    ground_data = GroundConstantTemperature(k_s=3, T_g=11.01291, volumetric_heat_capacity=2.4 * 10 ** 6)

    fluid_data = ConstantFluidData(0.568, 998, 4180, 1e-3)
    pipe_data = MultipleUTube(1, 0.015, 0.02, 0.4, 0.05, 2, cv_grout=2000 * 1900)
    flow_data = ConstantFlowRate(mfr=4, flow_per_borehole=False)

    load = HourlyGeothermalLoad()
    load.load_hourly_profile(FOLDER.joinpath("test\methods\hourly_data\\auditorium.csv"), col_extraction=1,
                             col_injection=0)

    borefield = Borefield(load=load, ground_data=ground_data, fluid_data=fluid_data, flow_data=flow_data,
                          pipe_data=pipe_data)
    borefield.create_rectangular_borefield(4, 5, 6, 6, 2026 / 20, 4, 0.075)
    borefield.calculation_setup(use_short_term_effects=True)

    results = []

    tf_max_mod = 15.32
    tf_min_mod = 6.67
    modelica_tf = pd.read_csv(FOLDER.joinpath("Validation\data_ste\\auditorium_modelica.csv"))
    igspha_model = pd.read_csv(FOLDER.joinpath("Validation\data_ste\\auditorium_ste_igshpa_2024.csv"))

    for use_ste, method in [(True, "STE"), (False, "Without STE")]:
        import time
        start = time.time()
        for i in range(100):
            borefield.calculation_setup(use_short_term_effects=use_ste)
            borefield.calculate_temperatures(hourly=True)
        print((time.time() - start) / 100)
        tf_max = borefield.results.max_temperature
        tf_min = borefield.results.min_temperature
        rmse = np.sqrt(np.mean((borefield.results.Tf - modelica_tf["TAvgFluid"][:175200] + 273.15) ** 2))
        rmse_ighspa = np.sqrt(np.mean((borefield.results.Tf - igspha_model["Tf"]) ** 2))
        results.append({
            "Method": method,
            "Maximum STE [°C]": tf_max,
            "Maximum Modelica [°C]": tf_max_mod,
            "Maximum difference [%]": (
                    (tf_max - tf_max_mod) / tf_max_mod * 100
            ),
            "Minimum STE [°C]": tf_min,
            "Minimum Modelica [°C]": tf_min_mod,
            "Minimum difference [%]": (
                    (tf_min - tf_min_mod) / tf_min_mod * 100
            ),
            "RMSE Modelica [°C]": rmse,
            "RMSE IGSHPA [°C]": rmse_ighspa
        })

    results_df = pd.DataFrame(results)

    numeric_columns = results_df.select_dtypes(include="number").columns
    results_df[numeric_columns] = results_df[numeric_columns].round(2)

    table = results_df.to_string(index=False)
    print(table)

    borefield.calculation_setup(use_short_term_effects=True)
    borefield.calculate_temperatures(hourly=True)
    tf_ste = copy.deepcopy(borefield.results.Tf)

    borefield.calculation_setup(use_short_term_effects=False)
    borefield.calculate_temperatures(hourly=True)
    tf_wo_ste = copy.deepcopy(borefield.results.Tf)

    # create graphs
    plt.figure()
    plt.plot(tf_wo_ste, label="w/o ste")
    plt.plot(modelica_tf["TAvgFluid"] - 273.15, label="modelica")
    plt.plot(tf_ste, label="ste")
    plt.plot(igspha_model['Tf'], label="ste (IGSHPA model))")
    plt.ylabel('Temperature [°C]')
    plt.title('Fluid temperatures for different models')
    plt.legend()
    plt.show()


def office():
    ground_data = GroundFluxTemperature(k_s=3, T_g=10, volumetric_heat_capacity=2.4 * 10 ** 6, flux=0.06)
    fluid_data = ConstantFluidData(0.568, 998, 4180, 1e-3)
    pipe_data = MultipleUTube(1, 0.015, 0.02, 0.4, 0.05, 2, cv_grout=2000 * 1900)
    flow_data = ConstantFlowRate(mfr=20, flow_per_borehole=False)

    load = HourlyGeothermalLoad()
    load.load_hourly_profile(FOLDER.joinpath("test\methods\hourly_data\\office.csv"), col_extraction=1,
                             col_injection=0)

    borefield = Borefield(load=load, ground_data=ground_data, fluid_data=fluid_data, flow_data=flow_data,
                          pipe_data=pipe_data)
    borefield.create_rectangular_borefield(10, 10, 6, 6, 100, 4, 0.075)
    borefield.calculation_setup(use_short_term_effects=True)

    results = []

    cases = [
        ("L2", 11080 / 100, 16.07, 8.95),
        ("L3", 11290 / 100, 16.01, 9.00),
        ("L4", 10700 / 100, 16.18, 8.86),
    ]

    for level, depth, tf_max_mod, tf_min_mod in cases:
        borefield.H = depth

        for use_ste, method in [(True, "STE"), (False, "Without STE")]:
            borefield.calculation_setup(use_short_term_effects=use_ste)
            borefield.calculate_temperatures(hourly=True)

            tf_max = borefield.results.max_temperature
            tf_min = borefield.results.min_temperature

            results.append({
                "Level": level,
                "Method": method,
                "Maximum STE [°C]": tf_max,
                "Maximum Modelica [°C]": tf_max_mod,
                "Maximum difference [%]": (
                        (tf_max - tf_max_mod) / tf_max_mod * 100
                ),
                "Minimum STE [°C]": tf_min,
                "Minimum Modelica [°C]": tf_min_mod,
                "Minimum difference [%]": (
                        (tf_min - tf_min_mod) / tf_min_mod * 100
                ),
            })

    results_df = pd.DataFrame(results)

    numeric_columns = results_df.select_dtypes(include="number").columns
    results_df[numeric_columns] = results_df[numeric_columns].round(2)

    YELLOW = "\033[93m"
    RESET = "\033[0m"

    table = results_df.to_string(index=False)

    for line in table.splitlines():
        if not "Without STE" in line:
            print(f"{YELLOW}{line}{RESET}")
        else:
            print(line)


def swimming_pool():
    ground_data = GroundFluxTemperature(k_s=3, T_g=10, volumetric_heat_capacity=2.4 * 10 ** 6, flux=0.06)
    fluid_data = ConstantFluidData(0.568, 998, 4180, 1e-3)
    pipe_data = MultipleUTube(1, 0.015, 0.02, 0.4, 0.05, 2, cv_grout=2000 * 1900)
    flow_data = ConstantFlowRate(mfr=60, flow_per_borehole=False)

    load = HourlyGeothermalLoad()
    load.load_hourly_profile(FOLDER.joinpath("test\methods\hourly_data\\swimming_pool.csv"), col_extraction=1,
                             col_injection=0)

    borefield = Borefield(load=load, ground_data=ground_data, fluid_data=fluid_data, flow_data=flow_data,
                          pipe_data=pipe_data)
    borefield.create_rectangular_borefield(15, 20, 6, 6, 100, 4, 0.075)
    borefield.calculation_setup(use_short_term_effects=True)

    results = []

    cases = [
        ("L2", 95430 / 300, 13.03, 3.6),
        ("L3", 93660 / 300, 12.97, 3.39),
        ("L4", 93510 / 300, 12.95, 3.33),
    ]

    for level, depth, tf_max_mod, tf_min_mod in cases:
        borefield.H = depth

        for use_ste, method in [(True, "STE"), (False, "Without STE")]:
            borefield.calculation_setup(use_short_term_effects=use_ste)
            borefield.calculate_temperatures(hourly=True)

            tf_max = borefield.results.max_temperature
            tf_min = borefield.results.min_temperature

            results.append({
                "Level": level,
                "Method": method,
                "Maximum STE [°C]": tf_max,
                "Maximum Modelica [°C]": tf_max_mod,
                "Maximum difference [%]": (
                        (tf_max - tf_max_mod) / tf_max_mod * 100
                ),
                "Minimum STE [°C]": tf_min,
                "Minimum Modelica [°C]": tf_min_mod,
                "Minimum difference [%]": (
                        (tf_min - tf_min_mod) / tf_min_mod * 100
                ),
            })

    results_df = pd.DataFrame(results)

    numeric_columns = results_df.select_dtypes(include="number").columns
    results_df[numeric_columns] = results_df[numeric_columns].round(2)

    YELLOW = "\033[93m"
    RESET = "\033[0m"

    table = results_df.to_string(index=False)

    for line in table.splitlines():
        if not "Without STE" in line:
            print(f"{YELLOW}{line}{RESET}")
        else:
            print(line)


if __name__ == "__main__":
    auditorium()
    office()
    swimming_pool()
