import copy

import numpy as np
import matplotlib.pyplot as plt

from GHEtool.VariableClasses.Efficiency.EER import EER
from scipy.interpolate import LinearNDInterpolator, NearestNDInterpolator
from scipy.spatial import QhullError
from typing import Union

from GHEtool.VariableClasses.Efficiency._Efficiency import _is_time_dependent, _get_time_dependent_temperature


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
    The efficiency is calculated based on at least three measuring points and use these points to correct
    the carnot efficiency of the entire working range.

    The model (Carnot efficiency, temperature lift and power interpolation) is always based on the average fluid
    temperatures in the condenser and evaporator. When a temperature difference over the secondary side
    (delta_t_secondary) is given, all secondary (evaporator) temperatures that are given to or asked from this class
    are evaporator outlet temperatures (i.e. supply temperatures). These are converted internally to average
    temperatures, so the efficiency is the same as when the average evaporator temperatures were given directly.
    The condenser is connected to the borefield (primary side), so its temperatures are always average temperatures.
    """

    def __init__(self, temp_cond: np.ndarray, temp_eva: np.ndarray, power: np.ndarray, efficiency: np.ndarray,
                 min_temperature_lift: float = 20, min_condenser_temperature: float = 20,
                 max_condenser_temperature: float = 60,
                 default_evaporator_temperature: Union[float, np.ndarray] = 33.5,
                 delta_t_secondary: float = 0.) -> None:
        """
        Create an efficiency correlation based on the temperature lift.

        Parameters
        ----------
        temp_cond : np.ndarray
            Average condenser temperatures [°C]
        temp_eva : np.ndarray
            Evaporator temperatures [°C]. These are average temperatures when delta_t_secondary is 0, and evaporator
            outlet temperatures otherwise.
        power : np.ndarray
            Heat pump power values [kW]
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

        Raises
        ------
        ValueError
            If the input arrays do not have equal lengths.
            If there are less than 3 different temperatures lifts defined.
            If not all condenser fluid temperatures are above the evaporator ones.
            Not all powers and efficiencies are above 0.
            If the temperature difference over the secondary side is negative.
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
            (relative_difference - np.mean(relative_difference)) ** 2)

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

    def _secondary_to_average(self, secondary_temperature: Union[float, list, np.ndarray]) \
            -> Union[float, np.ndarray]:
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
        This function plots the given efficiency of the
        """
        plt.figure()
        plt.scatter([i[0] for i in self._scatter], [i[1] * 100 for i in self._scatter], label="Data points")

        polyline = np.linspace(35 - 10, 65, 100)
        plt.plot(polyline, self.model(polyline) * 100, label="Fit")
        plt.xlabel('Temperature lift [°C]')
        plt.ylabel('Real efficiency w.r.t. Carnot EER [%]')
        plt.legend()
        plt.show()

    def _get_default_secondary_temperature(self, primary_temperature: Union[float, np.ndarray],
                                           power: Union[float, np.ndarray] = None,
                                           **kwargs) -> Union[float, np.ndarray]:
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

    def _get_efficiency(self,
                        primary_temperature: Union[float, np.ndarray],
                        secondary_temperature: Union[float, np.ndarray] = None,
                        power: Union[float, np.ndarray] = None, **kwargs) -> np.ndarray:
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
            _secondary_temperature = self._get_default_secondary_temperature(primary_temperature, power,
                                                                             **kwargs)
        _secondary_temperature = self._secondary_to_average(_secondary_temperature)

        # Ensure a minimum temperature lift
        primary_temperature = np.maximum(primary_temperature, _secondary_temperature + self._min_lift)

        # Make sure the temperatures are within the working range of the heat pump
        primary_temperature = self._fit_within_range(primary_temperature)

        # Calculate Carnot efficiency
        eer_carnot = _eer_carnot(_secondary_temperature, primary_temperature)

        return eer_carnot * self.model(primary_temperature - _secondary_temperature)

    def _get_max_power(self,
                       primary_temperature: Union[float, np.ndarray],
                       secondary_temperature: Union[float, np.ndarray] = None, **kwargs) -> np.ndarray:
        """
        This function returns the maximum available power for a certain primary and secondary temperature,
        using Delaunay-based linear interpolation over the raw (evaporator, condenser) scatter, with
        nearest-neighbor fallback outside the convex hull (no extrapolation).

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
            np.asarray(primary_temperature, dtype=float),
            np.asarray(secondary_temperature, dtype=float)
        )
        scalar_input = primary_arr.ndim == 0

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

    def get_EER(self,
                primary_temperature: Union[float, np.ndarray],
                secondary_temperature: Union[float, np.ndarray] = None,
                power: Union[float, np.ndarray] = None, **kwargs) -> np.ndarray:
        """
        This function calculates the EER using the quadratic model and the Carnot efficiency.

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

    def get_SEER(self, power: np.ndarray, primary_temperature: np.ndarray,
                 secondary_temperature: np.ndarray = None, **kwargs) -> float:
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
                secondary_temperature is None or len(secondary_temperature) == len(power)):
            raise ValueError('The hourly arrays should have equal length!')

        eer_array = self.get_EER(primary_temperature, secondary_temperature, power)

        # SCOP = sum(Q)/sum(W)
        w_array = np.array(power) / eer_array

        return np.sum(power) / np.sum(w_array)

    def convert_to_cop_non_modulating(self, default_condenser_temperature: Union[float, np.ndarray] = 12,
                                      delta_t_secondary: float = 0.):
        """
        This function converts the current class to its equivalent COP class.
        During heating, the evaporator is connected to the borefield (primary side) and hence its temperatures are
        average temperatures, whereas the condenser is connected to the building (secondary side).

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
            delta_t_secondary=delta_t_secondary
        )
        return cop

    def convert_to_regular_EER(self, min_evaporator_temperature: float, max_evaporator_temperature: float,
                               nb_of_elements: int = 10, **kwargs) -> EER:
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

        return EER(np.array(eff), np.array(data), True, True,
                   default_secondary_temperature=self._secondary_temp)

    def __export__(self):
        return {'type': 'Non-modulating EER'}
