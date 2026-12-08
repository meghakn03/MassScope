from statistics import mean, stdev
import unittest

from massscope.calibration import MassSummary, calibrate, particle_contrast
from massscope.camera import VirtualCamera
from massscope.detection import count_matches, detect_particles
from massscope.diagnostics import Fault, Recovery, inspect_frame
from massscope.simulator import Landing, Simulator


class PipelineTest(unittest.TestCase):
    def test_seeded_feed_detects_landings_with_few_misses(self):
        camera, simulator = VirtualCamera(), Simulator()
        self.assertEqual(detect_particles(camera.capture(())), [])
        actual = detected = matched = 0
        for _ in range(300):
            events = simulator.advance()
            frame = camera.capture(events)
            self.assertIsNone(inspect_frame(frame))
            peaks = detect_particles(frame)
            actual += len(events)
            detected += len(peaks)
            matched += count_matches(frame, peaks, events)
        self.assertGreater(actual, 500)
        self.assertGreater(matched / actual, 0.99)
        self.assertEqual(detected, matched)

    def test_calibration_estimates_held_out_masses(self):
        fit = calibrate()
        self.assertGreater(fit.r_squared, 0.99)
        self.assertIsNone(fit.estimate(fit.intercept))
        self.assertIsNone(fit.estimate(fit.intercept + 400 * fit.slope))
        camera = VirtualCamera(seed=211)
        summary = MassSummary()
        samples, errors = [], []
        for mass in (70, 120, 180, 240, 280):
            for _ in range(40):
                frame = camera.capture([Landing(1, 0.35, 0.6, mass)])
                peak, = detect_particles(frame)
                estimated = fit.estimate(particle_contrast(frame, peak))
                self.assertIsNotNone(estimated)
                summary.add(estimated)
                samples.append(estimated)
                errors.append(abs(estimated - mass))
        self.assertLess(mean(errors), 15)
        self.assertAlmostEqual(summary.mean, mean(samples))
        self.assertAlmostEqual(summary.sample_stddev, stdev(samples))
        self.assertEqual(sum(summary.histogram), len(samples))

    def test_quality_checks_classify_each_fault_and_allow_recovery(self):
        for setting, fault in (
            ("connected", Fault.CAMERA), ("focused", Fault.FOCUS), ("low_noise", Fault.NOISE)
        ):
            with self.subTest(fault=fault):
                camera, recovery = VirtualCamera(), Recovery()
                setattr(camera, setting, False)
                self.assertIs(inspect_frame(camera.capture_instrument_frame(())), fault)
                self.assertTrue(recovery.reject(fault))
                for _ in range(recovery.WAIT_TICKS):
                    self.assertTrue(recovery.wait())
                self.assertFalse(recovery.wait())
                setattr(camera, setting, True)
                self.assertIsNone(inspect_frame(camera.capture_instrument_frame(())))
                self.assertIs(recovery.confirm(), fault)
                self.assertEqual(recovery.attempts, 0)

    def test_recovery_rejects_retries_beyond_limit(self):
        recovery = Recovery()
        for _ in range(Recovery.MAX_ATTEMPTS):
            self.assertTrue(recovery.reject(Fault.CAMERA))
        self.assertFalse(recovery.reject(Fault.CAMERA))
