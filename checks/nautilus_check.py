"""Cross-check of the notebook MA(50,200) SPY result in the NautilusTrader engine (no costs)."""
import pandas as pd
from nautilus_trader.backtest.engine import BacktestEngine,BacktestEngineConfig
from nautilus_trader.config import StrategyConfig,LoggingConfig
from nautilus_trader.trading.strategy import Strategy
from nautilus_trader.model.identifiers import Venue
from nautilus_trader.model.enums import OmsType,AccountType,OrderSide
from nautilus_trader.model.objects import Money
from nautilus_trader.model.currencies import USD
from nautilus_trader.model.data import BarType
from nautilus_trader.persistence.wranglers import BarDataWrangler
from nautilus_trader.test_kit.providers import TestInstrumentProvider
class C(StrategyConfig,frozen=True): bar_type:BarType
class S(Strategy):
    def on_start(self): self.h=[]; self.i=self.cache.instrument(self.config.bar_type.instrument_id); self.subscribe_bars(self.config.bar_type)
    def on_bar(self,b):
        self.h.append(float(b.close))
        if len(self.h)<200: return
        f,s=sum(self.h[-50:])/50,sum(self.h[-200:])/200; flat=self.portfolio.is_flat(self.i.id)
        if f>s and flat:
            cash=float(self.portfolio.account(self.i.id.venue).balance_total(USD)); self.submit_order(self.order_factory.market(self.i.id,OrderSide.BUY,self.i.make_qty(int(cash*.995/float(b.close)))))
        elif f<=s and not flat: self.close_all_positions(self.i.id)
i=TestInstrumentProvider.equity('SPY','XNAS'); e=BacktestEngine(BacktestEngineConfig(logging=LoggingConfig(log_level='ERROR')))
v=Venue('XNAS'); e.add_venue(v,OmsType.NETTING,AccountType.CASH,[Money(1_000_000,USD)],base_currency=USD); e.add_instrument(i)
bt=BarType.from_str('SPY.XNAS-1-DAY-LAST-EXTERNAL'); d=pd.read_pickle('data/us.pkl').xs('SPY',axis=1,level=1).dropna(); d.columns=[c.lower() for c in d]; d=d[['open','high','low','close','volume']].astype(float).round(2)
o=d[['open','high','low','close']]; d['high'],d['low']=o.max(axis=1),o.min(axis=1); d.index=pd.DatetimeIndex(d.index).tz_localize('UTC')
e.add_data(BarDataWrangler(bt,i).process(d)); e.add_strategy(S(C(bar_type=bt))); e.run()
fin=float(e.portfolio.account(v).balance_total(USD)); c=d.close
u=sum(float(x.quantity)*float(c.iloc[-1]) for x in e.cache.positions_open())
p=(c.rolling(50).mean()>c.rolling(200).mean()).astype(float).shift(1).fillna(0)
print('Nautilus multiple',(fin+u)/1e6,'| pandas multiple',(1+p*c.pct_change()).prod(),'| positions',e.cache.positions_total_count(),'pandas entries',int((p.diff()==1).sum()))
