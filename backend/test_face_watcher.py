"""Offline unit tests for backend/face_recognition_module/face_watcher.py."""
import importlib.util
import os
import sys
import types
import unittest
from contextlib import ExitStack
from unittest.mock import MagicMock, patch


class FaceWatcherTests(unittest.TestCase):
    def _load_watcher(self):
        watcher_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "face_recognition_module",
            "face_watcher.py",
        )

        numpy_stub = types.ModuleType("numpy")
        numpy_stub.ndarray = type("_FakeNdarray", (), {})
        numpy_stub.argmin = lambda values: min(range(len(values)), key=values.__getitem__)

        picamera2_stub = types.ModuleType("picamera2")
        picamera2_stub.Picamera2 = MagicMock

        face_rec_stub = types.ModuleType("face_recognition")
        face_rec_stub.face_locations = MagicMock()
        face_rec_stub.face_encodings = MagicMock()
        face_rec_stub.compare_faces = MagicMock()
        face_rec_stub.face_distance = MagicMock()

        requests_stub = types.ModuleType("requests")
        requests_stub.post = MagicMock()

        pil_stub = types.ModuleType("PIL")
        pil_image_stub = types.ModuleType("PIL.Image")
        pil_image_stub.fromarray = MagicMock()
        pil_stub.Image = pil_image_stub

        stub_modules = {
            "numpy": numpy_stub,
            "picamera2": picamera2_stub,
            "face_recognition": face_rec_stub,
            "requests": requests_stub,
            "PIL": pil_stub,
            "PIL.Image": pil_image_stub,
        }

        env = {"API_URL": "http://test-backend", "BACKEND_TOKEN": "test-token"}
        with patch.dict(sys.modules, stub_modules), patch.dict(os.environ, env):
            os.environ.pop("FACE_RECOGNITION_TOLERANCE", None)
            spec = importlib.util.spec_from_file_location("face_watcher_under_test", watcher_path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module

    def _run_main(self, fw, frames, *, enrolling=False, known=None, clock=None, on_alert=None):
        index = {"i": 0}
        camera = MagicMock()

        def capture_array():
            i = index["i"]
            index["i"] += 1
            if i >= len(frames):
                raise KeyboardInterrupt
            item = frames[i]
            if isinstance(item, tuple):
                timestamp, frame = item
                if clock is not None:
                    clock["t"] = timestamp
                return frame
            return item

        camera.capture_array.side_effect = capture_array

        fake_time = MagicMock()
        if clock is not None:
            fake_time.time.side_effect = lambda: clock["t"]
        else:
            fake_time.time.return_value = 0

        fake_image = MagicMock()
        fake_image.save.side_effect = lambda buf, format="JPEG", quality=85: buf.write(b"fake-jpeg")

        with ExitStack() as stack:
            stack.enter_context(patch.object(fw, "Picamera2", return_value=camera))
            stack.enter_context(patch.object(fw, "load_known_faces", return_value=known or ([], [])))
            stack.enter_context(patch.object(fw.os.path, "exists", return_value=False))
            save_frame = stack.enter_context(patch.object(fw, "_save_latest_frame"))
            stack.enter_context(patch.object(fw.Image, "fromarray", return_value=fake_image))
            stack.enter_context(patch.object(fw, "_is_enrollment_active", return_value=enrolling))
            send_alert = stack.enter_context(patch.object(fw, "send_alert", side_effect=on_alert))
            stack.enter_context(patch.object(fw, "time", fake_time))
            post = stack.enter_context(patch.object(fw.requests, "post"))
            fw.main()

        camera.stop.assert_called_once()
        return save_frame, send_alert, post

    def test_no_detected_face_skips_unlock_and_alert(self):
        fw = self._load_watcher()
        fw.face_recognition.face_locations.return_value = []

        _, send_alert, post = self._run_main(fw, ["frame-0"], known=(["enc-a"], ["Alice"]))

        fw.face_recognition.face_encodings.assert_not_called()
        post.assert_not_called()
        send_alert.assert_not_called()

    def test_two_matches_selects_closest_distance_and_auto_unlocks(self):
        fw = self._load_watcher()
        fw.face_recognition.face_locations.return_value = [(10, 80, 90, 20)]
        fw.face_recognition.face_encodings.return_value = ["probe-enc"]
        fw.face_recognition.compare_faces.return_value = [True, True]
        fw.face_recognition.face_distance.return_value = [0.48, 0.35]

        _, send_alert, post = self._run_main(
            fw,
            ["frame-0"],
            known=(["enc-1", "enc-2"], ["First", "Second"]),
        )

        fw.face_recognition.compare_faces.assert_called_once_with(
            ["enc-1", "enc-2"],
            "probe-enc",
            tolerance=0.60,
        )
        post.assert_called_once_with(
            "http://test-backend/door/auto-unlock",
            json={"person_name": "Second"},
            headers={"X-Backend-Token": "test-token"},
            timeout=5,
        )
        send_alert.assert_not_called()

    def test_unknown_face_respects_alert_cooldown(self):
        fw = self._load_watcher()
        fw.face_recognition.face_locations.return_value = [(10, 80, 90, 20)]
        fw.face_recognition.face_encodings.return_value = ["unknown-enc"]
        fw.face_recognition.compare_faces.return_value = [False]
        fw.face_recognition.face_distance.return_value = [0.85]

        clock = {"t": 100}
        sent_times = []

        def record_alert(image_bytes):
            self.assertEqual(image_bytes, b"fake-jpeg")
            sent_times.append(clock["t"])

        _, send_alert, post = self._run_main(
            fw,
            [(100, "f1"), (129, "f2"), (130, "f3")],
            known=(["enc-1"], ["First"]),
            clock=clock,
            on_alert=record_alert,
        )

        self.assertEqual(sent_times, [100, 130])
        self.assertEqual(send_alert.call_count, 2)
        post.assert_not_called()

    def test_enrollment_refreshes_frame_and_skips_recognition_alert_and_unlock(self):
        fw = self._load_watcher()

        save_frame, send_alert, post = self._run_main(
            fw,
            ["enroll-frame"],
            enrolling=True,
            known=(["enc-1"], ["First"]),
        )

        save_frame.assert_called_once_with("enroll-frame")
        fw.face_recognition.face_locations.assert_not_called()
        fw.face_recognition.face_encodings.assert_not_called()
        fw.face_recognition.compare_faces.assert_not_called()
        fw.face_recognition.face_distance.assert_not_called()
        send_alert.assert_not_called()
        post.assert_not_called()


if __name__ == "__main__":
    unittest.main()
