import abc

import numpy as np

from ._LoadData import _LoadData
from abc import ABC
from typing import Tuple


class _HourlyData(_LoadData, ABC):
    def __init__(self):
        _LoadData.__init__(self)
        self._hourly = True

        # initiate variables
        self._hourly_heating_load: np.ndarray = np.zeros(8760)
        self._hourly_cooling_load: np.ndarray = np.zeros(8760)
        self.hourly_regeneration_load_simulation_period = 0

        # delete unnecessary variables
        del self._peak_injection
        del self._peak_extraction
        del self._baseload_injection
        del self._baseload_extraction

    @abc.abstractmethod
    def hourly_injection_load_simulation_period(self) -> np.ndarray:
        """
        This function returns the hourly injection load in kWh/h for the whole simulation period.

        Returns
        -------
        hourly injection : np.ndarray
            Hourly injection values [kWh/h] for the whole simulation period
        """

    @property
    def hourly_injection_load_simulation_period_with_regeneration(self) -> np.ndarray:
        """
        This function returns the hourly injection load in kWh/h for the whole simulation period including regeneration.

        Returns
        -------
        hourly injection : np.ndarray
            Hourly injection values [kWh/h] for the whole simulation period
        """
        regen = np.where(
            self.hourly_regeneration_load_simulation_period > 0, self.hourly_regeneration_load_simulation_period, 0
        )
        return self.hourly_injection_load_simulation_period + regen

    @abc.abstractmethod
    def hourly_extraction_load_simulation_period(self) -> np.ndarray:
        """
        This function returns the hourly extraction load in kWh/h for the whole simulation period.

        Returns
        -------
        hourly injection : np.ndarray
            Hourly extraction values [kWh/h] for the whole simulation period
        """

    @property
    def hourly_extraction_load_simulation_period_with_regeneration(self) -> np.ndarray:
        """
        This function returns the hourly extraction load in kWh/h for the whole simulation period including regeneration.

        Returns
        -------
        hourly injection : np.ndarray
            Hourly extraction values [kWh/h] for the whole simulation period
        """
        regen = np.where(
            self.hourly_regeneration_load_simulation_period < 0, self.hourly_regeneration_load_simulation_period, 0
        )
        return self.hourly_extraction_load_simulation_period - regen  # negative so it positive

    @property
    def hourly_injection_load(self) -> np.ndarray:
        """
        This function returns the hourly injection load in kWh/h.

        Returns
        -------
        hourly injection : np.ndarray
            Hourly injection values [kWh/h] for one year, so the length of the array is 8760
        """
        return np.mean(self.hourly_injection_load_simulation_period.reshape((self.simulation_period, 8760)), axis=0)

    @property
    def hourly_extraction_load(self) -> np.ndarray:
        """
        This function returns the hourly extraction load in kWh/h.

        Returns
        -------
        hourly extraction : np.ndarray
            Hourly extraction values [kWh/h] for one year, so the length of the array is 8760
        """
        return np.mean(self.hourly_extraction_load_simulation_period.reshape((self.simulation_period, 8760)), axis=0)

    @property
    def hourly_net_resulting_injection_power(self) -> np.ndarray:
        """
        This function calculates the net resulting hourly load in kW for the whole simulation period.
        A negative value means the borefield is extraction dominated.

        Returns
        -------
        resulting hourly load : np.ndarray
        """
        return (
            self.hourly_injection_load_simulation_period_with_regeneration
            - self.hourly_extraction_load_simulation_period_with_regeneration
        )

    @property
    def monthly_baseload_injection_simulation_period(self) -> np.ndarray:
        """
        This function returns the monthly injection baseload in kWh/month for the whole simulation period.

        Returns
        -------
        baseload injection : np.ndarray
            baseload injection for the whole simulation period
        """
        return self.resample_to_monthly(self.hourly_injection_load_simulation_period)[1]

    @property
    def monthly_baseload_extraction_simulation_period(self) -> np.ndarray:
        """
        This function returns the monthly extraction baseload in kWh/month for the whole simulation period.

        Returns
        -------
        baseload extraction : np.ndarray
            baseload extraction for the whole simulation period
        """
        return self.resample_to_monthly(self.hourly_extraction_load_simulation_period)[1]

    @property
    def monthly_peak_injection_simulation_period(self) -> np.ndarray:
        """
        This function returns the monthly injection peak in kW/month for the whole simulation period.

        Returns
        -------
        peak injection : np.ndarray
            peak injection for the whole simulation period
        """
        return self.resample_to_monthly(self.hourly_injection_load_simulation_period)[0]

    @property
    def monthly_peak_extraction_simulation_period(self) -> np.ndarray:
        """
        This function returns the monthly extraction peak in kW/month for the whole simulation period.

        Returns
        -------
        peak extraction : np.ndarray
            peak extraction for the whole simulation period
        """
        return self.resample_to_monthly(self.hourly_extraction_load_simulation_period)[0]

    @property
    def imbalance(self) -> float:
        """
        This function calculates the average yearly ground imbalance.
        A positive imbalance means that the field is injection dominated, i.e. it heats up every year.

        Returns
        -------
        imbalance : float
        """
        return (
            np.sum(
                self.hourly_injection_load_simulation_period_with_regeneration
                - self.hourly_extraction_load_simulation_period_with_regeneration
            )
            / self.simulation_period
        )

    @property
    def max_peak_injection(self) -> float:
        """
        This returns the max peak injection in kW.

        Returns
        -------
        max peak injection : float
        """
        return np.max(self.hourly_injection_load_simulation_period)

    @property
    def max_peak_extraction(self) -> float:
        """
        This returns the max peak extraction in kW.

        Returns
        -------
        max peak extraction : float
        """
        return np.max(self.hourly_extraction_load_simulation_period)

    def resample_to_monthly(self, hourly_load: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """
        This function resamples an hourly_load to monthly peaks (kW/month) and baseloads (kWh/month).

        Parameters
        ----------
        hourly_load : np.ndarray
            Hourly loads in kWh/h

        Returns
        -------
        peak loads [kW], monthly energy demand [kWh/month] : np.ndarray, np.ndarray
        """

        if self.all_months_equal and len(hourly_load) % 8760 == 0 and len(hourly_load) > 0:
            # all months have the same length, so a simple (and much faster) reshape
            # gives the same result as splitting the array per month
            data = np.reshape(hourly_load, (-1, _LoadData.AVG_UPM))
            return np.max(data, axis=1), np.sum(data, axis=1)

        data = np.array_split(hourly_load, np.cumsum(np.tile(self.UPM, int(len(hourly_load) / 8760)))[:-1])

        return np.array([np.max(i) for i in data]), np.array([np.sum(i) for i in data])

    @property
    def simulation_period(self) -> int:
        """
        This property returns the simulation period.

        Returns
        -------
        simulation period : int
        """
        return int(len(self.hourly_injection_load_simulation_period) / 8760)
