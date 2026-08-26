from GHEtool import *
from numpy import *

import copy
import matplotlib.pyplot as plt

ground_data = GroundFluxTemperature(k_s=2, T_g=9.6, volumetric_heat_capacity=2.4 * 10 ** 6, flux=0.07)
fluid_data = TemperatureDependentFluidData('MPG', 25, mass_percentage=False)
pipe_data = MultipleUTube(1.5, 0.013, 0.016, 0.4, 0.035, 2)
pipe_data._cp = 2000 * 1900  # J/m³K
flow_data = ConstantFlowRate(mfr=0.25)

load = HourlyBuildingLoad()
load.load_hourly_profile('auditorium.csv', col_heating=1, col_cooling=0)

borefield = Borefield(load=load, ground_data=ground_data, fluid_data=fluid_data, flow_data=flow_data,
                      pipe_data=pipe_data)

borefield.set_min_fluid_temperature(2)
borefield.set_max_fluid_temperature(19)
borefield.create_rectangular_borefield(5, 5, 6, 6, 100, 0.7, 0.07)

import time

start = time.time()

borefield.calculate_temperatures(ste=True, hourly=True)
print(f'Ste simulate took {time.time() - start} seconds')
result_ste = copy.deepcopy(borefield.results)
print(np.sum(borefield.load.hourly_net_resulting_injection_power))
print(np.sum(borefield._temp_results.get('hourly_ground_load')))
start = time.time()
borefield.calculate_temperatures(hourly=True)
print(f'Reg simulate took {time.time() - start} seconds')
result_reg = copy.deepcopy(borefield.results)

start = time.time()
print(borefield.size_L4(ste=True))
print(f'Ste depth calc took {time.time() - start} seconds')

start = time.time()
print(borefield.size_L4())
print(f'Reg depth calc took {time.time() - start} seconds')

plt.figure()
plt.plot(result_reg.Tf, label="reg")
plt.plot(result_ste.Tf, label="ste")
plt.legend()

plt.figure()
plt.plot(result_reg.Tb, label="reg")
plt.plot(result_ste.Tb, label="ste")
plt.legend()
plt.show()
