SPY, QQQ and IWM from 2016 to June 2020, with SPY option chains for January to April 2020.

- Prices and options: options-dataset-hist by Philipp D. Dubach, MIT licence, via github.com/anahatsingh-ui/options-dataset-hist
- Inflation and jobs figures: US Bureau of Labor Statistics, via FRED
- Statements: US Federal Reserve

Load it with `python -m quantverse load --sample`.

Two differences from a full install: the source has no dividend-adjusted IWM prices, so IWM uses plain closes, and
option contracts with no volume and under 500 open interest are left out to keep the file small.
