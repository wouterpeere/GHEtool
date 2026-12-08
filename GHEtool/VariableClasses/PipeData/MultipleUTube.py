import math

import numpy as np
import pygfunction as gt
import matplotlib.pyplot as plt

from math import pi

from GHEtool.utils.calculate_friction_factor import *
from GHEtool.VariableClasses.PipeData._PipeData import _PipeData
from GHEtool.VariableClasses.FluidData import _FluidData
from GHEtool.VariableClasses.FlowData import _FlowData

_WATER = None  # cached water properties for groundwater-filled boreholes


class MultipleUTube(_PipeData):
    """
    Contains information regarding the Multiple U-Tube class.
    """

    __slots__ = _PipeData.__slots__ + ('r_in', 'r_out', 'D_s', 'number_of_pipes', 'pos', 'R_p', 'R_f')

    def __init__(
        self,
        k_g: float = None,
        r_in: float = None,
        r_out: float = None,
        k_p: float = None,
        D_s: float = None,
        number_of_pipes: int = 1,
        epsilon: float = 1e-6,
        config: str = 'diagonal',
        groundwater_filled: bool = False,
    ):
        """

        Parameters
        ----------
        k_g : float
            Grout thermal conductivity [W/(mK)]
        r_in : float
            Inner pipe radius [m]
        r_out : float
            Outer pipe radius [m]
        k_p : float
            Pipe thermal conductivity [W/(mK)]
        D_s : float
            Distance of the pipe until center [m]
        number_of_pipes : int
            Number of pipes [#] (single U-tube: 1, double U-tube:2)
        epsilon : float
            Pipe roughness [m]
        config : str
            Either 'diagonal' or 'adjacent'
        groundwater_filled : bool
            Filled with groundwater (overwrites the grout conductivity)
        """
        if config not in ('diagonal', 'adjacent'):
            raise ValueError('Invalid value for config. Only diagonal and adjacent is allowed.')
        super().__init__(k_g, k_p, epsilon, groundwater_filled)

        self.r_in = r_in  # inner pipe radius m
        self.r_out = r_out  # outer pipe radius m
        self.D_s = D_s  # distance of pipe until center m
        self.number_of_pipes = number_of_pipes  # number of pipes #
        self.config = config
        self.pos = []
        self.R_p = 0  # pipe thermal resistance mK/W
        self.R_f = 0  # film (i.e. fluid) thermal resistance mK/W

        if self.check_values():
            self.pos = self._axis_symmetrical_pipe  # position of the pipes
            # define for groundwater filled borehole
            self.area_outer = np.pi * self.r_out**2
            self.perimeter_outer = np.pi * self.r_out * 2

    @property
    def _axis_symmetrical_pipe(self) -> list:
        """
        This function gives back the coordinates of the pipes in an axis-symmetrical pipe.

        Returns
        -------
        Positions : list
            List of coordinates tuples of the pipes in the borehole
        """
        dt: float = pi / float(self.number_of_pipes)
        pos: list = [(0.0, 0.0)] * 2 * self.number_of_pipes
        if self.config == 'diagonal':
            for i in range(self.number_of_pipes):
                pos[i] = (self.D_s * np.cos(2.0 * i * dt + pi), self.D_s * np.sin(2.0 * i * dt + pi))
                pos[i + self.number_of_pipes] = (
                    self.D_s * np.cos(2.0 * i * dt + pi + dt),
                    self.D_s * np.sin(2.0 * i * dt + pi + dt),
                )
            return pos

        for i in range(self.number_of_pipes):
            pos[2 * i] = (self.D_s * np.cos(2.0 * i * dt + pi), self.D_s * np.sin(2.0 * i * dt + pi))
            pos[2 * i + 1] = (self.D_s * np.cos(2.0 * i * dt + pi + dt), self.D_s * np.sin(2.0 * i * dt + pi + dt))
        return pos

    def calculate_resistances(self, fluid_data: _FluidData, flow_rate_data: _FlowData, **kwargs) -> None:
        """
        This function calculates the conductive and convective resistances, which are constant.

        Parameters
        ----------
        fluid_data : FluidData
            Fluid data
        flow_rate_data : FlowData
            Flow rate data

        Returns
        -------
        None
        """
        # Pipe thermal resistance [m.K/W]
        self.R_p = gt.pipes.conduction_thermal_resistance_circular_pipe(self.r_in, self.r_out, self.k_p)

        # Film thermal resistance [m.K/W]
        self.R_f = self.calculate_convective_resistance(flow_rate_data, fluid_data, **kwargs)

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
        if self.groundwater_filled:
            raise ValueError(
                'You cannot use the pipe model when the borehole is filled with groundwater. '
                'Please use the explicit models (use_explicit_multipole=True).'
            )
        return gt.pipes.MultipleUTube(
            self.pos, self.r_in, self.r_out, borehole, k_s, self.k_g, self.R_p + self.R_f, self.number_of_pipes, J=2
        )

    def Re(self, fluid_data: _FluidData, flow_rate_data: _FlowData, **kwargs) -> float:
        """
        Reynolds number.

        Parameters
        ----------
        fluid_data: FluidData
            Fluid data
        flow_rate_data : FlowData
            Flow rate data

        Returns
        -------
        Reynolds number : float
        """
        u = (
            flow_rate_data.vfr_borehole(fluid_data=fluid_data, **kwargs)
            / self.number_of_pipes
            / (pi * self.r_in**2)
            / 1000
        )
        return fluid_data.rho(**kwargs) * u * self.r_in * 2 / fluid_data.mu(**kwargs)

    def pressure_drop(
        self,
        fluid_data: _FluidData,
        flow_rate_data: _FlowData,
        borehole_length: float,
        include_bend: bool = True,
        **kwargs,
    ) -> float:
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

        # Darcy fluid factor
        if kwargs.get('haaland', False):
            fd = friction_factor_Haaland(
                self.Re(fluid_data, flow_rate_data, **kwargs), self.r_in, self.epsilon, **kwargs
            )
        else:
            fd = friction_factor_darcy_weisbach(
                self.Re(fluid_data, flow_rate_data, **kwargs), self.r_in, self.epsilon, **kwargs
            )

        A = pi * self.r_in**2
        V = (flow_rate_data.vfr_borehole(fluid_data=fluid_data, **kwargs) / 1000) / A / self.number_of_pipes

        bend = 0
        if include_bend:
            # add 0.2 for the local losses
            # (source: https://www.engineeringtoolbox.com/minor-loss-coefficients-pipes-d_626.html)
            bend = 0.2
        return ((fd * (borehole_length * 2) / (2 * self.r_in) + bend) * fluid_data.rho(**kwargs) * V**2 / 2) / 1000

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

        # borehole
        borehole = gt.boreholes.Borehole(100, 1, r_b, 0, 0)
        if self.R_p == 0:
            self.R_p = 0.1
            self.R_f = 0.1
            pipe = self.pipe_model(2, borehole)
            self.R_p, self.R_f = 0, 0
        else:
            pipe = self.pipe_model(2, borehole)

        pipe.visualize_pipes()
        plt.show()

    def calculate_convective_resistance(self, flow_data: _FlowData, fluid_data: _FluidData, **kwargs):
        """
        This function calculates the convective resistance.
        For the laminar flow, a fixed Nusselt number of 3.66 is used, for the turbulent flow, the Gnielinski
        equation is used. Linear interpolation is used over the range 2300 < Re < 4000 for the evaluation of the Nusselt number,
        as proposed by Gnielinski (2013) [#Gnielinksi2013]_.

        Parameters
        ----------
        flow_data : _FlowData
            Flow data object
        fluid_data : _FluidData
            Fluid data object

        Returns
        -------
        float or np.ndarray
            Convective resistances

        References
        ----------
        .. [#Gnielinksi2013] Gnielinski, V. (2013). On heat transfer in tubes.
            International Journal of Heat and Mass Transfer, 63, 134–140.
            https://doi.org/10.1016/j.ijheatmasstransfer.2013.04.015
        """
        return calculate_convective_resistance(
            flow_data, fluid_data, r_in=self.r_in, nb_of_pipes=self.number_of_pipes, epsilon=self.epsilon, **kwargs
        )

    def calculate_conductive_resistance(self, **kwargs) -> float:
        """
        This function calculates the pipe thermal conductive resistance.

        Returns
        -------
        float
            Conductive resistance [mK/W]
        """
        return gt.pipes.conduction_thermal_resistance_circular_pipe(self.r_in, self.r_out, self.k_p)

    @staticmethod
    def _get_water():
        """
        Returns (and caches) the temperature dependent properties of water, used for groundwater-filled boreholes.
        """
        global _WATER
        if _WATER is None:
            from GHEtool import TemperatureDependentFluidData

            _WATER = TemperatureDependentFluidData('Water', 100)
        return _WATER

    def _groundwater_filled_resistances(self, R_p, h_po, h_bhw, r_b: float) -> tuple:
        """
        Thermal resistance network of a groundwater-filled borehole (Spitler et al., 2016, fig. 2, eq. 8 and 9),
        generalised to n U-tubes.

        Note: eq. 17 in Spitler et al. (2016) defines h_po with 4 pi r_po (i.e. both legs lumped), whereas eq. 4 and 9
        divide R_poc by 2 as if it were the resistance of one leg. The Nusselt numbers in Table 4 of the paper are only
        consistent with each other (and with the annulus shares reported in section 3.1) when the lumped resistance
        1/(4 pi r_po h_po) is counted once, i.e. with a per-leg resistance 1/(2 pi r_po h_po) in eq. 9.

        Parameters
        ----------
        R_p : float or np.ndarray
            Resistance of one leg: pipe conduction + internal convection [mK/W]
        h_po : float or np.ndarray
            Convective heat transfer coefficient at the outer pipe wall [W/(m²K)]
        h_bhw : float or np.ndarray
            Convective heat transfer coefficient at the borehole wall [W/(m²K)]
        r_b : float
            Borehole radius [m]

        Returns
        -------
        tuple
            Local borehole resistance R_b, internal resistance R_a, borehole wall convective resistance R_bhw [mK/W]
        """
        n_p = 2 * self.number_of_pipes  # number of legs
        # convective resistance at the outer wall of ONE leg (also valid for non-circular legs, e.g. MuoviEllipse)
        R_poc = 1 / (self.perimeter_outer * h_po)
        R_bhw = 1 / (2 * np.pi * r_b * h_bhw)
        # local borehole resistance (eq. 9) and resistance between the legs (eq. 8)
        R_b = R_bhw + (R_p + R_poc) / n_p
        R12 = 2 * (R_p + R_poc)
        # internal resistance; factor 4 instead of 2 since R_b is used instead of R_1b
        R_a = 4 * R_b * R12 / (4 * R_b + R12)
        return R_b, R_a, R_bhw

    def explicit_model_borehole_resistance(
        self,
        fluid_data: _FluidData,
        flow_rate_data: _FlowData,
        k_s: float,
        borehole: gt.boreholes.Borehole,
        order: int = 1,
        R_p: float = None,
        **kwargs,
    ) -> float:
        """
        This function calculates the conductive and convective resistances, which are constant.
        For the single U case, the formulas from Claesson & Javed (2018) are taken [#CJ2018]_.
        For double U probes, this is based on Claesson & Javed (2019) [#CJ2019]_.

        When the borehole is filled with groundwater, the correlations by Spitler et al. (2016) [#S2016] and
        Todorov et al. (2021) [T2021]_ are used.

        Parameters
        ----------
        fluid_data : FluidData
            Fluid data
        flow_rate_data : FlowData
            Flow rate data
        k_s : float
            Ground thermal conductivity
        borehole : Borehole
            Borehole object
        order : int
            Order of the model. For the single U, a zeroth, first and second order explicit model is implemented,
            for the double U, only a zeroth and first order.
        R_p : float
            Pipe thermal resistance [mK/W], when this is not given, it is calculated explicitly.

        Returns
        -------
        float
            Effective borehole thermal resistance [mK/W]

        References
        ----------
        .. [#S2016] Spitler J., Javed S., Ramstad R. (2016). Natural convection in groundwater-filled boreholes and used as ground heat exchangers. Applied Energy, 164, 352-365.
        .. [#CJ2018] Claesson, J., & Javed, S. (2018). Explicit Multipole Formulas for Calculating Thermal Resistance of Single U-Tube Ground Heat Exchangers. Energies, 11(1), 214. https://doi.org/10.3390/en11010214
        .. [#CJ2019] Claesson, J., & Javed, S. (2019). Explicit multipole formulas and thermal network models for calculating thermal resistances of double U-pipe borehole heat exchangers. Science and Technology for the Built Environment, 25(8), 980–992. https://doi.org/10.1080/23744731.2019.1620565
        .. [#T2021] Todorov O., Alanne K., Virtanen M., Kosonen R. (2021). Different Approaches for Evaluation and Modeling of Effective Thermal Resistance of Groundwater-filled Boreholes. Energies, 14, 6908.

        """

        # Pipe resistance [m.K/W]
        if R_p is None:
            R_p_cond = self.calculate_conductive_resistance(**kwargs)
            R_p_conv = self.calculate_convective_resistance(flow_rate_data, fluid_data, **kwargs)

            R_p = R_p_cond + R_p_conv

        if self.groundwater_filled:
            if 'temperature_borehole_wall' not in kwargs:
                raise ValueError(
                    'You cannot simulate a groundwater-filled borehole without specifying the borehole wall temperature.'
                    'Please provide the "temperature_borehole_wall" parameter.'
                )
            if 'power' not in kwargs or 'nb_of_boreholes' not in kwargs or 'temperature' not in kwargs:
                raise ValueError(
                    'You cannot simulate a groundwater-filled borehole without specifying the "power", '
                    '"nb_of_boreholes" and "temperature" parameters.'
                )

            water = self._get_water()
            g = 9.81  # m/s²
            r_b = borehole.r_b
            # outer cross-section and outer perimeter of one leg (also valid for non-circular legs, e.g. MuoviEllipse)
            A_po = self.area_outer
            P_po = self.perimeter_outer
            # number of pipe legs in the annulus (N_p in Spitler et al. (2016), N_p = 2 for a single U-tube)
            n_p = 2 * self.number_of_pipes

            # hydraulic diameter of the water-filled annulus (Spitler et al., 2016, eq. 19)
            D_H = 4 * (np.pi * r_b**2 - n_p * A_po) / (2 * np.pi * r_b + n_p * P_po)  # m

            T_f = np.asarray(kwargs['temperature'], dtype=np.float64)
            T_bhw = np.asarray(kwargs['temperature_borehole_wall'], dtype=np.float64)

            # heat rejection rate per meter borehole (positive = injection into the ground)
            q = np.asarray(kwargs['power'], dtype=np.float64) * 1000 / borehole.H / kwargs['nb_of_boreholes']  # W/m
            # heat flux at the outer pipe walls (all legs) and at the borehole wall
            q_po = q / (n_p * P_po)  # W/m²
            q_bhw = q / (2 * np.pi * r_b)  # W/m²

            # temperature at the outer pipe wall (Spitler et al., 2016, eq. 13, generalised to n_p legs)
            # R_p is the resistance of one leg (conduction + internal convection)
            T_po = T_f - q * R_p / n_p

            def convection_coefficient(C: float, heat_flux, T_film, Ra_min: float):
                """Natural convection coefficient h = k Nu / D_H with Nu = C Ra*^0.25 (Spitler et al., 2016)."""
                beta = np.interp(T_film, water._spacing, water._thermal_expansion)  # 1/K
                k_w = water.k_f(temperature=T_film)
                Ra = np.abs(
                    g
                    * beta
                    * heat_flux
                    * D_H**4
                    / (k_w * water.nu(temperature=T_film) * water.alpha(temperature=T_film))
                )
                # clip at the lower validity limit of the correlation (eq. 27 and 28)
                Ra = np.maximum(Ra_min, Ra)
                return k_w * C * Ra**0.25 / D_H

            # thermal capacity rate per U-tube, used for the short-circuit correction
            if 'mfr_borehole' in kwargs:
                m_dot = kwargs['mfr_borehole']
            else:
                m_dot = flow_rate_data.mfr_borehole(**kwargs, fluid_data=fluid_data)
            r_v = borehole.H / (m_dot * fluid_data.cp(**kwargs) / self.number_of_pipes)

            # Annulus temperature (Spitler et al., 2016, eq. 16), needed for the film temperatures at which the water
            # properties are evaluated. Solving T_ann = T_bhw + q R_bhw(T_ann) self-consistently has up to three
            # solutions when the film temperature is close to the density maximum of water (4 °C), which leads to
            # jumps in Rb*. Therefore, one explicit step is used, with R_bhw evaluated at the borehole wall temperature.
            # This is continuous and within a few percent of the self-consistent solution outside that region.
            h_bhw_wall = convection_coefficient(0.20, q_bhw, T_bhw, 5.4e5)
            T_ann = T_bhw + q / (2 * np.pi * r_b * h_bhw_wall)

            # outer pipe wall: Nu_po = 0.30 Ra_po^0.25, 4.1E7 > Ra_po > 1.8E6 (eq. 27)
            h_po = convection_coefficient(0.30, q_po, (T_po + T_ann) / 2, 1.8e6)
            # borehole wall: Nu_BHW = 0.20 Ra_BHW^0.25, 2.9E7 > Ra_BHW > 5.4E5 (eq. 28)
            h_bhw = convection_coefficient(0.20, q_bhw, (T_bhw + T_ann) / 2, 5.4e5)
            R_b, R_a, R_bhw = self._groundwater_filled_resistances(R_p, h_po, h_bhw, r_b)

            # effective borehole resistance with uniform borehole wall temperature (eq. 6 and 7)
            n = r_v / (self.number_of_pipes * R_b * R_a) ** 0.5
            self._r_a = R_a
            self._r_b = R_b
            return R_b * n * np.cosh(n) / np.sinh(n)

        if self.number_of_pipes > 2:
            raise NotImplementedError('Explicit models are only implemented for the single and double probes.')

        sigma = (self.k_g - k_s) / (self.k_g + k_s)

        if self.number_of_pipes == 1:
            # use solution from (Claesson & Javed, 2018)
            # calculate zeroth order
            R_plus = R_p + 1 / (2 * np.pi * self.k_g) * (
                np.log(borehole.r_b**2 / (2 * self.r_out * self.D_s))
                + sigma * np.log(borehole.r_b**4 / (borehole.r_b**4 - self.D_s**4))
            )
            R_min = R_p + 1 / (2 * np.pi * self.k_g) * (
                np.log(2 * self.D_s / (self.r_out))
                + sigma * np.log((borehole.r_b**2 + self.D_s**2) / (borehole.r_b**2 - self.D_s**2))
            )
            if order == 0:
                # calculate internal resistance and local borehole resistance
                R_a = 2 * R_min
                R_b = R_plus / 2
            elif order == 1:
                beta = R_p * 2 * np.pi * self.k_g
                p0 = self.r_out / (2 * self.D_s)
                p1 = self.r_out * self.D_s / (borehole.r_b**2 - self.D_s**2)
                p2 = self.r_out * self.D_s / (borehole.r_b**2 + self.D_s**2)
                b1 = (1 - beta) / (1 + beta)

                B1_plus = (
                    1
                    / (2 * np.pi * self.k_g)
                    * (
                        (b1 * (-p0 + sigma * p1 - sigma * p2) ** 2)
                        / (1 + b1 * (p0**2 + sigma * (p1 * (p1 + 2 * p0) + p2 * (p2 - 2 * p0))))
                    )
                )
                B1_min = (
                    1
                    / (2 * np.pi * self.k_g)
                    * (
                        (b1 * (p0 + sigma * p1 + sigma * p2) ** 2)
                        / (1 + b1 * ((-1) * p0**2 + sigma * (p1 * (p1 + 2 * p0) + p2 * (p2 - 2 * p0) * (-1))))
                    )
                )

                # calculate internal resistance and local borehole resistance
                R_a = 2 * R_min - 2 * B1_min
                R_b = R_plus / 2 - B1_plus / 2
            elif order == 2:
                beta = R_p * 2 * np.pi * self.k_g
                p0 = self.r_out / (2 * self.D_s)
                p1 = self.r_out * self.D_s / (borehole.r_b**2 - self.D_s**2)
                p2 = self.r_out * self.D_s / (borehole.r_b**2 + self.D_s**2)
                b1 = (1 - beta) / (1 + beta)
                b2 = (1 - 2 * beta) / (1 + 2 * beta)

                A12_plus = -2 * p0**3 + 2 * sigma * (p1**2 * (p1 + 2 * p0) - p2**2 * (p2 - 2 * p0))
                A12_min = +2 * p0**3 + 2 * sigma * (p1**2 * (p1 + 2 * p0) - p2**2 * (p2 - 2 * p0) * (-1))
                A22_plus = 6 * p0**4 + 2 * sigma * (
                    p1**2 * (3 * p1**3 + 8 * p1 * p0 + 4 * p0**2) + p2**2 * (3 * p2**2 - 8 * p2 * p0 + 4 * p0**2)
                )
                A22_min = (-1) * 6 * p0**4 + 2 * sigma * (
                    p1**2 * (3 * p1**3 + 8 * p1 * p0 + 4 * p0**2) + p2**2 * (3 * p2**2 - 8 * p2 * p0 + 4 * p0**2) * (-1)
                )
                V1_plus = -p0 + sigma * p1 - sigma * p2
                V1_min = p0 + sigma * p1 + sigma * p2
                A11_plus = p0**2 + sigma * (p1 * (p1 + 2 * p0) + p2 * (p2 - 2 * p0))
                A11_min = -(p0**2) - sigma * (p1 * (p1 + 2 * p0) - p2 * (p2 - 2 * p0))
                V2_plus = p0**2 + sigma * p1**2 + sigma * p2**2
                V2_min = (-1) * p0**2 + sigma * p1**2 + sigma * p2**2 * (-1)

                B2_plus = (
                    1
                    / (2 * np.pi * self.k_g)
                    * (
                        (b1 * V1_plus**2) * (2 + b2 * A22_plus)
                        - 2 * b1 * b2 * V1_plus * V2_plus * A12_plus
                        + b2 * V2_plus**2 * (1 + b1 * A11_plus)
                    )
                    / ((1 + b1 * A11_plus) * (2 + b2 * A22_plus) - b1 * b2 * A12_plus**2)
                )

                B2_min = (
                    1
                    / (2 * np.pi * self.k_g)
                    * (
                        (b1 * V1_min**2) * (2 + b2 * A22_min)
                        - 2 * b1 * b2 * V1_min * V2_min * A12_min
                        + b2 * V2_min**2 * (1 + b1 * A11_min)
                    )
                    / ((1 + b1 * A11_min) * (2 + b2 * A22_min) - b1 * b2 * A12_min**2)
                )

                # calculate internal resistance and local borehole resistance
                R_a = 2 * R_min - 2 * B2_min
                R_b = R_plus / 2 - B2_plus / 2
            else:
                raise NotImplementedError(
                    'Explicit models are only implemented for single U probes are only implemented for orders 0 to 2.'
                )
        else:
            # use solution from (Claesson & Javed, 2019)
            R_plus = R_p / 2 + 1 / (4 * np.pi * self.k_g) * (
                np.log(borehole.r_b**4 / (4 * self.r_out * self.D_s**3))
                + sigma * np.log(borehole.r_b**8 / (borehole.r_b**8 - self.D_s**8))
            )

            if self.config == 'diagonal':
                # FOR DIAGONAL
                R_min = R_p + 1 / (2 * np.pi * self.k_g) * (
                    np.log(self.D_s / (self.r_out))
                    + sigma * np.log((borehole.r_b**4 + self.D_s**4) / (borehole.r_b**4 - self.D_s**4))
                )
            else:
                # FOR ADJACENT
                R_min = R_p + 1 / (2 * np.pi * self.k_g) * (
                    np.log(2 * self.D_s / (self.r_out))
                    + sigma * np.log((borehole.r_b**2 + self.D_s**2) / (borehole.r_b**2 - self.D_s**2))
                )

            if order == 0:
                # calculate internal resistance and local borehole resistance
                R_a = 2 * R_min
                R_b = R_plus / 2
            elif order == 1:
                beta = R_p * 2 * np.pi * self.k_g
                ppc = self.r_out**2 / (4 * self.D_s**2)
                pc = self.D_s**2 / ((borehole.r_b**8 - self.D_s**8) ** (1 / 4))
                pb = borehole.r_b**2 / ((borehole.r_b**8 - self.D_s**8) ** (1 / 4))
                b1 = (1 - beta) / (1 + beta)

                B1_plus = (
                    1
                    / (4 * np.pi * self.k_g)
                    * (b1 * ppc * (3 - 8 * sigma * pc**4) ** 2)
                    / (1 + b1 * ppc * (5 + 64 * sigma * pc**4 * pb**4))
                )

                if self.config == 'diagonal':
                    # FOR DIAGONAL
                    B1_min = (
                        1
                        / (2 * np.pi * self.k_g)
                        * (b1 * ppc * (1 + 8 * sigma * pc**2 * pb**2) ** 2)
                        / (1 - b1 * ppc * (3 - 32 * sigma * (pc**2 * pb**6 + pc**6 * pb**2)))
                    )
                else:
                    # FOR ADJACENT
                    # calculate internal resistance and local borehole resistance
                    M11 = 1 + 16 * b1 * sigma * ppc * (3 * pc**3 * pb**5 + pc**7 * pb)
                    M21 = b1 * ppc
                    M12 = -M21  # noqa: F841
                    V1 = 1 - 8 * sigma * pc**3 * pb
                    M22 = -1 - 16 * b1 * sigma * ppc * (pc * pb**7 + 3 * pc**5 * pb**3)
                    V2 = 3 + 8 * sigma * pc * pb**3
                    B1_min = (
                        -1
                        / (2 * pi * self.k_g)
                        * b1
                        * ppc
                        / 2
                        * (V2**2 * M11 - 2 * V1 * V2 * M21 - V1**2 * M22)
                        / (M11 * M22 + M21**2)
                    )

                R_a = 2 * R_min - 2 * B1_min  # See paper
                R_b = R_plus / 2 - B1_plus / 2
            else:
                raise NotImplementedError(
                    'Explicit models are only implemented for double U probes are only implemented for orders 0 an 1.'
                )
        if 'mfr_borehole' in kwargs:
            m_dot = kwargs['mfr_borehole']
        else:
            m_dot = flow_rate_data.mfr_borehole(**kwargs, fluid_data=fluid_data)
        r_v = borehole.H / (m_dot * fluid_data.cp(**kwargs) / self.number_of_pipes)
        n = r_v / (self.number_of_pipes * R_b * R_a) ** 0.5
        self._r_a = R_a
        self._r_b = R_b
        return R_b * n * np.cosh(n) / np.sinh(n)

    def __export__(self):
        return {
            'type': 'U',
            'nb_of_tubes': self.number_of_pipes,
            'thickness [mm]': (self.r_out * 1000 - self.r_in * 1000),
            'diameter [mm]': self.r_out * 2 * 1000,
            'spacing [mm]': math.sqrt(self.pos[0][0] ** 2 + self.pos[0][1] ** 2) * 1000,
            'k_g [W/(m·K)]': self.k_g,
            'k_p [W/(m·K)]': self.k_p,
            'epsilon [mm]': self.epsilon * 1000,
        }
