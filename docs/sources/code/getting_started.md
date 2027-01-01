# Installation

## Requirements

This code is tested with Python 3.12, 3.13 and 3.14 and requires the following libraries

* matplotlib >= 3.9.2
* numpy >= 2.0.0
* pandas >= 1.4.3
* pygfunction >= 2.3.1
* scipy >= 1.18.1
* secondarycoolantprops >= 1.5
* optuna >= 3.6.1

For the tests

* pytest >= 7.1.2

## Installation

One can install GHEtool by running Pip and running the command

```
pip install GHEtool
```

or one can install a newer development version using

```
pip install --extra-index-url https://test.pypi.org/simple/ GHEtool
```

GHEtool is also available as a conda package. Therefore, you can install GHEtool with the command:

````
conda install GHEtool
````

Developers can clone this repository.

It is a good practise to use virtual environments (venv) when working on a (new) Python project so different Python and
package versions don't conflict with eachother. For GHEtool, Python 3.8 or higher is recommended. General information
about Python virtual environments can be found [here](https://docs.Python.org/3.9/library/venv.html) and
in [this article](https://www.freecodecamp.org/news/how-to-setup-virtual-environments-in-python/).

### Check installation

To check whether everything is installed correctly, run the following command

```
pytest --pyargs GHEtool
```

This runs some predefined cases to see whether all the internal dependencies work correctly. 9 test should pass
successfully.

# Get started with GHEtool

## Building blocks of GHEtool

GHEtool is a flexible package that can be extended with methods
from [pygfunction](https://pygfunction.readthedocs.io/en/stable/) (
and [ScenarioGUI](https://github.com/tblanke/ScenarioGUI) for the GUI part).
To work efficiently with GHEtool, it is important to understand the main structure of the package.

### Borefield

The Borefield object is the central object within GHEtool. It is within this object that all the calculations and
optimizations take place.
All attributes (ground properties, load data ...) are set inside the borefield object.

### Ground properties

Within GHEtool, there are multiple ways of setting the ground data. Currently, your options are:

* _GroundConstantTemperature_: if you want to model your borefield with a constant, know ground temperature.
* _GroundFluxTemperature_: if you want to model your ground with a varying ground temperature due to a constant
  geothermal heat flux.
* _GroundTemperatureGradient_: if you want to model your ground with a varying ground temperature due to a geothermal
  gradient.
* _GroundLayeredTemperature_: if you want to work with a non-linear ground temperature.
* You can also use multiple ground layers to define your ground model. Please take a look
  at [our example](https://ghetool.readthedocs.io/en/latest/sources/code/Examples/multiple_ground_layers.html).

Please note that it is possible to add your own ground types by inheriting the attributes from the abstract _GroundData
class.

#### Groundwater flow

Every ground layer can have a groundwater flow, which is taken into account in the g-functions using a moving finite
line source. You need the Darcy flux in m/s (so not the pore velocity) and the direction towards which the water flows,
in degrees counter-clockwise from the x-axis. The volumetric heat capacity should be the one of the saturated ground.

```Python
ground.set_groundwater_flow(1e-7, 90)  # the same flow in all layers
layer = GroundLayer(2.5, 2.6e6, thickness=40, darcy_velocity=2e-7, flow_direction=45)  # flow in one layer
borefield.set_options_gfunction_calculation({"groundwater_flow": True})  # default is False
```

An example can be found [here](https://ghetool.readthedocs.io/en/latest/sources/code/Examples/groundwater_flow.html).

### Pipe data

Within GHEtool, you can use different structures for the borehole internals: U-tubes or coaxial pipes.
Concretely, the classes you can use are:

* _Multiple U-tubes_
* _Single U-tubes (special case of multiple U-tubes)_
* _Double U-tubes (special case of multiple U-tubes)_
* _Coaxial pipe_
* _Conical pipe_ (like the GEROtherm VARIO and FLUX probes from
  HakaGerodur ([learn more]('https://www.hakagerodur.ch/de/gerotherm-vario/')))
* _Separatus tube_: The Separatus geothermal heat exchanger is an innovation in the geothermal domain. It consists of a
  single, DN50 pipe with a unique 'splitpipe'-technology that separates the cold and the hot side of the fluid. For
  design purposes, it is advised to use this with rather small borehole diameters of DN90. For more information, visit
  the [separatus website](https://separatus.ch/en/). An example in GHEtool can be
  found [here](https://ghetool.readthedocs.io/en/latest/sources/code/Examples/separatus.html).
* _Turbocollector_: The TurboCollector from Muovitech has internal fins which enhances the turbulent flow character
  at lower flow rates. Visit their website for more
  information [TurboCollector website](https://www.muovitech.com/group/?page=turbo). An example in GHEtool can be
  found [here](https://ghetool.readthedocs.io/en/latest/sources/code/Examples/turbocollector.html).
* _MuoviELLIPSE_: The MuoviELLIPSE is an elliptical heat exchanger from Muovitech with internal fins (like the
  TurboCollector) which enhances the turbulent flow character
  at lower flow rates. Visit their website for more
  information [MuoviELLIPSE website](https://www.muovitech.com/group/?page=MuoviELLIPSE). An example in GHEtool can be
  found [here](https://ghetool.readthedocs.io/en/latest/sources/code/Examples/muoviellipse.html).
  Please note that it is possible to add your own pipe types by inheriting the attributes from the abstract _PipeData
  class.
* _Powerwave coax_: The JANSEN powerwave coax is a coaxial heat exhanger from JANSEN with a corrugated design enhancing
  the turbulence at lower flow rates. More information can be found on there
  website [here](https://www.jansen.com/en/plastic-solutions/products/geothermal-energy/thermal-earth-probes/jansen-powerwave.html).
  An example in GHEtool can be
  found [here](https://ghetool.readthedocs.io/en/latest/sources/code/Examples/powerwavecoax.html).

Please note that it is possible to add your own pipe types by inheriting the attributes from the abstract _PipeData
class.

#### Fluid data

You can set the fluid data by using the FluidData class.

* _ConstantFluidData_: Temperature independent fluid properties
* _TemperatureDependentFluidData_: Temperature dependent fluid data (Water, MPG, MEG, MMA, MEA, Thermox DTX, Coolflow
  NTP, Kilfrost GEO, Kilfrost GEO Plus or GeoPro)

#### Flow rate data

* _ConstantFlowRate_: A single, unique constant flow rate for the system.
* _VariableHourlyFlowRate_: An hourly varying flow rate for the system.
* _VariableHourlyMultiyearFlowRate_: An multiyear hourly varying flow rate for the system.
* _ConstantDeltaTFlowRate_: Calculate the flow rate based on a fixed delta T for extraction and injection.
*

#### Efficiency data

Within GHEtool, you can work with both seasonal efficiencies (SCOP and SEER) and temperature dependent efficiencies (COP
and SEER).
These efficiencies can be used in the Building load classes (cf. infra). The different available efficiency classes are:

* _SCOP_: Constant seasonal performance for heating
* _SEER_: Constant seasonal performance for cooling
* _COP_: Instant efficiency for heating, with inlet temperature, outlet temperature and part load dependency
* _EER_: Instant efficiency for cooling, with inlet temperature, outlet temperature and part load dependency
* _EERCombined_: EER for combined active and passive cooling
* _COPNonModulating_: COP for non-modulating heat pumps
* _EERNonModulating_: EER for non-modulating heat pumps

### Load data

One last element which you will need in your calculations, is the load data. Within GHEtool, there are three important
aspects
when it comes to choosing the right load data class.

1. _Load type_: Do you want to work with building (i.e. secondary) or geothermal (i.e. primary) load?
2. _Resolution type_: Do you want to work with monthly or hourly data?
3. _Multiyear_: Do you want to assume a building/geothermal demand that is constant over the simulation period or do you
   want to enter the load for multiple years?

Depending on your answer on these three questions, you can opt for one of eight different load classes:

* _MonthlyGeothermalLoadAbsolute_: You can set the monthly baseload and peak load for extraction and injection for
  one standard year which will be used for all years within the simulation period.
* _HourlyGeothermalLoad_: You can set (or load) the hourly extraction and injection load of a standard year which will
  be used for all years within the simulation period.
* _HourlyGeothermalLoadMultiYear_: You can set (or load) the hourly extraction and injection load for multiple years (
  i.e. for the whole simulation period).
* _MonthlyGeothermalLoadMultiYear_: You can set the monthly extraction and injection load for multiple years (i.e. for
  the whole simulation period).
* _MonthlyBuildingLoadAbsolute_: You can set one the monthly baseload and peak load for heating and cooling for
  one standard year which will be used for all years within the simulation period.
* _HourlyBuildingLoad_: You can set (or load) the hourly heating and cooling load of a standard year which will
  be used for all years within the simulation period.
* _HourlyBuildingLoadMultiYear_: You can set (or load) the hourly heating and cooling load for multiple years (
  i.e. for the whole simulation period).
* _MonthlyBuildingLoadMultiYear_: You can set the monthly heating and cooling load for multiple years (i.e. for
  the whole simulation period).

On the other hand, you can also choose a Cluster load where you can add multiple loads together. Be careful however
when mixing hourly and monthly loads!

All building load classes also have the option to add a yearly domestic hot water (DHW) demand and require you to define
an efficiency for heating, cooling (and optionally DHW) (cf. supra).

Please note that it is possible to add your own load types by inheriting the attributes from the abstract _LoadData,
_HourlyLoad, _LoadDataBuilding and _HourlyLoadBuilding classes.

### Options for sizing methods

Like always with iterative methods, there is a trade-off between speed and accuracy. Within GHEtool (using the
CalculationSetup class) one can alter different parameters
to customize the behaviour they want. Note that these options are additive, meaning that, for example, the strongest
criteria from the
atol and rtol is chosen when sizing. The options are:

* _atol_: For the sizing methods, an absolute tolerance in meters between two consecutive iterations can be set.
* _rtol_: For the sizing methods, a relative tolerance in meters between two consecutive iterations can be set.
* _max_nb_of_iterations_: For the sizing methods, a maximum number of iterations can be set. If the size is not
  converged, a RuntimeError is thrown.
* _use_precalculated_dataset_: This option makes sure the custom g-function dataset (if available) is not used.
* _interpolate_gfunctions_: Calculating the gvalues gives a large overhead cost, although they are not that sensitive to
  a change in borehole length. If this parameter is True
  it is allowed that gfunctions are interpolated. (To change the threshold for this interpolation, go to the Gfunction
  class.)
* _deep_sizing_: An alternative sizing method for cases with high injection (peaks) and a variable ground temperature.
  This method is potentially slower, but proves to be more robust.
* _force_deep_sizing_: When the alternative method from above should always be used.
* _use_neural_network_: When the artificial neural network should be used. (This only works for regular borefield
  configurations configured withing GHEtool itself.)
* _approximate_req_depth_: Sets the minimum and maximum fluid temperatures constant during sizing. Can cause significant
  speed improvements with a slight overestimation of the required depth.
* _use_explicit_multipole_: True if the explict multipole method should be used, false if the method from pygfunction
  should be used.

## Simple example

To show how all the pieces of GHEtool work together, below you can find a step-by-step example of how, traditionally,
one would work with GHEtool.
Start by importing all the relevant classes. In this case we are going to work with a ground model which assumes a
constant ground temperature (e.g. from a TRT-test),
and we will provide the load with a monthly resolution.

```Python
from GHEtool import Borefield, GroundConstantTemperature, MonthlyGeothermalLoadAbsolute
```

After importing the necessary classes, the relevant ground data parameters are set.

```Python
data =
GroundConstantTemperature(3,  # ground thermal conductivity (W/mK)
                          10,  # initial/undisturbed ground temperature (deg C)
                          2.4 * 10 ** 6)  # volumetric heat capacity of the ground (J/m3K) 
```

Furthermore, for our loads, we need to set the peak loads as well as the monthly base loads for extraction and
injection.

```Python
peak_injection = [0., 0, 34., 69., 133., 187., 213., 240., 160., 37., 0., 0.]  # Peak injection in kW
peak_extraction = [160., 142, 102., 55., 0., 0., 0., 0., 40.4, 85., 119., 136.]  # Peak extraction in kW

monthly_load_extraction = [46500.0, 44400.0, 37500.0, 29700.0, 19200.0, 0.0, 0.0, 0.0, 18300.0, 26100.0, 35100.0,
                           43200.0]  # in kWh
monthly_load_injection = [4000.0, 8000.0, 8000.0, 8000.0, 12000.0, 16000.0, 32000.0, 32000.0, 16000.0, 12000.0, 8000.0,
                          4000.0]  # in kWh

# set load object
load = MonthlyGeothermalLoadAbsolute(monthly_load_extraction, monthly_load_injection, peak_extraction, peak_injection)

```

Next, we create the borefield object in GHEtool and set the temperature constraints and the ground data.
Here, since we do not use a pipe and fluid model (
see [Examples](https://ghetool.readthedocs.io/en/stable/sources/code/examples.html) if you need examples where no
borehole thermal resistance is given),
we set the borehole equivalent thermal resistance.

```Python
# create the borefield object
borefield = Borefield(load=load)

# set ground parameters
borefield.set_ground_parameters(data)

# set the borehole equivalent resistance
borefield.Rb = 0.12

# set temperature boundaries
borefield.set_max_fluid_temperature(16)  # maximum temperature
borefield.set_min_fluid_temperature(0)  # minimum temperature
```

Next we create a rectangular borefield.

```Python
# set a rectangular borefield
borefield.create_rectangular_borefield(10, 12, 6, 6, 110, 4, 0.075)
```

Note that the borefield can also be set using the [pygfunction](https://pygfunction.readthedocs.io/en/stable/) package,
if you want more complex designs.

```Python
import pygfunction as gt

# set a rectangular borefield
borefield_gt = gt.borefield.Borefield.rectangle_field(10, 12, 6, 6, 110, 1, 0.075)
borefield.set_borefield(borefield_gt)
```

Once a Borefield object is created, one can make use of all the functionalities of GHEtool. One can for example size the
borefield using:

```Python
length = borefield.size()
print("The borehole length is: ", length, "m")
```

Or one can plot the temperature profile by using

```Python
borefield.print_temperature_profile(legend=True)
```
