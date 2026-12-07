import base64
import hashlib
import hmac
import json
import os
import time
import unittest
import uuid
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from app.database import Base
from app.feeding import Mixer, Sample, Feeding, FeedingAlarm, ingest, evaluate, snapshot, DEFAULT_RECIPE

os.environ['DIGISTAR_DEMO_KEY'] = 'test-only-digistar-key-1234567890'


class FeedingTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine('sqlite:///:memory:')
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine, autoflush=False)
        self.mixer = Mixer(id='demo', device_id='demo', tenant_id=10, farm_id=20, name='Test', is_demo=True)
        self.db.add(self.mixer)
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def packet(self, **changes):
        payload = {'event_id':str(uuid.uuid4()),'boot_id':'boot1','sent_at':time.time(),'tenant_id':10,'farm_id':20,'device_id':'demo','kind':'telemetry','weight_kg':3000}
        payload.update(changes)
        encoded = base64.b64encode(json.dumps(payload).encode()).decode()
        return {'body':encoded,'signature':hmac.new(os.environ['DIGISTAR_DEMO_KEY'].encode(),encoded.encode(),hashlib.sha256).hexdigest()}

    def test_weight_duplicate_and_old_buffer(self):
        packet = self.packet()
        topic = 'specagro/digistar/v1/10/20/demo/telemetry'
        ingest(topic, packet, self.db)
        self.assertEqual(self.mixer.weight, 3000)
        self.assertTrue(ingest(topic, packet, self.db)['duplicate'])
        ingest(topic, self.packet(sent_at=time.time()-600, weight_kg=20), self.db)
        self.assertEqual(self.mixer.weight, 3000)
        self.assertEqual(len(self.db.scalars(select(Sample)).all()), 2)

    def test_tenant_and_signature_rejection(self):
        with self.assertRaises(ValueError):
            ingest('specagro/digistar/v1/999/20/demo/telemetry', self.packet(), self.db)
        with self.assertRaises(ValueError):
            ingest('specagro/digistar/v1/10/20/demo/telemetry', self.packet(tenant_id=999), self.db)
        packet = self.packet()
        packet['signature'] = '0'*64
        with self.assertRaises(ValueError):
            ingest('specagro/digistar/v1/10/20/demo/telemetry', packet, self.db)

    def test_nonfinite_rejected(self):
        with self.assertRaises(ValueError):
            ingest('specagro/digistar/v1/10/20/demo/telemetry', self.packet(weight_kg=float('nan')), self.db)

    def test_last_will_is_bound_to_boot(self):
        ingest('specagro/digistar/v1/10/20/demo/telemetry', self.packet(), self.db)
        ingest('specagro/digistar/v1/10/20/demo/status', self.packet(kind='status',online=False,will=True,boot_id='old-boot'), self.db)
        self.assertTrue(self.mixer.gateway_online)
        ingest('specagro/digistar/v1/10/20/demo/status', self.packet(kind='status',online=False,will=True), self.db)
        self.assertFalse(self.mixer.gateway_online)

    def test_watchdog_and_recovery(self):
        evaluate(self.db,self.mixer)
        self.db.commit()
        self.assertTrue(self.db.scalar(select(FeedingAlarm).where(FeedingAlarm.code=='gateway_offline')).active)
        ingest('specagro/digistar/v1/10/20/demo/telemetry',self.packet(weight_kg=9000),self.db)
        self.assertFalse(self.db.scalar(select(FeedingAlarm).where(FeedingAlarm.code=='gateway_offline')).active)
        self.assertTrue(self.db.scalar(select(FeedingAlarm).where(FeedingAlarm.code=='overload')).active)

    def test_demo_completion_history_and_alarms(self):
        recipe = json.loads(json.dumps(DEFAULT_RECIPE))
        for item in recipe['ingredients']: item['actual'] = item['plan'] * .9
        demo = {'session_id':str(uuid.uuid4()),'phase':'complete','recipe':recipe['name'],'ingredients':recipe['ingredients'],'groups':recipe['groups']}
        ingest('specagro/digistar/v1/10/20/demo/telemetry',self.packet(demo=demo,weight_kg=35),self.db)
        self.assertIsNotNone(self.db.get(Feeding,demo['session_id']).completed_at)
        codes = {row.code for row in self.db.scalars(select(FeedingAlarm).where(FeedingAlarm.active==True)).all()}
        self.assertIn('feeding_complete', codes)
        self.assertIn('underload', codes)

    def test_analytics_respects_selected_period(self):
        now = time.time()
        recipe = json.dumps(DEFAULT_RECIPE, ensure_ascii=False)
        self.db.add_all([
            Feeding(id='old', tenant_id=10, farm_id=20, equipment_id='demo', device_id='demo', started_at=now-172800, updated_at=now-172700, completed_at=now-172700, phase='complete', recipe=recipe),
            Feeding(id='today', tenant_id=10, farm_id=20, equipment_id='demo', device_id='demo', started_at=now-100, updated_at=now-20, completed_at=now-20, phase='complete', recipe=recipe),
        ])
        self.db.commit()
        result = snapshot(self.db, self.mixer, now-3600, now)
        self.assertEqual(result['analytics']['completed'], 1)
        self.assertEqual(result['analytics']['scope'], 'Выбранный период')


if __name__ == '__main__': unittest.main()
