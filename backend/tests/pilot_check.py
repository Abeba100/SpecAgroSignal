import os,tempfile
from pathlib import Path
from datetime import datetime,timedelta
from sqlalchemy import select
from fastapi.testclient import TestClient
with tempfile.TemporaryDirectory() as tmp:
 os.environ['DEFAULT_ADMIN_PASSWORD']='fixture-pilot-only-password'
 os.environ['DATABASE_URL']='sqlite:///'+str(Path(tmp)/'pilot.db');os.environ['PILOT_MODE']='true'
 from app.database import Base,engine,SessionLocal
 from app.main import app,refresh_device_statuses
 from app.models import Farm,TelemetryReading
 from app.pilot import seed_pilot
 Base.metadata.create_all(engine)
 with SessionLocal() as db:
  seed_pilot(db);seed_pilot(db);assert len(db.scalars(select(Farm)).all())==1
 c=TestClient(app)
 r=c.post('/api/v1/auth/login',json={'email':'owner@specagro.local','password':os.environ['DEFAULT_ADMIN_PASSWORD']});assert r.status_code==200,r.text
 h={'Authorization':'Bearer '+r.json()['access_token']}
 def dashboard():
  r=c.get('/api/v1/dashboard',headers=h);assert r.status_code==200,r.text
  return r.json()
 def send(code,v,device='Training DHT11'):
  return c.post('/api/v1/telemetry',headers={'X-Telemetry-Key':'local-telemetry-key'},json={'code':code,'value':v,'device_name':device})
 d=dashboard();assert all(m['value']=='—' for m in d['metrics']);assert d['trend']==[] and d['events']==[] and len(d['zones'])==1
 assert c.get('/api/v1/zones/1',headers=h).json()['history']=={'temp':[],'humidity':[],'co2':[]}
 assert send('temp',22,'simulator').status_code==422
 assert send('unsupported_gas',5).status_code==422
 assert send('temp',22).status_code==200
 assert send('humidity',60).status_code==200
 d=dashboard();assert {m['id']:m['value'] for m in d['metrics']}=={'temp':'22','humidity':'60','co2':'—'}
 assert d['zones'][0]['air']=='Нет данных' and d['devices'][0]['signal'] is None
 assert send('temp',30).status_code==200
 assert any(e['severity']=='warning' and 'Курятник' in e['title'] for e in dashboard()['events'])
 assert send('temp',22).status_code==200
 assert any('нормализована' in e['title'] for e in dashboard()['events'])
 with SessionLocal() as db:
  for r in db.scalars(select(TelemetryReading)).all():r.created_at=datetime.utcnow()-timedelta(seconds=120)
  db.commit();refresh_device_statuses(db,1)
 d=dashboard();assert all(m['value']=='—' for m in d['metrics']);assert d['devices'][0]['status']=='Офлайн';assert d['devices'][0]['temperature'] is None
 assert c.get('/api/v1/zones/1',headers=h).json()['history']['temp']
 assert send('temp',23).status_code==200
 assert any('связь восстановлена' in e['title'] for e in dashboard()['events'])
 assert c.get('/api/v1/dashboard').status_code==401
 print('PASS pilot: auth, empty values, ingestion, history, warning/recovery, offline/reconnect, rejection of unknown devices/metrics')
