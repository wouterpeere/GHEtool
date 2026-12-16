import copy

import numpy as np
import matplotlib.pyplot as plt

from GHEtool.VariableClasses.Efficiency.EER import EER
from scipy.interpolate import LinearNDInterpolator, NearestNDInterpolator
from scipy.spatial import QhullError
from typing import Union

from GHEtool.VariableClasses.Efficiency._Efficiency import _is_time_dependent, _get_time_dependent_temperature
from GHEtool.VariableClasses.Efficiency._ModelB import (
    capacity_plane,
    check_data,
    check_model_b_fit,
    check_model_b_range,
    check_quadratic_range,
    cooling_capacity,
    cooling_to_heating,
    fit_capacity_plane,
    fit_model_b,
    model_b_electrical_power,
    model_b_eer,
    operating_range,
    positive_power,
    warn_quadratic_fallback,
    OPERATING_RANGE_MARGIN,
)

EFFICIENCY_MODELS = ('auto', 'quadratic')


def _eer_carnot(temp_eva: Union[float, np.ndarray], temp_cond: Union[float, np.ndarray]) -> Union[float, np.ndarray]:
    """
    This function calculates the Carnot efficiency for cooling.

    Parameters
    ----------
    temp_eva : float, np.ndarray
        Average fluid temperature at the evaporator [°C]
    temp_cond : float, np.ndarray
        Average fluid temperature at the condenser [°C]

    Returns
    -------
    float, np.ndarray
        Carnot efficiency [-]

    Raises
    ------
    ValueError
        When the temperature at the condenser is lower than at the evaporator.
    """
    if np.all(temp_cond < temp_eva):
        raise ValueError('The temperature at the condenser should be higher than the evaporator.')
    return (temp_cond + 273.15) / (temp_cond - temp_eva) - 1


