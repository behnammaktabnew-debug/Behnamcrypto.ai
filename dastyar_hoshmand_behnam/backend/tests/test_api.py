from fastapi.testclient import TestClient
from app.main import app
from app.risk import calculate_risk
from app.analysis import analyze
import pytest

client=TestClient(app)

def test_health_is_read_only():
    r=client.get('/health'); assert r.status_code==200
    assert r.json()['order_placement'] is False

def test_exchange_list():
    ids={x['id'] for x in client.get('/v1/exchanges').json()['items']}
    assert {'binance','bybit','okx','kucoin','lbank'} <= ids

def test_risk_position_size():
    r=calculate_risk(1000,2,100,98,10,'long',.0005,106)
    assert r['position_quantity']==10
    assert r['estimated_initial_margin']==100
    assert r['reward_to_risk']==3

def test_risk_rejects_wrong_stop():
    with pytest.raises(ValueError): calculate_risk(1000,2,100,101,direction='long')

def test_analysis_flat_rsi():
    rows=[[i*3600000,100,101,99,100,1000] for i in range(100)]
    out=analyze(rows,'binance','BTC/USDT','1h','spot')
    assert out['indicators']['rsi14']==50
    assert out['confluence']['is_win_probability'] is False
