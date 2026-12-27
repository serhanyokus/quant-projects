from freqtrade.strategy import IStrategy
import talib.abstract as ta
class MaCross(IStrategy):
    INTERFACE_VERSION=3; timeframe='1d'; can_short=False; minimal_roi={"0":100}; stoploss=-0.99; startup_candle_count=200
    def populate_indicators(self,df,m): df['f']=ta.SMA(df,50); df['s']=ta.SMA(df,200); return df
    def populate_entry_trend(self,df,m): df.loc[df.f>df.s,'enter_long']=1; return df
    def populate_exit_trend(self,df,m): df.loc[df.f<=df.s,'exit_long']=1; return df
