import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.killswitch import KillSwitch, StoppedByKillSwitch

def test_stop_file_halts():
    with tempfile.TemporaryDirectory() as d:
        stop = os.path.join(d, "STOP")
        ks = KillSwitch(stop)
        ks.check()  # no file: fine
        open(stop, "w").write("stop")
        try:
            ks.check(); assert False, "should have raised"
        except StoppedByKillSwitch:
            pass

def test_steps_after_stop_do_not_run():
    with tempfile.TemporaryDirectory() as d:
        stop = os.path.join(d, "STOP"); open(stop, "w").write("x")
        ks = KillSwitch(stop); ran = []
        try:
            for i in range(5):
                ks.check(); ran.append(i)
        except StoppedByKillSwitch:
            pass
        assert ran == []
