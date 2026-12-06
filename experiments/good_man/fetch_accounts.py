"""Download yearly company accounts (income, balance sheet, cash flow) and share-count history from Yahoo
for every S&P 500 member in the name-sound universe (Dec 2021 to Nov 2026).

Yahoo serves the last 4 fiscal years of income statements and 5 of balance sheets and cash flows, so the
earliest usable accounts are fiscal 2022 (published early 2023). Output (long format):
  data/accounts.csv  ticker, statement, field, fiscal_end, value
  data/shares.csv    ticker, date, shares
"""
import concurrent.futures as cf, os, sys, time, warnings
import pandas as pd, yfinance as yf

warnings.filterwarnings('ignore')
HERE = os.path.dirname(os.path.abspath(__file__))
UNIVERSE = os.path.join(HERE, '..', 'name_beauty', 'data', 'broad', 'universe.csv')
OUT = os.path.join(HERE, 'data')
KEEP = {
    'income': ['TotalRevenue', 'OperatingRevenue', 'GrossProfit', 'CostOfRevenue', 'OperatingIncome', 'EBIT',
               'PretaxIncome', 'NetIncome', 'NetIncomeCommonStockholders', 'ResearchAndDevelopment',
               'TaxProvision', 'InterestExpense'],
    'balance': ['TotalAssets', 'TotalDebt', 'CashAndCashEquivalents', 'CashCashEquivalentsAndShortTermInvestments',
                'StockholdersEquity', 'CommonStockEquity', 'OrdinarySharesNumber', 'ShareIssued',
                'CurrentAssets', 'CurrentLiabilities', 'TotalLiabilitiesNetMinorityInterest', 'NetDebt'],
    'cashflow': ['OperatingCashFlow', 'CapitalExpenditure', 'FreeCashFlow', 'RepurchaseOfCapitalStock',
                 'CashDividendsPaid', 'IssuanceOfCapitalStock'],
}


def one(tk):
    rows, shares, err = [], None, []
    t = yf.Ticker(tk)
    getters = {'income': t.get_income_stmt, 'balance': t.get_balance_sheet, 'cashflow': t.get_cash_flow}
    for st, get in getters.items():
        for attempt in range(3):
            try:
                df = get(freq='yearly', pretty=False)
                break
            except Exception as e:  # rate limit or transient
                df = None; time.sleep(3 * (attempt + 1)); last = e
        if df is None or df.empty:
            err.append(st); continue
        for f in KEEP[st]:
            if f in df.index:
                for col, v in df.loc[f].items():
                    if pd.notna(v):
                        rows.append((tk, st, f, pd.Timestamp(col).date().isoformat(), float(v)))
    for attempt in range(3):
        try:
            s = t.get_shares_full(start='2021-01-01')
            if s is not None and len(s):
                s = s[~s.index.duplicated(keep='last')]
                shares = [(tk, d.date().isoformat(), float(v)) for d, v in s.items()]
            break
        except Exception:
            time.sleep(3 * (attempt + 1))
    if not shares: err.append('shares')
    return tk, rows, shares or [], err


def main():
    tickers = sorted(pd.read_csv(UNIVERSE).price_ticker.dropna().unique())
    if len(sys.argv) > 1: tickers = tickers[:int(sys.argv[1])]
    acc, sh, missing = [], [], {}
    with cf.ThreadPoolExecutor(4) as ex:
        for i, (tk, rows, shares, err) in enumerate(ex.map(one, tickers), 1):
            acc += rows; sh += shares
            if err: missing[tk] = err
            if i % 50 == 0: print(f'{i}/{len(tickers)} done, {len(missing)} with gaps', flush=True)
    pd.DataFrame(acc, columns=['ticker', 'statement', 'field', 'fiscal_end', 'value']).to_csv(
        os.path.join(OUT, 'accounts.csv'), index=False)
    pd.DataFrame(sh, columns=['ticker', 'date', 'shares']).to_csv(os.path.join(OUT, 'shares.csv'), index=False)
    print('tickers', len(tickers), 'with gaps', len(missing))
    for tk, e in sorted(missing.items()): print('  gap', tk, e)


if __name__ == '__main__':
    main()
