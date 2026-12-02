"""BTC scalp race bot for make.fun btc-race-4h-20261202-1000.

Strategy, chosen from local simulation over three frozen 24-hour dev
windows (20261129, 20261201, 20261202):

CORE: capitulation dip. When the close is at least 75 bps below the
close five bars earlier, buy with all cash except a $115 reserve.
Exit when the close is at least 120 bps above the decision close.
No stop-loss and no trailing stop: both were tested locally and cut
the rebound this entry is buying. The core may re-enter on a later
capitulation after a take-profit exit.

CHURN: a fixed $105 slice exists only to clear the race guardrail of
at least 20 trades in four hours at the lowest measured cost. After
16 flat bars it re-buys when the 3-minute return is non-negative,
then exits at +40 bps, -5 bps, or after three bars. In local
simulation this produced 20-26 trades in every historical four-hour
block examined, at a mean cost of about $1.51 per block.

Official local grade on the 20261202 dev window: +$12.466235
net PnL, 137 trades, 1.0672504% maximum drawdown, reproduced byte
for byte. That is not a promise about the race window.

Deterministic, standard library only, no clock, network, files, or
randomness. Position buckets are tracked from reported fills.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

CORE_LOOKBACK = 5
CORE_DIP_BPS = -75
CORE_TAKE_PROFIT_BPS = 120
RESERVE = 115_000_000
MIN_BUY = 100_000_000

SLICE_SIZE = 105_000_000
SLICE_IDLE_BARS = 16
SLICE_TAKE_PROFIT_BPS = 40
SLICE_STOP_BPS = 5
SLICE_MAX_HOLD = 3

MAX_SLIPPAGE_BPS = 200

# Order handling: never send a second order of a kind that is still
# pending, and after a rejection wait this many bars before retrying
# the same kind. A sell can be rejected when its value slips under
# the $100 minimum notional; retrying it every bar only piles up
# rejected orders without changing the outcome, while a short
# cooldown still catches the price recovering above the minimum.
REJECT_COOLDOWN_BARS = 3


def _ret_bps(closes, back):
    if len(closes) <= back:
        return None
    then = closes[-1 - back]
    return (closes[-1] - then) * 10000 // then


class Bot:
    def __init__(self):
        self.closes = []
        self.core_qty = 0
        self.core_ref = 0
        self.slice_qty = 0
        self.slice_cost = 0
        self.slice_since = -10 ** 9
        self.slice_last_exit = -10 ** 9
        self.pending = {}
        self.retry_after = {}
        self.next_id = 1

    def _new_id(self):
        cid = "o%d" % self.next_id
        self.next_id += 1
        return cid

    def _apply_fills(self, batch, seq):
        for fill in batch.get("fills", []):
            cid = fill.get("client_id")
            if cid not in self.pending:
                continue
            kind = self.pending.pop(cid)
            if fill.get("status") != "filled":
                self.retry_after[kind] = seq + REJECT_COOLDOWN_BARS
                continue
            qty = int(fill["qty"])
            if kind == "buy_core":
                self.core_qty += qty
            elif kind == "sell_core":
                self.core_qty = 0
                self.core_ref = 0
            elif kind == "buy_slice":
                spend = int(fill["notional_quote_units"]) - int(fill["fee_quote_units"])
                self.slice_qty += qty
                self.slice_cost += spend
                self.slice_since = seq
            elif kind == "sell_slice":
                self.slice_qty = 0
                self.slice_cost = 0
                self.slice_last_exit = seq

    def _ready(self, kind, seq):
        """True when no order of this kind is pending or cooling down."""
        return (kind not in self.pending.values()
                and seq >= self.retry_after.get(kind, -10 ** 9))

    def _buy(self, orders, kind, notional):
        cid = self._new_id()
        self.pending[cid] = kind
        orders.append({
            "side": "buy",
            "client_id": cid,
            "symbol": SYMBOL,
            "notional_quote_units": notional,
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        })

    def _sell(self, orders, kind, qty):
        cid = self._new_id()
        self.pending[cid] = kind
        orders.append({
            "side": "sell",
            "client_id": cid,
            "symbol": SYMBOL,
            "qty": qty,
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        })

    def on_batch(self, state, batch):
        self._apply_fills(batch, state.seq)
        close = state.close(SYMBOL)
        if close is None:
            return []
        self.closes.append(close)
        seq = state.seq
        r3 = _ret_bps(self.closes, 3)
        r5 = _ret_bps(self.closes, CORE_LOOKBACK)
        orders = []

        core_bought = False
        if self.core_qty > 0:
            gain_bps = (close - self.core_ref) * 10000 // self.core_ref
            if gain_bps >= CORE_TAKE_PROFIT_BPS and self._ready("sell_core", seq):
                self._sell(orders, "sell_core", self.core_qty)
        elif r5 is not None and r5 <= CORE_DIP_BPS and self._ready("buy_core", seq):
            notional = state.cash - RESERVE
            if notional >= MIN_BUY:
                self.core_ref = close
                self._buy(orders, "buy_core", notional)
                core_bought = True

        if self.slice_qty > 0:
            cost_px = self.slice_cost * 10_000_000 // self.slice_qty
            gain_bps = (close - cost_px) * 10000 // cost_px
            if ((gain_bps >= SLICE_TAKE_PROFIT_BPS
                    or gain_bps <= -SLICE_STOP_BPS
                    or seq - self.slice_since >= SLICE_MAX_HOLD)
                    and self._ready("sell_slice", seq)):
                self._sell(orders, "sell_slice", self.slice_qty)
        elif (not core_bought
              and self._ready("buy_slice", seq)
              and state.cash >= SLICE_SIZE
              and r3 is not None and r3 >= 0
              and seq - self.slice_last_exit >= SLICE_IDLE_BARS):
            self._buy(orders, "buy_slice", SLICE_SIZE)

        return orders


BOT = Bot()


def on_batch(state, batch):
    return BOT.on_batch(state, batch)


makefun_bars.run(on_batch)
