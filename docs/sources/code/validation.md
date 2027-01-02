# Validation

GHEtool is validated in a couple of ways. The goal is to increase the number of validation documents in the future.

First of all, it is internally checked for coherence, meaning that different methodology give (more or less) the same
result.
Examples of this can be found in the validation files below.

```{toctree}
:maxdepth: 1

Validation/sizing_method_comparison.rst
Validation/sizing_method_comparison_L2_L3_L4.rst
Validation/speed_comparison.rst
```

Peere et al. (2021) validates the hybrid sizing method of GHEtool. The validation code can be found below.

```{toctree}
:maxdepth: 1

Validation/cases.rst
```

The equivalent borehole thermal resistance is validated with the commercial software of Earth Energy Designer (EED) and
can be found here.

```{toctree}
:maxdepth: 1

Validation/validation_effective_borehole_thermal_resistance.rst
```

The deep sizing methodology, using a 1/depth assumption for the convergence of the borefield sizing when there is a
temperature gradient can be found here.

```{toctree}
:maxdepth: 1

Validation/deep_sizing.rst
```

The methodologies used in GHEtool have been validated against 14 other sizing methods (based on the work of Ahmadfard
and Bernier (2019)), including the classic ASHRAE sizing equation and commercial tools such as EED, GLHEpro, and DTS.
The results and their interpretations from this comparison across four different cases can be found here.

```{toctree}
:maxdepth: 1

Validation/inter_sizing_tool_comparison.rst
```

The validation of the artificial neural network, used in GHEtool, can be found here.

```{toctree}
:maxdepth: 1

Validation/artificial_neural_network.rst
```

The validation for the enhanced and faster sizing method, can be found here.

```{toctree}
:maxdepth: 1

Validation/enhanced_sizing_method.rst
```

The validation for the explicit models for the borehole thermal resistance calculation, can be found here.

```{toctree}
:maxdepth: 1

Validation/explicit_models.rst
```

The validation of the groundwater flow (moving finite line source) with analytical solutions and MODFLOW 6, can be found
here.

```{toctree}
:maxdepth: 1

Validation/groundwater_flow.rst
```