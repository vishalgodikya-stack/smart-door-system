"""Exercise the actual FastAPI routers without touching a Pi, Firebase or saved data.

Run from backend/ with python -m unittest -v test_door_flows.
"""
import os
import secrets
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, call, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import auth
import database
from database import AccessLog, Alert, AuthorizedPerson, Base, DoorState, User, get_db
from routers import alerts_router, persons_router

# Both controllers initialize GPIO at import. Keep the physical driver out of this suite.
with patch.dict(sys.modules, {"RPi": None, "RPi.GPIO": None}):
    import doorbell
    from routers import door_router


class DoorbellTests(unittest.TestCase):
    def test_button_drives_buzzer_even_when_photo_alert_is_on_cooldown(self):
        # LOW is a press. A second press at +14 s should buzz, but only
        # the first press and the one at +15 s should start alert workers.
        samples = [(100, 0), (101, 0), (102, 1), (114, 0), (114.5, 1),
                   (115, 0), (131, 0), (132, 1)]
        clock, workers, stop = Mock(), Mock(), Mock()
        stop.is_set.side_effect = [False] * len(samples) + [True]
        gpio = SimpleNamespace(HIGH=1, LOW=0, input=Mock(), output=Mock())
        readings = iter(samples)
        alerts = []

        def read_button(pin):
            now, level = next(readings)
            clock.time.return_value = now
            return level

        gpio.input.side_effect = read_button
        workers.Thread.return_value.start.side_effect = lambda: alerts.append(clock.time())
        with (
            patch.multiple(doorbell, GPIO_AVAILABLE=True, _stop_event=stop,
                           _last_alert_time=0, _was_pressed=False,
                           time=clock, threading=workers),
            patch.object(doorbell, "GPIO", gpio, create=True),
        ):
            doorbell._doorbell_loop()

        self.assertEqual(gpio.input.call_args_list, [call(doorbell.BUTTON_PIN)] * len(samples))
        self.assertEqual(gpio.output.call_args_list,
                         [call(doorbell.BUZZER_PIN, 1 - level) for _, level in samples])
        self.assertEqual(alerts, [100, 115])
        for worker in workers.Thread.call_args_list:
            self.assertIs(worker.kwargs["target"], doorbell._trigger_doorbell_alert)


class DoorFlowTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine(
            "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
        )
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)
        self.sessions = sessionmaker(bind=engine)

        def isolated_db():
            with self.sessions() as session:
                yield session

        # Mount only the tested routers. Skip production startup, seeding and sensor threads.
        api = FastAPI()
        api.include_router(door_router.router, prefix="/door")
        api.include_router(alerts_router.router, prefix="/alerts")
        api.include_router(persons_router.router, prefix="/persons")
        api.dependency_overrides[get_db] = isolated_db
        self.client = self.enterContext(TestClient(api))
        self.enterContext(patch.object(door_router, "SessionLocal", self.sessions))
        self.enterContext(patch.object(auth, "SECRET_KEY", secrets.token_hex(32)))
        self.camera_token = secrets.token_hex(32)
        self.enterContext(patch.dict(os.environ, {"BACKEND_TOKEN": self.camera_token}))
        self.broadcast = self.enterContext(
            patch.object(door_router.manager, "broadcast", new_callable=AsyncMock)
        )
        self.sleep = AsyncMock()
        # Replace the router's clock only. Starlette still runs its actual background task.
        self.enterContext(patch.object(door_router, "asyncio", SimpleNamespace(sleep=self.sleep)))
        self.gpio = SimpleNamespace(HIGH=1, LOW=0, output=Mock())
        self.timeline = Mock()
        self.timeline.attach_mock(self.gpio.output, "output")
        self.timeline.attach_mock(self.sleep, "sleep")
        self.enterContext(patch.dict(sys.modules, {
            "RPi": SimpleNamespace(GPIO=self.gpio), "RPi.GPIO": self.gpio
        }))
        self.enterContext(patch.object(door_router, "GPIO_AVAILABLE", True))
        self.enterContext(patch.object(door_router, "DOOR_PIN", 18, create=True))
        with self.sessions.begin() as db:
            db.add(DoorState(id=1, status="locked"))
            for uid, role in [(1, "admin"), (2, "member")]:
                db.add(User(id=uid, name=role, username=role, role=role,
                            password_hash="unused", is_logged_in=True))
        self.admin = self.headers(1, "admin")
        self.member = self.headers(2, "member")

    @staticmethod
    def headers(uid, role):
        return {"Authorization": f"Bearer {auth.create_access_token(uid, role)}"}

    def pending_alert(self):
        with self.sessions.begin() as db:
            alert = Alert(image_path="test.jpg", alert_type="doorbell", status="pending")
            db.add(alert)
            db.flush()
            return f"/alerts/{alert.id}"

    def check_relock(self, action):
        self.sleep.assert_awaited_once_with(7)
        self.assertEqual(self.timeline.mock_calls, [
            call.output(18, 1), call.sleep(7), call.output(18, 0),
        ])
        states = [event.args[1]["status"] for event in self.broadcast.await_args_list
                  if event.args[0] == "door_status"]
        self.assertEqual(states, ["unlocked", "locked"])
        with self.sessions() as db:
            self.assertEqual(db.get(DoorState, 1).status, "locked")
            self.assertEqual(db.query(AccessLog).one().action, action)

    def test_member_remote_unlock_and_timer(self):
        response = self.client.post("/door/unlock", headers=self.member)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["status"], "unlocked")
        self.check_relock("remote_unlock")

    def test_watchers_recognized_face_relocks(self):
        response = self.client.post(
            "/door/auto-unlock", json={"person_name": "Test Resident"},
            headers={"X-Backend-Token": self.camera_token},
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.check_relock("auto_opened")

    def test_camera_token_checked_when_configured(self):
        for token in ("", "invalid"):
            with self.subTest(token=token):
                response = self.client.post(
                    "/door/auto-unlock", json={"person_name": "Test Resident"},
                    headers={"X-Backend-Token": token},
                )
                self.assertEqual(response.status_code, 401)
        self.gpio.output.assert_not_called()
        self.sleep.assert_not_awaited()

    def test_approval_unlocks_once_and_records_member(self):
        path = self.pending_alert()
        approved = self.client.post(path + "/approve", headers=self.member)
        self.assertEqual(approved.status_code, 200, approved.text)
        self.assertEqual(self.client.post(path + "/approve", headers=self.admin).status_code, 400)
        result = self.client.get(path, headers=self.admin).json()
        self.assertEqual(result["status"], "approved")
        self.assertEqual(result["decided_by_name"], "member")
        self.check_relock("approved")

    def test_rejected_alert_cannot_be_approved_later(self):
        path = self.pending_alert()
        rejected = self.client.post(path + "/reject", headers=self.admin)
        self.assertEqual(rejected.status_code, 200, rejected.text)
        self.assertEqual(self.client.post(path + "/approve", headers=self.member).status_code, 400)
        self.gpio.output.assert_not_called()
        self.sleep.assert_not_awaited()
        with self.sessions() as db:
            self.assertEqual(db.query(Alert).one().status, "rejected")
            self.assertEqual(db.query(AccessLog).one().action, "rejected")
            self.assertEqual(db.get(DoorState, 1).status, "locked")

    def test_doorbell_without_camera_creates_pending_alert_with_placeholder(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, {
            "IMAGES_DIR": folder, "BASE_URL": "https://example.invalid",
        }))
        # Isolate the hard-coded RAM path without changing os.path for other modules.
        missing = SimpleNamespace(join=os.path.join, exists=lambda _: False)
        self.enterContext(patch.object(doorbell, "os", SimpleNamespace(
            path=missing, getenv=os.getenv, makedirs=os.makedirs,
        )))
        self.enterContext(patch.object(database, "SessionLocal", self.sessions))
        push = self.enterContext(patch.object(alerts_router, "send_push_notification",
                                             new_callable=AsyncMock))

        doorbell._trigger_doorbell_alert()

        with self.sessions() as db:
            alert = db.query(Alert).one()
            self.assertEqual((alert.alert_type, alert.status), ("doorbell", "pending"))
            with Image.open(alert.image_path) as photo:
                self.assertEqual((photo.format, photo.size), ("JPEG", (640, 480)))
                self.assertEqual(len(photo.getcolors()), 1)
            url = f"https://example.invalid/images/{Path(alert.image_path).name}"
            self.broadcast.assert_awaited_once()
            event, payload = self.broadcast.await_args.args
            self.assertEqual((event, payload["id"], payload["image_url"]),
                             ("new_alert", alert.id, url))
            push.assert_awaited_once()
            self.assertEqual(push.await_args.kwargs["data"]["alert_id"], str(alert.id))
            self.assertEqual(push.await_args.kwargs["image_url"], url)
        self.gpio.output.assert_not_called()

    def prepare_enrollment(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.frame = folder / "frame.jpg"
        self.active = folder / "active"
        self.reload = folder / "reload"
        self.enterContext(patch.multiple(
            persons_router,
            IMAGES_DIR=str(folder),
            KNOWN_FACES_DIR=str(folder / "known"),
            LATEST_FRAME_PATH=str(self.frame),
            ENROLL_FLAG_PATH=str(self.active),
            RELOAD_FLAG_PATH=str(self.reload),
        ))
        # Use a synthetic JPEG. The vision stubs pass through the two input sizes
        # so we can check the real crop coordinates without installing dlib.
        Image.new("RGB", (640, 480)).save(self.frame)
        self.faces = Mock()
        self.enterContext(patch.dict(sys.modules, {
            "face_recognition": self.faces,
            "numpy": SimpleNamespace(array=lambda image: image.size),
        }))

    def scan(self, step):
        response = self.client.post(
            "/persons/enroll/scan", headers=self.admin,
            json={"name": "Sample", "step": step},
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_only_admin_can_start_or_read_live_enrollment(self):
        self.prepare_enrollment()
        for method, endpoint in [("POST", "start"), ("GET", "frame"), ("POST", "stop")]:
            with self.subTest(endpoint=endpoint):
                response = self.client.request(
                    method, f"/persons/enroll/{endpoint}", headers=self.member
                )
                self.assertEqual(response.status_code, 403)
        denied = self.client.post("/persons/enroll/scan", headers=self.member,
                                  json={"name": "Sample", "step": "register"})
        self.assertEqual(denied.status_code, 403)
        self.faces.face_locations.assert_not_called()
        self.assertFalse(self.active.exists())
        self.assertEqual(self.client.post("/persons/enroll/start", headers=self.admin).status_code, 200)
        self.assertTrue(self.active.exists())
        live = self.client.get("/persons/enroll/frame", headers=self.admin)
        self.assertEqual(live.content, self.frame.read_bytes())
        self.assertIn("no-store", live.headers["cache-control"])
        self.assertEqual(self.client.post("/persons/enroll/stop", headers=self.admin).status_code, 200)
        self.assertFalse(self.active.exists())

    def test_enrollment_retries_unusable_frames_without_writing_a_person(self):
        self.prepare_enrollment()
        for boxes in [[], [(10, 30, 25, 5)], [(10, 90, 80, 10), (20, 180, 90, 110)]]:
            with self.subTest(boxes=boxes):
                self.faces.face_locations.return_value = boxes
                self.assertEqual(self.scan("register")["status"], "positioning")
        self.faces.face_encodings.assert_not_called()
        self.assertFalse(self.reload.exists())
        with self.sessions() as db:
            self.assertEqual(db.query(AuthorizedPerson).count(), 0)

    def test_enrollment_scales_the_box_and_registers_from_the_full_frame(self):
        self.prepare_enrollment()
        self.faces.face_locations.return_value = [(20, 110, 90, 30)]
        self.faces.face_encodings.return_value = [[0.25] * 128]
        self.assertEqual(self.scan("detect")["status"], "scanning")
        self.faces.face_encodings.assert_not_called()
        self.assertTrue(self.active.exists())

        result = self.scan("register")
        self.assertEqual(result["status"], "registered")
        self.assertEqual(self.faces.face_locations.call_args_list, [call((320, 240))] * 2)
        self.faces.face_encodings.assert_called_once_with((640, 480), [(40, 220, 180, 60)])
        self.assertFalse(self.active.exists())
        self.assertTrue(self.reload.exists())
        with self.sessions() as db:
            person = db.query(AuthorizedPerson).one()
            self.assertEqual(person.name, "Sample")
            self.assertTrue(person.face_encoding)
            self.assertEqual(Path(person.photo_path).read_bytes(), self.frame.read_bytes())


if __name__ == "__main__":
    unittest.main()
