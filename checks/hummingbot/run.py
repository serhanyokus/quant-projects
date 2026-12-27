import asyncio, logging, sys, json; from decimal import Decimal as D; import pandas as pd
logging.disable(logging.WARNING)
from hummingbot.connector.trading_rule import TradingRule
from hummingbot.data_feed.candles_feed.data_types import CandlesConfig
from hummingbot.strategy_v2.backtesting.backtesting_engine_base import BacktestingEngineBase
from pmm_ctl import PMMConfig
c=pd.read_csv('btc.csv')[['timestamp','open','high','low','close','volume']]
for k in ['quote_asset_volume','n_trades','taker_buy_base_volume','taker_buy_quote_volume']: c[k]=0.
c['timestamp']=c.timestamp.astype(float); c.index=c.timestamp.values
async def go(sp,fee,start,end):
    e=BacktestingEngineBase(); p=e.backtesting_data_provider; con='kucoin_perpetual'; pair='BTC-USDT'
    p.trading_rules[con]={pair:TradingRule(pair,min_order_size=D('0.00001'),min_price_increment=D('0.1'),min_base_amount_increment=D('0.00001'))}
    cc=CandlesConfig(connector=con,trading_pair=pair,interval='1m'); p.candles_feeds[p._generate_candle_feed_key(cc)]=c[(c.timestamp>=start)&(c.timestamp<=end)].copy()
    cfg=PMMConfig(id='x',connector_name=con,trading_pair=pair,total_amount_quote=D(10000),buy_spreads=str(sp),sell_spreads=str(sp),buy_amounts_pct='1',sell_amounts_pct='1',leverage=1,
        executor_refresh_time=300,cooldown_time=60,take_profit=D(str(sp)),stop_loss=D('0.01'),time_limit=2700)
    r=(await e.run_backtesting(cfg,start,end,'1m',trade_cost=fee))['results']
    return r
if __name__=='__main__':
    s,t=float(c.timestamp.iloc[0]),float(c.timestamp.iloc[-1])
    if len(sys.argv)>1: t=min(t,s+int(sys.argv[1])*86400)
    for fee in ([float(sys.argv[2])] if len(sys.argv)>2 else (0.0,0.0002,0.001)):
        for sp in (.001,.002,.004):
            r=asyncio.run(go(sp,fee,s,t)); print(json.dumps(dict(fee=fee,spread=sp,net=round(r['net_pnl_quote'],1),n=r['total_executors_with_position'],acc=round(r['accuracy'],3),dd=round(r['max_drawdown_pct'],4),vol=round(r['total_volume']),fees=round(r['total_fees_quote'],1),closes={str(k):int(v) for k,v in r['close_types'].items()})),flush=True)
