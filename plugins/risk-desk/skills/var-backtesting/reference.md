# Sources (checked 11 December 2026)

- BCBS (January 1996) "Supervisory framework for the use of backtesting in conjunction with the internal models approach to market risk capital requirements" (Table 2 zones and plus factors, causes of exceptions): https://www.bis.org/publications/199601-standards-supervisory-framework-use-backtesting-conjunction-internal-models-approach-market-risk-capital.pdf
- Basel Framework MAR32 (FRTB backtesting: 99% VaR bank-wide, desk thresholds 12 and 30, multipliers 1.50-2.00): https://www.bis.org/basel_framework/chapter/MAR/32.htm
- Basel Framework MAR99 (guidance, traffic-light table): https://www.bis.org/basel_framework/chapter/MAR/99.htm
- Kupiec, P. (1995) "Techniques for verifying the accuracy of risk measurement models", Journal of Derivatives 3(2):73-84.
- Christoffersen, P. (1998) "Evaluating interval forecasts", International Economic Review 39(4):841-862.
- Acerbi, C. & Szekely, B. (2014) "Backtesting expected shortfall", Risk, December 2014 (Z2 test, approximate thresholds): https://www.msci.com/documents/1296102/1636401/risk1214msci.pdf

The traffic-light zones in the tool are computed from the binomial
distribution with the BCBS 95% / 99.99% rule; for 250 days at 99% they
reproduce the BCBS table exactly (self-test).
