"""The covered tickers. Sector ETFs are what each stock is compared against."""
INDEX_ETFS = {"SPY": "S&P 500", "QQQ": "Nasdaq-100", "IWM": "Russell 2000"}
SECTOR_ETFS = {
    "XLK": "Technology", "XLC": "Communication Services", "XLY": "Consumer Discretionary",
    "XLP": "Consumer Staples", "XLF": "Financials", "XLV": "Health Care", "XLE": "Energy",
    "XLI": "Industrials", "XLU": "Utilities", "XLB": "Materials", "XLRE": "Real Estate",
}
STOCKS = {
    "AAPL": ("Apple", "XLK"), "MSFT": ("Microsoft", "XLK"), "NVDA": ("NVIDIA", "XLK"),
    "AMD": ("AMD", "XLK"), "INTC": ("Intel", "XLK"), "AVGO": ("Broadcom", "XLK"),
    "CRM": ("Salesforce", "XLK"), "ORCL": ("Oracle", "XLK"), "ADBE": ("Adobe", "XLK"),
    "CSCO": ("Cisco", "XLK"), "GOOGL": ("Alphabet", "XLC"), "META": ("Meta Platforms", "XLC"),
    "NFLX": ("Netflix", "XLC"), "DIS": ("Disney", "XLC"), "VZ": ("Verizon", "XLC"),
    "AMZN": ("Amazon", "XLY"), "TSLA": ("Tesla", "XLY"), "HD": ("Home Depot", "XLY"),
    "MCD": ("McDonald's", "XLY"), "NKE": ("Nike", "XLY"), "WMT": ("Walmart", "XLP"),
    "KO": ("Coca-Cola", "XLP"), "PG": ("Procter & Gamble", "XLP"), "JPM": ("JPMorgan Chase", "XLF"),
    "BAC": ("Bank of America", "XLF"), "GS": ("Goldman Sachs", "XLF"), "JNJ": ("Johnson & Johnson", "XLV"),
    "UNH": ("UnitedHealth", "XLV"), "PFE": ("Pfizer", "XLV"), "LLY": ("Eli Lilly", "XLV"),
    "XOM": ("Exxon Mobil", "XLE"), "CVX": ("Chevron", "XLE"), "BA": ("Boeing", "XLI"),
    "CAT": ("Caterpillar", "XLI"), "GE": ("GE Aerospace", "XLI"), "NEE": ("NextEra Energy", "XLU"),
}
OPTION_TICKERS = tuple(INDEX_ETFS)


def assets() -> list[dict]:
    rows = [dict(ticker=t, name=n, kind="index_etf", sector_etf=None) for t, n in INDEX_ETFS.items()]
    rows += [dict(ticker=t, name=n, kind="sector_etf", sector_etf=None) for t, n in SECTOR_ETFS.items()]
    return rows + [dict(ticker=t, name=n, kind="stock", sector_etf=s) for t, (n, s) in STOCKS.items()]


# SEC company numbers, newest first where a reorganisation created a new registrant.
CIKS = {
    "AAPL": [320193], "MSFT": [789019], "NVDA": [1045810], "AMD": [2488], "INTC": [50863],
    "AVGO": [1730168, 1649338, 1441634], "CRM": [1108524], "ORCL": [1341439], "ADBE": [796343],
    "CSCO": [858877], "GOOGL": [1652044, 1288776], "META": [1326801], "NFLX": [1065280],
    "DIS": [1744489, 1001039], "VZ": [732712], "AMZN": [1018724], "TSLA": [1318605], "HD": [354950],
    "MCD": [63908], "NKE": [320187], "WMT": [104169], "KO": [21344], "PG": [80424], "JPM": [19617],
    "BAC": [70858], "GS": [886982], "JNJ": [200406], "UNH": [731766], "PFE": [78003], "LLY": [59478],
    "XOM": [34088], "CVX": [93410], "BA": [12927], "CAT": [18230], "GE": [40545], "NEE": [753308],
}