class EERNonModulating:
    """
    Class for EER efficiency for non-modulating heat pumps.

    Two efficiency models are available:

    * the physical model ('model B', default when the data allows it). The cooling data is converted into the
      equivalent heating data of the same refrigerant cycle (Q_h = Q_c * (1 + 1/EER), COP = EER + 1, at the
      evaporator (building) and condenser (ground) temperatures) and the heating model is fitted to it:
      W = W0 + Q_h / (eta_i * COP_C_eff), with lift_eff = (T_c - T_e) + k * Q_h,
      COP_C_eff = (T_c + 273.15 + k * Q_h / 2) / lift_eff and eta_i = e0 + e1 * lift_eff. The heating capacity is a
      plane Q_h(T_e, T_c) through the data. A non-modulating heat pump always runs at full capacity, so the cooling
      capacity is Q_c = Q_h - W and the EER = Q_c / W. This model needs at least 4 points at at least two evaporator
      temperatures.
    * the quadratic model: the ratio of the EER to the Carnot EER is a quadratic function of the temperature lift,
      fitted to at least three measuring points. The capacity is linearly interpolated between the data points.

    The model (Carnot efficiency, temperature lift and power) is always based on the average fluid
    temperatures in the condenser and evaporator. When a temperature difference over the secondary side
    (delta_t_secondary) is given, all secondary (evaporator) temperatures that are given to or asked from this class
    are evaporator outlet temperatures (i.e. supply temperatures). These are converted internally to average
    temperatures, so the efficiency is the same as when the average evaporator temperatures were given directly.
    The condenser is connected to the borefield (primary side), so its temperatures are always average temperatures.

    For dense manufacturer tables, the interpolation-based EER class can be more accurate, since it does not need a
    model, but it cannot extrapolate.
    """

    def __init__(
        self,
        temp_cond: np.ndarray,
        temp_eva: np.ndarray,
        power: np.ndarray,
        efficiency: np.ndarray,
        min_temperature_lift: float = 20,
        min_condenser_temperature: float = 20,
        max_condenser_temperature: float = 60,
        default_evaporator_temperature: Union[float, np.ndarray] = 33.5,
        delta_t_secondary: float = 0.0,
        efficiency_model: str = "auto",
    ) -> None:
        """
        Create an efficiency correlation based on the measuring points.

        Parameters
        ----------
        temp_cond : np.ndarray
            Average condenser temperatures [°C]
        temp_eva : np.ndarray
            Evaporator temperatures [°C]. These are average temperatures when delta_t_secondary is 0, and evaporator
            outlet temperatures otherwise.
        power : np.ndarray
            Heat pump power values (cooling capacity) [kW]
        efficiency : np.ndarray
            Heat pump efficiency values [-]
        min_temperature_lift : float
            The minimum temperature lift between the average evaporator and average condenser temperature
            of the heat pump [°C]
        min_condenser_temperature : float
            The lowest (average) temperature the heat pump can have at the condenser [°C]
        max_condenser_temperature : float
            The highest (average) temperature the heat pump can have at the condenser [°C]
        default_evaporator_temperature : float or np.ndarray
            The default evaporator temperature [°C]. This is an average temperature when delta_t_secondary is 0, and
            an outlet temperature otherwise.
        delta_t_secondary : float
            Temperature difference over the evaporator (secondary side) [K]. When this is larger than 0, all
            evaporator temperatures are outlet temperatures, which are converted to average temperatures by adding
            half of this temperature difference.
        efficiency_model : str
            'auto' (default) uses the physical model (model B) when the data contains at least 4 points and at least
            2 different evaporator temperatures, and the quadratic model otherwise (with a HeatPumpDataWarning).
            'quadratic' always uses the quadratic model (the behaviour of GHEtool before v2.4.3).

        Raises
        ------
        ValueError
            If the efficiency model is not 'auto' or 'quadratic'.
            If the input arrays do not have equal lengths.
            If there are less than 3 different temperatures lifts defined.
            If not all condenser fluid temperatures are above the evaporator ones.
            Not all powers and efficiencies are above 0.
            If the temperature difference over the secondary side is negative.
        """
        if efficiency_model not in EFFICIENCY_MODELS:
            raise ValueError(f'The efficiency model should be one of {EFFICIENCY_MODELS}, not {efficiency_model}.')
        self._setup(
            temp_cond,
            temp_eva,
            power,
            efficiency,
            min_temperature_lift,
            min_condenser_temperature,
            max_condenser_temperature,
            default_evaporator_temperature,
            delta_t_secondary,
        )
        check_data(
            self._temp_eva, self._temp_cond, self._efficiency, _eer_carnot(self._temp_eva, self._temp_cond), 'EER'
        )

        nb_of_evaporator_temperatures = np.unique(self._temp_eva).size
        if efficiency_model == 'auto' and self._efficiency.size >= 4 and nb_of_evaporator_temperatures >= 2:
            # fit the model to the equivalent heating data
            power_heating, cop = cooling_to_heating(self._power, self._efficiency)
            parameters, relative_errors = fit_model_b(self._temp_eva, self._temp_cond, power_heating, cop)
            plane = fit_capacity_plane(self._temp_eva, self._temp_cond, power_heating)
            check_model_b_fit(parameters, relative_errors, np.max(power_heating))
            check_model_b_range(
                parameters,
                [plane],
                *operating_range(self._temp_eva, self._min_temperature, self._max_temperature, self._min_lift),
            )
            self._use_model_b(parameters, plane)
            return

        if efficiency_model == 'auto':
            warn_quadratic_fallback(self._efficiency.size, nb_of_evaporator_temperatures)
        check_quadratic_range(
            self.model,
            max(self._min_lift, self._min_temperature - np.max(self._temp_eva) - OPERATING_RANGE_MARGIN),
            self._max_temperature - np.min(self._temp_eva) + OPERATING_RANGE_MARGIN,
        )

    def _setup(
        self,
        temp_cond: np.ndarray,
        temp_eva: np.ndarray,
        power: np.ndarray,
        efficiency: np.ndarray,
        min_temperature_lift: float = 20,
        min_condenser_temperature: float = 20,
        max_condenser_temperature: float = 60,
        default_evaporator_temperature: Union[float, np.ndarray] = 33.5,
        delta_t_secondary: float = 0.0,
    ) -> None:
        """
        This function checks and stores the data and creates the quadratic model and the capacity interpolation.
        The parameters are the same as for the constructor.

        Returns
        -------
        None
        """
        if not (temp_cond.size == temp_eva.size == power.size == efficiency.size):
            raise ValueError("All input arrays must have equal lengths.")

        if delta_t_secondary < 0:
            raise ValueError("The temperature difference over the secondary side should be positive.")
        self._delta_t_secondary = delta_t_secondary

        # internally, the model is based on the average evaporator temperatures
        temp_eva = self._secondary_to_average(temp_eva)

        if np.unique(temp_cond - temp_eva).size < 3:
            raise ValueError("At least three different temperature lifts should be defined.")

        if not np.all(temp_cond > temp_eva):
            raise ValueError("All condenser fluid temperatures should be above the evaporator ones.")

        if not (np.all(efficiency > 0) and np.all(power > 0)):
            raise ValueError('All efficiencies and powers should be larger than 0.')

        # store variables
        self._temp_cond = temp_cond
        self._temp_eva = temp_eva
        self._power = power
        self._efficiency = efficiency

        temperature_lift = temp_cond - temp_eva
        carnot_efficiency = _eer_carnot(temp_eva, temp_cond)

        relative_difference = efficiency / carnot_efficiency
        self._scatter = np.column_stack((temperature_lift, relative_difference))

        self.model = np.poly1d(np.polyfit(temperature_lift, relative_difference, deg=2))
        self._r_squared = 1 - np.sum((relative_difference - self.model(temperature_lift)) ** 2) / np.sum(
            (relative_difference - np.mean(relative_difference)) ** 2
        )

        self._power_points = np.column_stack((temp_eva, temp_cond))
        try:
            self._power_linear_interp = LinearNDInterpolator(self._power_points, power)
        except QhullError:  # pragma: no cover
            # degenerate/collinear point set — Delaunay can't triangulate;
            # fall back to nearest-neighbor everywhere
            self._power_linear_interp = None
        self._power_nearest_interp = NearestNDInterpolator(self._power_points, power)

        # defaults
        self._min_lift = min_temperature_lift
        self._min_temperature = min_condenser_temperature
        self._max_temperature = max_condenser_temperature
        # the default secondary temperature is kept as given (outlet temperature when delta_t_secondary > 0)
        self._secondary_temp = default_evaporator_temperature

        # quadratic model, unless model B is set
        self._efficiency_model = 'quadratic'
        self._model_b_parameters = None
        self._capacity_max = None

    def _use_model_b(self, parameters: np.ndarray, plane: np.ndarray) -> None:
        """
        This function sets the physical model (model B) as efficiency model.

        Parameters
        ----------
        parameters : np.ndarray
            Model parameters (W0, k, e0, e1) of the equivalent heating model
        plane : np.ndarray
            Coefficients of the plane for the equivalent heating capacity (a, b, c)

        Returns
        -------
        None
        """
        self._efficiency_model = 'model B'
        self._model_b_parameters = parameters
        self._capacity_max = plane

    @classmethod
    def _from_model_b(
        cls,
        temp_cond: np.ndarray,
        temp_eva: np.ndarray,
        power: np.ndarray,
        efficiency: np.ndarray,
        parameters: np.ndarray,
        plane: np.ndarray,
        **kwargs,
    ) -> "EERNonModulating":
        """
        This function creates the class with a given physical model (model B), without fitting it again. It is used
        when converting a COP class into an EER class.

        Parameters
        ----------
        temp_cond : np.ndarray
            Average condenser temperatures [°C]
        temp_eva : np.ndarray
            Evaporator temperatures [°C] (outlet temperatures when delta_t_secondary > 0)
        power : np.ndarray
            Cooling capacities [kW]
        efficiency : np.ndarray
            EER values [-]
        parameters : np.ndarray
            Model parameters (W0, k, e0, e1) of the equivalent heating model
        plane : np.ndarray
            Coefficients of the plane for the equivalent heating capacity
        kwargs : dict
            The other arguments of the constructor (except efficiency_model)

        Returns
        -------
        EERNonModulating
        """
        eer = cls.__new__(cls)
        eer._setup(temp_cond, temp_eva, power, efficiency, **kwargs)
        eer._use_model_b(parameters, plane)
        return eer

    def _secondary_to_average(self, secondary_temperature: Union[float, list, np.ndarray]) -> Union[float, np.ndarray]:
        """
        This function converts a given secondary (evaporator) temperature to the average evaporator temperature.
        When delta_t_secondary is 0, the given temperature is already an average one.

        Parameters
        ----------
        secondary_temperature : float, list or np.ndarray
            Evaporator temperature as given to this class [°C]

        Returns
        -------
        float or np.ndarray
            Average evaporator temperature [°C]
        """
        if isinstance(secondary_temperature, (list, tuple)):
            secondary_temperature = np.asarray(secondary_temperature, dtype=float)
        if self._delta_t_secondary == 0:
            return secondary_temperature
        return secondary_temperature + self._delta_t_secondary / 2

    def plot_efficiency_curve(self):
        """
        This function plots the efficiency of the data and of the model w.r.t. the Carnot efficiency, in function of
        the temperature lift. For the physical model, the model is shown at the data points, since it also depends on
        the evaporator temperature and the capacity.
        """
        plt.figure()
        plt.scatter([i[0] for i in self._scatter], [i[1] * 100 for i in self._scatter], label="Data points")

        if self._efficiency_model == 'quadratic':
            polyline = np.linspace(35 - 10, 65, 100)
            plt.plot(polyline, self.model(polyline) * 100, label="Fit")
        else:
            eer = model_b_eer(self._model_b_parameters, self._temp_eva, self._temp_cond, self._power)
            plt.scatter(
                self._scatter[:, 0],
                eer / _eer_carnot(self._temp_eva, self._temp_cond) * 100,
                marker='x',
                label="Fit (model B)",
            )
        plt.xlabel('Temperature lift [°C]')
        plt.ylabel('Real efficiency w.r.t. Carnot EER [%]')
        plt.legend()
        plt.show()

    def _get_default_secondary_temperature(
        self, primary_temperature: Union[float, np.ndarray], power: Union[float, np.ndarray] = None, **kwargs
    ) -> Union[float, np.ndarray]:
        """
        This function returns the default secondary temperature. When this is time-dependent, only the values for
        the requested hours (keyword argument 'indices') are returned.

        Parameters
        ----------
        primary_temperature : np.ndarray or float
            Value(s) for the average primary temperature of the heat pump. Used to determine the number of values.
        power : np.ndarray or float
            Value(s) for the part load. Used to determine the number of values.

        Returns
        -------
        float or np.ndarray
            Default secondary temperature [°C]
        """
        if _is_time_dependent(self._secondary_temp):
            length = max(np.size(primary_temperature), 1 if power is None else np.size(power))
            return _get_time_dependent_temperature(self._secondary_temp, length, kwargs.get('indices'))
        return self._secondary_temp

    def _fit_within_range(self, primary_temperature: Union[float, np.ndarray]) -> Union[float, np.ndarray]:
        """
        This function makes sure the primary temperatures are within the minimum and maximum condenser temperatures
        and that the minimum lift is also ensured.

        Parameters
        ----------
        primary_temperature : float, np.ndarray
            Average fluid temperatures at the condenser side of the heat pump [°C]

        Returns
        -------
        primary_temperature : float, np.ndarray
            Average fluid temperatures at the condenser side of the heat pump [°C]
        """

        # Make sure the secondary temperature is within the operating range
        primary_temperature = np.maximum(primary_temperature, self._min_temperature)
        primary_temperature = np.minimum(primary_temperature, self._max_temperature)

        return primary_temperature

    def _get_efficiency(
        self,
        primary_temperature: Union[float, np.ndarray],
        secondary_temperature: Union[float, np.ndarray] = None,
        power: Union[float, np.ndarray] = None,
        **kwargs,
    ) -> np.ndarray:
        """
        This function calculates the efficiency, with the help of the correlations it created.

        Parameters
        ----------
        primary_temperature : np.ndarray or float
            Value(s) for the average primary temperature of the heat pump for the efficiency calculation.
        secondary_temperature : np.ndarray or float
            Value(s) for the secondary temperature of the heat pump for the efficiency calculation. This is an
            average temperature when delta_t_secondary is 0, and an evaporator outlet temperature otherwise.
        power : np.ndarray or float
            Value(s) for the part load data of the heat pump for the efficiency calculation.

        Returns
        -------
        Efficiency
            np.ndarray
        """
        _secondary_temperature = copy.copy(secondary_temperature)
        primary_temperature = copy.copy(primary_temperature)
        if secondary_temperature is None:
            _secondary_temperature = self._get_default_secondary_temperature(primary_temperature, power, **kwargs)
        _secondary_temperature = self._secondary_to_average(_secondary_temperature)

        # Ensure a minimum temperature lift
        primary_temperature = np.maximum(primary_temperature, _secondary_temperature + self._min_lift)

        # Make sure the temperatures are within the working range of the heat pump
        primary_temperature = self._fit_within_range(primary_temperature)

        # Calculate Carnot efficiency
        eer_carnot = _eer_carnot(_secondary_temperature, primary_temperature)

        if self._efficiency_model == 'quadratic':
            return eer_carnot * self.model(primary_temperature - _secondary_temperature)

        # model B at full capacity: EER = Q_c / W = (Q_h - W) / W
        power_heating = positive_power(capacity_plane(self._capacity_max, _secondary_temperature, primary_temperature))
        electrical_power = model_b_electrical_power(
            self._model_b_parameters, _secondary_temperature, primary_temperature, power_heating
        )
        return (power_heating - electrical_power) / electrical_power

    def _get_max_power(
        self,
        primary_temperature: Union[float, np.ndarray],
        secondary_temperature: Union[float, np.ndarray] = None,
        **kwargs,
    ) -> np.ndarray:
        """
        This function returns the maximum available power for a certain primary and secondary temperature.
        For the quadratic model, Delaunay-based linear interpolation over the raw (evaporator, condenser) scatter is
        used, with nearest-neighbor fallback outside the convex hull (no extrapolation). For the physical model, the
        cooling capacity follows from the heating capacity plane: Q_c,max = Q_h,max - W(Q_h,max).

        Parameters
        ----------
        primary_temperature : np.ndarray or float
            Value(s) for the average primary temperature of the heat pump for the efficiency calculation.
        secondary_temperature : np.ndarray or float
            Value(s) for the secondary temperature of the heat pump for the efficiency calculation. This is an
            average temperature when delta_t_secondary is 0, and an evaporator outlet temperature otherwise.

        Raises
        ------
        ValueError
            When secondary_temperature is in the dataset, and it is not provided. Same for power.

        Returns
        -------
        Efficiency
            np.ndarray
        """
        if secondary_temperature is None:
            secondary_temperature = self._get_default_secondary_temperature(primary_temperature, **kwargs)
        secondary_temperature = self._secondary_to_average(copy.copy(secondary_temperature))
        primary_temperature = self._fit_within_range(copy.copy(primary_temperature))

        primary_arr, secondary_arr = np.broadcast_arrays(
            np.asarray(primary_temperature, dtype=float), np.asarray(secondary_temperature, dtype=float)
        )
        scalar_input = primary_arr.ndim == 0

        if self._efficiency_model == 'model B':
            result = np.maximum(
                cooling_capacity(self._model_b_parameters, self._capacity_max, secondary_arr, primary_arr), 0
            )
            return result.item() if scalar_input else result

        query = np.column_stack((np.atleast_1d(primary_arr).ravel(), np.atleast_1d(secondary_arr).ravel()))

        if self._power_linear_interp is not None:
            result = self._power_linear_interp(query)
        else:  # pragma: no cover
            result = np.full(len(query), np.nan)

        nan_mask = np.isnan(result)
        if nan_mask.any():  # pragma: no cover
            result[nan_mask] = self._power_nearest_interp(query[nan_mask])

        result = result.reshape(primary_arr.shape)
        return result.item() if scalar_input else result

    def get_EER(
        self,
        primary_temperature: Union[float, np.ndarray],
        secondary_temperature: Union[float, np.ndarray] = None,
        power: Union[float, np.ndarray] = None,
        **kwargs,
    ) -> np.ndarray:
        """
        This function calculates the EER using the efficiency model (quadratic model and the Carnot efficiency, or
        the physical model at full capacity).

        Parameters
        ----------
        primary_temperature : np.ndarray or float
            Value(s) for the average primary temperature of the heat pump for the EER calculation.
        secondary_temperature : np.ndarray or float
            Value(s) for the secondary temperature of the heat pump for the EER calculation. This is an average
            temperature when delta_t_secondary is 0, and an evaporator outlet temperature otherwise.
        power : np.ndarray or float
            Value(s) for the part load data of the heat pump for the EER calculation. (not used)

        Raises
        ------
        ValueError
            When secondary_temperature is in the dataset, and it is not provided. Same for power.

        Returns
        -------
        EER
            np.ndarray
        """
        return self._get_efficiency(primary_temperature, secondary_temperature, power, **kwargs)

    def get_SEER(
        self, power: np.ndarray, primary_temperature: np.ndarray, secondary_temperature: np.ndarray = None, **kwargs
    ) -> float:
        """
        This function calculates and returns the SEER.

        Parameters
        ----------
        power : np.ndarray
            Array with the hourly secondary power of the heat pump [kW] (not used)
        primary_temperature : np.ndarray
            Values for the average primary temperature of the heat pump for the EER calculation.
        secondary_temperature : np.ndarray
            Values for the secondary temperature of the heat pump for the EER calculation. This is an average
            temperature when delta_t_secondary is 0, and an evaporator outlet temperature otherwise.

        Raises
        ------
        ValueError
            When the length of all the arrays are not equal

        Returns
        -------
        SEER
            float
        """

        if len(primary_temperature) != len(power) and (
            secondary_temperature is None or len(secondary_temperature) == len(power)
        ):
            raise ValueError('The hourly arrays should have equal length!')

        eer_array = self.get_EER(primary_temperature, secondary_temperature, power)

        # SCOP = sum(Q)/sum(W)
        w_array = np.array(power) / eer_array

        return np.sum(power) / np.sum(w_array)

    def convert_to_cop_non_modulating(
        self, default_condenser_temperature: Union[float, np.ndarray] = 12, delta_t_secondary: float = 0.0
    ):
        """
        This function converts the current class to its equivalent COP class.
        During heating, the evaporator is connected to the borefield (primary side) and hence its temperatures are
        average temperatures, whereas the condenser is connected to the building (secondary side).

        For the quadratic model, the data points are converted (COP = EER + 1 and Q_h = Q_c / (1 - 1/COP)) and a new
        quadratic model is fitted. For the physical model, the same (heating) model parameters are used.

        Parameters
        ----------
        default_condenser_temperature : float or np.ndarray
            Default fluid temperature in the condenser during heating [°C]. This is an average temperature when
            delta_t_secondary is 0, and a condenser outlet temperature otherwise.
        delta_t_secondary : float
            Temperature difference over the condenser (secondary side during heating) [K]

        Returns
        -------
        COPNonModulating
        """
        from GHEtool.VariableClasses.Efficiency.COPNonModulating import COPNonModulating

        if self._efficiency_model == 'model B':
            power, efficiency = cooling_to_heating(self._power, self._efficiency)
            return COPNonModulating._from_model_b(
                # convert the average condenser temperatures to outlet temperatures
                temp_cond=self._temp_cond + delta_t_secondary / 2,
                temp_eva=self._temp_eva,
                power=power,
                efficiency=efficiency,
                parameters=self._model_b_parameters,
                plane=self._capacity_max,
                min_temperature_lift=self._min_lift,
                max_condenser_temperature=self._max_temperature + delta_t_secondary / 2,
                min_condenser_temperature=self._min_temperature + delta_t_secondary / 2,
                default_condenser_temperature=default_condenser_temperature,
                delta_t_secondary=delta_t_secondary,
            )

        cop = COPNonModulating(
            # convert the average condenser temperatures to outlet temperatures
            temp_cond=self._temp_cond + delta_t_secondary / 2,
            temp_eva=self._temp_eva,
            efficiency=self._efficiency + 1,  # EER = COP -1
            power=self._power / (1 - 1 / (self._efficiency + 1)),  # Qh = Ql/(1-1/COP) with COP = EER + 1
            min_temperature_lift=self._min_lift,
            max_condenser_temperature=self._max_temperature + delta_t_secondary / 2,
            min_condenser_temperature=self._min_temperature + delta_t_secondary / 2,
            default_condenser_temperature=default_condenser_temperature,
            delta_t_secondary=delta_t_secondary,
            efficiency_model='quadratic',
        )
        return cop

    def convert_to_regular_EER(
        self, min_evaporator_temperature: float, max_evaporator_temperature: float, nb_of_elements: int = 10, **kwargs
    ) -> EER:
        """
        This function converts the current class to an equivalent EER class by creating an interpolation grid.

        Parameters
        ----------
        min_evaporator_temperature : float
            Minimum evaporator temperature to consider [°C]. This is an average temperature when delta_t_secondary
            is 0, and an evaporator outlet temperature otherwise.
        max_evaporator_temperature : float
            Maximum evaporator temperature to consider [°C]. This is an average temperature when delta_t_secondary
            is 0, and an evaporator outlet temperature otherwise.
        nb_of_elements : int
            Number of elements in the interpolation grid [-]

        Returns
        -------
        EER
            EER object with the efficiency of the heat pump. Its secondary temperatures are evaporator outlet
            temperatures when delta_t_secondary > 0, and average temperatures otherwise.
        """

        eva_temperatures = np.linspace(min_evaporator_temperature, max_evaporator_temperature, nb_of_elements)
        cond_temperatures = np.linspace(self._min_temperature, self._max_temperature, nb_of_elements)

        data = []
        eff = []
        for eva_temp in eva_temperatures:
            for cond_temp in cond_temperatures:
                data.append([cond_temp, eva_temp, self._get_max_power(cond_temp, eva_temp)])
                eff.append(self._get_efficiency(cond_temp, eva_temp))

        return EER(np.array(eff), np.array(data), True, True, default_secondary_temperature=self._secondary_temp)

    def convert_to_regular_COP(
        self,
        min_evaporator_temperature: float,
        max_evaporator_temperature: float,
        nb_of_elements: int = 10,
        default_condenser_temperature: Union[float, np.ndarray] = 35,
        delta_t_secondary: float = 0.0,
    ):
        """
        This function converts the current class to an equivalent COP class by creating an interpolation grid. The
        class is first converted to its equivalent COPNonModulating class (see convert_to_cop_non_modulating).

        Parameters
        ----------
        min_evaporator_temperature : float
            Minimum (average) evaporator temperature to consider in heating, i.e. the ground side [°C]
        max_evaporator_temperature : float
            Maximum (average) evaporator temperature to consider in heating, i.e. the ground side [°C]
        nb_of_elements : int
            Number of elements in the interpolation grid [-]
        default_condenser_temperature : float or np.ndarray
            Default fluid temperature in the condenser during heating [°C]
        delta_t_secondary : float
            Temperature difference over the condenser (secondary side during heating) [K]

        Returns
        -------
        COP
            COP object with the efficiency of the heat pump
        """
        return self.convert_to_cop_non_modulating(
            default_condenser_temperature, delta_t_secondary
        ).convert_to_regular_COP(min_evaporator_temperature, max_evaporator_temperature, nb_of_elements)

    def __export__(self):
        return {'type': 'Non-modulating EER', 'efficiency model': self._efficiency_model}
