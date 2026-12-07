import pandas as pd

def ema_backtest(rows, fast_period=20, slow_period=50, initial_balance=1000.0, fee_rate=.0005, slippage_rate=.0002):
    if not 2 <= fast_period < slow_period <= 200: raise ValueError("دوره‌های EMA نامعتبرند")
    if len(rows) < slow_period+5: raise ValueError("تعداد کندل برای بک‌تست کافی نیست")
    if initial_balance <= 0 or not 0 <= fee_rate <= .02 or not 0 <= slippage_rate <= .02: raise ValueError("پارامترهای مالی نامعتبرند")
    df = pd.DataFrame(rows, columns=["time","open","high","low","close","volume"])
    f = df.close.ewm(span=fast_period, adjust=False).mean(); s = df.close.ewm(span=slow_period, adjust=False).mean()
    cross = ((f>s)&(f.shift()<=s.shift())) | ((f<s)&(f.shift()>=s.shift()))
    balance = initial_balance; pos = 0; entry = 0; entry_fee = 0; trades=[]; peak=balance; max_dd=0
    for i in range(1, len(df)-1):
        if not cross.iloc[i]: continue
        desired = 1 if f.iloc[i] > s.iloc[i] else -1
        price = float(df.open.iloc[i+1])
        if pos:
            exit_price = price*(1-slippage_rate if pos==1 else 1+slippage_rate)
            gross = pos*(exit_price/entry-1)*allocated
            exit_fee = allocated*(exit_price/entry)*fee_rate
            pnl = gross-entry_fee-exit_fee; balance += pnl
            trades.append({"side":"long" if pos==1 else "short","entry_price":entry,"exit_price":exit_price,"net_pnl":pnl})
            pos=0
        if desired != pos:
            pos=desired; entry=price*(1+slippage_rate if pos==1 else 1-slippage_rate)
            allocated=balance; entry_fee=allocated*fee_rate
        peak=max(peak,balance); max_dd=max(max_dd,(peak-balance)/peak*100 if peak else 0)
    if pos:
        price=float(df.close.iloc[-1])*(1-slippage_rate if pos==1 else 1+slippage_rate)
        pnl=pos*(price/entry-1)*allocated-entry_fee-allocated*(price/entry)*fee_rate
        balance+=pnl; trades.append({"side":"long" if pos==1 else "short","entry_price":entry,"exit_price":price,"net_pnl":pnl})
    wins=[t["net_pnl"] for t in trades if t["net_pnl"]>0]; losses=[t["net_pnl"] for t in trades if t["net_pnl"]<0]
    return {"strategy":"EMA crossover","execution":"next candle open","initial_balance":initial_balance,"final_balance":balance,
            "net_pnl":balance-initial_balance,"return_pct":(balance/initial_balance-1)*100,"trades_count":len(trades),
            "win_rate_pct":len(wins)/len(trades)*100 if trades else 0,"profit_factor":sum(wins)/abs(sum(losses)) if losses else None,
            "max_realized_drawdown_pct":max_dd,"trades":trades[-100:],
            "limitations":["مدل آموزشی با تخصیص ۱۰۰٪ موجودی و اهرم ۱ است.","Funding، لیکوییدیشن، نقدشوندگی و اثر بازار لحاظ نشده‌اند.","افت سرمایه درون معامله محاسبه نمی‌شود؛ نتیجه گذشته تضمین آینده نیست."]}
