import abc

import pygfunction as gt
import numpy as np

from abc import ABC
from GHEtool.VariableClasses.BaseClass import BaseClass
from GHEtool.VariableClasses.FluidData import _FluidData
from GHEtool.VariableClasses.FlowData import _FlowData


class _PipeData(BaseClass, ABC):
    """
    Contains information regarding the pipe data of the borefield.
    """

    __slots__ = 'k_g', 'k_p', 'epsilon'

    def __init__(self, k_g: float = None,
                 k_p: float = None,
                 epsilon: float = 1e-6,
                 groundwater_filled: bool = False,
                 cv_grout: float = 0.) -> None:
        """

        Parameters
        ----------
        k_g : float
            Grout thermal conductivity [W/mK]
        k_p : float
            Pipe thermal conductivity [W/mK]
        epsilon : float
            Pipe roughness [m]
        groundwater_filled : bool
            Filled with groundwater (overwrites the grout conductivity)
        cv_grout
            Volumetric heat capacity of the grout (required for the short-term effects) [J/(m³K)]
        """

        self.k_g = k_g  # grout thermal conductivity W/mK
        self.k_p = k_p  # pipe thermal conductivity W/mK
        self.epsilon = epsilon  # pipe roughness m
        self.groundwater_filled = groundwater_filled
        self._volume_in: float = 0
        self._volume_out: float = 0
        self._cp: float = cv_grout

    @abc.abstractmethod
    def calculate_resistances(self, fluid_data: _FluidData, flow_rate_data: _FlowData, borehole_length: float,
                              **kwargs) -> None:
        """
        This function calculates the conductive and convective resistances, which are constant.

        Parameters
        ----------
        fluid_data : FluidData
            Fluid data
        flow_rate_data : FlowData
            Flow rate data
        borehole_length : float
            Borehole length [m]

        Returns
        -------
        None
        """

    @abc.abstractmethod
    def pipe_model(self, k_s: float, borehole: gt.boreholes.Borehole) -> gt.pipes._BasePipe:
        """
        This function returns the BasePipe model.

        Parameters
        ----------
        k_s : float
            Ground thermal conductivity
        borehole : Borehole
            Borehole object

        Returns
        -------
        BasePipe
        """

    @abc.abstractmethod
    def Re(self, fluid_data: _FluidData, flow_rate_data: _FlowData, borehole_length: float, **kwargs) -> float:
        """
        Reynolds number.

        Parameters
        ----------
        fluid_data: FluidData
            Fluid data
        flow_rate_data : FlowData
            Flow rate data
        borehole_length : float
            Borehole length [m]

        Returns
        -------
        Reynolds number : float
        """

    @abc.abstractmethod
    def pressure_drop(self, fluid_data: _FluidData, flow_rate_data: _FlowData, borehole_length: float,
                      include_bend: bool = True, **kwargs) -> float:
        """
        Calculates the pressure drop across the entire borehole.
        It assumed that the U-tubes are all connected in parallel.

        Parameters
        ----------
        fluid_data: FluidData
            Fluid data
        flow_rate_data : FlowData
            Flow rate data
        borehole_length : float
            Borehole length [m]
        include_bend : bool
            True if the losses in the bend should be included

        Returns
        -------
        Pressure drop : float
            Pressure drop [kPa]
        """

    @abc.abstractmethod
    def draw_borehole_internal(self, r_b: float) -> None:
        """
        This function draws the internal structure of a borehole.
        This means, it draws the pipes inside the borehole.

        Parameters
        ----------
        r_b : float
            Borehole radius [m]

        Returns
        -------
        None
        """

    def _get_volume_in(self, depth=None):
        """
        This function calculates the volume of fluid in one meter of borehole.
        """
        return self._volume_in

    def _get_volume_out(self, depth=None):
        """
        This function calculates the volume of taken in by the pipes in one meter of borehole.
        """
        return self._volume_out

    def get_short_term_parameters(self, flow_data: _FlowData, fluid_data: _FluidData,
                                  k_s, borehole, **kwargs) -> dict:
        """
        This function returns the required parameters for the short-term effects.

        Parameters
        ----------
        flow_data : _FlowData
            Flow data
        fluid_data : _FluidData
            Fluid data
        k_s : float
            Ground thermal conductivity [W/(mK)]
        borehole : gt.boreholes.Borehole
            Pygfunction borehole object

        Returns
        -------
        dict
            With the R1, R2, C1 and C2 values used in the second order RC model.
        """

        R_p_cond = self.calculate_conductive_resistance(**kwargs)
        R_p_conv = self.calculate_convective_resistance(flow_data, fluid_data, **kwargs)

        R1 = (R_p_cond + R_p_conv) / self.number_of_pipes / 2
        R2 = self.explicit_model_borehole_resistance(fluid_data, flow_data, k_s, borehole, R_p=R_p_cond + R_p_conv,
                                                     **kwargs) - R1
        C1 = (fluid_data.cp(temperature=np.min(kwargs.get('temperature'))) *
              fluid_data.rho(temperature=np.min(kwargs.get('temperature'))) * self._get_volume_in())  # fluid
        C2 = self._cp * (borehole.r_b ** 2 * np.pi - self._get_volume_out())  # grout
        return {'R1': R1, 'R2': R2, 'C1': C1, 'C2': C2}

    def __eq__(self, other):
        if not isinstance(other, self.__class__):
            return False
        for i in self.__slots__:
            if getattr(self, i) != getattr(other, i):
                return False
        return True
