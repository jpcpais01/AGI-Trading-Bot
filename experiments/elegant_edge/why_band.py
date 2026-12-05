"""Why the crowd rule buys favourites at 80-99c, derived from the squeeze alone (no data, no fitting here).
If the true log-odds are the market's divided by beta, a favourite priced p wins with chance q = sigmoid(logit(p)/beta).
Bought at pe (p plus the half-spread the engine charges: 0.5c from 4c to 96c, 0.05c outside), its edge per $1 is
q/pe - 1 and its edge per unit of risk (the bet's own coin-flip noise) is (q - pe) / sqrt(q (1 - q)): the number that
decides how much a portfolio of such bets can grow (Kelly growth per bet is about half its square).
Usage: python -I why_band.py"""
import numpy as np

sig = lambda x: 1 / (1 + np.exp(-x))
logit = lambda p: np.log(p / (1 - p))

if __name__ == "__main__":
    for beta, src in ((0.815, "E3: Deadline markets, No bets, dev"), (0.88, "E5: every non-sports type, dev")):
        print(f"beta {beta} ({src})")
        print("  price  true chance  edge per $1  edge per unit of risk")
        for p in (0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90, 0.93, 0.95, 0.97, 0.98, 0.99, 0.995):
            q = sig(logit(p) / beta)
            pe = p + (0.005 if 0.04 <= p <= 0.96 else 0.0005)
            print(f"  {p*100:5.1f}c   {q*100:6.1f}%     {(q/pe-1)*100:+5.2f}c        {(q-pe)/np.sqrt(q*(1-q)):+.3f}")
