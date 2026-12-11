"""
This document contains all the information of the borehole class.
"""

import copy
import numbers

import pygfunction as gt
from scipy.interpolate import RegularGridInterpolator

from GHEtool.VariableClasses.BaseClass import BaseClass
from GHEtool.VariableClasses.FluidData import _FluidData, ConstantFluidData
from GHEtool.VariableClasses.FlowData import (
    _FlowData,
    VariableHourlyFlowRate,
    VariableHourlyMultiyearFlowRate,
    ConstantDeltaTFlowRate,
)
from GHEtool.VariableClasses.PipeData import _PipeData
from typing import Union

import numpy as np


class Borehole(BaseClass):
    """
    The borehole class contains all the functionalities related to the calculation of the equivalent
    borehole thermal resistance and contains a fluid and pipe class object.
    """

    __slots__ = '_fluid_data', '_pipe_data', '_Rb', 'use_constant_Rb', '_flow_data'

    def __init__(self, fluid_data: _FluidData = None, pipe_data: _PipeData = None, flow_data: _FlowData = None):
        """

        Parameters
        ----------
        fluid_data : FluidData
            Fluid data
        pipe_data : PipeData
            Pipe data
        flow_data : FlowData
            Flow rate data
        """
        self._Rb: float = 0.12
        self.use_constant_Rb: bool = True

        self._fluid_data = None
        self._pipe_data = None
        self._flow_data = None
        self.fluid_data = fluid_data
        self.pipe_data = pipe_data
        self.flow_data = flow_data

        if self.data_available:
            self.use_constant_Rb: bool = False

        self._stored_interp_data = {}
        self._y_val = None
        self._temperature_range = None
        self._use_stored_data = True
        self._nb_of_data_points = 50

        self._interp = None

    @property
    def Rb(self) -> float:
        """
        This returns the constant, equivalent borehole thermal resistance [mK/W].

        Returns
        -------
        Rb* : float
            Equivalent borehole thermal resistance [mK/W]
        """
        return self._Rb

    @Rb.setter
    def Rb(self, Rb: float) -> None:
        """
        This function sets the constant equivalent borehole thermal resistance [mK/W].
        Furthermore, it sets the use_constant_Rb to True.

        Parameters
        ----------
        Rb : float
            Equivalent borehole thermal resistance [mK/W]

        Returns
        -------
        None
        """
        self._Rb = Rb
        self.use_constant_Rb = True

    def Re(self, **kwargs) -> float:
        """
        Reynolds number.

        Returns
        -------
        float
            Reynolds number
        """
        return self.pipe_data.Re(self.fluid_data, self.flow_data, **kwargs)

    @property
    def data_available(self) -> bool:
        """
        Checks if all the data is available for the Rb calculation.

        Returns
        -------
        bool
            True if all the data is available
        """
        if self._flow_data is None or self._fluid_data is None or self._pipe_data is None:
            return False
        if self.fluid_data.check_values() and self.pipe_data.check_values() and self._flow_data.check_values():
            return True
        return False  # pragma: no cover

    @property
    def fluid_data(self) -> _FluidData:
        """
        This function returns the fluid data object.

        Returns
        -------
        FluidData
        """
        return self._fluid_data

    @fluid_data.setter
    def fluid_data(self, fluid_data: _FluidData) -> None:
        """
        This function sets the fluid data.
        Furthermore, it sets the use_constant_Rb to False (if the pipe data is available) so the next time the Rb*
        is calculated dynamically. If this is not wanted, set the use_constant_Rb attribute back to True.

        Parameters
        ----------
        fluid_data : FluidData
            Fluid data

        Returns
        -------
        None
        """
        self._fluid_data = fluid_data
        self._interp = None
        if isinstance(self._pipe_data, _PipeData):
            self.pipe_data.R_f = 0
            self.pipe_data.R_p = 0
        if self.data_available:
            self.use_constant_Rb = False

    @fluid_data.deleter
    def fluid_data(self) -> None:
        """
        This function resets the fluid data object and sets the use_constant_Rb to True.

        Returns
        -------
        None
        """
        self._fluid_data = None
        self.use_constant_Rb = True

    @property
    def pipe_data(self) -> _PipeData:
        """
        This function returns the pipe data object.

        Returns
        -------
        PipeData
        """
        return self._pipe_data

    @pipe_data.setter
    def pipe_data(self, pipe_data: _PipeData) -> None:
        """
        This function sets the pipe data.
        Furthermore, it sets the use_constant_Rb to False (if the pipe data is available) so the next time the Rb*
        is calculated dynamically. If this is not wanted, set the use_constant_Rb attribute back to True.

        Parameters
        ----------
        pipe_data : PipeData
            Pipe data

        Returns
        -------
        None
        """
        self._pipe_data = pipe_data
        self._interp = None
        if isinstance(self._pipe_data, _PipeData):
            self.pipe_data.R_f = 0
            self.pipe_data.R_p = 0
        if self.data_available:
            self.use_constant_Rb = False

    @pipe_data.deleter
    def pipe_data(self) -> None:
        """
        This function resets the pipe data object and sets the use_constant_Rb to True.

        Returns
        -------
        None
        """
        self._pipe_data = None
        self.use_constant_Rb = True

    @property
    def flow_data(self) -> _FlowData:
        """
        This function returns the flow data object.

        Returns
        -------
        FlowData
        """
        return self._flow_data

    @flow_data.setter
    def flow_data(self, flow_data: _FlowData) -> None:
        """
        This function sets the flow rate data.
        Furthermore, it sets the use_constant_Rb to False (if the pipe data is available) so the next time the Rb*
        is calculated dynamically. If this is not wanted, set the use_constant_Rb attribute back to True.

        Parameters
        ----------
        flow_data : FlowData
            Flow data

        Returns
        -------
        None
        """
        self._flow_data = flow_data
        self._interp = None
        if isinstance(self._pipe_data, _PipeData):
            self.pipe_data.R_f = 0
            self.pipe_data.R_p = 0
        if self.data_available:
            self.use_constant_Rb = False

    @flow_data.deleter
    def flow_data(self) -> None:
        """
        This function resets the flow rate data object and sets the use_constant_Rb to True.

        Returns
        -------
        None
        """
        self._flow_data = None
        self.use_constant_Rb = True

    def calculate_Rb(
        self,
        H: float,
        D: float,
        r_b: float,
        k_s: Union[float, callable],
        depth: float = None,
        use_explicit_models: bool = False,
        **kwargs,
    ) -> float:
        """
        This function calculates the equivalent borehole thermal resistance.

        Parameters
        ----------
        H : float
            Borehole length [m]
        D : float
            Borehole burial depth [m]
        r_b : float
            Borehole radius [m]
        k_s : float or callable
            (Function to calculate the) ground thermal conductivity [mk/W]
        depth : float
            Borehole depth [m] (only needed if k_s is a function, not a number)
        use_explicit_models : bool
            True if the explicit multipole method should be used.

        Returns
        -------
        Rb : float
            Equivalent borehole thermal resistance

        Raises
        ------
        ValueError
            ValueError when the pipe and/or fluid data is not set correctly.
        """
        if depth is None:
            # assume all vertical boreholes
            depth = D + H

        # check if all data is available
        if not self.data_available:
            print("Please make sure you set al the pipe and fluid data.")
            raise ValueError

        # initiate temporary borefield
        borehole = gt.boreholes.Borehole(H, D, r_b, 0, 0)

        if self._interp is not None:
            try:
                mfr = self.flow_data.mfr_borehole(fluid_data=self.fluid_data, **kwargs)
                temp = self._interp(
                    np.column_stack(
                        [
                            kwargs.get('temperature')
                            if not isinstance(kwargs.get('temperature'), (float, int))
                            else np.full_like(mfr, kwargs.get('temperature'), dtype=np.float64),
                            mfr,
                        ]
                    )
                )
                return temp
            except:  # pragma: no cover
                pass

        if use_explicit_models:
            return np.nan_to_num(
                self.pipe_data.explicit_model_borehole_resistance(
                    self.fluid_data,
                    self.flow_data,
                    (k_s if isinstance(k_s, numbers.Real) else k_s(depth, D)),
                    borehole,
                    borehole_length=H,
                    **kwargs,
                )
            )

        if isinstance(
            self.flow_data, (VariableHourlyFlowRate, VariableHourlyMultiyearFlowRate, ConstantDeltaTFlowRate)
        ):
            raise ValueError('You can only use explicit models when working with an constant flow rate.')

        def calculate(**kwargs):
            self.pipe_data.calculate_resistances(self.fluid_data, self.flow_data, borehole_length=H, **kwargs)

            # initiate pipe
            pipe = self.pipe_data.pipe_model(k_s if isinstance(k_s, numbers.Real) else k_s(depth, D), borehole)

            return pipe.effective_borehole_thermal_resistance(
                self.flow_data.mfr_borehole(fluid_data=self.fluid_data, **kwargs), self.fluid_data.cp(**kwargs)
            )

        if 'temperature' in kwargs:
            kwargs_new = copy.deepcopy(kwargs)
            if isinstance(kwargs_new['temperature'], numbers.Real):
                return calculate(**kwargs_new)
            elif isinstance(self.fluid_data, ConstantFluidData):
                kwargs_new['temperature'] = 0  # does not matter since constant
                return np.full(kwargs['temperature'].shape, calculate(**kwargs_new))

            else:
                # there are multiple values to be calculated
                # check if stored data is still accurate
                stored_interp_data = {
                    'D': D,
                    'H': H,
                    'r_b': r_b,
                    'k_s': k_s if isinstance(k_s, (float, int)) else k_s(depth, D),
                    'fluid': str(self.fluid_data),
                    'pipe': str(self.pipe_data),
                    'flow': str(self.flow_data),
                }
                if stored_interp_data != self._stored_interp_data or not self._use_stored_data:
                    self._temperature_range = np.concatenate(
                        (
                            np.linspace(
                                self.fluid_data.freezing_point, 30, kwargs.get('nb_of_points', self._nb_of_data_points)
                            ),
                            np.arange(35, 105, 5),
                        )
                    )

                    self._y_val = np.zeros(self._temperature_range.shape)

                    for idx, temperature in enumerate(self._temperature_range):
                        kwargs_new['temperature'] = temperature
                        self._y_val[idx] = calculate(**kwargs_new)

                    self._stored_interp_data = {
                        'D': D,
                        'H': H,
                        'r_b': r_b,
                        'k_s': k_s if isinstance(k_s, (float, int)) else k_s(depth, D),
                        'fluid': str(self.fluid_data),
                        'pipe': str(self.pipe_data),
                        'flow': str(self.flow_data),
                    }

                # interpolate
                return np.interp(kwargs['temperature'], self._temperature_range, self._y_val)

        return calculate(**kwargs)

    def get_Rb(
        self, H: float, D: float, r_b: float, k_s: Union[callable, float], depth: float = None, **kwargs
    ) -> float:
        """
        This function returns the equivalent borehole thermal resistance.
        If use_constant_Rb is True, self._Rb is returned, otherwise the resistance is calculated.

        Parameters
        ----------
        H : float
            Borehole length [m]
        D : float
            Borehole burial depth [m]
        r_b : float
            Borehole radius [m]
        k_s : float or callable
            (Function to calculate) ground thermal conductivity in function of the borehole depth [mk/W]
        depth : float
            Borehole depth [m] (only needed if k_s is a function, not a number)

        Returns
        -------
        Rb* : float
            Equivalent borehole thermal resistance [mK/W]
        """
        if depth is None:
            # assume all vertical boreholes
            depth = D + H

        if self.use_constant_Rb:
            return self.Rb

        return self.calculate_Rb(H, D, r_b, k_s if isinstance(k_s, (int, float)) else k_s(depth, D), **kwargs)

    def _calculate_borefield_inlet_outlet_temperature(
        self,
        power: Union[float, np.ndarray],
        temperature: Union[float, np.ndarray],
        borehole_wall: Union[float, np.ndarray] = None,
        nb_of_boreholes: int = 0,
        **kwargs,
    ) -> tuple:
        """
        This function calculates the inlet and outlet temperature of the borefield given the power and the average
        fluid temperature.

        Parameters
        ----------
        power : float, np.ndarray
            Power for which the inlet and outlet temperatures are calculated (negative means extraction) [kW]
        temperature : float, np.ndarray
            Temperature for which the inlet and outlet temperatures are calculated [°C]
        borehole_wall : float, np.ndarray
            Temperature of the borehole wall as a limitation on the outlet temperature [°C]
        nb_of_boreholes : int
            Number of boreholes

        Returns
        -------
        tuple
            Borefield inlet temperature [°C] (float, np.ndarray), Borefield outlet temperature [°C] (float, np.ndarray)

        Raises
        ------
        TypeError
            Raises TypeError when a constant borehole thermal resistance is used.
        """
        if self.use_constant_Rb:
            raise TypeError(
                "The inlet and outlet temperatures cannot be calculated when a constant effective borehole"
                "thermal resistance is used."
            )

        delta_temp = power / (
            self.fluid_data.cp(temperature=temperature)
            / 1000
            * self.flow_data.mfr_borefield(
                fluid_data=self.fluid_data,
                temperature=temperature,
                nb_of_boreholes=nb_of_boreholes,
                power=power,
                **kwargs,
            )
        )

        delta_temp = np.nan_to_num(
            delta_temp,
        )

        # limit delta temp to max 2x difference between fluid and borehole wall
        if borehole_wall is not None:
            diff = temperature - borehole_wall  # negative is extraction
            max_delta = 2 * diff
            delta_temp = np.where(delta_temp > 0, np.minimum(max_delta, delta_temp), np.maximum(max_delta, delta_temp))

        # power < 0 when in extraction
        return temperature + delta_temp / 2, temperature - delta_temp / 2

    def set_interpolator(
        self,
        H: float,
        D: float,
        r_b: float,
        k_s: float,
        depth: float,
        nb_of_boreholes: int,
        mfr_range=(0.01, 5),
        n_mfr=500,
    ):
        """
        Precompute Rb on a (temperature x flow_rate) grid and return a fast interpolator.

        Parameters
        ----------
        mfr_range : tuple
            (min, max) flow rate per borehole in kg/s. Should comfortably span the
            actual range produced by borefield.flow_data.mfr_borefield(...) / n_boreholes,
            including the clamped minimum flow rate.

        Returns
        -------
        interp : RegularGridInterpolator
            Call as interp(np.column_stack([temp_query, mfr_query])).
        temp_grid, mfr_grid : np.ndarray
            The 1D axes used to build the grid (for bounds-checking / diagnostics).
        """
        from GHEtool import TemperatureDependentFluidData

        if isinstance(self._fluid_data, TemperatureDependentFluidData):
            temp_grid = self._fluid_data._spacing
        else:
            temp_grid = np.array([0])

        mfr_grid = np.linspace(*mfr_range, n_mfr)

        # Cartesian grid; 'ij' indexing keeps reshape consistent with (temperature, mfr) order.
        T_mesh, MFR_mesh = np.meshgrid(temp_grid, mfr_grid, indexing='ij')
        T_flat = T_mesh.ravel()
        MFR_flat = MFR_mesh.ravel()

        Rb_flat = self.get_Rb(
            H,
            D,
            r_b,
            k_s,
            depth,
            use_explicit_models=True,
            nb_of_boreholes=nb_of_boreholes,
            temperature=T_flat,
            mfr_borehole=MFR_flat,
        )

        Rb_grid = np.asarray(Rb_flat).reshape(len(temp_grid), n_mfr)

        interp = RegularGridInterpolator(
            (temp_grid, mfr_grid),
            Rb_grid,
            method='linear',  # 'cubic'/'quintic' available if you want smoother Rb
            bounds_error=False,  # extrapolate rather than raise outside the grid...
            fill_value=None,  # ...set to np.nan instead if you'd rather be warned
        )
        self._interp = interp
        return interp

    def remove_interp(self):
        self._interp = None

    def __eq__(self, other):
        if not isinstance(other, Borehole):
            return False
        for i in self.__slots__:
            if getattr(self, i) != getattr(other, i):
                return False
        return True

    def __export__(self):
        if self.use_constant_Rb:
            return {'Rb': self.Rb}
        return {
            'fluid': self.fluid_data.__export__(),
            'pipe': self.pipe_data.__export__(),
            'flow': self.flow_data.__export__(),
        }
