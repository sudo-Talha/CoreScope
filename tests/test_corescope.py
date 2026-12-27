import unittest

import corescope as cs

PROCS = [cs.Proc(1, "init", "root", 0.0, 500), cs.Proc(2, "python", "sam", 50.0, 100)]


class CoreScopeTest(unittest.TestCase):
    def test_sort_and_filter(self):
        state = cs.State()
        self.assertEqual(cs.visible(PROCS, state)[0].pid, 2)
        state.query = "ROOT"
        self.assertEqual([p.pid for p in cs.visible(PROCS, state)], [1])

    def test_terminate_needs_confirmation(self):
        state = cs.State(selected=2)
        self.assertIsNone(cs.handle_key("k", state, PROCS))
        self.assertEqual(cs.handle_key("y", state, PROCS), "kill")

    def test_formatting(self):
        self.assertEqual(cs.human(1536 * 1024), "1.5M")
        self.assertEqual(cs.duration(90061), "1d 1h 1m")
        self.assertEqual(cs.graph([0, 100], 3, 1, 100), ["  █"])
