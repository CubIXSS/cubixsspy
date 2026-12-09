# CubIXSSPy

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24987870.svg)](https://doi.org/10.5281/zenodo.24987870)
[![CI](https://github.com/CubIXSS/cubixsspy/actions/workflows/CI.yml/badge.svg)](https://github.com/CubIXSS/cubixsspy/actions/workflows/CI.yml)
[![codecov](https://codecov.io/gh/CubIXSS/cubixsspy/graph/badge.svg?token=Za0pTvatW3)](https://codecov.io/gh/CubIXSS/cubixsspy)

Data reduction pipeline for CubIXSS data.

The CubeSat Imaging X-Ray Solar Spectrometer (CubIXSS) is a NASA cubesat mission led by the Southwest Research Institute that will "measure the elemental composition of hot, multimillion-degree plasmas in the Sun’s corona – its outermost atmosphere."

CubIXSSPy processes and creates data for the two science instruments on CubIXSS: the Small Assembly for Solar Spectroscopy (SASS), and the Multi-Order X-ray Spectral Imager (MOXSI), using pointing data provided by the third instrument, the Solar Position Sensor (SPS).

## Metadata validation
This project has [solarnet_metadata](https://github.com/IHDE-Alliance/solarnet_metadata) as an optional dependency. This is primarily useful for the pipeline developers to verify that the output FITS files are following the SOLARNET metadata schema requirements. Instructions for the developers on how to use this tool are provided in the [SOLARNET Metadata documentation](https://solarnet-metadata.readthedocs.io/en/latest/user-guide/validation.html#using-the-validation-functions).
