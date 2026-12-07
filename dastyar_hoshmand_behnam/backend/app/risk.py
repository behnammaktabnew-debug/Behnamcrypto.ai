def calculate_risk(balance: float, risk_percent: float, entry: float, stop: float,
                   leverage: float = 1, direction: str = "long", fee_rate: float = 0.0005,
                   target: float | None = None):
    if min(balance, entry, stop) <= 0: raise ValueError("موجودی، ورود و حد ضرر باید مثبت باشند")
    if not 0 < risk_percent <= 5: raise ValueError("ریسک باید بین صفر و ۵ درصد باشد")
    if not 1 <= leverage <= 125: raise ValueError("اهرم باید بین ۱ تا ۱۲۵ باشد")
    if direction not in ("long", "short"): raise ValueError("جهت باید long یا short باشد")
    if (direction == "long" and stop >= entry) or (direction == "short" and stop <= entry): raise ValueError("حد ضرر در سمت نادرست ورود قرار دارد")
    if not 0 <= fee_rate <= .02: raise ValueError("کارمزد نامعتبر است")
    if target is not None and ((direction == "long" and target <= entry) or (direction == "short" and target >= entry)):
        raise ValueError("هدف باید در جهت معامله باشد")
    cash = balance*risk_percent/100; distance = abs(entry-stop); qty = cash/distance
    notional = qty*entry; fees_est = notional*fee_rate*2
    return {"risk_cash_before_fees": cash, "position_quantity": qty, "position_notional": notional,
            "estimated_initial_margin": notional/leverage, "stop_distance_pct": distance/entry*100,
            "estimated_round_trip_fees": fees_est, "risk_including_estimated_fees": cash+fees_est,
            "reward_to_risk": abs(target-entry)/distance if target is not None else None,
            "warning": "برآورد تقریبی؛ Funding، اسلیپیج، لیکوییدیشن و مشخصات قرارداد لحاظ نشده‌اند."}
