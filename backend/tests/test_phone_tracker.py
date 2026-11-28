import unittest

from modules.phone_tracker import PhoneTracker

BOX = [(10, 10, 50, 90, 0.8)]


class PhoneTrackerTest(unittest.TestCase):
    def test_enters_on_first_hit(self):
        tracker = PhoneTracker(hold_seconds=1.5)
        self.assertEqual(tracker.update(BOX, now=0.0), BOX)

    def test_holds_after_short_miss(self):
        tracker = PhoneTracker(hold_seconds=1.5)
        tracker.update(BOX, now=0.0)
        self.assertEqual(tracker.update([], now=1.0), BOX)

    def test_releases_after_hold_expires(self):
        tracker = PhoneTracker(hold_seconds=1.5)
        tracker.update(BOX, now=0.0)
        self.assertEqual(tracker.update([], now=1.6), [])
        self.assertEqual(tracker.update([], now=1.7), [])

    def test_new_hit_refreshes_hold(self):
        tracker = PhoneTracker(hold_seconds=1.5)
        tracker.update(BOX, now=0.0)
        tracker.update(BOX, now=1.4)
        self.assertEqual(tracker.update([], now=2.5), BOX)


if __name__ == "__main__":
    unittest.main()
